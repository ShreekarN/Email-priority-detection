import csv
import re
from pathlib import Path


LOW_PATTERNS = [
    r"\bno immediate action\b",
    r"\bdoes not require immediate action\b",
    r"\bnon-urgent\b",
    r"\bno urgent\b",
    r"\bout[- ]of[- ]office\b",
    r"\bpromotional\b",
    r"\bunsolicited\b",
    r"\bcasual\b",
    r"\binformative update\b",
]

MEDIUM_PATTERNS = [
    r"\btimely response\b",
    r"\bdeadline\b",
    r"\bby end of (the )?day\b",
    r"\bby tomorrow\b",
    r"\bby thursday\b",
    r"\brequires response\b",
    r"\bspecific date\b",
    r"\bfollow[- ]up\b",
    r"\bimportant dates?\b",
]


def matches_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(p, text, flags=re.IGNORECASE) for p in patterns)


def main():
    root = Path(__file__).resolve().parent
    csv_path = root / "datasets" / "raw" / "github_labels.csv"
    changes_path = root / "results" / "label_audit_changes.csv"
    out_tmp = root / "datasets" / "raw" / "github_labels.audit_tmp.csv"

    rows = []
    changes = []

    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, skipinitialspace=True)
        fieldnames = reader.fieldnames or ["email", "priority", "justification"]
        for row in reader:
            priority = str(row.get("priority", "")).strip()
            just = str(row.get("justification", "")).strip()
            new_priority = priority

            # Only audit medium(3) vs low(4) boundary.
            if priority == "3" and matches_any(just, LOW_PATTERNS):
                new_priority = "4"
            elif priority == "4" and matches_any(just, MEDIUM_PATTERNS):
                new_priority = "3"

            if new_priority != priority:
                changes.append(
                    {
                        "email": row.get("email", ""),
                        "old_priority": priority,
                        "new_priority": new_priority,
                        "justification": just,
                    }
                )
                row["priority"] = new_priority

            rows.append(row)

    with open(out_tmp, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    with open(changes_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["email", "old_priority", "new_priority", "justification"]
        )
        writer.writeheader()
        writer.writerows(changes)

    # Atomic replace after successful write.
    out_tmp.replace(csv_path)
    print(f"Applied conservative label updates: {len(changes)}")
    print(f"Change log: {changes_path}")


if __name__ == "__main__":
    main()
