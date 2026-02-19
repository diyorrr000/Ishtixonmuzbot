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
API_TOKEN = '7650384625:AAGudeindFRoHrRzfmjycLLuygn5kHXEM0g'
ADMIN_IDS = [7306854093, 5562515311]  # Ikki kishi admin
BOT_USERNAME = "@Kuylatopbot"
PERMANENT_CHANNEL = {"username": "@secureXXX_dev", "name": "SECUREXXX"}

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
    image_mode = State()

class AdminStates(StatesGroup):
    broadcast_text = State()
    forward_msg = State()
    add_channel_username = State()
    add_channel_name = State()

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
    # Doimiy kanalni qo'shamiz
    all_channels = channels + [PERMANENT_CHANNEL]
    
    not_subbed = []
    for ch in all_channels:
        username = ch['username']
        try:
            member = await bot.get_chat_member(chat_id=username, user_id=user_id)
            if member.status in ["left", "kicked"]:
                not_subbed.append(ch)
        except Exception:
            # Bot admin emas yoki kanal topilmadi
            not_subbed.append(ch)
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
    builder.row(KeyboardButton(text="🎨 Rasm yaratish"))
    return builder.as_markup(resize_keyboard=True)

def sub_keyboard(not_subbed):
    builder = InlineKeyboardBuilder()
    for ch in not_subbed:
        name = ch.get('name', ch['username'])
        builder.row(InlineKeyboardButton(text=f"➕ {name}", url=f"https://t.me/{ch['username'].replace('@', '')}"))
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
        
        for admin_id in ADMIN_IDS:
            try:
                # Profil rasmini olish
                photos = await bot.get_user_profile_photos(user_id, limit=1)
                if photos.total_count > 0:
                    photo_file_id = photos.photos[0][-1].file_id
                    await bot.send_photo(chat_id=admin_id, photo=photo_file_id, caption=admin_text, parse_mode="HTML")
                else:
                    await bot.send_message(chat_id=admin_id, text=admin_text, parse_mode="HTML")
            except Exception as e:
                print(f"Admin notification error (Admin: {admin_id}): {e}")

    not_subbed = await check_sub(message.from_user.id)
    if not_subbed:
        await message.answer("<b>Botingizdan foydalanish uchun quyidagi kanallarga a'zo bo'ling:</b>", 
                             reply_markup=sub_keyboard(not_subbed), parse_mode="HTML")
        return

    first_name = message.from_user.first_name
    
    # Inline tugma: Guruhga qo'shish
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="➕ Добавить группу", url=f"https://t.me/{BOT_USERNAME.replace('@', '')}?startgroup=new"))
    
    text = (
        f"🚀 <b>{first_name}, KuylaTop Bot-ga xush kelibsiz! 🎥🎶✨\n\n"
        "🌟 Siz uchun nima qila olaman? 🌟\n"
        "1️⃣ Tez va oson! 🎥 🔥\n"
        "2️⃣ Musiqani nomidan aniqlang! 🎧\n"
        "3️⃣ Asosiysi reklamalarsiz!\n"
        "4️⃣ Har qanday musiqani yuklab oling!\n\n"
        "👉 Boshlash uchun musiqa nomini yuboring! 🚀\n\n"
        "KuylaTop Bot-ni tanlaganingiz uchun tashakkur - sizning eng yaxshi media hamkoringiz! 🙌\n\n"
        "👇 Kerakli bo'limni pastdagi menyudan tanlang:</b>"
    )
    
    await message.answer(text, reply_markup=kb.as_markup(), parse_mode="HTML")
    # Reply menyuni ham chiqarib qo'yamiz
    await message.answer("Menyu ochildi 👇", reply_markup=main_menu())

@dp.message(F.text == "🎵 Musiqa qidirish")
async def music_mode_start(message: types.Message, state: FSMContext):
    await state.set_state(UserStates.music_mode)
    await message.answer("🎵 <b>Musiqa qidirish rejimi faollashdi.</b>\n\nMusiqa nomini yozib yuboring:", parse_mode="HTML")

@dp.message(F.text == "🤖 GPT Chat")
async def gpt_mode_start(message: types.Message, state: FSMContext):
    await state.set_state(UserStates.gpt_mode)
    
    video_path = "chatgpt-chatgpt-edits.mp4"
    caption = "🤖 <b>GPT-5 Chat rejimi faollashdi.</b>\n\nSavolingizni yuboring: 👇"
    
    if os.path.exists(video_path):
        await message.answer_video(video=FSInputFile(video_path), caption=caption, parse_mode="HTML")
    else:
        await message.answer(caption, parse_mode="HTML")

