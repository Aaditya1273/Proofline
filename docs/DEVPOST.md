# Devpost project page (paste-ready)

**Name:** Proofline
**Tagline:** The AI co-founder that refuses to agree with you.

## Inspiration

Founders don't fail for lack of customer conversations. They fail by misreading them. "She loved it!" goes in the notes as validation, and a month later nobody has paid. AI assistants make this worse: they're fast, fluent and agreeable, and research shows sycophantic AI makes people less likely to correct their misconceptions. We wanted an agent that removes the admin of customer discovery **and** makes the founder's judgment sharper, not weaker.

## What it does

After every customer call, the founder sends Proofline a voice note on Telegram.

1. **Capture:** Proofline transcribes the note and extracts who, the problem, the current workaround and the signals.
2. **Commit first:** before Proofline shows anything evaluative, the founder rates the evidence 1–5.
3. **Challenge:** Proofline reveals its own grade, with every reason backed by a verbatim quote from the note. It flags interview biases (leading questions, pitching before learning the problem, compliments treated as validation, hypotheticals, one person generalised to a market) and suggests one better question for next time.
4. **Decide:** the founder Accepts, Overrides (one line of reasoning required) or Discards. Nothing counts until they do.
5. **Learn:** a calibration score shows how well the founder's gut matches the evidence, with a weekly trend.
6. **Report:** `/week` drafts an investor-style traction update built only from evidence the founder validated, with commitments kept separate from opinions. The founder edits and sends it. Proofline never contacts anyone.

## How we built it

- Python, `python-telegram-bot` (long polling), SQLite, Pydantic, plus an MCP server that shares the same service layer.
- **Free models only:** `openai/gpt-oss-120b` (open-weight) and `whisper-large-v3-turbo` on Groq's free tier, with Google AI Studio's free tier as an automatic fallback.
- **2 LLM calls per note:** (1) extract and grade, (2) a critic pass that hunts for leniency and sycophancy.
- **Code-verified proof:** a deterministic check removes any quote the model made up before the founder sees it. Code also stops the critic from raising a grade without a verifiable commitment quote.
- **Commit-first lives in the service layer,** so every interface (Telegram, MCP) is forced to collect the human's grade before revealing the AI's.
- Reliability: retries with backoff, `retry-after`, timeouts, provider fallback, JSON repair, idempotent message handling, per-user rate limits, and a friendly message on every failure.
- Tested: unit/integration tests with a mocked LLM, plus a 16-case synthetic eval set (every grade, every bias flag, enthusiastic-founder sycophancy traps and a prompt-injection case) run against the real free models.

## Human judgment by design

The human decides; the agent challenges. Commit-first is a cognitive forcing function (Buçinca et al., 2021), and the override is always available. See `docs/HUMAN_JUDGMENT.md` for the design rationale and research.

## Time saved

About 2–3.5 hours per founder per week on writing up, grading and reporting 8 customer conversations, plus the less visible saving of not building on false validation. Method and measured numbers are in `docs/TIME_SAVED.md`. *(Team: insert your stopwatch numbers.)*

## Challenges

- Groq's free tier allows ~100 requests/day per model, so we merged extraction and grading into one call and made the critic the only second call.
- LLMs sometimes "quote" things nobody said. We stopped trusting them to quote and verify every quote in code.

## Accomplishments

- An agent that measurably resists enthusiastic founders (see eval results).
- Zero cost to run, and anyone can reuse it with two free keys.

## What's next

Per-user timezones and an opt-in evening nudge, a shared team ledger, and hypothesis-level dashboards (which assumptions are supported or contradicted, by how much evidence).

## Built with

python, telegram, groq, gpt-oss, whisper, gemini, sqlite, pydantic, mcp

## Required sections

- Architecture: `docs/ARCHITECTURE.md`
- AI Disclosure: `docs/AI_DISCLOSURE.md`
- Time-Saved Report: `docs/TIME_SAVED.md`
- Human Judgment: `docs/HUMAN_JUDGMENT.md`
- Responsible AI: `docs/RESPONSIBLE_AI.md`
