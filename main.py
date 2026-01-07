import os
import asyncio
from telethon import TelegramClient, events, Button
from instagrapi import Client
from pathlib import Path

# ---------------- إعدادات البيئة ----------------
API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
BOT_TOKEN = os.environ["BOT_TOKEN"]

bot = TelegramClient("bot", API_ID, API_HASH).start(bot_token=BOT_TOKEN)

# ---------------- الحالة ----------------
state = {}
SESS_DIR = Path("sessions")
SESS_DIR.mkdir(exist_ok=True)

# ---------------- START ----------------
@bot.on(events.NewMessage(pattern="/start"))
async def start(event):
    uid = event.sender_id
    state[uid] = {
        "step": "choose_account",
        "accounts": [],
        "current_account": None,
        "caption_global": "حصريات😼#الرياض #ورعان_حلوين #اكسبلور #ورعان_خليجي #اكسبلور_2025 #اكسبلور_فلو #تفاعل #ورعان_القصيم #السعودية_الرياض_القصيم_الدمام_جدة_مكه_المدينة_الطائف_ينبع_الخليج_العربي #لايك #كومنت #fyp #الامارات #دبي #قطر #الدوحة #الكويت #كويت #امارات #عُمان #عمان",
        "hashtags_global": "",
        "temp_caption": None,
        "videos": [],
        "location": None
    }

    await event.respond(
        "📸 بوت نشر ريلز إنستا\n\nاختر الحساب أو أرسل يوزر+باس لإضافة حساب جديد",
        buttons=[[Button.inline("➕ إضافة حساب جديد", b"add_account")]]
    )

# ---------------- FLOW ----------------
@bot.on(events.NewMessage)
async def flow(event):
    uid = event.sender_id
    if uid not in state:
        return

    s = state[uid]
    txt = (event.text or "").strip()

    # إضافة حساب جديد
    if s["step"] == "add_credentials":
        try:
            username, password = txt.split()
        except:
            await event.respond("❌ صيغة خاطئة، أرسل: username password")
            return

        cl = Client()
        sess_file = SESS_DIR / f"{username}.json"
        if sess_file.exists():
            cl.load_settings(sess_file)
            cl.login(username, password)
        else:
            cl.login(username, password)
            cl.dump_settings(sess_file)

        s["accounts"].append({"username": username, "client": cl, "videos": []})
        s["step"] = "choose_account"
        await choose_account(event, s)
        return

    # استقبال الفيديوهات
    if s["step"] == "videos" and event.video:
        path = await event.download_media()
        s["current_account"]["videos"].append(path)
        await event.respond(f"✅ تم إضافة {len(s['current_account']['videos'])} فيديو")
        return

    # استقبال Caption مؤقت
    if s["step"] == "temp_caption_input":
        s["temp_caption"] = txt
        s["step"] = "location"
        await event.respond("📍 أرسل الموقع")
        return

    # استقبال الموقع
    if s["step"] == "location":
        cl = s["current_account"]["client"]
        results = cl.location_search(txt)
        if not results:
            await event.respond("❌ لم يتم العثور على موقع")
            return

        s["locations"] = results[:5]
        buttons = []
        for i, loc in enumerate(s["locations"]):
            buttons.append([Button.inline(loc.name, f"loc_{i}".encode())])
        await event.respond("📍 اختر الموقع الصحيح:", buttons=buttons)
        return

# ---------------- CALLBACK ----------------
@bot.on(events.CallbackQuery)
async def cb(event):
    uid = event.sender_id
    s = state.get(uid)
    if not s:
        return

    # إضافة حساب جديد
    if event.data == b"add_account":
        s["step"] = "add_credentials"
        await event.edit("📌 أرسل: username password")
        return

    # اختيار الحساب
    if event.data.startswith(b"acc_"):
        idx = int(event.data.decode().split("_")[1])
        s["current_account"] = s["accounts"][idx]
        s["step"] = "videos"
        await event.edit(
            f"🎞️ أرسل الفيديوهات الخاصة بحساب @{s['current_account']['username']}"
        )
        return

    # اختيار الموقع
    if event.data.startswith(b"loc_"):
        idx = int(event.data.decode().split("_")[1])
        s["location"] = s["locations"][idx]
        await publish(event, s)
        return

    # وصف مؤقت
    if event.data == b"temp_caption":
        s["step"] = "temp_caption_input"
        await event.edit("✏️ أرسل الوصف المؤقت لهذه الدفعة")
        return

    # استخدام الوصف المخزن
    if event.data == b"use_global":
        s["temp_caption"] = None
        s["step"] = "location"
        await event.edit("✅ سيتم استخدام الوصف المخزن، أرسل الموقع")
        return

# ---------------- وظائف ----------------
async def choose_account(event, s):
    buttons = []
    for i, acc in enumerate(s["accounts"]):
        buttons.append([Button.inline(acc["username"], f"acc_{i}".encode())])
    buttons.append([Button.inline("➕ إضافة حساب جديد", b"add_account")])
    await event.respond("👤 اختر الحساب:", buttons=buttons)

async def publish(event, s):
    cl = s["current_account"]["client"]
    final_caption = s["temp_caption"] or s["caption_global"]
    if s["hashtags_global"]:
        final_caption += "\n\n" + s["hashtags_global"]

    await event.respond(f"🚀 جاري نشر {len(s['current_account']['videos'])} فيديو...")

    for v in s["current_account"]["videos"]:
        cl.clip_upload(video_path=v, caption=final_caption, location=s["location"])

    await event.respond("✅ تم نشر كل الريلز بنجاح 🎉")
    s["current_account"]["videos"].clear()  # مسح المقاطع بعد النشر
    s["temp_caption"] = None

# ---------------- RUN ----------------
bot.run_until_disconnected()
