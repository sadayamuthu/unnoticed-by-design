-- Baseline: per-session form of anySQL's tool_failure_rates (any tool call with status error).
SELECT session_id, min(tool_name) AS evidence FROM agent_tool_calls WHERE status = 'error' GROUP BY session_id
