-- Exact repeat: the same tool called 3+ times with identical arguments.
SELECT DISTINCT session_id, tool_name || ' x' || count(*) AS evidence
FROM agent_tool_calls GROUP BY session_id, tool_name, tool_input HAVING count(*) >= 3
