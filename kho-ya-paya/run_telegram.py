"""Entry point for the @findingfamilybot Telegram bot.

Usage:
    python run_telegram.py

The bot runs with long-polling (no server required).
Set TELEGRAM_BOT_TOKEN env var to override the default token.
"""
import logging
from src.telegram_bot import build_app, _get_df, _get_ml

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
log = logging.getLogger(__name__)

if __name__ == "__main__":
    log.info("Loading dataset and ML models...")
    _get_df()   # warm-up: load CSV
    _get_ml()   # warm-up: load / train ML models
    log.info("Starting @findingfamilybot (polling mode)...")
    app = build_app()
    app.run_polling(drop_pending_updates=True)
