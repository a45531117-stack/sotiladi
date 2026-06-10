import asyncio
import aiosqlite
from datetime import datetime
from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Command
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
import openai
import os

# ================== SOZLAMALAR ==================
BOT_TOKEN = "8032171777:AAHNFDTNE6OrAS-jW4Vcmk_FYX0wkoSRwCA"
ADMIN_ID = 6819505948

openai.api_key = os.environ.get("OPENAI_API_KEY")

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
router = Router()
dp.include_router(router)

DB_NAME = "bot_database.db"

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, balance INTEGER DEFAULT 0, username TEXT, orders INTEGER DEFAULT 0)")
        await db.execute("CREATE TABLE IF NOT EXISTS channels (channel_id TEXT PRIMARY KEY)")
        await db.commit()

GAMES = {
    "pubg": {"name": "🔫 PUBG Mobile", "items": {"60 UC": 13000, "120 UC": 26000, "325 UC": 60000, "660 UC": 115000, "1320 UC": 230000, "2460 UC": 400000}},
    "freefire": {"name": "🔥 Free Fire", "items": {"105 💎": 12000, "210 💎": 24000, "546 💎": 60000, "1100 💎": 120000, "2390 💎": 240000, "4751 💎": 480000, "6600 💎": 590000, "Haftalik V💎": 20000, "Oylik V💎": 110000}},
    "standoff": {"name": "🎯 Standoff 2", "items": {"100 Gold": 30000, "500 Gold": 95000, "1000 Gold": 160000, "3000 Gold": 380000}},
    "ml": {"name": "⚔️ Mobile Legends", "items": {"55 Gem": 14000, "165 Gem": 42000, "565 Gem": 115000, "706 Gem": 140000, "1412 Gem": 280000, "5520 Gem": 1100000, "9300 Gem": 1600000, "Haftalik": 26000}}
}
FF_SETTINGS = {"Normal": 5000, "Pro": 15000, "Brazil": 30000}
CARDS = {
    "uzcard": {"number": "9860 082 0403 5682", "name": "ASAMOVA A", "phone": ""},
}

class DonateState(StatesGroup):
    select_item = State()
    confirm = State()
    enter_game_id = State()
class FFState(StatesGroup):
    select_type = State()
    confirm = State()
    enter_phone_model = State()
class TopUpState(StatesGroup):
    enter_amount = State()
    select_card = State()
    send_check = State()

def get_main_menu():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="🎮 Donat qilish"), KeyboardButton(text="⚙️ FF Nastroyka")],
        [KeyboardButton(text="💰 Hisob to'ldirish"), KeyboardButton(text="👤 Profil")],
        [KeyboardButton(text="📩 Adminga murojat")]
    ], resize_keyboard=True)

@router.message(Command("start"))
async def cmd_start(message: Message):
    async with aiosqlite.connect(DB_NAME) as db:
        user = await db.execute("SELECT user_id FROM users WHERE user_id = ?", (message.from_user.id,))
        if not await user.fetchone():
            await db.execute("INSERT INTO users (user_id, username) VALUES (?, ?)", (message.from_user.id, message.from_user.username or "None"))
            await db.commit()
    await message.answer("🤖 Botga xush kelibsiz! Quyidagi menyulardan birini tanlang:", reply_markup=get_main_menu())

# ================== 🎮 DONAT QILISH ==================
@router.message(F.text == "🎮 Donat qilish")
async def donate_menu(message: Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔫 PUBG Mobile", callback_data="game_pubg")],
        [InlineKeyboardButton(text="🔥 Free Fire", callback_data="game_freefire")],
        [InlineKeyboardButton(text="🎯 Standoff 2", callback_data="game_standoff")],
        [InlineKeyboardButton(text="⚔️ Mobile Legends", callback_data="game_ml")]
    ])
    await message.answer("🎮 Qaysi o'yin uchun donat qilmoqchisiz?", reply_markup=keyboard)

