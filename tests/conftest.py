from typing import Any, TypeVar

import pytest
from pydantic import BaseModel

from proofline.config import Settings
from proofline.core.service import Service
from proofline.llm.providers import Usage
from proofline.storage.repo import Repo

T = TypeVar("T", bound=BaseModel)

NOTE = (
    "Talked to Sarah Chen, ops lead at a 40-person bakery. Last month they threw away "
    "300 euros of bread because the order sheet was wrong. She now spends every Sunday night "
    "fixing it in Excel. She said: honestly I'd love an app for this. Call me on +33 6 12 34 56 78."
)

ANALYSIS: dict[str, Any] = {
    "language": "en",
    "customer_role": "ops lead at a bakery",
    "problem": "wrong order sheets cause waste",
    "current_workaround": "fixes it in Excel every Sunday",
    "signals": ["lost 300 euros last month"],
    "summary": ["Sarah Chen loses money on wrong orders", "Uses Excel", "Said she'd love an app"],
    "people_names": ["Sarah Chen"],
    "grade": 4,
    "reasons": [
        {"claim": "Specific past cost", "quote": "threw away 300 euros of bread"},
        {"claim": "Existing workaround", "quote": "fixing it in Excel"},
        {
            "claim": "Customer begged to pay",
            "quote": "I will pay you 1000 euros today",
        },  # fabricated
    ],
    "biases": [{"flag": "compliment_as_validation", "quote": "I'd love an app for this"}],
    "next_question": "What did the last wrong order cost you?",
    "hypothesis_relation": "supports",
}


class FakeLLM:
    def __init__(
        self, analysis: dict[str, Any] | None = None, critic: dict[str, Any] | None = None
    ):
        self.analysis = analysis or ANALYSIS
        self.critic = critic or {"final_grade": 4, "changes": "No change."}
        self.calls: list[str] = []

    async def chat_json(self, system: str, user: str, schema: type[T], usage: Usage) -> T:
        usage.calls += 1
        usage.prompt_tokens += 100
        usage.models.append("fake:model")
        self.calls.append(schema.__name__)
        data = {
            "Analysis": self.analysis,
            "CriticVerdict": self.critic,
            "WeeklyUpdate": {"commitments": ["Invented LOI"], "what_we_learned": ["Waste is real"]},
        }[schema.__name__]
        return schema.model_validate(data)

    async def transcribe(self, audio: bytes, filename: str, usage: Usage) -> str:
        usage.calls += 1
        return NOTE


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, db_path=":memory:", groq_api_key="x")  # type: ignore[call-arg]


@pytest.fixture
def svc(settings: Settings) -> Service:
    return Service(Repo(":memory:"), FakeLLM(), settings)
