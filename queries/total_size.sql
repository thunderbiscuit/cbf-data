SELECT
    'mainnet'  AS network, ROUND(SUM(filter_size) / 1048576.0, 2) AS total_mb, COUNT(*) AS total_filters FROM filters_mainnet
UNION ALL SELECT
    'signet',              ROUND(SUM(filter_size) / 1048576.0, 2), COUNT(*) FROM filters_signet
UNION ALL SELECT
    'testnet4',            ROUND(SUM(filter_size) / 1048576.0, 2), COUNT(*) FROM filters_testnet4;
