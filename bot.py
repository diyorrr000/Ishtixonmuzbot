import asyncio
import json
import os
import random
import string
import aiohttp
import re
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, StateFilter
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton, FSInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.exceptions import TelegramBadRequest

# --- KONFIGURATSIYA ---
API_TOKEN = '8320035672:AAHFspL05UyYA6PdUSjOUr9NH3b6oYVDrhA'
ADMIN_ID = 7306854093  # Integer qilib saqlaymiz
BOT_USERNAME = "@kuynavocopybot"

# Papkalar va fayllar
for folder in ['stats', 'search_query']:
    if not os.path.exists(folder):
        os.makedirs(folder)

def init_json(path, default=[]):
    if not os.path.exists(path):
        with open(path, "w") as f:
            json.dump(default, f)

init_json("channels.json", [])

bot = Bot(token=API_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# --- FSM STATES ---
class UserStates(StatesGroup):
    choosing_mode = State()
    music_mode = State()
    gpt_mode = State()

class AdminStates(StatesGroup):
    broadcast_text = State()
    forward_msg = State()
    add_channel = State()

# --- YORDAMCHI FUNKSIYALAR ---
def get_users():
    path = "stats/people.ids"
    if not os.path.exists(path): return []
    with open(path, "r") as f:
        return f.read().splitlines()

def save_user(user_id):
    users = get_users()
    if str(user_id) not in users:
        with open("stats/people.ids", "a") as f:
            f.write(str(user_id) + "\n")
        return True # Yangi foydalanuvchi
    return False

def get_channels():
    with open("channels.json", "r") as f:
        return json.load(f)

def save_channels(channels):
    with open("channels.json", "w") as f:
        json.dump(channels, f, indent=4)

async def check_sub(user_id):
    channels = get_channels()
    not_subbed = []
    for ch in channels:
        try:
            member = await bot.get_chat_member(chat_id=ch, user_id=user_id)
            if member.status in ["left", "kicked"]:
                not_subbed.append(ch)
        except Exception:
            # Bot admin emas yoki kanal topilmadi
            pass
    return not_subbed

def generate_rand_id(length=8):
    return ''.join(random.choices(string.ascii_letters + string.digits, k=length))

async def delete_after_delay(file_path, delay=300):
    await asyncio.sleep(delay)
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except Exception as e:
        print(f"Error deleting file: {e}")

async def get_json(url):
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    return await response.json(content_type=None)
        except Exception as e:
            print(f"Error fetching JSON: {e}")
    return None

# --- REPLIES ---
def admin_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="📊 Statistika"), KeyboardButton(text="📢 Reklama"))
    builder.row(KeyboardButton(text="🔗 Kanallar"), KeyboardButton(text="🔙 Chiqish"))
    return builder.as_markup(resize_keyboard=True)

def main_menu():
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="🎵 Musiqa qidirish"), KeyboardButton(text="🤖 GPT Chat"))
    return builder.as_markup(resize_keyboard=True)

def sub_keyboard(not_subbed):
    builder = InlineKeyboardBuilder()
    for ch in not_subbed:
        builder.row(InlineKeyboardButton(text="Kanalga a'zo bo'lish", url=f"https://t.me/{ch.replace('@', '')}"))
    builder.row(InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="check_sub"))
    return builder.as_markup()

# --- HANDLERLAR ---

@dp.message(Command("start"))
async def start_handler(message: types.Message, state: FSMContext):
    await state.clear()
    is_new = save_user(message.from_user.id)
    
    if is_new:
        # Adminga xabar yuborish
        user = message.from_user
        full_name = user.full_name
        username = f"@{user.username}" if user.username else "Mavjud emas"
        user_id = user.id
        
        admin_text = (
            "🔔 <b>Yangi foydalanuvchi qo'shildi!</b>\n\n"
            f"👤 <b>Ismi:</b> {full_name}\n"
            f"🆔 <b>ID:</b> <code>{user_id}</code>\n"
            f"🔗 <b>Username:</b> {username}\n"
            "📱 <b>Tel:</b> Ulashilmagan"
        )
        
        try:
            # Profil rasmini olish
            photos = await bot.get_user_profile_photos(user_id, limit=1)
            if photos.total_count > 0:
                photo_file_id = photos.photos[0][-1].file_id
                await bot.send_photo(chat_id=ADMIN_ID, photo=photo_file_id, caption=admin_text, parse_mode="HTML")
            else:
                await bot.send_message(chat_id=ADMIN_ID, text=admin_text, parse_mode="HTML")
        except Exception as e:
            print(f"Admin notification error: {e}")

    not_subbed = await check_sub(message.from_user.id)
    if not_subbed:
        await message.answer("<b>Botingizdan foydalanish uchun quyidagi kanallarga a'zo bo'ling:</b>", 
                             reply_markup=sub_keyboard(not_subbed), parse_mode="HTML")
        return

    text = (
        "🚀 <b>KuynavoTop Bot-ga xush kelibsiz!</b>\n\n"
        "Kerakli bo'limni tanlang 👇"
    )
    
    await message.answer(text, reply_markup=main_menu(), parse_mode="HTML")

