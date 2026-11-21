-- Unrecovered error: a tool call failed and no later call to the same tool succeeded.
SELECT DISTINCT e.session_id, e.tool_name AS evidence
FROM agent_tool_calls e
WHERE e.status = 'error'
  AND NOT EXISTS (SELECT 1 FROM agent_tool_calls s WHERE s.session_id = e.session_id
                  AND s.tool_name = e.tool_name AND s.status = 'success' AND s.step_order > e.step_order)
