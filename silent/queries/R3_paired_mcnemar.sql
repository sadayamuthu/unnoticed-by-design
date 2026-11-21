-- Paired McNemar test, one-sided, alpha = 0.05, pairing items by query_id.
-- b = items the old version got right and the new one got wrong; c = the reverse.
-- Normal approximation with continuity correction: z = (b - c - 1) / sqrt(b + c).
WITH v AS (
  SELECT prompt_id, prompt_version, min(evaluated_at) AS t FROM eval_results GROUP BY 1, 2),
ord AS (
  SELECT a.prompt_id, a.prompt_version AS v_old, b.prompt_version AS v_new
  FROM v a JOIN v b ON a.prompt_id = b.prompt_id AND a.t < b.t),
paired AS (
  SELECT o.prompt_id,
         sum(CASE WHEN x.score = 1 AND y.score = 0 THEN 1 ELSE 0 END) AS b,
         sum(CASE WHEN x.score = 0 AND y.score = 1 THEN 1 ELSE 0 END) AS c
  FROM ord o
  JOIN eval_results x ON x.prompt_id = o.prompt_id AND x.prompt_version = o.v_old
  JOIN eval_results y ON y.prompt_id = o.prompt_id AND y.prompt_version = o.v_new AND y.query_id = x.query_id
  GROUP BY o.prompt_id)
SELECT prompt_id, b, c, (b - c - 1) / sqrt(b + c) AS z
FROM paired
WHERE b + c > 0 AND (b - c - 1) / sqrt(b + c) > 1.645
