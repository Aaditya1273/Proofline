"""Telegram adapter. Thin: parses updates, calls Service, renders messages."""

import logging
from collections.abc import Callable, Coroutine
from functools import wraps
from html import escape
from typing import Any

from telegram import InlineKeyboardButton as Btn
from telegram import InlineKeyboardMarkup as Kb
from telegram import Message, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from proofline.bot import messages as m
from proofline.core.service import Service, UserError
from proofline.llm.providers import LLMError
from proofline.log import new_request_id

log = logging.getLogger(__name__)
Ctx = ContextTypes.DEFAULT_TYPE
Handler = Callable[[Update, Ctx], Coroutine[Any, Any, None]]
HTML = ParseMode.HTML


def svc(ctx: Ctx) -> Service:
    s: Service = ctx.application.bot_data["svc"]
    return s


def handler(fn: Handler) -> Handler:
    """Per-update request id + friendly replies for expected failures (never fail silently)."""

    @wraps(fn)
    async def run(update: Update, ctx: Ctx) -> None:
        new_request_id()
        try:
            await fn(update, ctx)
        except UserError as e:
            await _say(update, str(e))
        except LLMError:
            log.exception("llm failure")
            await _say(update, m.LLM_DOWN)

    return run


async def _say(update: Update, text: str, **kw: Any) -> Message | None:
    if update.effective_chat is None:
        return None
    return await update.get_bot().send_message(
        update.effective_chat.id, text, parse_mode=HTML, **kw
    )


def rate_kb(eid: int) -> Kb:
    return Kb([[Btn(str(g), callback_data=f"rate:{eid}:{g}") for g in range(1, 6)]])


def decide_kb(eid: int) -> Kb:
    return Kb(
        [
            [
                Btn("✅ Accept", callback_data=f"dec:{eid}:accept"),
                Btn("✍️ Override", callback_data=f"dec:{eid}:override"),
                Btn("🗑 Discard", callback_data=f"dec:{eid}:discard"),
            ]
        ]
    )


# ---------- commands ----------
@handler
async def start(update: Update, ctx: Ctx) -> None:
    assert ctx.user_data is not None and update.effective_user
    svc(ctx).save_profile(
        update.effective_user.id, language=update.effective_user.language_code or "en"
    )
    ctx.user_data.clear()
    ctx.user_data["onboard"] = "startup_name"
    await _say(update, m.WELCOME)


@handler
async def help_(update: Update, ctx: Ctx) -> None:
    await _say(update, m.HELP)


@handler
async def privacy(update: Update, ctx: Ctx) -> None:
    await _say(update, m.PRIVACY)


@handler
async def score(update: Update, ctx: Ctx) -> None:
    assert update.effective_user
    await _say(update, m.score(svc(ctx).calibration(update.effective_user.id)))


@handler
async def evidence(update: Update, ctx: Ctx, offset: int = 0) -> None:
    assert update.effective_user
    items = svc(ctx).list_evidence(update.effective_user.id, limit=10, offset=offset)
    if not items:
        await _say(update, "No evidence yet. Send me a note about your last customer conversation.")
        return
    kb = Kb([[Btn("Older →", callback_data=f"ev:{offset + 10}")]]) if len(items) == 10 else None
    await _say(update, "\n".join(m.evidence_line(v) for v in items), reply_markup=kb)


@handler
async def week(update: Update, ctx: Ctx) -> None:
    assert update.effective_user
    await _say(update, "✍️ Drafting from your validated evidence only…")
    text = await svc(ctx).weekly_update(update.effective_user.id)
    await _say(
        update,
        f"<pre>{escape(text)}</pre>\nCopy, edit, and send it yourself. I never contact anyone.",
    )


@handler
async def export(update: Update, ctx: Ctx) -> None:
    assert update.effective_user and update.effective_message
    uid = update.effective_user.id
    msg = update.effective_message
    await msg.reply_document(svc(ctx).export_markdown(uid).encode(), filename="proofline_ledger.md")
    await msg.reply_document(svc(ctx).export_csv(uid).encode(), filename="proofline_ledger.csv")


@handler
async def delete_my_data(update: Update, ctx: Ctx) -> None:
    kb = Kb(
        [
            [
                Btn("Yes, delete everything", callback_data="del:yes"),
                Btn("Cancel", callback_data="del:no"),
            ]
        ]
    )
    await _say(update, m.DELETE_CONFIRM, reply_markup=kb)


