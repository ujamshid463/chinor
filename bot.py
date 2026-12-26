import asyncio
import logging

from aiogram import Bot, Dispatcher

from app import admin, guard, user
from app.config import cfg
from app.db import engine, init_db
from app.sender import autopost


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    await init_db()
    bot = Bot(cfg.bot_token)
    dp = Dispatcher()
    dp.include_routers(admin.router, user.router, guard.router)
    task = asyncio.create_task(autopost(bot))
    try:
        await bot.delete_webhook()
        await dp.start_polling(bot)
    finally:
        task.cancel()
        await engine.dispose()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
