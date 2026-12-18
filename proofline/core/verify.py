"""Deterministic proof check: every quote the model shows must really be in the note.

This is the 'proof' in Proofline. The LLM can't be trusted to quote faithfully, so code checks it
and removes anything it made up before the founder ever sees it.
"""

import re
from difflib import SequenceMatcher

from proofline.llm.schemas import CANT_TELL, Analysis, BiasFlag, Reason

_NON_WORD = re.compile(r"[^\w\s]")


def _norm(text: str) -> str:
    return " ".join(_NON_WORD.sub(" ", text.lower()).split())


def quote_in_note(quote: str, note: str, min_cover: float = 0.9) -> bool:
    q, n = _norm(quote), _norm(note)
    if not q:
        return False
    if q in n:
        return True
    # Tolerate tiny transcription/punctuation drift, never paraphrase.
    m = SequenceMatcher(None, n, q, autojunk=False).find_longest_match(0, len(n), 0, len(q))
    return m.size / len(q) >= min_cover


def verify_analysis(a: Analysis, note: str) -> tuple[Analysis, int]:
    """Return (analysis with only verified quotes, number of fabricated quotes removed)."""
    removed = 0
    reasons: list[Reason] = []
    for r in a.reasons:
        if r.quote.strip() == CANT_TELL or quote_in_note(r.quote, note):
            reasons.append(r)
        else:
            removed += 1
    biases: list[BiasFlag] = []
    for b in a.biases:
        if b.quote.strip().lower() == "inferred" or quote_in_note(b.quote, note):
            biases.append(b)
        else:
            removed += 1
            biases.append(BiasFlag(flag=b.flag, quote="inferred"))
    return a.model_copy(update={"reasons": reasons, "biases": biases}), removed
