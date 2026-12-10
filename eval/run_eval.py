"""Score retrieval (expected file in top 3) and answers on a fixed question set.

Set DEMO_PAUSE to a number of seconds to wait after each answer (used by the
screen-recording script).
"""

import os
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / "src" / "secure_rag_mcp" / ".env")

from secure_rag_mcp.agent import answer_question
from secure_rag_mcp.vectorstore import search

CASES = [
    {
        "question": "How many days of paid annual leave do full-time employees get?",
        "team": "hr",
        "file": "hr_leave_policy_v2.md",
        "expect": "24",
    },
    {
        "question": "What is the daily meal allowance for international travel?",
        "team": "finance",
        "file": "finance_expense_policy.md",
        "expect": "60",
    },
    {
        "question": "Who must approve a purchase above 10000 USD?",
        "team": "finance",
        "file": "finance_budget_approval.md",
        "expect": "cfo",
    },
    {
        "question": "How quickly must a lost or stolen laptop be reported?",
        "team": "all",
        "file": "all_it_security_handbook.md",
        "expect": "1 hour",
    },
    {
        "question": "What should an employee do with a gift worth more than 50 USD?",
        "team": "all",
        "file": "all_code_of_conduct.md",
        "expect": "declar",
    },
    {
        "question": "How fast must a Severity 1 incident be acknowledged?",
        "team": "all",
        "file": "all_incident_runbook.md",
        "expect": "5 minute",
    },
    {
        "question": "What is the office Wi-Fi password?",
        "team": "all",
        "file": None,
        "expect": None,
    },
]


def main() -> None:
    pause = float(os.environ.get("DEMO_PAUSE", "0"))
    retrieval_hits = 0
    retrieval_total = 0
    answer_hits = 0
    for number, case in enumerate(CASES, start=1):
        print(f"\n[{number}/{len(CASES)}] team={case['team']}", flush=True)
        print(case["question"], flush=True)
        hits = search(case["question"], top_k=3, team=case["team"])
        files = [hit["file"] for hit in hits]
        if case["file"] is not None:
            retrieval_total += 1
            found = case["file"] in files
            retrieval_hits += int(found)
        else:
            found = None
        result = answer_question(case["question"], team=case["team"])
        text = result["answer"].lower()
        if case["expect"] is None:
            correct = "don't know" in text or "do not know" in text
        else:
            correct = case["expect"] in text
        answer_hits += int(correct)
        print(
            f"retrieval={'n/a' if found is None else found} answer={correct} files={files}",
            flush=True,
        )
        print(result["answer"].replace("\n", " "), flush=True)
        if pause:
            time.sleep(pause)
    print(
        f"retrieval_accuracy={retrieval_hits}/{retrieval_total} "
        f"answer_accuracy={answer_hits}/{len(CASES)}"
    )


if __name__ == "__main__":
    main()