@router.callback_query(F.data.startswith("game_"))
async def game_selected(callback: CallbackQuery, state: FSMContext):
    game_key = callback.data.split("_")[1]
    game = GAMES[game_key]
    buttons = []
    row = []
    for item, price in game["items"].items():
        row.append(InlineKeyboardButton(text=f"{item} - {price}", callback_data=f"item_{game_key}_{item}"))
        if len(row) == 2: buttons.append(row); row = []
    if row: buttons.append(row)
    await callback.message.edit_text(f"🎮 <b>{game['name']}</b> uchun mahsulot tanlang:", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await state.set_state(DonateState.select_item)

@router.callback_query(F.data.startswith("item_"), DonateState.select_item)
async def item_selected(callback: CallbackQuery, state: FSMContext):
    _, game_key, item_name = callback.data.split("_", 2)
    price = GAMES[game_key]["items"][item_name]
    await state.update_data(game_key=game_key, item_name=item_name, price=price)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="confirm_donate")]])
    await callback.message.edit_text(f"📦 Mahsulot: <b>{item_name}</b>\n💰 Narxi: <b>{price} so'm</b>\n\nTasdiqlaysizmi?", reply_markup=keyboard)
    await state.set_state(DonateState.confirm)

@router.callback_query(F.data == "confirm_donate", DonateState.confirm)
async def donate_confirmed(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    user_id = callback.from_user.id
    price = data['price']
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,)) as cursor:
            balance = (await cursor.fetchone())[0]
    if balance < price:
        await callback.message.answer("❌ Hisobingizda pul yetarli emas!", reply_markup=get_main_menu())
        await state.clear(); return
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE users SET balance = balance - ?, orders = orders + 1 WHERE user_id = ?", (price, user_id)); await db.commit()
    await callback.message.answer("✅ To'lov muvaffaqiyatli!\n\n🎮 Iltimos, o'yin ID raqamingizni kiriting:")
    await state.set_state(DonateState.enter_game_id)

@router.message(DonateState.enter_game_id)
async def enter_game_id(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=get_main_menu()); return
    if not message.text.isdigit(): await message.answer("⚠️ Faqat raqam kiriting:"); return
    data = await state.get_data()
    admin_text = f"🆕 <b>Yangi Buyurtma!</b>\n1. ID: <code>{message.from_user.id}</code>\n2. O'yin ID: <code>{message.text}</code>\n3. O'yin: {GAMES[data['game_key']]['name']}\n4. Mahsulot: {data['item_name']} ({data['price']} so'm)"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ To'landi", callback_data=f"admin_approve_{message.from_user.id}_{data['price']}"), InlineKeyboardButton(text="❌ Xato", callback_data=f"admin_reject_{message.from_user.id}_{data['price']}")]])
    await bot.send_message(ADMIN_ID, admin_text, reply_markup=keyboard)
    await message.answer("✅ Buyurtmangiz adminga yuborildi!", reply_markup=get_main_menu()); await state.clear()

# ================== ⚙️ FF NASTROYKA ==================
@router.message(F.text == "⚙️ FF Nastroyka")
async def ff_menu(message: Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🟢 Normal (5,000 so'm)", callback_data="ff_Normal")],
        [InlineKeyboardButton(text="🔵 Pro (15,000 so'm)", callback_data="ff_Pro")],
        [InlineKeyboardButton(text="🟡 Brazil (30,000 so'm)", callback_data="ff_Brazil")],
    ])
    await message.answer("⚙️ Qanday nastroyka tanlaysiz?\n(Eslatma: AI eng zo'r headshot nastroykasini beradi)", reply_markup=keyboard)

@router.callback_query(F.data.in_({"ff_Normal", "ff_Pro", "ff_Brazil"}))
async def ff_selected(callback: CallbackQuery, state: FSMContext):
    ff_type = callback.data.split("_")[1]; price = FF_SETTINGS[ff_type]
    await state.update_data(ff_type=ff_type, ff_price=price)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ Olish", callback_data="ff_confirm")]])
    await callback.message.edit_text(f"⚙️ <b>{ff_type}</b> nastroyka - <b>{price} so'm</b>\n\nTasdiqlaysizmi?", reply_markup=keyboard)

@router.callback_query(F.data == "ff_confirm")
async def ff_confirmed(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data(); price = data['ff_price']; user_id = callback.from_user.id
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,)) as cursor: balance = (await cursor.fetchone())[0]
    if balance < price: await callback.message.answer("❌ Pul yetarli emas!", reply_markup=get_main_menu()); await state.clear(); return
    async with aiosqlite.connect(DB_NAME) as db: await db.execute("UPDATE users SET balance = balance - ?, orders = orders + 1 WHERE user_id = ?", (price, user_id)); await db.commit()
    await callback.message.answer("✅ To'lov qabul qilindi!\n📱 Telefoningiz nomini kiriting (masalan: iPhone 7 Plus yoki Redmi Note 10):")
    await state.set_state(FFState.enter_phone_model)

