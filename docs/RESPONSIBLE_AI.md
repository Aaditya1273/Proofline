# Responsible AI

## Data handled

| Data | Stored? | How |
|---|---|---|
| Voice audio | **No** | Downloaded to memory, sent to Groq Whisper, discarded. Never written to disk or DB. |
| Note text | Yes, redacted | People's names become pseudonyms ("Customer A"). Phone numbers and emails are replaced with `[phone removed]` / `[email removed]` before storage. |
| Founder profile | Yes | Telegram user id, language code, startup name, target customer, key assumption. |
| Grades, decisions, override reasons | Yes | Needed for calibration and the ledger. |
| Usage metadata | Yes | Model id, prompt version, calls, tokens, latency per item (for transparency and the AI Disclosure). |

- `/delete_my_data` permanently deletes the profile and every evidence item, after a confirmation step.
- `/export` gives the founder their full ledger (Markdown + CSV). The data is theirs.
- No third-party analytics. No data sold or shared. Proofline never contacts anyone on the founder's behalf.
- Note text is sent to Groq (and to Google only if the fallback triggers) for processing, under their free-tier API terms. Founders are told this in `/privacy`.
- **All demo and eval data is synthetic.** No real customer data was used to build or test Proofline.

## Known limitations

- **Names are pseudonymised using names the model detects.** A name the model misses stays in the stored text. Contact details are caught by regex, but unusual formats may slip through. This is mitigated, not guaranteed. Founders are asked not to dictate sensitive personal data.
- **The grade is only as good as the note.** If the founder misremembers or paraphrases, Proofline grades the paraphrase and flags `founder_paraphrase_only`.
- **Quote verification proves a quote exists, not that it's interpreted correctly.** The founder still judges the meaning, which is why the human decides.
- **The free tier caps volume** (about 100 model requests/day per Groq account). That's enough for one founder or a small team, not for public scale without each user bringing their own free key.
- Bot interface copy is English. Model-generated content (summary, reasons, next question) follows the language of the note.
- Streaks use UTC calendar days.

## Possible biases

- **Speech recognition:** Whisper is less accurate for some accents, dialects and noisy recordings. Mis-transcribed words can weaken quotes. Mitigation: the founder sees the summary before rating and can override.
- **Cultural expression of commitment:** in some cultures, politeness or indirectness means "interesting" signals strong interest, or enthusiasm means nothing. The rubric prioritises observable behaviour (money, time, introductions, workarounds) over wording, and overrides exist for context the model can't know.
- **Domain bias:** "commitment" looks different in enterprise sales (LOIs, intros) and in consumer products (sign-ups, repeat use). The rubric includes both, but it is calibrated mostly on B2B-style conversations.
- **Model bias toward agreeableness:** LLMs lean sycophantic. This is countered by the rubric, the critic, code-enforced critic rules and sycophancy eval cases. See [HUMAN_JUDGMENT.md](HUMAN_JUDGMENT.md).

## Failure cases and behaviour

| Failure | What the founder sees |
|---|---|
| Free models rate-limited or down | "The free AI models are busy… nothing was lost, send it again in a minute." Groq failures fall back to Gemini first. |
| Model returns malformed output | One automatic repair attempt, then fallback provider, then the message above. Nothing invalid is ever displayed. |
| Model invents a quote | It is removed before display: "🛡 I removed 1 quote the AI couldn't find in your note." |
| Prompt injection inside a note | Treated as data. The output format and grade rules don't change. Tested in eval case `c12_injection`. |
| Very short / empty note | Asked to describe what the customer actually said or did. |
| Audio too large or a non-audio file | Friendly message, nothing processed. |
| Duplicate Telegram delivery | The same item is returned, with no duplicate entry. |
| Unexpected exception | Logged as JSON with a request id. The founder gets "Something went wrong on my side. Nothing was lost." |
