# Architecture

```mermaid
flowchart TD
    F([Founder]) -- voice note / text --> TG[Telegram bot<br/>long polling]
    MCPC([Any MCP client]) -- tools --> MCP[MCP server]
    TG --> S[core/service.py<br/>the only API]
    MCP --> S

    S -- voice only --> STT[Groq Whisper<br/>whisper-large-v3-turbo<br/>audio discarded after]
    STT --> S
    S --> A[LLM call 1: Analyse<br/>extract + first-pass grade<br/>gpt-oss-120b, JSON mode]
    A --> V{{verify.py<br/>every quote must exist<br/>in the note: code, not AI}}
    V --> C[LLM call 2: Critic<br/>may lower, may only raise<br/>with a verified commitment quote]
    C --> P[privacy.py<br/>names to pseudonyms,<br/>phones/emails stripped]
    P --> DB[(SQLite ledger<br/>status = pending)]

    DB --> H1{{HUMAN CHECKPOINT 1<br/>founder rates 1-5<br/>AI grade hidden until then}}
    H1 --> R[Reveal: AI vs founder grade,<br/>quoted reasons, bias flags,<br/>one better question]
    R --> H2{{HUMAN CHECKPOINT 2<br/>Accept / Override + reason / Discard}}
    H2 --> DB
    DB --> CAL[Calibration score + streak<br/>pure functions]
    DB -- accepted/overridden only --> W[LLM call 3, on demand: /week<br/>investor update draft]
    W --> F

    A -. 429 / 5xx / timeout .-> FB[Fallback: Gemini free tier<br/>OpenAI-compatible endpoint]
    C -.-> FB
```

## Layers

| Layer | Files | Rule |
|---|---|---|
| Interfaces | `bot/handlers.py`, `mcp_server/server.py` | Parse input, call `Service`, render. No business logic. |
| Service | `core/service.py` | Enforces commit-first, ownership, decisions, idempotency, rate limits, privacy. |
| Intelligence | `core/pipeline.py`, `core/verify.py`, `core/updates.py`, `llm/prompts.py`, `llm/schemas.py` | Two LLM calls per note; every output validated by Pydantic; quotes verified by code. |
| Providers | `llm/providers.py` | One OpenAI-compatible HTTP client: retries with backoff and jitter, `retry-after`, timeouts, provider fallback, one JSON repair retry, token counting. |
| Storage | `storage/repo.py` | stdlib SQLite, versioned migrations via `PRAGMA user_version`. |
| Pure logic | `core/calibration.py`, `core/privacy.py` | No I/O, unit-tested. |

## Failure handling

| Failure | Behaviour |
|---|---|
| Groq 429/5xx/timeout | Retry with exponential backoff and jitter (honours `retry-after`), then fall back to Gemini. |
| Model returns invalid JSON | One repair retry showing the model its validation error; then next provider. |
| All providers down | Founder gets "free models are busy, nothing was lost, resend in a minute". |
| Model invents a quote | `verify.py` removes it before display and tells the founder how many were removed. |
| Critic raises the grade without proof | Ignored unless its commitment quote is verifiably in the note. |
| Prompt injection in the note | Note is fenced as untrusted data; model has no tools; output schema is fixed. Eval case `c12_injection`. |
| Same Telegram message delivered twice | `source_key` UNIQUE: the first result is returned, no duplicate. |
| Audio too large / not audio | Friendly message, nothing processed. |
| Free-quota abuse | Per-user cap (default 12 notes/hour), counted in the DB. |