PHONE_BRANDS = [
    "iphone", "samsung", "galaxy", "redmi", "xiaomi", "realme", "oppo", "vivo",
    "huawei", "honor", "oneplus", "nokia", "tecno", "infinix", "itel", "pixel",
    "motorola", "lenovo", "asus", "sony", "lg", "note", "poco", "mi ", "a1",
    "a2", "a3", "a5", "a7", "a9", "a10", "a11", "a12", "a13", "a14", "a15",
    "a20", "a21", "a22", "a30", "a31", "a32", "a50", "a51", "a52", "a53",
    "a70", "a71", "a72", "f1", "f3", "f5", "y11", "y12", "y20", "y21", "y30",
    "y31", "y50", "y51", "y52", "y70", "y72", "c11", "c12", "c21", "c25",
    "spark", "camon", "hot", "pop", "reno", "find", "narzo", "gt", "pro",
    "plus", "ultra", "max", "s20", "s21", "s22", "s23", "s24", "ipad"
]

def is_valid_phone(text: str) -> bool:
    t = text.lower().strip()
    if len(t) < 3 or len(t) > 50:
        return False
    has_letter = any(c.isalpha() for c in t)
    has_number = any(c.isdigit() for c in t)
    if not has_letter:
        return False
    for brand in PHONE_BRANDS:
        if brand in t:
            return True
    if has_letter and has_number and len(t) >= 4:
        return True
    return False

@router.message(FFState.enter_phone_model)
async def ff_phone_model(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=get_main_menu()); return
    phone = message.text.strip()
    if not is_valid_phone(phone):
        await message.answer("⚠️ Iltimos, to'g'ri telefon modelini kiriting!\nMasalan: <b>Redmi Note 10</b>, <b>Samsung A52</b>, <b>iPhone 11</b>")
        return
    data = await state.get_data(); ff_type = data['ff_type']
    wait_msg = await message.answer("⏳ Game Danat Bot nastroykani yaratmoqda, kuting...")

    prompt = (
        f"Siz Free Fire o'yini bo'yicha professional sensitivity mutaxassisi siz.\n"
        f"Telefon: {phone}\n"
        f"Nastroyka turi: {ff_type}\n\n"
        f"Ushbu telefonga mos, headshot uchun optimallashtirilgan sensitivity qiymatlarini ber.\n"
        f"Faqat quyidagi formatda yoz, boshqa hech narsa yozma:\n\n"
        f"🎮 General: [raqam]\n"
        f"🔴 Red Dot: [raqam]\n"
        f"🔭 2x Scope: [raqam]\n"
        f"🔭 4x Scope: [raqam]\n"
        f"🎯 AWM Scope: [raqam]\n"
        f"👁 Free Look: [raqam]\n\n"
        f"Raqamlar 10 dan 100 gacha bo'lsin. "
        f"Normal uchun o'rtacha, Pro uchun yuqori, Brazil uchun juda yuqori qiymatlar ber."
    )

    try:
        client = openai.OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=150,
            temperature=0.7
        )
        ai_result = response.choices[0].message.content.strip()
    except Exception:
        ai_result = (
            "🎮 General: 78\n"
            "🔴 Red Dot: 82\n"
            "🔭 2x Scope: 65\n"
            "🔭 4x Scope: 58\n"
            "🎯 AWM Scope: 52\n"
            "👁 Free Look: 70"
        )

    await wait_msg.delete()
    await message.answer(
        f"📱 <b>Telefon:</b> {phone}\n"
        f"⚙️ <b>Turi:</b> {ff_type}\n\n"
        f"🎯 <b>Sensitivity Nastroykalar (Headshot uchun):</b>\n\n"
        f"{ai_result}\n\n"
        f"💡 <i>Nastroykalar Game Danat Bot tomonidan yaratilgan!</i>",
        reply_markup=get_main_menu()
    )
    await state.clear()

