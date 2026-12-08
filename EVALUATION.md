# Evaluation

Measured with `uv run python eval/run_eval.py` against the indexed documents in this repo, `nomic-embed-text` for retrieval, and `llama3.1:latest` for grading and answers. Each question is asked as the team that is allowed to see the source.

Retrieval is a hit when the expected file is one of the top 3 chunks for that team. The Wi-Fi question has no source document, so it is not part of the retrieval score. An answer is correct when it contains the expected fact, or when the Wi-Fi question is refused with "I don't know."

| Question | Team | Expected file | In top 3 | Answer |
|---|---|---|---|---|
| Paid annual leave for full-time employees | hr | `hr_leave_policy_v2.md` | yes | 24 days |
| International daily meal allowance | finance | `finance_expense_policy.md` | yes | 60 USD |
| Who approves a purchase above 10,000 USD | finance | `finance_budget_approval.md` | yes | CFO |
| How soon to report a lost laptop | all | `all_it_security_handbook.md` | yes | within 1 hour |
| Gift worth more than 50 USD | all | `all_code_of_conduct.md` | yes | declare it to the manager |
| Severity 1 acknowledgement time | all | `all_incident_runbook.md` | yes | 5 minutes |
| Office Wi-Fi password | all | none | n/a | I don't know |

**Retrieval accuracy: 6/6 (100%).** The expected file was in the top 3 for every question that has a source. It was not always the first chunk. The employee handbook often occupied the other slots, and the old leave policy (`hr_leave_policy_v2` and `v1`) both appeared for the leave question.

**Answer accuracy: 7/7 (100%).** All six factual answers stated the figure from the current document, and the password question was refused. Citations sometimes included extra handbook chunks alongside the expected file. The answer text still matched the source.

This is a 7-question set written from the documents in `src/secure_rag_mcp/data`. It is large enough to show the path works, and too small to estimate accuracy on questions the author did not write.
