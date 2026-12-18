# Decisions

| Decision | Why |
|---|---|
| Primary model `openai/gpt-oss-120b` on Groq, not a Llama 3.x model | Groq's current docs list Llama 3.x as enterprise-only and gpt-oss-120b on the free tier. It is open-weight (Apache-2.0), which keeps the Equal Access claim clean. |
| Extraction and first-pass grading in **one** call | The Groq free tier allows ~100 requests/day per model. 2 calls per note instead of 3 means ~50% more notes per day. `extractor` + `grader` live in `core/pipeline.py` instead of separate files. |
| One OpenAI-compatible HTTP client instead of the Groq and Google SDKs | Both providers speak the same API. Fewer dependencies, one retry/fallback path to test. |
| JSON mode + Pydantic validation, not provider-specific JSON schema | Works the same on Groq and Gemini. Pydantic is the real contract, and invalid output gets one repair retry. |
| Deterministic quote verification | The trust-critical step shouldn't depend on the model. It costs zero tokens. |
| Critic rules enforced in code | "Can only raise with a commitment quote" is checked against the note, not trusted. |
| stdlib `sqlite3` + `PRAGMA user_version` migrations instead of SQLAlchemy/Alembic | A single-file DB with one table pair doesn't need an ORM. Queries take microseconds, so sync calls inside the async bot are fine at this scale. |
| Bot state in `context.user_data` (onboarding step, pending override) | Short-lived UI state. The source of truth (evidence, decisions) is in the DB. |
| Commit-first enforced in `Service.view()` | Every interface (bot, MCP, future web) gets the same rule automatically. |
| Re-rating after commit is ignored | Otherwise the founder could peek, then change their grade, which defeats calibration. |
| Rate limit counted from the DB | Survives restarts; no in-memory state. |
| Voice transcription has no fallback | Gemini audio via the OpenAI-compatible endpoint wasn't verified for Telegram's OGG/Opus format. Text notes still work if Groq STT is down. |
| Streak uses UTC days | Telegram doesn't expose the user's timezone. A per-user timezone setting can be added if needed. |
| Static bot copy in English; model output follows the note's language | Localising every UI string isn't worth it before user demand. The content founders care about (summary, reasons, next question) is already in their language. |
| Daily nudge not built | Optional in the spec. It needs per-user timezones and scheduling. Skipped for time. |
| OpenClaw skill not built | Optional "if time allows". The MCP server already exposes the same capabilities to any MCP-capable agent. |
| Weekly commitments section stripped if no item is graded 5 | Prevents the model from inventing commitments in an investor update. |
