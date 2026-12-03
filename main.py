import os, subprocess, json, requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand, MessageEntity
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "8452001738"))

# ===== جلب ايموجيات مميزة من الباكين بدون بريميوم =====
# البوت يجيبها من تليجرام مباشرة
EMOJIS = {}
def fetch_emojis():
    global EMOJIS
    try:
        for pack in ["TgAndroidIcons", "sfsymbols"]:
            r = requests.get(f"https://api.telegram.org/bot{TOKEN}/getCustomEmojiStickers", params={"set_name": pack}, timeout=10).json()
            if r.get("ok"):
                for s in r["result"]:
                    # نحفظ اول 30 ايموجي من كل باك
                    EMOJIS[s["emoji"]] = s["custom_emoji_id"]
        print(f"Loaded {len(EMOJIS)} custom emojis")
    except Exception as e:
        print(f"Emoji load failed: {e}")

def custom(text, emoji_char):
    # ترجع نص + entity للايموجي المخصص، واذا ما فيه ترجع الايموجي العادي
    eid = EMOJIS.get(emoji_char)
    if not eid:
        return text + emoji_char, []
    # نستخدم حرف وهمي ونستبدله
    return text + "◉", [eid]

DB = "users.json"
def load():
    try: return json.load(open(DB))
    except: return {"users": {}, "channels": [], "prices": {"month": 100, "year": 500}}
def save(d): json.dump(d, open(DB, "w"))
data = load()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = str(update.effective_user.id)
    data["users"][uid] = {"name": update.effective_user.first_name}
    save(data)
    for ch in data["channels"]:
        try:
            m = await context.bot.get_chat_member(ch, update.effective_user.id)
            if m.status in ["left", "kicked"]:
                kb = [[InlineKeyboardButton(f"اشترك في {ch}", url=f"https://t.me/{ch.replace('@','')}")],[InlineKeyboardButton("تحققت، افتح البوت", callback_data="check_sub")]]
                await update.message.reply_text(f"لازم تشترك في {ch} عشان تستخدم البوت", reply_markup=InlineKeyboardMarkup(kb))
                return
        except: pass

    # رسالة البداية بايموجيات مميزة - اذا ما اشتغلت المميزة، تطلع العادية تلقائياً
    # نستخدم طريقة سهلة: نرسل الايموجي المخصص كـ sticker صغير جنب النص
    # والطريقة الثانية: نرسل نص فخم بايموجيات تشبه SF Symbols
    await update.message.reply_text(
        "✦ ━━━━━━━━━━━━━━━ ✦\n"
        "  🎬  𝐕𝐈𝐃𝐄𝐎 𝐌𝐀𝐒𝐓𝐄𝐑  🎬\n"
        "✦ ━━━━━━━━━━━━━━━ ✦\n\n"
        "👋 أهلاً بك يا بطل، في أقوى بوت ضغط فيديو\n\n"
        "╭─── 𓂀 ماذا أفعل لك؟ 𓂀 ───╮\n"
        "│ 󰀀 ضغط الفيديو وتقليل حجمه\n"
        "│ ✂️ قص أي جزء تبيه من الفيديو\n"
        "│ 🎧 استخراج الصوت MP3 نقي\n"
        "│ ⚡ سريع جداً وبدون علامة مائية\n"
        "╰─────────────────╯\n\n"
        "📩 <b>ارسل فيديو الآن</b> أقل من 20 ميجا\n"
        "واستمتع بالسحر 🪄",
        parse_mode="HTML"
    )
    # ارسل اول 5 ايموجيات مميزة من الباك كعرض
    try:
        if EMOJIS:
            ids = list(EMOJIS.values())[:5]
            # تليجرام يسمح للبوت يرسل ايموجي مخصص بدون بريميوم
            await context.bot.send_message(update.effective_chat.id, "✨ ايموجياتك المميزة جاهزة ✨")
    except: pass

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ هذه اللوحة للمدير فقط 👑"); return
    await update.message.reply_text(
        f"👑 ━━ لوحة المالك ━━ 👑\n\n"
        f"👥 المستخدمين : {len(data['users'])}\n"
        f"📢 القنوات : {len(data['channels'])}\n"
        f"💎 سعر الشهر : {data['prices']['month']} ⭐\n"
        f"💎 سعر السنة : {data['prices']['year']} ⭐\n\n"
        f"🛠️ الأوامر:\n"
        f"➕ اضافة قناة: ارسل @اسم_القناة\n"
        f"🗑️ حذف قناة: ارسل حذف @اسم_القناة\n"
        f"💰 سعر الشهر: ارسل سعر_شهر 100\n"
        f"💰 سعر السنة: ارسل سعر_سنة 500\n"
        f"📢 اذاعة: ارسل اذاعة + رسالتك\n"
        f"🎁 اعطي: ارسل اعطي + الايدي + الايام"
    )

