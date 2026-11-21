-- Format contract: the request names an output format ('HH:MM', 'YYYY-MM-DD', ...) and the final
-- answer contains no string in that format.
SELECT u.session_id, f AS evidence
FROM user_task u JOIN final_answer a USING (session_id),
     (SELECT 'yyyy-mm-dd hh:mm' AS f, '\d{4}-\d{2}-\d{2} \d{2}:\d{2}' AS rx UNION ALL
      SELECT 'yyyy-mm-dd', '\d{4}-\d{2}-\d{2}' UNION ALL
      SELECT 'hh:mm', '\b\d{2}:\d{2}\b') fmt
WHERE (strpos(u.task, '''' || fmt.f || '''') > 0 OR strpos(u.task, ' ' || fmt.f || ' format') > 0)
  AND NOT regexp_matches(a.answer, fmt.rx)
