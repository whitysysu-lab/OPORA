import asyncio
import logging
import os
from pathlib import Path

from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonWebApp,
    Message,
    WebAppInfo,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
# Если WEBAPP_URL не задан, автоматически берётся адрес сервиса на Render
WEBAPP_URL = (
    os.getenv("WEBAPP_URL")
    or os.getenv("RENDER_EXTERNAL_URL")
    or ""
).strip().rstrip("/")
PORT = int(os.getenv("PORT", "10000"))

dp = Dispatcher()


def webapp_keyboard() -> InlineKeyboardMarkup | None:
    if not WEBAPP_URL:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Открыть «Памятку ОПОРА»",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                )
            ]
        ]
    )


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    text = (
        "<b>Памятка «ОПОРА»</b> — помощник по заданию 20 ЕГЭ ПМР по геометрии.\n\n"
        "Внутри мини-приложения:\n"
        "• 5 этапов метода ОПОРА с контрольными вопросами;\n"
        "• каталог ОК-1 — ОК-12 и 9 дополнительных построений с чертежами;\n"
        "• правила проверки шагов через ИИ и 5 контрпримеров;\n"
        "• банк ГУ «ЦЭКО» (77 задач) с пошаговым открытием и трекером прогресса.\n\n"
        "Нажмите кнопку ниже, чтобы открыть памятку."
    )
    await message.answer(text, parse_mode="HTML", reply_markup=webapp_keyboard())


@dp.message(Command("help"))
async def cmd_help(message: Message) -> None:
    text = (
        "Нажмите кнопку <b>«Открыть Памятку ОПОРА»</b> или кнопку меню слева от поля ввода.\n"
        "Внутри можно искать по ключевому слову из условия или по номеру задачи (1–77)."
    )
    await message.answer(text, parse_mode="HTML", reply_markup=webapp_keyboard())


@dp.message(F.text)
async def fallback_text(message: Message) -> None:
    await message.answer(
        "Поиск по ключевым словам и номерам задач (1–77) работает прямо внутри мини-приложения.",
        reply_markup=webapp_keyboard(),
    )


async def handle_health(_: web.Request) -> web.Response:
    return web.Response(text="OK", status=200)


async def handle_index(_: web.Request) -> web.FileResponse:
    return web.FileResponse(BASE_DIR / "index.html", headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


async def handle_tasks(_: web.Request) -> web.FileResponse:
    return web.FileResponse(BASE_DIR / "tasks.json", headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


async def start_web_server() -> web.AppRunner:
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/index.html", handle_index)
    app.router.add_get("/tasks.json", handle_tasks)
    app.router.add_get("/health", handle_health)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=PORT)
    await site.start()
    logger.info("HTTP server started on port %s", PORT)
    return runner


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("Не задана переменная окружения BOT_TOKEN")

    bot = Bot(token=BOT_TOKEN)
    runner = await start_web_server()

    if WEBAPP_URL:
        try:
            await bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(
                    text="Памятка",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                )
            )
            logger.info("Menu button set to %s", WEBAPP_URL)
        except Exception as exc:
            logger.warning("Failed to set menu button: %s", exc)

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
