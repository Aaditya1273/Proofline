"""Note -> analysis (extract + grade) -> deterministic quote check -> critic -> final grade.

Two LLM calls per note. Extraction and first-pass grading share one call to stay inside the
free tier (Groq free: ~100 requests/day per model).
"""

from dataclasses import dataclass

from proofline.core.verify import quote_in_note, verify_analysis
from proofline.llm import prompts
from proofline.llm.providers import LLM, Usage
from proofline.llm.schemas import Analysis, CriticVerdict


@dataclass
class Graded:
    analysis: Analysis
    first_pass_grade: int
    final_grade: int
    critic_changes: str
    unverified_quotes: int


async def grade_note(llm: LLM, note: str, hypothesis: str, target: str, usage: Usage) -> Graded:
    raw = await llm.chat_json(
        prompts.ANALYZE_SYSTEM, prompts.analyze_user(hypothesis, target, note), Analysis, usage
    )
    analysis, removed = verify_analysis(raw, note)

    verdict = await llm.chat_json(
        prompts.CRITIC_SYSTEM,
        prompts.critic_user(hypothesis, note, analysis.model_dump_json(exclude={"people_names"})),
        CriticVerdict,
        usage,
    )
    final, changes = enforce_critic_rules(analysis.grade, verdict, note)
    if removed:
        changes = f"{changes} Removed {removed} quote(s) not found in your note.".strip()
    return Graded(analysis, raw.grade, final, changes, removed)


def enforce_critic_rules(first: int, v: CriticVerdict, note: str) -> tuple[int, str]:
    """The critic may lower freely; it may only raise with a commitment quote that is really there."""
    if v.final_grade <= first:
        return v.final_grade, v.changes or "No change."
    if v.commitment_quote and quote_in_note(v.commitment_quote, note):
        return v.final_grade, v.changes
    return first, "Critic tried to raise the grade without a verifiable commitment quote; kept."
