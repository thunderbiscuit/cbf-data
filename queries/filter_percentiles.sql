-- Filter size percentiles (p25, p50, p75, p90, p95, p99) for mainnet.
-- Change the table name to query a different network:
-- filters_mainnet | filters_signet | filters_testnet4
WITH ordered AS (
    SELECT
        filter_size,
        ROW_NUMBER() OVER (ORDER BY filter_size) AS rn,
        COUNT(*)     OVER ()                     AS total
    FROM filters_mainnet
)
SELECT
    " min: " || MIN(filter_size)                                        || " bytes "  AS min_bytes,
    " p25: " || MAX(CASE WHEN rn <= total * 0.25 THEN filter_size END)  || " bytes "  AS p25_bytes,
    " p50: " || MAX(CASE WHEN rn <= total * 0.50 THEN filter_size END)  || " bytes "  AS p50_bytes,
    " p75: " || MAX(CASE WHEN rn <= total * 0.75 THEN filter_size END)  || " bytes "  AS p75_bytes,
    " p90: " || MAX(CASE WHEN rn <= total * 0.90 THEN filter_size END)  || " bytes "  AS p90_bytes,
    " p95: " || MAX(CASE WHEN rn <= total * 0.95 THEN filter_size END)  || " bytes "  AS p95_bytes,
    " p99: " || MAX(CASE WHEN rn <= total * 0.99 THEN filter_size END)  || " bytes "  AS p99_bytes,
    " max: " || MAX(filter_size)                                        || " bytes "  AS max_bytes
FROM ordered;
