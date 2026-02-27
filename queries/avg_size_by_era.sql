-- Average MB per 1,000-block window (~1 week) by Bitcoin protocol era (mainnet only).
--   genesis-to-segwit  : blocks       0 – 481,823  (SegWit activates at 481,824)
--   segwit-to-taproot  : blocks 481,824 – 709,631  (Taproot activates at 709,632)
--   taproot-to-now     : blocks 709,632 – present
WITH windows AS (
    SELECT
        (block_height / 1000) * 1000        AS window_start,
        SUM(filter_size) / 1048576.0        AS window_mb
    FROM filters_mainnet
    GROUP BY block_height / 1000
)
SELECT
    CASE era
        WHEN 0 THEN "genesis-to-segwit  (blocks 0 to 481,823)       "
        WHEN 1 THEN "segwit-to-taproot  (blocks 481,824 to 709,631) "
        WHEN 2 THEN "taproot-to-now     (blocks 709,632+)           "
    END                              AS era,
    " avg: " || ROUND(AVG(window_mb), 2) || " MB "   AS avg_mb_per_1000_blocks,
    " min: " || ROUND(MIN(window_mb), 2) || " MB "   AS min_mb_per_1000_blocks,
    " max: " || ROUND(MAX(window_mb), 2) || " MB "   AS max_mb_per_1000_blocks
FROM (
    SELECT
        window_mb,
        CASE
            WHEN window_start < 481824 THEN 0
            WHEN window_start < 709632 THEN 1
            ELSE                            2
        END AS era
    FROM windows
)
GROUP BY era
ORDER BY era;