@dp.message(F.text == "🎵 Musiqa qidirish")
async def music_mode_start(message: types.Message, state: FSMContext):
    await state.set_state(UserStates.music_mode)
    
    keyboard = InlineKeyboardBuilder()
    keyboard.row(InlineKeyboardButton(text="➕ Добавить группу", url=f"https://t.me/{BOT_USERNAME.replace('@', '')}?startgroup=new"))
    
    text = (
        "🚀 <b>KuynavoTop Bot-ga xush kelibsiz! 🎥🎶✨\n\n"
        "🌟 Siz uchun nima qila olaman? 🌟\n"
        "1️⃣ Tez va oson! 🎥🔥\n"
        "2️⃣ Musiqani nomidan aniqlang! 🎧\n"
        "3️⃣ Asosiysi reklamalarsiz!\n"
        "4️⃣ Har qanday musiqani yuklab oling!\n\n"
        "<blockquote>👉 Boshlash uchun musiqa nomini yuboring! 🚀</blockquote>\n\n"
        "KuynavoTop Bot-ni tanlaganingiz uchun tashakkur - sizning eng yaxshi media hamkoringiz! 🙌</b>"
    )
    
    await message.answer(text, reply_markup=keyboard.as_markup(), parse_mode="HTML")

@dp.message(F.text == "🤖 GPT Chat")
async def gpt_mode_start(message: types.Message, state: FSMContext):
    await state.set_state(UserStates.gpt_mode)
    
    video_path = "chatgpt-chatgpt-edits.mp4"
    caption = "🤖 <b>GPT-5 Chat rejimi faollashdi.</b>\n\nSavolingizni yuboring: 👇"
    
    if os.path.exists(video_path):
        await message.answer_video(video=FSInputFile(video_path), caption=caption, parse_mode="HTML")
    else:
        await message.answer(caption, parse_mode="HTML")

@dp.callback_query(F.data == "check_sub")
async def check_sub_callback(callback: types.CallbackQuery, state: FSMContext):
    not_subbed = await check_sub(callback.from_user.id)
    if not_subbed:
        await callback.answer("❌ Hali hamma kanallarga a'zo bo'lmadingiz!", show_alert=True)
    else:
        await callback.message.delete()
        await start_handler(callback.message, state)

# --- ADMIN PANEL ---

@dp.message(Command("panel"), F.from_user.id == ADMIN_ID)
async def admin_panel(message: types.Message):
    await message.answer("👑 <b>Admin Panelga xush kelibsiz!</b>", reply_markup=admin_keyboard(), parse_mode="HTML")

@dp.message(F.text == "📊 Statistika", F.from_user.id == ADMIN_ID)
async def stats_handler(message: types.Message):
    users = get_users()
    await message.answer(f"👥 <b>Bot foydalanuvchilari soni: {len(users)} ta</b>", parse_mode="HTML")

@dp.message(F.text == "📢 Reklama", F.from_user.id == ADMIN_ID)
async def ads_menu(message: types.Message):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📝 Oddiy xabar", callback_data="send_text"))
    builder.row(InlineKeyboardButton(text="🔄 Forward (uzatish)", callback_data="send_forward"))
    await message.answer("<b>Reklama turini tanlang:</b>", reply_markup=builder.as_markup(), parse_mode="HTML")