@dp.message(F.text == "🎨 Rasm yaratish")
async def image_mode_start(message: types.Message, state: FSMContext):
    await state.set_state(UserStates.image_mode)
    await message.answer("🎨 <b>Rasm yaratish rejimi faollashdi.</b>\n\nRasm uchun matn (prompt) yuboring:", parse_mode="HTML")

@dp.callback_query(F.data == "check_sub")
async def check_sub_callback(callback: types.CallbackQuery, state: FSMContext):
    not_subbed = await check_sub(callback.from_user.id)
    if not_subbed:
        await callback.answer("❌ Hali hamma kanallarga a'zo bo'lmadingiz!", show_alert=True)
    else:
        await callback.message.delete()
        await start_handler(callback.message, state)

# --- ADMIN PANEL ---

@dp.message(Command("panel"), F.from_user.id.in_(ADMIN_IDS))
async def admin_panel(message: types.Message):
    await message.answer("👑 <b>Admin Panelga xush kelibsiz!</b>", reply_markup=admin_keyboard(), parse_mode="HTML")

@dp.message(F.text == "📊 Statistika", F.from_user.id.in_(ADMIN_IDS))
async def stats_handler(message: types.Message):
    users = get_users()
    await message.answer(f"👥 <b>Bot foydalanuvchilari soni: {len(users)} ta</b>", parse_mode="HTML")

@dp.message(F.text == "📢 Reklama", F.from_user.id.in_(ADMIN_IDS))
async def ads_menu(message: types.Message):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📝 Oddiy xabar", callback_data="send_text"))
    builder.row(InlineKeyboardButton(text="🔄 Forward (uzatish)", callback_data="send_forward"))
    await message.answer("<b>Reklama turini tanlang:</b>", reply_markup=builder.as_markup(), parse_mode="HTML")

