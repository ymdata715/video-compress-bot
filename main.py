import os, asyncio, subprocess, json, time
import aiohttp
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

TOKEN = os.getenv("BOT_TOKEN")
BOT_API_URL = os.getenv("BOT_API_URL", "http://telegram-bot-api.railway.internal:8081/bot")
ADMIN_ID = int(os.getenv("ADMIN_ID", "8452001738"))

DB = "users.json"
def load():
    try: return json.load(open(DB))
    except: return {"users": {}, "channels": [], "prices": {"month": 100, "year": 500}}
def save(d): json.dump(d, open(DB, "w"))
data = load()

# --- دالة التحميل الجديدة من المهندس + تصحيح التوكن المكرر ---
async def download_file_from_local_api(file, dest_path, timeout=600):
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    file_path = file.file_path
    if not file_path:
        raise ValueError("file.file_path is empty")
    print(f"[DEBUG] file_path={file_path}")

    if file_path.startswith("/"):
        parts = file_path.split("/")
        try:
            idx = next(i for i, p in enumerate(parts) if ":" in p and len(p) > 20)
            relative = "/".join(parts[idx+1:])
        except StopIteration:
            relative = "/".join(parts[-2:])
    else:
        relative = file_path
        if relative.startswith(TOKEN):
            relative = relative[len(TOKEN):].lstrip("/")

    base = BOT_API_URL.rstrip("/").removesuffix("/bot")
    download_url = f"{base}/file/bot{TOKEN}/{relative}"
    print(f"[DEBUG] Downloading from: {download_url}")

    timeout_obj = aiohttp.ClientTimeout(total=timeout)
    async with aiohttp.ClientSession(timeout=timeout_obj) as session:
        async with session.get(download_url) as resp:
            if resp.status != 200:
                text = await resp.text()
                raise Exception(f"Download failed {resp.status}: {text[:300]}")
            with open(dest_path, "wb") as f:
                async for chunk in resp.content.iter_chunked(1024*1024):
                    f.write(chunk)
    return dest_path

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = str(update.effective_user.id)
    data["users"][uid] = {"name": update.effective_user.first_name}
    save(data)
    for ch in data["channels"]:
        try:
            m = await context.bot.get_chat_member(ch, update.effective_user.id)
            if m.status in ["left", "kicked"]:
                kb = [[InlineKeyboardButton(f"اشترك في {ch}", url=f"https://t.me/{ch.replace('@','')}")],[InlineKeyboardButton("✅ تحققت، افتح البوت", callback_data="check_sub")]]
                await update.message.reply_text(f"⚠️ لازم تشترك في {ch} عشان تستخدم البوت", reply_markup=InlineKeyboardMarkup(kb))
                return
        except: pass
    await update.message.reply_text("🔥 أهلاً بك في بوت ضغط الفيديو\n\nارسل فيديو واختر:\n🗜 ضغط - يصغر الحجم\n✂️ قص - تقص جزء\n🔊 استخراج صوت\n\n⭐ للاشتراك اضغط زر اشتراك")

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ انت مش مدير"); return
    txt = f"🛠 لوحة المدير\n\n👥 المستخدمين: {len(data['users'])}\n📢 القنوات: {len(data['channels'])}\n💰 سعر الشهر: {data['prices']['month']} نجمة\n💰 سعر السنة: {data['prices']['year']} نجمة\n\nالأوامر:\n➕ اضافة قناة: ارسل @اسم_القناة\n🗑 حذف قناة: ارسل حذف @اسم_القناة\n💰 تغيير سعر الشهر: ارسل سعر_شهر 100\n💰 تغيير سعر السنة: ارسل سعر_سنة 500\n📢 اذاعة: ارسل اذاعة + رسالتك\n🎁 اشتراك مجاني: ارسل اعطي + الايدي + الايام\nمثال: اعطي 123456 30"
    await update.message.reply_text(txt)

