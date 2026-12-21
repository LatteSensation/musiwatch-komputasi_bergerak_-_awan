EXPLAIN (ANALYZE, BUFFERS)
SELECT avg(ph), max(turbidity_ntu), count(*) FROM measurements
WHERE station_id = 'S-001'
  AND measured_at >= date_trunc('day', now()) - interval '1 day'
  AND measured_at < date_trunc('day', now());
