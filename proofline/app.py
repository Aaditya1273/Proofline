"""Wiring + entry points: `python -m proofline` runs the Telegram bot (long polling)."""

import logging
import sys

from telegram import Update
from telegram.ext import Application

from proofline.config import get_settings
from proofline.core.service import Service
from proofline.llm.providers import FreeTierLLM
from proofline.log import setup_logging
from proofline.storage.repo import Repo


def build_service() -> Service:
    s = get_settings()
    return Service(Repo(s.db_path), FreeTierLLM(s), s)


def run_bot() -> None:
    setup_logging()
    s = get_settings()
    if not s.telegram_bot_token:
        sys.exit("TELEGRAM_BOT_TOKEN is missing. Create a bot with @BotFather and put it in .env.")
    from proofline.bot.handlers import register

    app = Application.builder().token(s.telegram_bot_token).build()
    app.bot_data["svc"] = build_service()
    register(app)
    logging.getLogger(__name__).info("Proofline bot polling")
    app.run_polling(allowed_updates=Update.ALL_TYPES)
