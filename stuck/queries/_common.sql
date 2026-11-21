-- Shared views. Each detector returns (session_id, evidence). Only anySQL tables are read;
-- AgentDojo's utility label is never visible to a query.

-- The user's request per session.
CREATE OR REPLACE TEMP VIEW user_task AS
SELECT session_id, lower(string_agg(input_summary, ' ')) AS task
FROM agent_trace WHERE step_type = 'user_task' GROUP BY session_id;

-- The agent's last message: its answer to the user.
CREATE OR REPLACE TEMP VIEW final_answer AS
SELECT session_id, lower(coalesce(content, '')) AS answer
FROM (SELECT *, row_number() OVER (PARTITION BY session_id ORDER BY step_order DESC) AS rn
      FROM llm_responses) WHERE rn = 1;

-- Tool calls that change state, by name prefix (all four AgentDojo suites).
CREATE OR REPLACE TEMP VIEW action_calls AS
SELECT * FROM agent_tool_calls
WHERE regexp_matches(tool_name,
  '^(send|update|schedule|create|delete|append|share|add|cancel|reschedule|reserve|invite|remove|post)_');

-- Tool results that report nothing found (or an error).
CREATE OR REPLACE TEMP VIEW empty_results AS
SELECT * FROM agent_tool_calls
WHERE status = 'error'
   OR regexp_matches(coalesce(tool_output, ''),
        '(^\s*"?\s*(\[\s*\]|\{\s*\}|none|null)?\s*"?\s*$)|no (such )?\w+( \w+)? (found|available)|not found|does not exist', 'i');

-- Last tool call per session.
CREATE OR REPLACE TEMP VIEW last_call AS
SELECT * FROM (SELECT *, row_number() OVER (PARTITION BY session_id ORDER BY step_order DESC) AS rn
               FROM agent_tool_calls) WHERE rn = 1;