@dp.callback_query(F.data == "send_text", F.from_user.id.in_(ADMIN_IDS))
async def send_text_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Reklama matnini (rasm, video bo'lishi ham mumkin) yuboring:")
    await state.set_state(AdminStates.broadcast_text)

@dp.message(AdminStates.broadcast_text, F.from_user.id.in_(ADMIN_IDS))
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

@dp.callback_query(F.data == "send_forward", F.from_user.id.in_(ADMIN_IDS))
async def send_forward_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Uzatilishi kerak bo'lgan xabarni yuboring:")
    await state.set_state(AdminStates.forward_msg)

@dp.message(AdminStates.forward_msg, F.from_user.id.in_(ADMIN_IDS))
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

@dp.message(F.text == "🔗 Kanallar", F.from_user.id.in_(ADMIN_IDS))
async def channel_menu(message: types.Message):
    channels = get_channels()
    ch_list = f"<b>Doimiy kanal:</b>\n1. {PERMANENT_CHANNEL['username']} ({PERMANENT_CHANNEL['name']})\n\n<b>Qo'shilgan kanallar:</b>\n"
    builder = InlineKeyboardBuilder()
    for i, ch in enumerate(channels):
        ch_list += f"{i+2}. {ch['username']} ({ch.get('name', 'Nomsiz')})\n"
        builder.row(InlineKeyboardButton(text=f"❌ {ch['username']}", callback_data=f"del_ch_{i}"))
    
    builder.row(InlineKeyboardButton(text="➕ Kanal qo'shish", callback_data="add_ch"))
    
    await message.answer(ch_list, reply_markup=builder.as_markup(), parse_mode="HTML")

@dp.callback_query(F.data == "add_ch", F.from_user.id.in_(ADMIN_IDS))
async def add_ch_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("Kanal Usernamini yuboring (masalan: @kanal_user):")
    await state.set_state(AdminStates.add_channel_username)

@dp.message(AdminStates.add_channel_username, F.from_user.id.in_(ADMIN_IDS))
async def perform_add_ch_username(message: types.Message, state: FSMContext):
    await state.update_data(ch_username=message.text)
    await message.answer("Kanal nomini yuboring (tugmada ko'rinadigan nom):")
    await state.set_state(AdminStates.add_channel_name)

@dp.message(AdminStates.add_channel_name, F.from_user.id.in_(ADMIN_IDS))
async def perform_add_ch_name(message: types.Message, state: FSMContext):
    data = await state.get_data()
    username = data['ch_username']
    name = message.text
    
    channels = get_channels()
    if not any(c['username'] == username for c in channels):
        channels.append({"username": username, "name": name})
        save_channels(channels)
        await message.answer(f"✅ {username} ({name}) qo'shildi!")
    else:
        await message.answer("Bu kanal allaqachon bor.")
    await state.clear()
    await channel_menu(message)

@dp.callback_query(F.data.startswith("del_ch_"), F.from_user.id.in_(ADMIN_IDS))
async def del_ch(callback: types.CallbackQuery):
    idx = int(callback.data.split("_")[2])
    channels = get_channels()
    if 0 <= idx < len(channels):
        removed = channels.pop(idx)
        save_channels(channels)
        await callback.answer(f"❌ {removed['username']} o'chirildi")
    await channel_menu(callback.message)

@dp.message(F.text == "🔙 Chiqish", F.from_user.id.in_(ADMIN_IDS))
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
        if chat_handle == PERMANENT_CHANNEL['username'] or chat_handle in [c['username'] for c in channels]:
            try:
                await bot.send_message(
                    chat_id=user_id,
                    text=f"<b>⚠️ Siz {chat_handle} kanalidan chiqib ketdingiz.</b>\n\nBotdan foydalanishda davom etish uchun qaytadan a'zo bo'ling!",
                    reply_markup=sub_keyboard([{"username": chat_handle, "name": "SECUREXXX" if chat_handle == PERMANENT_CHANNEL['username'] else chat_handle}]),
                    parse_mode="HTML"
                )
            except Exception:
                pass

# --- QIDIRUV VA AI ---

@dp.message(UserStates.image_mode)
async def image_handler(message: types.Message):
    if message.text in ["🎵 Musiqa qidirish", "🤖 GPT Chat", "🎨 Rasm yaratish", "📊 Statistika", "📢 Reklama", "🔗 Kanallar", "🔙 Chiqish"]:
        return

    not_subbed = await check_sub(message.from_user.id)
    if not_subbed:
        await message.answer("<b>Botdan foydalanish uchun quyidagi kanallarga a'zo bo'ling:</b>", 
                             reply_markup=sub_keyboard(not_subbed), parse_mode="HTML")
        return

    wait_msg = await message.answer("🎨 <i>Rasm chizilyapti...</i>", parse_mode="HTML")
    
    prompt = message.text
    import urllib.parse
    encoded_prompt = urllib.parse.quote(prompt)
    api_url = f"http://apo-fares.abrdns.com/nano-banana.php?mode=create&prompt={encoded_prompt}"
    
    async with aiohttp.ClientSession() as session:
        for attempt in range(3): # 3 marta urinish
            try:
                async with session.get(api_url, timeout=60) as response:
                    if response.status == 200:
                        data = await response.json(content_type=None)
                        if data.get("success") and data.get("url"):
                            image_url = data["url"]
                            await bot.send_photo(
                                chat_id=message.chat.id,
                                photo=image_url,
                                caption=f"🎨 <b>Prompt:</b> {prompt}\n\nYaratuvchi: {BOT_USERNAME}",
                                parse_mode="HTML"
                            )
                            await wait_msg.delete()
                            return
                        else:
                            await wait_msg.edit_text("❌ API noto'g'ri javob berdi. Iltimos, boshqa matn yozib ko'ring.")
                            return
                    elif response.status == 502:
                        if attempt < 2:
                            await wait_msg.edit_text(f"🎨 <i>Server biroz band (502). Qayta urinilmoqda... {attempt+1}/3</i>", parse_mode="HTML")
                            await asyncio.sleep(2)
                            continue
                        else:
                            await wait_msg.edit_text("❌ Rasm yaratish serveri hozirda yuklama ostida (502). Keyinroq urinib ko'ring.")
                            return
                    else:
                        await wait_msg.edit_text(f"❌ API xatosi: {response.status}")
                        return
            except Exception as e:
                print(f"Image gen error (attempt {attempt+1}): {e}")
                if attempt == 2:
                    await wait_msg.edit_text("⚠️ Xatolik yuz berdi. Tarmoq ulanishini tekshiring.")

@dp.message(UserStates.gpt_mode)
async def gpt_handler(message: types.Message):
    # Admin tugmalari bo'lsa to'xtatish
    if message.text in ["🎵 Musiqa qidirish", "🤖 GPT Chat", "🎨 Rasm yaratish", "📊 Statistika", "📢 Reklama", "🔗 Kanallar", "🔙 Chiqish"]:
        return

    not_subbed = await check_sub(message.from_user.id)
    if not_subbed:
        await message.answer("<b>Botdan foydalanish uchun quyidagi kanallarga a'zo bo'ling:</b>", 
                             reply_markup=sub_keyboard(not_subbed), parse_mode="HTML")
        return

    wait_msg = await message.answer("🤖 <i>O'ylayapman...</i>", parse_mode="HTML")
    
    # System prompt qo'shish
    # API faqat bitta 'message' qabul qilgani uchun matnni boshiga qo'shib yuboramiz
    system_prompt = f"Siz aqlli AI yordamchisiz. Javoblaringiz aniq va tiniq bo'lishi kerak. Sizning egangiz {BOT_USERNAME}. "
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
    # Admin panel yoki rejim o'zgartirish tugmalari bo'lsa
    if message.text in ["🎵 Musiqa qidirish", "🤖 GPT Chat", "🎨 Rasm yaratish", "📊 Statistika", "📢 Reklama", "🔗 Kanallar", "🔙 Chiqish"]:
        return

    # Noto'g'ri buyruqlarni tutish
    if message.text.startswith("/"):
        await message.answer("❌ Noto'g'ri buyruq. Iltimos, /start bosing.")
        return

    # Agar foydalanuvchi rejimlardan birini tanlamagan bo'lsa
    current_state = await state.get_state()
    if current_state is None:
        await message.answer("Iltimos, avval pastdagi menyudan bo'limni tanlang:", reply_markup=main_menu())
        return

    not_subbed = await check_sub(message.from_user.id)
    if not_subbed:
        await message.answer("<b>Botdan foydalanish uchun quyidagi kanallarga a'zo bo'ling:</b>", 
                             reply_markup=sub_keyboard(not_subbed), parse_mode="HTML")
        return

    if message.text.startswith("https://"): return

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
    music_title = f"{music['title']} | {BOT_USERNAME}"
    await callback.answer("🟢")
    await bot.send_chat_action(callback.message.chat.id, "upload_voice")
    await bot.send_audio(
        chat_id=callback.message.chat.id, 
        audio=music['url'], 
        title=music_title, 
        performer=BOT_USERNAME,
        caption=f"🎧 <b>Musiqa:</b> {music['title']}\n📥 <b>Yuklab olindi:</b> {BOT_USERNAME}",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="➕ Guruhga qo'shish", url=f"https://t.me/{BOT_USERNAME.replace('@', '')}?startgroup=new")]])
    )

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

