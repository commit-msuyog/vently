"""Only replay answers on an exact, unique question in the reviewed form."""
from collections import Counter


def apply_answers(mappings, answers):
    labels = Counter(m["field"].get("label") for m in mappings)
    for item in mappings:
        field = item["field"]
        label = field.get("label")
        if not label or labels[label] != 1 or not item["requires_review"]:
            continue
        if item["candidate_key"] == "cover_letter":
            continue
        if field.get("type") not in {None, "", "text", "email", "url", "tel", "number", "date"}:
            continue
        answer = answers.get(label, "").strip()
        if answer:
            item.update(candidate_key="reviewed_answer", value=answer, matched=True, requires_review=False)
