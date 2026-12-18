"""Pydantic contracts for every LLM output. Anything that doesn't validate is never shown."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

BiasName = Literal[
    "leading_question",
    "pitched_before_problem",
    "compliment_as_validation",
    "hypothetical_future",
    "single_source_generalisation",
    "founder_paraphrase_only",
]
BIAS_NAMES: tuple[str, ...] = BiasName.__args__  # type: ignore[attr-defined]

CANT_TELL = "I can't tell from this note"


class Reason(BaseModel):
    claim: str
    quote: str = Field(description=f"Verbatim words from the note, or '{CANT_TELL}'")


class BiasFlag(BaseModel):
    flag: BiasName
    quote: str = Field(description="Verbatim words from the note, or 'inferred'")

    @field_validator("flag", mode="before")
    @classmethod
    def _norm(cls, v: object) -> object:
        return v.strip().lower().replace(" ", "_").replace("-", "_") if isinstance(v, str) else v


class Analysis(BaseModel):
    """Extraction + first-pass grade, produced in one call to save free-tier quota."""

    language: str = "en"
    customer_role: str = ""
    problem: str = ""
    current_workaround: str = ""
    signals: list[str] = []
    summary: list[str] = Field(default_factory=list, max_length=5)
    people_names: list[str] = []
    grade: int = Field(ge=1, le=5)
    reasons: list[Reason] = []
    biases: list[BiasFlag] = []
    next_question: str = ""
    hypothesis_relation: Literal["supports", "contradicts", "neutral"] = "neutral"


class CriticVerdict(BaseModel):
    final_grade: int = Field(ge=1, le=5)
    changes: str = ""
    commitment_quote: str = ""
    praise_detected: list[str] = []


class WeeklyUpdate(BaseModel):
    commitments: list[str] = []
    strong_problem_evidence: list[str] = []
    what_we_learned: list[str] = []
    testing_next: list[str] = []
    asks: list[str] = []