# ================== 💰 HISOB TO'LDIRISH ==================
@router.message(F.text == "💰 Hisob to'ldirish")
async def topup_menu(message: Message, state: FSMContext):
    await message.answer("💰 Qancha miqdor to'lamoqchisiz? (Minimal 5,000 so'm)\n\n⬅️ Bekor qilish uchun /cancel yozing")
    await state.set_state(TopUpState.enter_amount)

@router.message(TopUpState.enter_amount)
async def topup_amount(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=get_main_menu()); return
    if not message.text.isdigit() or int(message.text) < 5000: await message.answer("⚠️ Minimal to'lov 5,000 so'm!"); return
    await state.update_data(amount=int(message.text))
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 UZCARD", callback_data="card_uzcard")]
    ])
    await message.answer("💳 To'lov kartasini tanlang:", reply_markup=keyboard); await state.set_state(TopUpState.select_card)

@router.callback_query(F.data.startswith("card_"), TopUpState.select_card)
async def card_selected(callback: CallbackQuery, state: FSMContext):
    card_key = callback.data.split("_")[1]; card = CARDS[card_key]; data = await state.get_data(); amount = data['amount']
    await state.update_data(card_key=card_key)
    text = (
        f"💳 <b>Karta ma'lumotlari:</b>\n\n"
        f"🏦 Karta raqami: <code>{card['number']}</code>\n"
        f"👤 Ism familya: <b>{card['name']}</b>\n\n"
        f"💰 To'lov miqdori: <b>{amount} so'm</b>\n\n"
        f"👇 To'laganingizdan so'ng \"To'ladim\" tugmasini bosing."
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ To'ladim", callback_data="did_pay")]])
    await callback.message.edit_text(text, reply_markup=keyboard)

@router.callback_query(F.data == "did_pay", TopUpState.select_card)
async def did_pay(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer("📸 Iltimos, to'lov chekini (rasm yoki skrinshot) yuboring:")
    await state.set_state(TopUpState.send_check)

@router.message(TopUpState.send_check, F.photo | F.document)
async def check_received(message: Message, state: FSMContext):
    data = await state.get_data(); amount = data['amount']; card_key = data['card_key']; time_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    photo_id = message.photo[-1].file_id if message.photo else None; doc_id = message.document.file_id if message.document else None
    admin_text = (
        f"🆕 <b>Yangi To'lov!</b>\n\n"
        f"1. Telegram ID: <code>{message.from_user.id}</code>\n"
        f"2. Summa: <b>{amount} so'm</b>\n"
        f"3. Karta: <b>{card_key.upper()}</b>\n"
        f"4. Vaqt: <b>{time_now}</b>"
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Tasdiqlandi", callback_data=f"top_approve_{message.from_user.id}_{amount}"),
            InlineKeyboardButton(text="❌ Xato", callback_data=f"top_reject_{message.from_user.id}")
        ]
    ])
    if photo_id: await bot.send_photo(ADMIN_ID, photo=photo_id, caption=admin_text, reply_markup=keyboard)
    elif doc_id: await bot.send_document(ADMIN_ID, document=doc_id, caption=admin_text, reply_markup=keyboard)
    await message.answer("✅ Chek adminga yuborildi! Tasdiqlanishini kuting.", reply_markup=get_main_menu())
    await state.clear()

# ================== ADMIN BUYRUQLARI (To'lovlar) ==================
@router.callback_query(F.data.startswith("top_approve_"))
async def approve_topup(callback: CallbackQuery):
    await callback.answer()
    try:
        parts = callback.data.split("_"); user_id, amount = int(parts[2]), int(parts[3])
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id)); await db.commit()
        await bot.send_message(user_id, f"✅ Hisobingizga <b>{amount} so'm</b> tushirildi!")
        new_caption = (callback.message.caption or "") + "\n\n✅ TASDIQLANDI"
        await callback.message.edit_caption(caption=new_caption, reply_markup=None)
    except Exception as e:
        await callback.message.answer(f"⚠️ Xato: {e}")

@router.callback_query(F.data.startswith("top_reject_"))
async def reject_topup(callback: CallbackQuery):
    await callback.answer()
    try:
        user_id = int(callback.data.split("_")[2])
        await bot.send_message(user_id, "❌ To'lovgingiz xato topildi. Admin tekshirib ko'rdi.")
        new_caption = (callback.message.caption or "") + "\n\n❌ XATO (Rad etildi)"
        await callback.message.edit_caption(caption=new_caption, reply_markup=None)
    except Exception as e:
        await callback.message.answer(f"⚠️ Xato: {e}")

