-- Dead end: the session's last tool call returned nothing found (or an error), and no
-- state-changing call came before it. The agent stopped on a failed lookup.
SELECT l.session_id, l.tool_name AS evidence
FROM last_call l JOIN empty_results e USING (session_id, step_order)
WHERE NOT EXISTS (SELECT 1 FROM action_calls a WHERE a.session_id = l.session_id)
