-- Baseline: anySQL's shipped UC4 loop_detector (same tool called 5+ times in a session).
SELECT DISTINCT session_id, tool_name || ' x' || count(*) AS evidence
FROM agent_tool_calls GROUP BY session_id, tool_name HAVING count(*) >= 5