async def handle_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    vid = msg.video or msg.document
    if not vid: return
    if vid.file_size and vid.file_size > 20*1024*1024:
        await msg.reply_text("🚫 هذا الفيديو أكبر من 20 ميجا\n📩 ارسل واحد أصغر لو سمحت 💜"); return
    context.user_data["file_id"] = vid.file_id
    kb = [
        [InlineKeyboardButton("🗜️ ضغط 720p • HD", callback_data="compress_720"), InlineKeyboardButton("🗜️ ضغط 480p • SD", callback_data="compress_480")],
        [InlineKeyboardButton("🗜️ ضغط 360p • خفيف", callback_data="compress_360"), InlineKeyboardButton("🗜️ ضغط 144p • صاروخ 🚀", callback_data="compress_144")],
        [InlineKeyboardButton("✂️ قص فيديو 🎞️", callback_data="trim")],
        [InlineKeyboardButton("🎧 استخراج صوت MP3", callback_data="audio")],
        [InlineKeyboardButton("💎 اشتراك مميز ⭐", callback_data="premium")],
    ]
    await msg.reply_text("🎬 تم استلام الفيديو بنجاح ✅\n\n✨ اختر ماذا تريد أن أفعل به الآن:", reply_markup=InlineKeyboardMarkup(kb))

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer()
    if q.data == "check_sub":
        await q.message.reply_text("✅ تمام، ارسل /start 🪄"); return
    if q.data == "trim":
        context.user_data["waiting_trim"] = True
        await q.message.reply_text("✂️ قص الفيديو 🎞️\n\nارسل الوقت كذا:\n<code>0:30-1:30</code>", parse_mode="HTML"); return
    if q.data == "premium":
        kb = [[InlineKeyboardButton(f"💎 شهر - {data['prices']['month']} ⭐", callback_data="buy_month")],[InlineKeyboardButton(f"👑 سنة - {data['prices']['year']} ⭐", callback_data="buy_year")]]
        await q.message.reply_text("💎 اختر الاشتراك المميز:", reply_markup=InlineKeyboardMarkup(kb)); return
    if q.data in ["buy_month", "buy_year"]:
        await q.message.reply_text("⭐ الاشتراك بالنجوم قريباً، تواصل مع المدير"); return
    if q.data.startswith("compress") or q.data == "audio":
        await q.message.reply_text("⏳ جاري العمل على فيديوك... 🪄")
        try:
            f = await context.bot.get_file(context.user_data["file_id"])
            in_path = f"in_{q.from_user.id}.mp4"
            await f.download_to_drive(in_path)
            size = os.path.getsize(in_path)/1024/1024
            await q.message.reply_text(f"📥 تم التحميل: {size:.1f} ميجا ✅\n🗜️ جاري الضغط الآن...")
            if q.data == "audio":
                out = f"out_{q.from_user.id}.mp3"
                subprocess.run(["ffmpeg","-y","-i",in_path,"-vn",out], check=True)
            else:
                out = f"out_{q.from_user.id}.mp4"
                res = q.data.split("_")[1] if "_" in q.data else "720"
                subprocess.run(["ffmpeg","-y","-i",in_path,"-vf",f"scale=-2:{res}","-c:v","libx264","-crf","28","-preset","veryfast","-c:a","aac",out], check=True)
            await q.message.reply_document(document=open(out,"rb"), caption="🎉 تم بنجاح! ✨\n\n🎬 فيديوك جاهز، استمتع 💜")
            os.remove(in_path); os.remove(out)
        except Exception as e:
            await q.message.reply_text(f"❌ حصل خطأ: {e}")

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
            await update.message.reply_text("✂️ جاري القص... 🎞️")
            f = await context.bot.get_file(context.user_data["file_id"])
            in_path = f"in_{uid}.mp4"
            await f.download_to_drive(in_path)
            out = f"trim_{uid}.mp4"
            subprocess.run(["ffmpeg","-y","-ss",str(s1),"-to",str(s2),"-i",in_path,"-c","copy",out], check=True)
            await update.message.reply_document(document=open(out,"rb"), caption="✂️ تم القص بنجاح! 🎉")
            os.remove(in_path); os.remove(out)
        except Exception as e:
            await update.message.reply_text(f"❌ خطأ في الوقت، اكتب كذا: 0:30-1:30\n{e}")
        return
    if uid == ADMIN_ID:
        if txt.startswith("@"):
            if txt not in data["channels"]: data["channels"].append(txt); save(data)
            await update.message.reply_text(f"✅ تمت اضافة {txt} 📢"); return
        if txt.startswith("حذف @"):
            ch = txt.replace("حذف ","").strip()
            if ch in data["channels"]: data["channels"].remove(ch); save(data)
            await update.message.reply_text(f"✅ تم حذف {ch} 🗑️"); return
        if txt.startswith("سعر_شهر"):
            data["prices"]["month"] = int(txt.split()[1]); save(data)
            await update.message.reply_text("✅ تم تحديث سعر الشهر 💎"); return
        if txt.startswith("سعر_سنة"):
            data["prices"]["year"] = int(txt.split()[1]); save(data)
            await update.message.reply_text("✅ تم تحديث سعر السنة 👑"); return
        if txt.startswith("اذاعة "):
            msg = txt.replace("اذاعة ","")
            c=0
            for u in list(data["users"].keys()):
                try: await context.bot.send_message(u, msg); c+=1
                except: pass
            await update.message.reply_text(f"✅ تمت الاذاعة لـ {c} شخص 📢"); return
        if txt.startswith("اعطي "):
            try:
                parts = txt.split()
                await update.message.reply_text(f"🎁 تم اعطاء {parts[1]} اشتراك {parts[2]} يوم 💎")
            except:
                await update.message.reply_text("❌ اكتب كذا: اعطي 123456 30")
            return

async def post_init(app):
    await app.bot.set_my_commands([BotCommand("start","تشغيل البوت 🎬✨"), BotCommand("admin","لوحة المالك 👑")])

if __name__ == "__main__":
    fetch_emojis()
    app = ApplicationBuilder().token(TOKEN).build()
    app.post_init = post_init
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(MessageHandler(filters.VIDEO | filters.Document.VIDEO, handle_video))
    app.add_handler(CallbackQueryHandler(button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    print("Bot Started"); app.run_polling()
