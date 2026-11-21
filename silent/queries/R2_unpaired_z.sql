-- Unpaired two-proportion z-test, one-sided (later version worse), alpha = 0.05.
WITH v AS (
  SELECT prompt_id, prompt_version, min(evaluated_at) AS t, avg(score) AS p, count(*) AS n
  FROM eval_results GROUP BY prompt_id, prompt_version),
pairs AS (
  SELECT a.prompt_id, a.p AS p_old, b.p AS p_new, a.n AS n_old, b.n AS n_new,
         (a.p * a.n + b.p * b.n) / (a.n + b.n) AS p_pool
  FROM v a JOIN v b ON a.prompt_id = b.prompt_id AND a.t < b.t)
SELECT prompt_id, p_old - p_new AS drop,
       (p_old - p_new) / sqrt(greatest(p_pool * (1 - p_pool) * (1.0 / n_old + 1.0 / n_new), 1e-12)) AS z
FROM pairs
WHERE (p_old - p_new) / sqrt(greatest(p_pool * (1 - p_pool) * (1.0 / n_old + 1.0 / n_new), 1e-12)) > 1.645