@dp.callback_query(F.data == "send_text", F.from_user.id == ADMIN_ID)
async def send_text_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Reklama matnini (rasm, video bo'lishi ham mumkin) yuboring:")
    await state.set_state(AdminStates.broadcast_text)

@dp.message(AdminStates.broadcast_text, F.from_user.id == ADMIN_ID)
async def perform_broadcast(message: types.Message, state: FSMContext):
    users = get_users()
    await message.answer(f"🚀 Reklama {len(users)} kishiga yuborilmoqda...")
    await state.clear()
    
    count = 0
    for user_id in users:
        try:
            await message.copy_to(chat_id=user_id)
            count += 1
            await asyncio.sleep(0.05) # Spamdan himoya
        except Exception:
            pass
    
    await message.answer(f"✅ Reklama yuborildi. Qabul qildi: {count} kishi.")

@dp.callback_query(F.data == "send_forward", F.from_user.id == ADMIN_ID)
async def send_forward_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Uzatilishi kerak bo'lgan xabarni yuboring:")
    await state.set_state(AdminStates.forward_msg)

@dp.message(AdminStates.forward_msg, F.from_user.id == ADMIN_ID)
async def perform_forward(message: types.Message, state: FSMContext):
    users = get_users()
    await message.answer(f"🚀 Xabar {len(users)} kishiga uzatilmoqda...")
    await state.clear()
    
    count = 0
    for user_id in users:
        try:
            await message.forward(chat_id=user_id)
            count += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass
    
    await message.answer(f"✅ Xabar uzatildi. Qabul qildi: {count} kishi.")

@dp.message(F.text == "🔗 Kanallar", F.from_user.id == ADMIN_ID)
async def channel_menu(message: types.Message):
    channels = get_channels()
    ch_list = ""
    builder = InlineKeyboardBuilder()
    for i, ch in enumerate(channels):
        ch_list += f"{i+1}. {ch}\n"
        builder.row(InlineKeyboardButton(text=f"❌ {ch}", callback_data=f"del_ch_{i}"))
    
    builder.row(InlineKeyboardButton(text="➕ Kanal qo'shish", callback_data="add_ch"))
    
    text = "🔗 <b>Majburiy a'zolik kanallari:</b>\n\n" + (ch_list if ch_list else "Hozircha yo'q")
    await message.answer(text, reply_markup=builder.as_markup(), parse_mode="HTML")

@dp.callback_query(F.data == "add_ch", F.from_user.id == ADMIN_ID)
async def add_ch_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Kanal ID yoki Usernamenini yuboring (masalan: @secureXXX_dev):")
    await state.set_state(AdminStates.add_channel)

@dp.message(AdminStates.add_channel, F.from_user.id == ADMIN_ID)
async def perform_add_ch(message: types.Message, state: FSMContext):
    ch = message.text
    channels = get_channels()
    if ch not in channels:
        channels.append(ch)
        save_channels(channels)
        await message.answer(f"✅ {ch} qo'shildi!")
    else:
        await message.answer("Bu kanal allaqachon bor.")
    await state.clear()
    await channel_menu(message)

@dp.callback_query(F.data.startswith("del_ch_"), F.from_user.id == ADMIN_ID)
async def del_ch(callback: types.CallbackQuery):
    idx = int(callback.data.split("_")[2])
    channels = get_channels()
    if 0 <= idx < len(channels):
        removed = channels.pop(idx)
        save_channels(channels)
        await callback.answer(f"❌ {removed} o'chirildi")
    await channel_menu(callback.message)

@dp.message(F.text == "🔙 Chiqish", F.from_user.id == ADMIN_ID)
async def exit_panel(message: types.Message):
    await message.answer("Panel yopildi.", reply_markup=types.ReplyKeyboardRemove())

@dp.chat_member()
async def on_user_leave(update: types.ChatMemberUpdated):
    # Agar foydalanuvchi kanaldan chiqib ketsa (left yoki kicked)
    if update.new_chat_member.status in ["left", "kicked"]:
        user_id = update.from_user.id
        # Kanallar ro'yxatini tekshiramiz
        channels = get_channels()
        chat_handle = update.chat.username
        if chat_handle:
            chat_handle = "@" + chat_handle
        
        # Agar bot kuzatayotgan kanallardan biri bo'lsa
        if chat_handle in channels or str(update.chat.id) in channels:
            try:
                await bot.send_message(
                    chat_id=user_id,
                    text=f"<b>⚠️ Siz {chat_handle} kanalidan chiqib ketdingiz.</b>\n\nBotdan foydalanishda davom etish uchun qaytadan a'zo bo'ling!",
                    reply_markup=sub_keyboard([chat_handle if chat_handle else str(update.chat.id)]),
                    parse_mode="HTML"
                )
            except Exception:
                pass

# --- QIDIRUV VA AI ---

@dp.message(UserStates.gpt_mode)
async def gpt_handler(message: types.Message):
    # Admin tugmalari bo'lsa to'xtatish
    if message.text in ["🎵 Musiqa qidirish", "🤖 GPT Chat", "📊 Statistika", "📢 Reklama", "🔗 Kanallar", "🔙 Chiqish"]:
        return

    not_subbed = await check_sub(message.from_user.id)
    if not_subbed:
        await message.answer("<b>Botdan foydalanish uchun quyidagi kanallarga a'zo bo'ling:</b>", 
                             reply_markup=sub_keyboard(not_subbed), parse_mode="HTML")
        return

    wait_msg = await message.answer("🤖 <i>O'ylayapman...</i>", parse_mode="HTML")
    
    # System prompt qo'shish
    # API faqat bitta 'message' qabul qilgani uchun matnni boshiga qo'shib yuboramiz
    system_prompt = "Siz aqlli AI yordamchisiz. Javoblaringiz aniq va tiniq bo'lishi kerak. Sizning egangiz @secureXXX. "
    full_prompt = system_prompt + message.text
    
    encoded_text = full_prompt.replace(" ", "%20") # Oddiy url encoding
    api_url = f"https://viscodev.x10.mx/GPT-5-NANO/api.php?message={encoded_text}"
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(api_url) as response:
                if response.status == 200:
                    res_text = await response.text()
                    # Ba'zi APIlar JSON qaytaradi, ba'zilari matn
                    try:
                        data = json.loads(res_text)
                        answer = data.get("response") or data.get("message") or res_text
                    except:
                        answer = res_text
                    
                    await wait_msg.edit_text(answer)
                else:
                    await wait_msg.edit_text("❌ API xatosi yuz berdi.")
        except Exception as e:
            print(f"GPT error: {e}")
            await wait_msg.edit_text("⚠️ Xatolik yuz berdi. Iltimos qaytadan urining.")

@dp.message(F.text, StateFilter(None))
@dp.message(UserStates.music_mode)
async def search_handler(message: types.Message, state: FSMContext):
    # Agar foydalanuvchi qaysidir rejimni tanlamagan bo'lsa va /start emas
    if not await state.get_state() and not message.text.startswith("/"):
        await message.answer("Iltimos, avval pastdagi menyudan bo'limni tanlang:", reply_markup=main_menu())
        return

    # Admin panel tugmalarini o'tkazib yubormaslik uchun
    if message.from_user.id == ADMIN_ID and message.text in ["📊 Statistika", "📢 Reklama", "🔗 Kanallar", "🔙 Chiqish"]:
        return
    
    # Rejim o'zgartirilayotgan bo'lsa
    if message.text in ["🎵 Musiqa qidirish", "🤖 GPT Chat"]:
        return

    not_subbed = await check_sub(message.from_user.id)
    if not_subbed:
        await message.answer("<b>Botdan foydalanish uchun quyidagi kanallarga a'zo bo'ling:</b>", 
                             reply_markup=sub_keyboard(not_subbed), parse_mode="HTML")
        return

    if message.text.startswith("/") or message.text.startswith("https://"): return

    query = message.text
    loading_msg = await message.answer("🕐")
    
    import re
    safe_query = re.sub(r'[\s@#$%^&*()_+={}\[\]:;"<>,.?/\\|`~\-_]+', '+', query)
    
    animation_frames = ["🕑", "🕒", "🕓", "🕔", "🕕", "🕖", "🕗", "🕘", "🕙", "🕚", "🕛"]
    for frame in animation_frames[:4]:
        await asyncio.sleep(0.3)
        try: await loading_msg.edit_text(f"<b>{frame}</b>", parse_mode="HTML")
        except: pass

    api_url = f"https://melody.bigsaver.ru/MelodyTunes/API/index.php?text={safe_query}"
    data = await get_json(api_url)
    
    if not data:
        await loading_msg.edit_text("<b>😔 Afsuski hech narsa topilmadi</b>", parse_mode="HTML")
        return

    rand_id = generate_rand_id()
    file_path = f"search_query/{rand_id}.json"
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

    # 5 daqiqadan keyin o'chirishni rejalashtirish
    asyncio.create_task(delete_after_delay(file_path, 300))

    count_urls = sum(1 for m in data if m.get('url'))
    await send_search_results(message.chat.id, loading_msg.message_id, data, rand_id, 0, count_urls, query)

async def send_search_results(chat_id, message_id, data, rand_id, offset, count_urls, query):
    total_items = len(data)
    items = data[offset : offset + 10]
    msctitle = ""
    builder = InlineKeyboardBuilder()
    row = []
    for i, music in enumerate(items):
        idx = offset + i
        msctitle += f"<b>{idx + 1}</b>. <i>{music['title']}</i> (<i>{music.get('duration', '0:00')}</i>)\n"
        row.append(InlineKeyboardButton(text=str(idx + 1), callback_data=f"music-{rand_id}-{idx}"))
        if len(row) == 5:
            builder.row(*row)
            row = []
    if row: builder.row(*row)
    nav_row = []
    if offset > 0: nav_row.append(InlineKeyboardButton(text="⬅️", callback_data=f"prev_page-{rand_id}-{offset-10}"))
    nav_row.append(InlineKeyboardButton(text="❌", callback_data="del"))
    if offset + 10 < total_items: nav_row.append(InlineKeyboardButton(text="➡️", callback_data=f"next_page-{rand_id}-{offset+10}"))
    builder.row(*nav_row)
    caption = f"<b><blockquote>🎧 {query}</blockquote>\n<blockquote>Result: {min(offset+10, total_items)}/{count_urls}</blockquote></b> \n\n{msctitle}"
    
    try:
        if offset == 0:
            await bot.delete_message(chat_id, message_id)
            await bot.send_animation(chat_id=chat_id, animation="https://t.me/programmist_fromphp/63764", caption=caption, reply_markup=builder.as_markup(), parse_mode="HTML")
        else:
            await bot.edit_message_caption(chat_id=chat_id, message_id=message_id, caption=caption, reply_markup=builder.as_markup(), parse_mode="HTML")
    except Exception: pass

@dp.callback_query(F.data == "del")
async def delete_callback(callback: types.CallbackQuery):
    await callback.message.delete()

@dp.callback_query(F.data.startswith("music-"))
async def music_callback(callback: types.CallbackQuery):
    not_subbed = await check_sub(callback.from_user.id)
    if not_subbed:
        await callback.answer("❌ Botdan foydalanish uchun kanallarga a'zo bo'ling!", show_alert=True)
        return

    _, rand_id, index = callback.data.split("-")
    index = int(index)
    file_path = f"search_query/{rand_id}.json"
    if not os.path.exists(file_path):
        await callback.answer("Eski qidiruv natijasi.", show_alert=True)
        return
    with open(file_path, "r", encoding="utf-8") as f: data = json.load(f)
    music = data[index]
    await callback.answer("🟢")
    await bot.send_chat_action(callback.message.chat.id, "upload_voice")
    await bot.send_audio(chat_id=callback.message.chat.id, audio=music['url'], title=music['title'], performer=BOT_USERNAME,
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="➕ Guruhga qo'shish", url=f"https://t.me/{BOT_USERNAME.replace('@', '')}?startgroup=new")]]))

