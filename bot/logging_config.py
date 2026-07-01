"""
bot/logging_config.py
----------------------
Centralized logging setup for the whole application.

    - Every API request, response, and error is written to
      logs/trading_bot.log (rotating, so it never grows unbounded).
    - INFO+ messages are also echoed to the console for immediate
      feedback while running the CLI.
    - All modules log under the "trading_bot" logger namespace
      (trading_bot.client, trading_bot.orders, trading_bot.cli, ...),
      so this one setup call configures logging for the entire app.
"""

import logging
import os
from logging.handlers import RotatingFileHandler

LOG_DIR = "logs"
LOG_FILE = os.path.join(LOG_DIR, "trading_bot.log")


def setup_logging(console_level=logging.INFO, file_level=logging.DEBUG):
    os.makedirs(LOG_DIR, exist_ok=True)

    logger = logging.getLogger("trading_bot")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    if logger.handlers:
        # Already configured in this process; avoid attaching duplicate handlers.
        return logger

    file_formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console_formatter = logging.Formatter(fmt="%(levelname)-7s | %(message)s")

    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setLevel(file_level)
    file_handler.setFormatter(file_formatter)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(console_level)
    console_handler.setFormatter(console_formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger
