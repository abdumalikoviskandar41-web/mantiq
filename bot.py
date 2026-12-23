import asyncio
import html
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from game import Game

game = Game()
dp = Dispatcher()


def keyboard(rows):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t, callback_data=d)] for t, d in rows])


MENU = keyboard([("🧠 O'ynash", "play"), ("🏆 Reyting", "top"), ("🔄 Qaytadan", "reset")])


async def send_question(message: Message, uid: int):
    item = game.next_question(uid)
    if item is None:
        await message.answer(
            f"🎉 Barcha savollar tugadi! Balingiz: {game.score(uid)}", reply_markup=MENU)
        return
    question, options = item
    qid = game.qid(question)
    await message.answer(
        f"❓ {html.escape(question)}",
        reply_markup=keyboard([(o, f"a:{qid}:{i}") for i, o in enumerate(options)]))


@dp.message(CommandStart())
async def start(message: Message):
    game.add_user(message.from_user.id, message.from_user.full_name)
    await message.answer(
        "Salom! Mantiqiy savollar o'yiniga xush kelibsiz.\n"
        "Har bir to'g'ri javob — 10 ball.", reply_markup=MENU)


@dp.message(Command("oyin"))
async def play_cmd(message: Message):
    game.add_user(message.from_user.id, message.from_user.full_name)
    await send_question(message, message.from_user.id)


@dp.callback_query(F.data == "play")
async def play(call: CallbackQuery):
    await call.answer()
    game.add_user(call.from_user.id, call.from_user.full_name)
    await send_question(call.message, call.from_user.id)


@dp.callback_query(F.data.startswith("a:"))
async def answer(call: CallbackQuery):
    _, qid, choice = call.data.split(":")
    result = game.answer(call.from_user.id, int(qid), int(choice))
    if result is None:
        await call.answer("Bu savolga javob berilgan.")
        return
    ok, right, note = result
    await call.answer("✅ To'g'ri!" if ok else "❌ Noto'g'ri")
    head = "✅ To'g'ri! +10 ball" if ok else f"❌ Noto'g'ri. Javob: {html.escape(right)}"
    await call.message.edit_text(
        f"{call.message.html_text}\n\n{head}\n💡 {html.escape(note)}")
    await send_question(call.message, call.from_user.id)


@dp.callback_query(F.data == "top")
async def top(call: CallbackQuery):
    await call.answer()
    lines = [f"{n}. {html.escape(name)} — {score}"
             for n, (name, score) in enumerate(game.top(), 1)]
    await call.message.answer(
        "🏆 Eng yaxshi 10 o'yinchi:\n" + "\n".join(lines)
        + f"\n\nSizning balingiz: {game.score(call.from_user.id)}", reply_markup=MENU)


@dp.callback_query(F.data == "reset")
async def reset(call: CallbackQuery):
    await call.answer()
    game.reset(call.from_user.id)
    await call.message.answer("Balingiz nolga tushirildi.", reply_markup=MENU)


async def main():
    logging.basicConfig(level=logging.INFO)
    token = os.environ["BOT_TOKEN"]
    bot = Bot(token, default=DefaultBotProperties(parse_mode="HTML"))
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
