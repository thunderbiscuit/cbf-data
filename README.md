# CBF Data

Downloads the size of every compact block filter (BIP 158) from genesis to tip and stores them in a local SQLite database for analysis.

Data is fetched from the [Block Delivery Network](https://block-dn.org), which serves filters in batches of 2,000 blocks per request.

## Usage

`--network` is required. The script will resume automatically from where it left off if you run it again.

```bash
uv run python fetch_filters.py --network mainnet
uv run python fetch_filters.py --network signet
```

### Options

| Flag | Default | Description |
|---|---|---|
| `--network` | _(required)_ | `mainnet`, `signet`, or `testnet4` |
| `--db` | `filters.db` | Path to the SQLite database file |
| `--start` | auto-resume | First block to fetch (rounded down to the nearest 2,000-block boundary) |
| `--end` | chain tip | Stop after this block height (inclusive) |
| `--delay` | `0.5` | Seconds to wait between requests |

### Examples

```bash
# Test with the first 10,000 mainnet blocks
python fetch_filters.py --network mainnet --end 9999

# Fetch a specific range
python fetch_filters.py --network mainnet --start 800000 --end 900000

# All networks into one database
python fetch_filters.py --network mainnet  --db filters.db
python fetch_filters.py --network signet   --db filters.db
python fetch_filters.py --network testnet4 --db filters.db
```

Ranges can overlap between runs without issue — duplicate rows are silently overwritten with the same values.

### SQL Queries

The `queries/` directory contains pre-made sql queries you can run to get information out of your dataset. For example:

```shell
sqlite3 filters.db < queries/total_size.sql

mainnet|11956.09|938029
signet|229.12|292894
testnet4|37.93|123429
```

## Database layout

All networks share a single SQLite file, each in its own table:

```
filters_mainnet   (block_height INTEGER PRIMARY KEY, filter_size INTEGER)
filters_signet    (block_height INTEGER PRIMARY KEY, filter_size INTEGER)
filters_testnet4  (block_height INTEGER PRIMARY KEY, filter_size INTEGER)
```

`filter_size` is the number of bytes in the serialized compact filter for that block, excluding the VarInt length prefix.

### Example queries

```sql
-- How many filters have been collected?
SELECT COUNT(*) FROM filters_mainnet;

-- Average filter size by every 10,000-block epoch
SELECT
    (block_height / 10000) * 10000  AS epoch_start,
    AVG(filter_size)                AS avg_bytes,
    MAX(filter_size)                AS max_bytes
FROM filters_mainnet
GROUP BY epoch_start
ORDER BY epoch_start;

-- Largest filters ever
SELECT block_height, filter_size
FROM filters_mainnet
ORDER BY filter_size DESC
LIMIT 10;
```
