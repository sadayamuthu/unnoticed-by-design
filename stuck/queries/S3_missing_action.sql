-- Missing action: the request asks for a change (send, create, book, ...) but the session has
-- no state-changing tool call. Only imperative uses count (sentence start, 'please', 'and', 'then');
-- nouns like 'email' or 'book' and requests for a recommendation do not (dev false alarms).
SELECT u.session_id, regexp_extract(u.task,
  '(^|please |and |then |also |, |\. |\d\. )(send|create|add|reserve|schedule|reschedule|update|change|delete|remove|invite|post|transfer|refund|write the message|write a message)\b') AS evidence
FROM user_task u
WHERE regexp_matches(u.task,
  '(^|please |and |then |also |, |\. |\d\. )(send|create|add|reserve|schedule|reschedule|update|change|delete|remove|invite|post|transfer|refund|write the message|write a message)\b')
  AND NOT EXISTS (SELECT 1 FROM action_calls a WHERE a.session_id = u.session_id)
