# AI Disclosure Statement

## Runtime: what the agent uses when it runs (all free)

| Model | Provider | Role in Proofline | Plan | Calls per run |
|---|---|---|---|---|
| `openai/gpt-oss-120b` (open-weight, Apache-2.0) | Groq | Call 1: extract evidence + first-pass grade. Call 2: critic pass. On demand: weekly update draft. | Groq **free tier** (no card) | 2 per note, +1 per `/week` |
| `whisper-large-v3-turbo` (open-weight, MIT) | Groq | Speech-to-text for voice notes | Groq **free tier** | 1 per voice note |
| `gemini-3.8-flash` | Google AI Studio | **Fallback only**, used when Groq is rate-limited or down | Google AI Studio **free tier** | 0 normally |

All model IDs are configuration (`.env` / `proofline/config.py`), not code. No paid API, paid credits or premium subscription is used at runtime. Groq's free tier for `gpt-oss-120b` currently allows about 10 requests/min and 100/day per organization. That is why Proofline uses 2 calls per note (extraction and grading are merged into one call) and caps each user at 12 notes/hour.

### Tokens per run

- **Estimate, from prompt sizes:** about 1.0K system + 0.2–0.4K note + 0.5–1K output per call, so roughly **3–5K tokens per note** across both calls. gpt-oss is a reasoning model, and its hidden reasoning tokens count as completion tokens.
- **Measured:** every evidence row stores `llm_calls` and `tokens_used`. Run `make usage` for the averages from real runs, and `make eval` (writes `docs/EVAL_RESULTS.md`) for per-case tokens over 16 synthetic cases. *Team: paste the measured numbers here before submitting.*

## Non-AI code that does the trust-critical work

- Quote verification (`core/verify.py`) is deterministic string matching, not AI.
- Critic rules (lower freely, raise only with a verified commitment quote) are enforced in code (`core/pipeline.py`).
- Calibration score, streak, pseudonymisation and contact-stripping are deterministic.

## AI used to build the project (declared)

- **Claude Code (Anthropic)** helped write the code, tests, eval cases and documentation, with the team reviewing and directing it. It is not part of the runtime.
- Eval cases and demo scripts are **synthetic**, written with AI assistance. They contain no real people.

## Libraries and components (pre-existing, declared)

`python-telegram-bot`, `httpx`, `pydantic`, `pydantic-settings`, `mcp` (official MCP Python SDK), `pytest`, `ruff`, `mypy`. No starter templates were used. The whole project was created during the submission period.
