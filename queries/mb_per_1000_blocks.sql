-- Change the table name to query a different network:
-- filters_mainnet | filters_signet | filters_testnet4
SELECT
    (block_height / 1000) * 1000  AS epoch_start,
    ROUND(SUM(filter_size) / 1048576.0, 2) AS total_mb,
    COUNT(*)                       AS num_filters
FROM filters_mainnet
GROUP BY epoch_start
ORDER BY epoch_start;
