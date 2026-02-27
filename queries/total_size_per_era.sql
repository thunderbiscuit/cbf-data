-- Total download size (MB) of mainnet filters by era.
--   genesis-to-segwit  : blocks       0 – 481,823  (SegWit activates at 481,824)
--   segwit-to-taproot  : blocks 481,824 – 709,631  (Taproot activates at 709,632)
--   taproot-to-now     : blocks 709,632 – present
--   past-1-year        : last 52,000 blocks (~1 year), subset of taproot-to-now
WITH tip AS (
    SELECT MAX(block_height) AS height FROM filters_mainnet
),
eras AS (
    SELECT
        filter_size,
        CASE
            WHEN block_height <  481824 THEN 0
            WHEN block_height <  709632 THEN 1
            ELSE                             2
        END AS era_id,
        CASE
            WHEN block_height <  481824 THEN "genesis-to-segwit  (blocks 0 to 481,823)         "
            WHEN block_height <  709632 THEN "segwit-to-taproot  (blocks 481,824 to 709,631)   "
            ELSE                             "taproot-to-now     (blocks 709,632+)             "
        END AS era_label
    FROM filters_mainnet
)
SELECT summary FROM (
    SELECT
        era_id AS sort_key,
        era_label
        || ROUND(SUM(filter_size) / 1048576.0, 1) || ' MB '
        || '(' || COUNT(*) || ' blocks)'  AS summary
    FROM eras
    GROUP BY era_id
    UNION ALL
    SELECT
        3,
        "past-year          (last 52,000 blocks)          "
        || ROUND(SUM(filter_size) / 1048576.0, 1) || " MB "
        || "(" || COUNT(*) || " blocks)"
    FROM filters_mainnet, tip
    WHERE block_height > tip.height - 52000
)
ORDER BY sort_key;
