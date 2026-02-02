import asyncio
import logging
import os
from dataclasses import dataclass

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


@dataclass
class ClassificationResult:
    code: str
    risk_level: str
    rationale: str


def classify_goods(description: str) -> ClassificationResult:
    """
    Placeholder classifier for TN VED codes.
    Replace with ML model or rules engine when available.
    """
    normalized = description.strip().lower()
    if not normalized:
        return ClassificationResult(
            code="Не удалось определить",
            risk_level="Высокий",
            rationale="Описание пустое — нужны данные о товаре.",
        )

    if any(word in normalized for word in ("телефон", "смартфон", "mobile")):
        return ClassificationResult(
            code="8517.12",
            risk_level="Низкий",
            rationale="Товары связаны с мобильными телефонами и смарт-устройствами.",
        )

    if any(word in normalized for word in ("ноутбук", "laptop", "компьютер")):
        return ClassificationResult(
            code="8471.30",
            risk_level="Средний",
            rationale="Похоже на портативный компьютер, уточните комплектность.",
        )

    return ClassificationResult(
        code="Нужна консультация",
        risk_level="Средний",
        rationale="Нужна детализация материала, назначения и степени обработки.",
    )


def build_reply(result: ClassificationResult) -> str:
    return (
        "<b>Результат классификации ТН ВЭД</b>\n"
        f"Код: <b>{result.code}</b>\n"
        f"Риск: <b>{result.risk_level}</b>\n"
        f"Комментарий: {result.rationale}"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Привет! Отправьте описание товара, и я помогу подобрать код ТН ВЭД.",
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Опишите товар (материал, назначение, форма, степень обработки).",
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    description = update.message.text or ""
    result = classify_goods(description)
    await update.message.reply_text(
        build_reply(result),
        parse_mode=ParseMode.HTML,
    )


async def on_startup(app: Application) -> None:
    logger.info("Bot started")


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN env var before запуском.")

    application = Application.builder().token(token).post_init(on_startup).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
