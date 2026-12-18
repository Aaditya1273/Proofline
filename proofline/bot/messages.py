"""All user-facing copy (Telegram HTML). Dynamic values are always escaped."""

from html import escape as h
from typing import Any

BIAS_LABELS = {
    "leading_question": "Leading question",
    "pitched_before_problem": "Pitched before learning the problem",
    "compliment_as_validation": "Compliment treated as validation",
    "hypothetical_future": 'Hypothetical future ("would", "will")',
    "single_source_generalisation": "One person generalised to a market",
    "founder_paraphrase_only": "Only your paraphrase, no customer words",
}
GRADE_LABELS = {
    5: "Commitment",
    4: "Strong problem evidence",
    3: "Credible problem signal",
    2: "Opinion",
    1: "Compliment / hypothetical",
}

WELCOME = (
    "👋 <b>I'm Proofline, the co-founder that refuses to agree with you.</b>\n\n"
    "After each customer conversation, send me a voice note or text. I pull out the evidence, "
    "<b>you</b> rate it first, then I show my grade with quotes, plus the biases I spotted. "
    "You always have the final word.\n\n"
    "🔒 Privacy: audio is deleted right after transcription, names become pseudonyms, "
    "phone numbers and emails are stripped. /delete_my_data wipes everything.\n\n"
    "Three quick questions. <b>1/3: What's your startup called?</b>"
)
ASK_CUSTOMER = '<b>2/3: Who is your target customer?</b> (e.g. "ops leads at small bakeries")'
ASK_HYPOTHESIS = (
    "<b>3/3: What's the one assumption you most need to prove?</b>\n"
    '(e.g. "Bakeries lose enough money to waste that they\'ll pay €50/month to fix it")'
)
READY = (
    "✅ Set. Now go talk to a customer, then send me a <b>voice note</b> or text about what "
    "<i>they</i> said and did. Try to quote them.\n\n/help shows all commands."
)
HELP = (
    "<b>How it works</b>\nSend a voice note or text after a customer conversation.\n\n"
    "/score  your calibration score and streak\n"
    "/evidence  your last 10 evidence items\n"
    "/week  draft an investor update from validated evidence\n"
    "/export  download your evidence ledger\n"
    "/start  change startup, customer or assumption\n"
    "/privacy  what I store\n"
    "/delete_my_data  wipe everything"
)
PRIVACY = (
    "🔒 <b>What I store</b>\n"
    "• Your startup name, target customer and key assumption.\n"
    '• Each note as text, with people\'s names replaced by pseudonyms ("Customer A") and '
    "phone numbers/emails removed.\n"
    "• Grades, your decisions and override reasons.\n\n"
    "<b>What I don't</b>\n"
    "• Audio: deleted right after transcription.\n"
    "• I never contact anyone on your behalf.\n\n"
    "AI runs on free open-weight models (Groq) with a free-tier fallback (Google AI Studio). "
    "/delete_my_data wipes everything, instantly."
)
WORKING = "📝 Got it, reading the evidence…"
TRANSCRIBING = "🎧 Got it, transcribing…"
ASK_OVERRIDE = "✍️ In one line: why do you disagree with my grade?"
DELETE_CONFIRM = "⚠️ This permanently deletes your profile and every evidence item. Sure?"
DELETED = "🗑 Done. Everything is deleted. /start to begin again."
NOT_AUDIO = "I can only read voice notes, audio files or text."
LLM_DOWN = (
    "😕 The free AI models are busy or rate-limited right now. Nothing was lost. "
    "Please send it again in a minute."
)
ONBOARD_FIRST = "Let's set you up first: /start"


def pending(v: dict[str, Any]) -> str:
    bullets = "\n".join(f"• {h(s)}" for s in v["summary"]) or "• (no clear customer statements)"
    return (
        f"<b>{h(v['customer_label'])}</b> · {h(v['customer_role'] or 'role unknown')}\n{bullets}\n\n"
        "🤔 <b>Before I grade it: how strong is this as evidence someone will pay?</b>\n"
        "1 = compliment · 3 = credible problem · 5 = commitment (money, LOI, intro)"
    )


def reveal(v: dict[str, Any]) -> str:
    ai, me = v["ai_grade"], v["founder_grade"]
    if me > ai:
        verdict = f"You rated it <b>{me - ai} higher</b> than the evidence supports."
    elif me < ai:
        verdict = f"You were <b>tougher</b> than needed, by {ai - me}."
    else:
        verdict = "🎯 <b>Spot on.</b> Your read matches the evidence."
    lines = [
        f"<b>You: {me}/5 · Proofline: {ai}/5 ({GRADE_LABELS[ai]})</b>",
        verdict,
        "",
        "<b>Why</b>",
    ]
    for r in v["reasons"][:3]:
        lines.append(f"• {h(r['claim'])}\n  <i>“{h(r['quote'])}”</i>")
    if v["biases"]:
        lines += ["", "<b>⚠️ Watch out</b>"]
        for b in v["biases"][:3]:
            q = "" if b["quote"] == "inferred" else f"\n  <i>“{h(b['quote'])}”</i>"
            lines.append(f"• {BIAS_LABELS.get(b['flag'], b['flag'])}{q}")
    if v.get("unverified_quotes"):
        lines += [
            "",
            f"🛡 I removed {v['unverified_quotes']} quote(s) the AI couldn't find in your note.",
        ]
    if v["next_question"]:
        lines += ["", f"❓ <b>Ask next time:</b> {h(v['next_question'])}"]
    lines += ["", "Your call:"]
    return "\n".join(lines)


def decided(v: dict[str, Any]) -> str:
    return {
        "accepted": "✅ Logged as validated evidence.",
        "overridden": f"✍️ Override logged: “{h(v.get('override_reason') or '')}”. Your call stands.",
        "discarded": "🗑 Discarded. It won't count anywhere.",
    }[v["status"]] + "\nSee /score anytime."


def score(c: dict[str, Any]) -> str:
    s = "—" if c["score"] is None else f"{c['score']}/100"
    trend = " → ".join("—" if x is None else str(x) for x in reversed(c["weekly_scores"]))
    return (
        f"📊 <b>Calibration: {s}</b> (last {c['rated_items']} rated)\n{h(c['interpretation'])}\n"
        f"Tendency: {h(c['direction'])}\n\n"
        f"Last 4 weeks: {trend}\n"
        f"🔥 Streak: {c['streak_days']} day(s)\n"
        f"Evidence mix: {c['strong_4_5']} strong (4–5) vs {c['weak_1_2']} weak (1–2), "
        f"{c['total_logged']} logged in total"
    )


def evidence_line(v: dict[str, Any]) -> str:
    g = v["ai_grade"] if isinstance(v["ai_grade"], int) else "?"
    icon = {"accepted": "✅", "overridden": "✍️", "discarded": "🗑", "pending": "⏳"}[v["status"]]
    summary = h(v["summary"][0]) if v["summary"] else ""
    return f"{icon} #{v['id']} {h(v['customer_label'])} · AI {g}/5 · you {v['founder_grade'] or '?'}/5\n   {summary}"
