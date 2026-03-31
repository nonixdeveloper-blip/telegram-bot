import sqlite3
import requests
import openai
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

# 🔑 TOKENLAR
BOT_TOKEN = "TOKENING"
OPENAI_API_KEY = "OPENAI_KEY"
REMOVE_BG_API_KEY = "REMOVE_BG_KEY"

openai.api_key = OPENAI_API_KEY

# 💾 DATABASE
conn = sqlite3.connect("users.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    name TEXT,
    lang TEXT DEFAULT 'uz'
)
""")
conn.commit()

# 🔘 MENU
def get_menu(lang):
    if lang == "ru":
        return ReplyKeyboardMarkup(
            [["🤖 Задать вопрос", "🎨 Создать изображение"],
             ["🖼 Убрать фон", "🌐 Сменить язык"]],
            resize_keyboard=True
        )
    else:
        return ReplyKeyboardMarkup(
            [["🤖 Savol berish", "🎨 Rasm chizish"],
             ["🖼 Fon olib tashlash", "🌐 Tilni o‘zgartirish"]],
            resize_keyboard=True
        )

# 🧠 MEMORY
user_memory = {}

# 🚀 START
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    cursor.execute("INSERT OR IGNORE INTO users (user_id, name) VALUES (?, ?)", (user.id, user.first_name))
    conn.commit()

    cursor.execute("SELECT lang FROM users WHERE user_id=?", (user.id,))
    lang = cursor.fetchone()[0]

    text = f"Salom, {user.first_name}! 👋" if lang == "uz" else f"Здравствуйте, {user.first_name}! 👋"

    await update.message.reply_text(text, reply_markup=get_menu(lang))

# 🌐 TIL
async def change_lang(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    cursor.execute("SELECT lang FROM users WHERE user_id=?", (user_id,))
    lang = cursor.fetchone()[0]

    new_lang = "ru" if lang == "uz" else "uz"
    cursor.execute("UPDATE users SET lang=? WHERE user_id=?", (new_lang, user_id))
    conn.commit()

    text = "Til o‘zgartirildi 🇺🇿" if new_lang == "uz" else "Язык изменен 🇷🇺"
    await update.message.reply_text(text, reply_markup=get_menu(new_lang))

# 🤖 AI CHAT
async def ai_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text

    cursor.execute("SELECT lang FROM users WHERE user_id=?", (user_id,))
    lang = cursor.fetchone()[0]

    if user_id not in user_memory:
        user_memory[user_id] = [
            {"role": "system", "content": "You are a helpful AI assistant. Answer shortly."}
        ]

    user_memory[user_id].append({"role": "user", "content": text})

    response = openai.ChatCompletion.create(
        model="gpt-4o-mini",
        messages=user_memory[user_id]
    )

    reply = response.choices[0].message.content
    user_memory[user_id].append({"role": "assistant", "content": reply})

    await update.message.reply_text(reply, reply_markup=get_menu(lang))

# 🎨 IMAGE GENERATE
async def generate_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    prompt = update.message.text.replace("🎨 Rasm chizish", "").replace("🎨 Создать изображение", "")

    await update.message.reply_text("🎨 Rasm yaratilmoqda...")

    response = openai.Image.create(
        prompt=prompt,
        n=1,
        size="1024x1024"
    )

    image_url = response['data'][0]['url']
    await update.message.reply_photo(photo=image_url)

# 🖼 REMOVE BG
async def remove_bg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    photo = update.message.photo[-1]
    file = await photo.get_file()

    await file.download_to_drive("input.jpg")

    await update.message.reply_text("🖼 Fon olib tashlanmoqda...")

    response = requests.post(
        "https://api.remove.bg/v1.0/removebg",
        files={"image_file": open("input.jpg", "rb")},
        headers={"X-Api-Key": REMOVE_BG_API_KEY},
    )

    if response.status_code == 200:
        with open("output.png", "wb") as f:
            f.write(response.content)

        await update.message.reply_photo(photo=open("output.png", "rb"))
    else:
        await update.message.reply_text("Xatolik ❌")

# 🎯 MAIN HANDLER
async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.lower()

    if "til" in text or "язык" in text:
        await change_lang(update, context)
    elif "rasm" in text or "изображение" in text:
        await generate_image(update, context)
    else:
        await ai_chat(update, context)

# 🚀 APP
app = ApplicationBuilder().token(BOT_TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
app.add_handler(MessageHandler(filters.PHOTO, remove_bg))

print("🚀 Bot ishlayapti...")
app.run_polling()