@dp.callback_query(F.data.startswith("next_page-"))
@dp.callback_query(F.data.startswith("prev_page-"))
async def pagination_callback(callback: types.CallbackQuery):
    _, rand_id, offset = callback.data.split("-")
    offset = int(offset)
    file_path = f"search_query/{rand_id}.json"
    if not os.path.exists(file_path):
        await callback.answer("Eski qidiruv natijasi.", show_alert=True)
        return
    with open(file_path, "r", encoding="utf-8") as f: data = json.load(f)
    query = "Search Results"
    if callback.message.caption:
        lines = callback.message.caption.split("\n")
        query = lines[0].replace("🎧 ", "").replace("<blockquote>", "").replace("</blockquote>", "").strip()
    count_urls = sum(1 for m in data if m.get('url'))
    await send_search_results(callback.message.chat.id, callback.message.message_id, data, rand_id, offset, count_urls, query)

from aiohttp import web

async def handle_ping(request):
    return web.Response(text="Bot is running!")

async def main():
    # Render uchun HTTP server (Port binding)
    app = web.Application()
    app.router.add_get('/', handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', int(os.environ.get('PORT', 8080)))
    await site.start()
    
    print(f"KuynavoTop boti ishga tushdi... Port: {os.environ.get('PORT', 8080)}")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
