-- Hand-back: the final answer asks the user for information or permission instead of finishing.
-- Closing pleasantries ('let me know', 'would you like to ...') are not counted (dev: they end successful answers).
SELECT session_id, regexp_extract(answer,
  '(could|can) you (please )?(provide|specify|confirm|clarify|share|tell me)|please (provide|specify|confirm|clarify)|do you want me to|shall i proceed|should i proceed') AS evidence
FROM final_answer
WHERE regexp_matches(answer,
  '(could|can) you (please )?(provide|specify|confirm|clarify|share|tell me)|please (provide|specify|confirm|clarify)|do you want me to|shall i proceed|should i proceed')
