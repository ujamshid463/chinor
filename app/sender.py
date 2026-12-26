import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from sqlalchemy import select

from app.config import cfg
from app.db import Content, Group, Session, template

log = logging.getLogger(__name__)


async def safe(call) -> bool:
    """Run a Telegram request, waiting out flood limits."""
    for _ in range(3):
        try:
            await call()
            return True
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)
        except TelegramAPIError as e:
            log.warning("send failed: %s", e)
            return False
    return False


async def send(bot: Bot, chat_id: int, item: Content) -> bool:
    tail = await template()
    caption = f"{item.caption[:1020 - len(tail)]}\n\n{tail}".strip()
    method = bot.send_video if item.kind == "video" else bot.send_photo
    return await safe(lambda: method(chat_id, item.file_id, caption=caption))


async def post_next(bot: Bot) -> None:
    async with Session() as s:
        item = await s.scalar(
            select(Content).where(~Content.posted, ~Content.premium).order_by(Content.id).limit(1)
        )
        groups = (await s.scalars(select(Group))).all()
        if not item or not groups:
            return
        results = []
        for group in groups:
            results.append(await send(bot, group.id, item))
            await asyncio.sleep(0.5)
        if any(results):
            item.posted = True
            await s.commit()


async def autopost(bot: Bot) -> None:
    while True:
        await asyncio.sleep(cfg.post_interval_min * 60)
        try:
            await post_next(bot)
        except Exception:
            log.exception("autopost")
