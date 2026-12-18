# Proofline

**The AI co-founder that refuses to agree with you.**

After each customer conversation, a founder sends Proofline a Telegram voice note or text. Proofline:

1. Transcribes the note and extracts the evidence: who, the problem, their current workaround, the signals.
2. **Asks the founder to rate the evidence 1–5 before showing its own grade** (commit-first).
3. Reveals its grade with **verbatim quotes, checked by code to really be in the note**, flags interview biases (leading questions, pitching too early, compliments mistaken for demand…) and suggests one better question.
4. Lets the founder **Accept / Override (with a one-line reason) / Discard**. The human always has the final word.
5. Tracks a **calibration score**: how well the founder's gut matches the evidence over time.
6. `/week` drafts an investor-style traction update **only from founder-validated evidence**. The founder sends it themselves.

It runs entirely on **free models**: open-weight `gpt-oss-120b` and Whisper on Groq's free tier, with Google AI Studio's free tier as a fallback. **2 LLM calls per note.**

Built for the [AI Agents for Founders Challenge — HETIC 2026](https://ai-agents-founders-hetic-26.devpost.com/).

## Quickstart (60 seconds, free)

```bash
git clone <this repo> && cd Proofline
cp .env.example .env        # add TELEGRAM_BOT_TOKEN (@BotFather) and GROQ_API_KEY (console.groq.com/keys)
make install                # needs uv: https://docs.astral.sh/uv/
make run                    # starts the bot (long polling: no server or webhook needed)
```

Or run it with Docker: `docker compose up --build`.

Then open your bot in Telegram, send `/start`, and paste a script from [`demo/SCRIPTS.md`](demo/SCRIPTS.md).

### For judges

- **Hosted bot:** `@<your_bot_username>` *(team: fill in)*. Free, no sign-up beyond Telegram.
- **Local:** the quickstart above. Both keys are free and need no credit card.
- **Without Telegram:** `make mcp` exposes the same agent as an MCP server (see below).
- **Proof of quality:** `make test` (unit and integration, mocked LLM) and `make eval` (16 synthetic cases on the real free models, writes [`docs/EVAL_RESULTS.md`](docs/EVAL_RESULTS.md)).

## Commands

| Command | What it does |
|---|---|
| voice note / text | Log a conversation |
| `/score` | Calibration score, 4-week trend, streak, evidence mix |
| `/evidence` | Last 10 items (paginated) |
| `/week` | Draft investor update from validated evidence |
| `/export` | Ledger as Markdown + CSV |
| `/start` | (Re)set startup, customer, key assumption |
| `/privacy` | What is stored |
| `/delete_my_data` | Wipe everything (with confirmation) |

## MCP server

The same service layer is exposed as tools: `log_evidence`, `grade_evidence`, `decide`, `get_calibration`, `list_evidence`, `draft_weekly_update`. Commit-first is enforced there too: `log_evidence` never returns the AI grade.

Add it to an MCP client (e.g. Claude Desktop `claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "proofline": {
      "command": "uv",
      "args": ["--directory", "/path/to/Proofline", "run", "python", "-m", "proofline.mcp_server.server"]
    }
  }
}
```

## Docs (hackathon deliverables)

- [Architecture diagram + failure handling](docs/ARCHITECTURE.md)
- [AI Disclosure Statement](docs/AI_DISCLOSURE.md)
- [Time-Saved Report](docs/TIME_SAVED.md)
- [Human Judgment](docs/HUMAN_JUDGMENT.md)
- [Responsible AI](docs/RESPONSIBLE_AI.md)
- [Eval results](docs/EVAL_RESULTS.md) · [Design decisions](docs/DECISIONS.md) · [Demo script](docs/DEMO_SCRIPT.md)

## Development

```bash
make test    # pytest, mocked LLM
make lint    # ruff + mypy --strict
make eval    # real free-tier models, ~32 requests, ~6 min with free-tier pacing
make usage   # average calls/tokens per logged item, from the DB
```

Layout: `proofline/core/service.py` is the only API. `bot/` and `mcp_server/` are thin adapters. `llm/` holds providers, versioned prompts and Pydantic schemas. `core/verify.py` holds the deterministic quote check.

## Screenshots to add

1. Commit-first prompt with the 1–5 buttons
2. Reveal: grade gap, quotes, bias flags, better question
3. Override with reason
4. `/score`
5. `/week` draft

## License

MIT
