"""Weekly investor-style update drafted ONLY from founder-validated evidence."""

import json
from typing import Any

from proofline.llm import prompts
from proofline.llm.providers import LLM, Usage
from proofline.llm.schemas import WeeklyUpdate

SECTIONS = (
    ("commitments", "Commitments"),
    ("strong_problem_evidence", "Strong problem evidence"),
    ("what_we_learned", "What we learned"),
    ("testing_next", "What we're testing next"),
    ("asks", "Asks"),
)


def effective_grade(e: dict[str, Any]) -> int:
    """Accepted -> AI grade. Overridden -> the founder's grade: the human has the final word."""
    return int(e["founder_grade"] if e["status"] == "overridden" else e["ai_grade"])


async def draft(llm: LLM, items: list[dict[str, Any]], startup: str, usage: Usage) -> WeeklyUpdate:
    payload = [
        {
            "grade": effective_grade(e),
            "customer": e["customer_label"],
            "role": e["customer_role"],
            "problem": e["problem"],
            "workaround": e["current_workaround"],
            "signals": e["signals"],
            "relation_to_hypothesis": e["hypothesis_relation"],
            "next_question": e["next_question"],
        }
        for e in items
    ]
    user = f"Startup: {startup or 'unnamed'}\n<items>\n{json.dumps(payload, ensure_ascii=False)}\n</items>"
    update = await llm.chat_json(prompts.WEEKLY_SYSTEM, user, WeeklyUpdate, usage)
    if not any(effective_grade(e) == 5 for e in items):
        # Never let the model claim commitments the ledger doesn't contain.
        update = update.model_copy(update={"commitments": []})
    return update


def render(update: WeeklyUpdate, n_items: int) -> str:
    lines = [f"DRAFT weekly update (from {n_items} validated conversations, edit before sending)"]
    for key, title in SECTIONS:
        items: list[str] = getattr(update, key)
        lines.append(f"\n{title}:")
        lines += [f"- {i}" for i in items] or ["- (nothing validated yet)"]
    return "\n".join(lines)