async def handle_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    vid = msg.video or msg.document
    if not vid: return
    context.user_data["file_id"] = vid.file_id
    kb = [[InlineKeyboardButton("🗜 ضغط 720p", callback_data="compress_720"), InlineKeyboardButton("🗜 ضغط 480p", callback_data="compress_480")],
          [InlineKeyboardButton("🗜 ضغط 360p", callback_data="compress_360"), InlineKeyboardButton("🗜 ضغط 144p", callback_data="compress_144")],
          [InlineKeyboardButton("✂️ قص فيديو", callback_data="trim")],
          [InlineKeyboardButton("🔊 استخراج صوت", callback_data="audio")],
          [InlineKeyboardButton("⭐ اشتراك مميز", callback_data="premium")]]
    await msg.reply_text("اختر وش تريد تسوي بالفيديو:", reply_markup=InlineKeyboardMarkup(kb))

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if q.data == "check_sub":
        await q.message.reply_text("✅ تمام، ارسل /start"); return
    if q.data == "trim":
        context.user_data["waiting_trim"] = True
        await q.message.reply_text("✂️ ارسل وقت القص كذا:\n0:30-1:30"); return
    if q.data == "premium":
        kb = [[InlineKeyboardButton(f"شهر - {data['prices']['month']} ⭐", callback_data="buy_month")],[InlineKeyboardButton(f"سنة - {data['prices']['year']} ⭐", callback_data="buy_year")]]
        await q.message.reply_text("⭐ اختر الاشتراك:", reply_markup=InlineKeyboardMarkup(kb)); return
    if q.data.startswith("compress") or q.data == "audio":
        await q.message.reply_text("⏳ جاري التحميل... هذا ممكن ياخذ وقت اذا الفيديو كبير، لا ترسل شي ثاني")
        try:
            f = await context.bot.get_file(context.user_data["file_id"])
            in_path = f"in_{q.from_user.id}.mp4"
            await download_file_from_local_api(f, in_path)
            size = os.path.getsize(in_path)/1024/1024
            await q.message.reply_text(f"✅ تم التحميل: {size:.1f} ميجا، جاري الضغط...")
            if q.data == "audio":
                out = f"out_{q.from_user.id}.mp3"
                subprocess.run(["ffmpeg","-y","-i",in_path,"-vn",out], check=True)
            else:
                out = f"out_{q.from_user.id}.mp4"
                res = q.data.split("_")[1] if "_" in q.data else "720"
                subprocess.run(["ffmpeg","-y","-i",in_path,"-vf",f"scale=-2:{res}","-c:v","libx264","-crf","28","-preset","veryfast","-c:a","aac",out], check=True)
            await q.message.reply_document(document=open(out,"rb"), caption="✅ تم! بوتك 🔥")
            os.remove(in_path); os.remove(out)
        except Exception as e:
            await q.message.reply_text(f"❌ خطأ: {e}")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txt = update.message.text.strip()
    uid = update.effective_user.id
    if context.user_data.get("waiting_trim"):
        context.user_data["waiting_trim"] = False
        try:
            a,b = txt.split("-")
            def tosec(s):
                p = list(map(int,s.split(":")))
                return p[0]*60+p[1] if len(p)==2 else p[0]
            s1, s2 = tosec(a), tosec(b)
            await update.message.reply_text("⏳ جاري القص...")
            f = await context.bot.get_file(context.user_data["file_id"])
            in_path = f"in_{uid}.mp4"
            await download_file_from_local_api(f, in_path)
            out = f"trim_{uid}.mp4"
            subprocess.run(["ffmpeg","-y","-ss",str(s1),"-to",str(s2),"-i",in_path,"-c","copy",out], check=True)
            await update.message.reply_document(document=open(out,"rb"), caption="✅ تم القص")
            os.remove(in_path); os.remove(out)
        except Exception as e: await update.message.reply_text(f"❌ خطأ في الوقت، اكتب كذا: 0:30-1:30\n{e}")
        return
    if uid == ADMIN_ID:
        if txt.startswith("@"):
            if txt not in data["channels"]: data["channels"].append(txt); save(data)
            await update.message.reply_text(f"✅ تمت اضافة {txt}"); return
        if txt.startswith("حذف @"):
            ch = txt.replace("حذف ","").strip()
            if ch in data["channels"]: data["channels"].remove(ch); save(data)
            await update.message.reply_text(f"✅ تم حذف {ch}"); return
        if txt.startswith("سعر_شهر"):
            data["prices"]["month"] = int(txt.split()[1]); save(data)
            await update.message.reply_text("✅ تم تحديث سعر الشهر"); return
        if txt.startswith("سعر_سنة"):
            data["prices"]["year"] = int(txt.split()[1]); save(data)
            await update.message.reply_text("✅ تم تحديث سعر السنة"); return
        if txt.startswith("اذاعة "):
            msg = txt.replace("اذاعة ","")
            c=0
            for u in data["users"]:
                try: await context.bot.send_message(u, msg); c+=1
                except: pass
            await update.message.reply_text(f"✅ تمت الاذاعة لـ {c} شخص"); return

async def post_init(app):
    await app.bot.set_my_commands([BotCommand("start","تشغيل البوت وارسال فيديو 🔥"), BotCommand("admin","لوحة تحكم المدير 🛠")])

if __name__ == "__main__":
    app = (
        ApplicationBuilder()
        .token(TOKEN)
        .base_url(BOT_API_URL)
        .base_file_url(BOT_API_URL.replace("/bot", "/file/bot"))
        .local_mode(False)
        .read_timeout(60)
        .write_timeout(60)
        .connect_timeout(30)
        .pool_timeout(30)
        .build()
    )
    app.post_init = post_init
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(MessageHandler(filters.VIDEO | filters.Document.VIDEO, handle_video))
    app.add_handler(CallbackQueryHandler(button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    print("Bot Started"); app.run_polling()
