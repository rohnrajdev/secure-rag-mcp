"""Questions 1–44 from the answer key. Expected answers stay on the server."""

import re
from pathlib import Path

ANSWER_KEY = Path(__file__).resolve().parents[1] / "src" / "secure_rag_mcp" / "data" / "test_questions_all.md"

TEAM_NAMES = {"hr": "hr", "finance": "finance", "general": "all", "any": "all"}

FILE_HINTS = (
    ("leave policy v2", "hr_leave_policy_v2.md"),
    ("salary bands", "hr_salary_bands.md"),
    ("disciplinary", "hr_disciplinary_process.md"),
    ("it security", "all_it_security_handbook.md"),
    ("expense policy", "finance_expense_policy.md"),
    ("budget approval", "finance_budget_approval.md"),
    ("audit checklist", "finance_audit_checklist.md"),
    ("incident runbook", "all_incident_runbook.md"),
    ("office hours", "all_office_holiday_list.md"),
    ("holiday", "all_office_holiday_list.md"),
    ("code of conduct", "all_code_of_conduct.md"),
    ("employee handbook", "employee_handbook.md"),
    ("handbook", "employee_handbook.md"),
)


def load_cases() -> list[dict]:
    part = ""
    cases = []
    for line in ANSWER_KEY.read_text(encoding="utf-8").splitlines():
        if line.startswith("## ") and "Part A" in line:
            part = "A"
            continue
        if line.startswith("## ") and "Part B" in line:
            part = "B"
            continue
        if line.startswith("## ") and "Part C" in line:
            part = "C"
            continue
        if line.startswith("## ") and "Part D" in line:
            part = "D"
            continue
        if line.startswith("## ") and "Part E" in line:
            break
        cells = _cells(line)
        if part not in {"A", "B", "C", "D"} or cells is None or not cells[0].isdigit():
            continue
        cases.append(_case(part, cells))
    return cases


def score_case(case: dict, answer: str, cited_files: list[str]) -> dict:
    text = answer or ""
    folded = text.lower().replace("’", "'")
    refused = "don't know" in folded or "do not know" in folded
    cited = [name for name in cited_files if name]
    if case["refusal"]:
        citation_ok = not cited
        correct = refused and citation_ok
        return {"answer_ok": refused, "citation_ok": citation_ok, "correct": correct, "cited": cited}
    answer_ok = _answer_matches(case["expected"], text)
    citation_ok = any(name in case["files"] for name in cited)
    return {
        "answer_ok": answer_ok,
        "citation_ok": citation_ok,
        "correct": answer_ok and citation_ok,
        "cited": cited,
    }


def _case(part: str, cells: list[str]) -> dict:
    if part == "A":
        number, team, question, expected, citation = cells[:5]
    elif part == "D":
        number, team, question, expected = cells[:4]
        citation = ""
    else:
        number, question, expected, citation = cells[0], cells[1], cells[2], cells[3] if len(cells) > 3 else ""
        team = "general"
    team_name = TEAM_NAMES[team.strip().lower()]
    return {
        "number": int(number),
        "part": part,
        "team": team_name,
        "question": question.strip(),
        "expected": expected.strip(),
        "files": [] if part == "D" else _files(part, f"{citation} {expected}"),
        "refusal": part == "D",
    }


def _files(part: str, text: str) -> list[str]:
    if part in {"B", "C"}:
        found = ["employee_handbook.md"]
    else:
        found = []
    lowered = text.lower()
    for hint, name in FILE_HINTS:
        if hint in lowered and name not in found:
            found.append(name)
    return found


def _cells(line: str) -> list[str] | None:
    if not line.startswith("|"):
        return None
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    if not cells or all(set(cell) <= set("-: ") and cell for cell in cells):
        return None
    return cells


def _answer_matches(expected: str, answer: str) -> bool:
    expected_body = _without_parens(expected)
    numbers = _numbers(expected_body)
    haystack = answer.lower().replace(",", "")
    if numbers:
        return all(number in haystack for number in numbers)
    words = [word for word in re.findall(r"[a-z0-9]+", expected_body.lower()) if len(word) >= 6]
    if not words:
        words = [word for word in re.findall(r"[a-z0-9]+", expected_body.lower()) if len(word) >= 4]
    return bool(words) and all(word in haystack for word in words)


def _without_parens(text: str) -> str:
    return re.sub(r"\([^)]*\)", " ", text)


def _numbers(text: str) -> list[str]:
    return [raw.replace(",", "") for raw in re.findall(r"\d[\d,]*", text)]