# ---------- notes ----------
@handler
async def text(update: Update, ctx: Ctx) -> None:
    assert ctx.user_data is not None and update.effective_user and update.effective_message
    uid, msg, body = (
        update.effective_user.id,
        update.effective_message,
        update.effective_message.text or "",
    )
    s = svc(ctx)

    if step := ctx.user_data.get("onboard"):
        nxt = {
            "startup_name": ("target_customer", m.ASK_CUSTOMER),
            "target_customer": ("hypothesis", m.ASK_HYPOTHESIS),
            "hypothesis": (None, m.READY),
        }[step]
        s.save_profile(uid, **{step: body.strip()[:300]})
        ctx.user_data["onboard"] = nxt[0]
        await _say(update, nxt[1])
        return

    if eid := ctx.user_data.get("override_eid"):
        v = s.decide(uid, eid, "override", body)
        ctx.user_data.pop("override_eid")
        await _say(update, m.decided(v))
        return

    if s.get_user(uid) is None:
        await _say(update, m.ONBOARD_FIRST)
        return
    status = await msg.reply_text(m.WORKING)
    v = await s.log_text(uid, body, source_key=f"tg:{msg.chat_id}:{msg.message_id}")
    await _show_pending(status, v)


@handler
async def voice(update: Update, ctx: Ctx) -> None:
    assert update.effective_user and update.effective_message
    uid, msg = update.effective_user.id, update.effective_message
    media = msg.voice or msg.audio
    if media is None:
        await _say(update, m.NOT_AUDIO)
        return
    s = svc(ctx)
    if s.get_user(uid) is None:
        await _say(update, m.ONBOARD_FIRST)
        return
    if (media.file_size or 0) > s.s.max_audio_bytes:
        raise UserError("That voice note is too long. Please keep it under ~10 minutes.")
    status = await msg.reply_text(m.TRANSCRIBING)
    data = bytes(await (await media.get_file()).download_as_bytearray())
    name = getattr(media, "file_name", None) or "voice.ogg"
    v = await s.log_voice(uid, data, name, source_key=f"tg:{msg.chat_id}:{msg.message_id}")
    del data  # audio is never persisted
    await _show_pending(status, v)


async def _show_pending(status: Message, v: dict[str, Any]) -> None:
    if v["founder_grade"] is None:
        await status.edit_text(m.pending(v), parse_mode=HTML, reply_markup=rate_kb(v["id"]))
    else:  # duplicate delivery of an already-rated note
        await status.edit_text(m.reveal(v), parse_mode=HTML)


@handler
async def other(update: Update, ctx: Ctx) -> None:
    await _say(update, m.NOT_AUDIO)


# ---------- buttons ----------
@handler
async def button(update: Update, ctx: Ctx) -> None:
    q = update.callback_query
    assert q and q.data and update.effective_user and ctx.user_data is not None
    await q.answer()
    uid, (kind, *args) = update.effective_user.id, q.data.split(":")
    s = svc(ctx)

    if kind == "rate":
        v = s.rate(uid, int(args[0]), int(args[1]))
        kb = decide_kb(v["id"]) if v["status"] == "pending" else None
        await q.edit_message_text(m.reveal(v), parse_mode=HTML, reply_markup=kb)
    elif kind == "dec":
        eid, decision = int(args[0]), args[1]
        if decision == "override":
            ctx.user_data["override_eid"] = eid
            await _say(update, m.ASK_OVERRIDE)
            return
        v = s.decide(uid, eid, decision)  # type: ignore[arg-type]
        await q.edit_message_reply_markup(None)
        await _say(update, m.decided(v))
    elif kind == "del":
        if args[0] == "yes":
            s.delete_my_data(uid)
            ctx.user_data.clear()
            await q.edit_message_text(m.DELETED)
        else:
            await q.edit_message_text("Cancelled. Nothing was deleted.")
    elif kind == "ev":
        await evidence.__wrapped__(update, ctx, int(args[0]))  # type: ignore[attr-defined]


async def on_error(update: object, ctx: Ctx) -> None:
    log.error("unhandled error", exc_info=ctx.error)
    if isinstance(update, Update):
        await _say(
            update, "😕 Something went wrong on my side. Nothing was lost, please try again."
        )


def register(app: Application[Any, Any, Any, Any, Any, Any]) -> None:
    for name, fn in [
        ("start", start),
        ("help", help_),
        ("privacy", privacy),
        ("score", score),
        ("evidence", evidence),
        ("week", week),
        ("export", export),
        ("delete_my_data", delete_my_data),
    ]:
        app.add_handler(CommandHandler(name, fn))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, voice))
    app.add_handler(MessageHandler(~filters.COMMAND, other))
    app.add_handler(CallbackQueryHandler(button))
    app.add_error_handler(on_error)
