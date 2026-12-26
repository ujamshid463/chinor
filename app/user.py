import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select

from app.config import cfg
from app.db import Content, Session, User, now
from app.sender import safe, send

router = Router()
router.message.filter(F.chat.type == "private")


def keyboard(*rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(**b)] for b in rows])


MENU = keyboard(
    {"text": "🎬 Videolar", "callback_data": "show:video"},
    {"text": "🖼 Rasmlar", "callback_data": "show:photo"},
    {"text": "💎 Premium", "callback_data": "premium"},
)
JOIN = keyboard(
    {"text": "📢 Kanalga obuna bo‘lish", "url": cfg.channel_url},
    {"text": "✅ Tekshirish", "callback_data": "check"},
)
ASK_JOIN = "Davom etish uchun avval kanalimizga obuna bo‘ling 👇"
HELLO = "Assalomu alaykum! 🌳 Chinor botga xush kelibsiz.\nBo‘limni tanlang 👇"


async def subscribed(bot: Bot, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(cfg.channel_id, user_id)
    except TelegramAPIError as e:
        logging.error("Obunani tekshirib bo‘lmadi (bot kanalda adminmi?): %s", e)
        return False
    if member.status == "restricted":
        return member.is_member
    return member.status in ("creator", "administrator", "member")


async def get_user(user_id: int) -> User:
    async with Session() as s:
        user = await s.get(User, user_id)
        if not user:
            user = User(id=user_id)
            s.add(user)
            await s.commit()
        return user


@router.message(CommandStart())
async def start(m: Message, bot: Bot):
    await get_user(m.from_user.id)
    if await subscribed(bot, m.from_user.id):
        await m.answer(HELLO, reply_markup=MENU)
    else:
        await m.answer(ASK_JOIN, reply_markup=JOIN)


@router.callback_query(F.data.in_({"check", "premium", "show:video", "show:photo"}))
async def menu(c: CallbackQuery, bot: Bot):
    uid = c.from_user.id
    if not await subscribed(bot, uid):
        await c.answer("Avval kanalga obuna bo‘ling", show_alert=True)
        return await bot.send_message(uid, ASK_JOIN, reply_markup=JOIN)
    await c.answer()
    user = await get_user(uid)
    premium = bool(user.premium_until and user.premium_until > now())
    if c.data == "check":
        await bot.send_message(uid, HELLO, reply_markup=MENU)
    elif c.data == "premium":
        if premium:
            return await bot.send_message(uid, f"💎 Premium faol: {user.premium_until:%d.%m.%Y} gacha")
        await bot.send_message(uid, f"💎 So‘rovingiz adminga yuborildi.\nSizning ID: {uid}")
        for admin in cfg.admins:
            await safe(lambda: bot.send_message(admin, f"Premium so‘rovi: {uid}\n/premium {uid} 30"))
    else:
        query = select(Content).where(Content.kind == c.data.split(":")[1])
        if not premium:
            query = query.where(~Content.premium)
        async with Session() as s:
            items = (await s.scalars(query.order_by(Content.id.desc()).limit(5))).all()
        if not items:
            await bot.send_message(uid, "Hozircha bo‘sh.")
        for item in items:
            await send(bot, uid, item)