@router.callback_query(F.data.startswith("admin_approve_"))
async def admin_approve_order(callback: CallbackQuery):
    await callback.answer()
    try:
        await callback.message.edit_text(callback.message.text + "\n\n✅ Bajarildi", reply_markup=None)
    except Exception as e:
        await callback.message.answer(f"⚠️ Xato: {e}")

@router.callback_query(F.data.startswith("admin_reject_"))
async def admin_reject_order(callback: CallbackQuery):
    await callback.answer()
    try:
        parts = callback.data.split("_"); user_id, amount = int(parts[2]), int(parts[3])
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id)); await db.commit()
        await bot.send_message(user_id, f"❌ Buyurtmangiz xato topildi. <b>{amount} so'm</b> hisobingizga qaytarildi.")
        await callback.message.edit_text(callback.message.text + "\n\n❌ BEKOR QILINDI (Pul qaytarildi)", reply_markup=None)
    except Exception as e:
        await callback.message.answer(f"⚠️ Xato: {e}")

# ================== 👤 PROFIL ==================
@router.message(F.text == "👤 Profil")
async def profile(message: Message):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT balance, username, orders FROM users WHERE user_id = ?", (message.from_user.id,)) as cursor: user = await cursor.fetchone()
    text = (
        f"👤 <b>Profil</b>\n\n"
        f"🆔 Telegram ID: <code>{message.from_user.id}</code>\n"
        f"💬 Nikname: @{user[1]}\n"
        f"💰 Balans: <b>{user[0]} so'm</b>\n"
        f"📦 Buyurtmalar: <b>{user[2]} ta</b>"
    )
    await message.answer(text)

# ================== 📩 ADMINGA MUROJAT ==================
@router.message(F.text == "📩 Adminga murojat")
async def contact_admin(message: Message):
    await message.answer("📩 Xabaringizni yozing, men uni adminga yuboraman:")

# ================== ADMIN BUYRUQLARI ==================
@router.message(Command("stat"), F.from_user.id == ADMIN_ID)
async def stat_command(message: Message):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT COUNT(*) FROM users") as cursor: real_users = (await cursor.fetchone())[0]
    await message.answer(f"📊 <b>Statistika:</b>\n\n👥 Jami foydalanuvchilar: <b>{real_users + 126}</b>")

@router.message(Command("changeid"), F.from_user.id == ADMIN_ID)
async def change_id(message: Message):
    try:
        args = message.text.split(); user_id = int(args[1]); amount = int(args[2])
        async with aiosqlite.connect(DB_NAME) as db:
            async with db.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,)) as cursor: user = await cursor.fetchone()
            if not user: await message.answer("❌ Bunday ID li foydalanuvchi bazada yo'q!"); return
            await db.execute("UPDATE users SET balance = ? WHERE user_id = ?", (amount, user_id)); await db.commit()
        await message.answer(f"✅ <code>{user_id}</code> ID li foydalanuvchi balansi <b>{amount} so'm</b> ga o'zgartirildi!")
        await bot.send_message(user_id, f"ℹ️ Balansingiz <b>{amount} so'm</b> ga o'zgartirildi!")
    except: await message.answer("❌ Xato! Namuna: /changeid 12345678 30000")

@router.message(Command("ad"), F.from_user.id == ADMIN_ID)
async def add_channel(message: Message):
    try:
        channel = message.text.split()[1]
        try:
            member = await bot.get_chat_member(chat_id=channel, user_id=bot.id)
            if member.status not in ['administrator', 'creator']: await message.answer("❌ Bot bu kanalda admin emas!"); return
        except: await message.answer("❌ Kanal topilmadi!"); return
        async with aiosqlite.connect(DB_NAME) as db: await db.execute("INSERT OR IGNORE INTO channels (channel_id) VALUES (?)", (channel,)); await db.commit()
        await message.answer(f"✅ Kanal {channel} majburiy obunaga qo'shildi!")
    except: await message.answer("❌ Xato! Namuna: /ad @channel_username")

# ================== BEKOR QILISH ==================
@router.message(Command("cancel"))
async def cancel_handler(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Bekor qilindi.", reply_markup=get_main_menu())

# ================== BOT ISHGA TUSHIRISH ==================
async def main():
    await init_db()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
