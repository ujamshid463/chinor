import asyncio
from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select

from app.config import cfg
from app.db import Content, Group, Option, Session, User, count, now
from app.sender import post_next, safe

router = Router()
router.message.filter(F.chat.type == "private", F.from_user.id.in_(cfg.admins))
router.callback_query.filter(F.from_user.id.in_(cfg.admins))

PANEL = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="📊 Dashboard", callback_data="adm:stats")],
    [InlineKeyboardButton(text="🚀 Hozir joylash", callback_data="adm:post")],
])
HELP = (
    "🛠 Admin panel\n\n"
    "Rasm yoki video yuboring: navbatga qo‘shiladi.\n"
    "Izohga #premium yozsangiz, faqat premium a’zolarga ko‘rinadi.\n\n"
    "/shablon matn — post ostidagi yozuv\n"
    "/premium ID kun — premium berish\n"
    "/ochir ID — kontentni o‘chirish\n"
    "/xabar — xabarga javoban yozing, hammaga tarqaladi"
)


@router.message(Command("admin"))
async def panel(m: Message):
    await m.answer(HELP, reply_markup=PANEL)


@router.message(F.photo | F.video)
async def upload(m: Message):
    kind = "video" if m.video else "photo"
    file_id = m.video.file_id if m.video else m.photo[-1].file_id
    caption = m.caption or ""
    premium = "#premium" in caption.lower()
    item = Content(kind=kind, file_id=file_id, premium=premium,
                   caption=caption.replace("#premium", "").strip())
    async with Session() as s:
        s.add(item)
        await s.commit()
    await m.reply(f"✅ Saqlandi, ID: {item.id}" + (" (premium)" if premium else ""))


@router.message(Command("shablon"))
async def set_template(m: Message, command: CommandObject):
    if not command.args or len(command.args) > 500:
        return await m.answer("Masalan: /shablon 🌳 @kanalim (500 belgigacha)")
    async with Session() as s:
        await s.merge(Option(key="template", value=command.args))
        await s.commit()
    await m.answer("✅ Shablon yangilandi")


@router.message(Command("premium"))
async def give_premium(m: Message, command: CommandObject):
    try:
        uid, days = map(int, (command.args or "").split())
        until = now() + timedelta(days=days)
    except (ValueError, OverflowError):
        return await m.answer("Masalan: /premium 123456789 30")
    async with Session() as s:
        await s.merge(User(id=uid, premium_until=until))
        await s.commit()
    await m.answer(f"✅ {uid}: {days} kunlik premium")


@router.message(Command("ochir"))
async def remove(m: Message, command: CommandObject):
    async with Session() as s:
        item = await s.get(Content, int(command.args)) if (command.args or "").isdigit() else None
        if not item:
            return await m.answer("Bunday ID topilmadi")
        await s.delete(item)
        await s.commit()
    await m.answer("🗑 O‘chirildi")


@router.message(Command("xabar"))
async def broadcast(m: Message, bot: Bot):
    if not m.reply_to_message:
        return await m.answer("Tarqatiladigan xabarga javoban /xabar yozing")
    async with Session() as s:
        ids = (await s.scalars(select(User.id))).all()
    sent = 0
    for uid in ids:
        sent += await safe(lambda: bot.copy_message(uid, m.chat.id, m.reply_to_message.message_id))
        await asyncio.sleep(0.05)
    await m.answer(f"📨 {sent}/{len(ids)} ga yuborildi")


@router.callback_query(F.data == "adm:stats")
async def stats(c: CallbackQuery):
    await c.message.answer(
        f"👥 Foydalanuvchilar: {await count(User)}\n"
        f"💎 Premium: {await count(User, User.premium_until > now())}\n"
        f"📢 Guruhlar: {await count(Group)}\n"
        f"🎬 Kontent: {await count(Content)}\n"
        f"⏳ Navbatda: {await count(Content, ~Content.posted, ~Content.premium)}"
    )
    await c.answer()


@router.callback_query(F.data == "adm:post")
async def post_now(c: CallbackQuery, bot: Bot):
    await c.answer("Joylanmoqda...")
    await post_next(bot)
