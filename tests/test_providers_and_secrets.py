import json
import re
import subprocess
from pathlib import Path

import httpx
import pytest

from proofline.config import Settings
from proofline.llm.providers import FreeTierLLM, LLMError, Usage
from proofline.llm.schemas import CriticVerdict


def _reply(content: str) -> httpx.Response:
    body = {
        "choices": [{"message": {"content": content}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }
    return httpx.Response(200, json=body)


async def test_falls_back_and_repairs_json() -> None:
    hits: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        host = req.url.host
        hits.append(host)
        if "groq" in host:
            return httpx.Response(503)
        n = hits.count(host)
        return _reply("not json" if n == 1 else json.dumps({"final_grade": 2}))

    s = Settings(_env_file=None, groq_api_key="a", gemini_api_key="b", max_retries=1)  # type: ignore[call-arg]
    llm = FreeTierLLM(s, httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    u = Usage()
    v = await llm.chat_json("sys", "user", CriticVerdict, u)
    assert v.final_grade == 2
    assert hits.count("api.groq.com") == 2  # retried once, then fell back
    assert u.calls == 2 and u.total_tokens == 30  # bad JSON + repair on gemini


async def test_all_providers_down_raises_llm_error() -> None:
    s = Settings(_env_file=None, groq_api_key="a", max_retries=0)  # type: ignore[call-arg]
    llm = FreeTierLLM(
        s, httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    )
    with pytest.raises(LLMError):
        await llm.chat_json("s", "u", CriticVerdict, Usage())


KEY_PATTERNS = [
    re.compile(r"gsk_[A-Za-z0-9]{20,}"),  # Groq
    re.compile(r"AIza[0-9A-Za-z_-]{30,}"),  # Google
    re.compile(r"sk-or-v1-[0-9a-f]{20,}"),  # OpenRouter
    re.compile(r"\b\d{8,10}:AA[0-9A-Za-z_-]{30,}"),  # Telegram bot token
]


def test_no_secrets_in_tracked_files() -> None:
    root = Path(__file__).parent.parent
    files = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    leaks = [
        f
        for f in files
        if (root / f).is_file()
        and any(p.search((root / f).read_text(errors="ignore")) for p in KEY_PATTERNS)
    ]
    assert leaks == [], f"Possible secrets committed in: {leaks}"