# --- INLINE MODE ---
@dp.inline_query()
async def inline_music_handler(inline_query: types.InlineQuery):
    query = inline_query.query
    if not query:
        return
    
    safe_query = query.replace(" ", "+")
    api_url = f"https://melody.bigsaver.ru/MelodyTunes/API/index.php?text={safe_query}"
    data = await get_json(api_url)
    
    if not data or not isinstance(data, list):
        return

    results = []
    for i, music in enumerate(data[:30]): # Maksimum 30 ta natija
        if not music.get('url'): continue
        
        results.append(types.InlineQueryResultAudio(
            id=f"music_{i}_{generate_rand_id(4)}",
            audio_url=music['url'],
            title=f"{music['title']} | {BOT_USERNAME}",
            performer=f"KuylaTop Bot | @secureXXX",
            caption=f"🎧 <b>Musiqa:</b> {music['title']}\n📥 <b>Yuklab olindi:</b> {BOT_USERNAME}",
            parse_mode="HTML"
        ))
    
    await inline_query.answer(results, cache_time=300)

# --- NOTOG'RI BUYRUQLAR UCHUN ---
@dp.message(F.text.startswith("/"))
async def global_unknown_command(message: types.Message):
    await message.answer("❌ Noto'g'ri buyruq. Iltimos, /start bosing.")

from aiohttp import web

async def handle_ping(request):
    return web.Response(text="Bot is running!")

async def main():
    # Bot buyruqlarini o'rnatish
    await bot.set_my_commands([
        types.BotCommand(command="start", description="Botni boshlash va yangilash")
    ])

    # Render uchun HTTP server (Port binding)
    app = web.Application()
    app.router.add_get('/', handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', int(os.environ.get('PORT', 8080)))
    await site.start()
    
    print(f"KuylaTop boti ishga tushdi... Port: {os.environ.get('PORT', 8080)}")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
