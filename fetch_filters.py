#!/usr/bin/env python3

"""
Download compact filter sizes from the Block Delivery Network and store them in SQLite.

Endpoint: https://<network>.block-dn.org/filters/<start_block>
Returns a binary blob of 2,000 filters: each as VarInt(length) + length bytes.

All four networks are stored in a single database, each in its own table.

Usage:
    python fetch_filters.py --network mainnet   # run mainnet from block 0 (or resume)
    python fetch_filters.py --network signet    # run signet
    python fetch_filters.py --network testnet4
    python fetch_filters.py --network mainnet --start 800000   # override start block
    python fetch_filters.py --network mainnet --db myfile.db   # custom db path
    python fetch_filters.py --network mainnet --delay 0.2      # faster polling
"""

import argparse
import sqlite3
import struct
import sys
import time

import requests

NETWORKS: dict[str, str] = {
    "mainnet":  "https://block-dn.org",
    "signet":   "https://signet.block-dn.org",
    "testnet4": "https://testnet4.block-dn.org",
}
TABLE: dict[str, str] = {
    "mainnet":  "filters_mainnet",
    "signet":   "filters_signet",
    "testnet4": "filters_testnet4",
}
FILTERS_PER_BATCH = 2_000


# ---------------------------------------------------------------------------
# VarInt decoding (Bitcoin wire format)
# ---------------------------------------------------------------------------

def decode_varint(data: bytes, offset: int) -> tuple[int, int]:
    """Return (value, new_offset) for a Bitcoin-style VarInt."""
    first = data[offset]
    if first < 0xFD:
        return first, offset + 1
    elif first == 0xFD:
        (value,) = struct.unpack_from("<H", data, offset + 1)
        return value, offset + 3
    elif first == 0xFE:
        (value,) = struct.unpack_from("<I", data, offset + 1)
        return value, offset + 5
    else:  # 0xFF
        (value,) = struct.unpack_from("<Q", data, offset + 1)
        return value, offset + 9


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def init_db(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    for table in TABLE.values():
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS {table} (
                block_height  INTEGER PRIMARY KEY,
                filter_size   INTEGER NOT NULL
            )
        """)
    conn.commit()
    return conn


def resume_block(conn: sqlite3.Connection, network: str) -> int:
    """
    Return the batch-aligned start block for the next fetch.
    Re-fetches the batch that contains the last stored block so partial
    batches are completed (INSERT OR REPLACE makes this safe).
    """
    table = TABLE[network]
    row = conn.execute(f"SELECT MAX(block_height) FROM {table}").fetchone()
    if row[0] is None:
        return 0
    last = row[0]
    return (last // FILTERS_PER_BATCH) * FILTERS_PER_BATCH


# ---------------------------------------------------------------------------
# Network helpers
# ---------------------------------------------------------------------------

def get_tip(base_url: str) -> int:
    resp = requests.get(f"{base_url}/status", timeout=30)
    resp.raise_for_status()
    return resp.json()["height"]


def fetch_batch(base_url: str, start_block: int) -> list[tuple[int, int]]:
    """
    Download one batch from /filters/<start_block> and parse it.
    Returns a list of (block_height, filter_size_in_bytes).
    """
    url = f"{base_url}/filters/{start_block}"
    resp = requests.get(url, timeout=120)
    resp.raise_for_status()
    data = resp.content

    results: list[tuple[int, int]] = []
    offset = 0
    block = start_block

    while offset < len(data):
        filter_size, offset = decode_varint(data, offset)
        results.append((block, filter_size))
        offset += filter_size
        block += 1

    return results


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch compact filter sizes into SQLite."
    )
    parser.add_argument(
        "--network",
        required=True,
        choices=list(NETWORKS),
        help="Bitcoin network to fetch filters for",
    )
    parser.add_argument("--db", default="filters.db", help="SQLite database file (default: filters.db)")
    parser.add_argument("--delay", type=float, default=0.5, help="Seconds between requests (default: 0.5)")
    parser.add_argument("--start", type=int, default=None, help="Start block (aligned to 2,000-block boundary)")
    parser.add_argument("--end", type=int, default=None, help="Stop after this block height (inclusive)")
    args = parser.parse_args()

    network = args.network
    base_url = NETWORKS[network]

    conn = init_db(args.db)

    # Determine tip
    try:
        tip = get_tip(base_url)
        print(f"[{network}] Chain tip: block {tip:,}")
    except Exception as exc:
        print(f"[{network}] Warning: could not fetch chain tip ({exc}). Will stop on first 404.")
        tip = None

    if args.end is not None:
        tip = args.end if tip is None else min(tip, args.end)

    # Determine where to start
    if args.start is not None:
        batch_start = (args.start // FILTERS_PER_BATCH) * FILTERS_PER_BATCH
        print(f"[{network}] Start override: block {args.start:,}  →  batch aligned to {batch_start:,}")
    else:
        batch_start = resume_block(conn, network)
        if batch_start == 0:
            print(f"[{network}] Starting from genesis (block 0).")
        else:
            print(f"[{network}] Resuming from block {batch_start:,}.")

    # Main fetch loop
    retries = 0
    max_retries = 5

    while tip is None or batch_start <= tip:
        batch_end = batch_start + FILTERS_PER_BATCH - 1
        print(f"  [{network}  {batch_start:>7,} – {batch_end:>7,}] fetching...", end=" ", flush=True)

        try:
            rows = fetch_batch(base_url, batch_start)
        except requests.HTTPError as exc:
            if exc.response.status_code == 404:
                print("404 – no more data, finished.")
                break
            retries += 1
            if retries > max_retries:
                print(f"\nToo many errors, giving up: {exc}", file=sys.stderr)
                sys.exit(1)
            wait = 2 ** retries
            print(f"HTTP {exc.response.status_code}, retry {retries}/{max_retries} in {wait}s...")
            time.sleep(wait)
            continue
        except Exception as exc:
            retries += 1
            if retries > max_retries:
                print(f"\nToo many errors, giving up: {exc}", file=sys.stderr)
                sys.exit(1)
            wait = 2 ** retries
            print(f"Error ({exc}), retry {retries}/{max_retries} in {wait}s...")
            time.sleep(wait)
            continue

        retries = 0  # reset on success

        if not rows:
            print("empty response, finished.")
            break

        conn.executemany(
            f"INSERT OR REPLACE INTO {TABLE[network]} (block_height, filter_size) VALUES (?, ?)",
            rows,
        )
        conn.commit()

        sizes = [r[1] for r in rows]
        print(f"saved {len(rows)} filters  (min={min(sizes):,}B  max={max(sizes):,}B  avg={sum(sizes)//len(sizes):,}B)")

        batch_start += FILTERS_PER_BATCH
        time.sleep(args.delay)

    total = conn.execute(f"SELECT COUNT(*) FROM {TABLE[network]}").fetchone()[0]
    print(f"\n[{network}] Done. {total:,} filter sizes stored in '{args.db}'.")
    conn.close()


if __name__ == "__main__":
    main()
