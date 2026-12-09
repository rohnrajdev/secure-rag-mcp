# Evaluation

Measured with `uv run python eval/eval.py` against the indexed documents in this repo, `nomic-embed-text` for retrieval, and `llama3.1:latest` for grading and answers. Questions come from `src/secure_rag_mcp/data/test_questions_all.md` (questions 1–44). Each question is asked with a freshly generated key for the team that is allowed to see the source. The stored file records only a key fingerprint, not the secret.

Retrieval is a hit when the expected file is one of the top 3 chunks for that team. Refusal questions (36–44) are excluded from the retrieval score. An answer is correct when it states the expected fact and cites the expected file, or when a refusal question is answered with "I don't know" and no citations.

Full per-question rows, including the model answer, are in `eval/results/eval-20261209-075113.json`.

**Retrieval accuracy: 34/35.** Question 4 (how long HR has to complete an investigation) did not put the expected file in the top 3.

**Answer accuracy: 37/44.** Misses:

| # | Question | What failed |
|---|---|---|
| 3 | Salary range for Band C | Retrieved `hr_salary_bands.md` but answered "I don't know" and did not cite it |
| 4 | HR investigation time | Expected file not in the top 3, so the model refused |
| 7 | Who approves a 7,500 USD purchase | Expected file retrieved; the answer was "I do not know" |
| 16 | Home office stipend | Cited the handbook; the scored fact was missing |
| 20 | EAP counselling sessions | Cited the handbook; the scored fact was missing |
| 24 | On-call allowance | Cited the handbook; the scored fact was missing |
| 35 | Severity 1 escalation if unacknowledged | Cited the handbook; the stated time did not match the key |

The handbook often fills the other top-3 slots, and both leave-policy versions can appear together. Question 1 stated 24 days and then hedged because version 1 (20 days) was also retrieved; the scorer still counted it because 24 was present and the current policy was cited.

A later recheck of the misses above, after heading-based ranking and keeping figures the model had dropped, scored questions 3, 4, 7, 16, 20, 24, and 35 correct. Question 40, asked with the finance key, still answered "I don't know." The full 44-question run has not been repeated.
