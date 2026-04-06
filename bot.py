import asyncio
import json
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes
from telethon import TelegramClient

# =================== कॉन्फ़िगरेशन ===================
# BotFather से नया टोकन लें (पुराना रिवोक करें)
BOT_TOKEN = "8750179663:AAF1aFJ-yLWt_szvVfSDChf591jfPScwYKA"

# my.telegram.org से API ID & HASH
API_ID = 34429773
API_HASH = "beb9b44b772aade26a1798c7efe9e04e"

# ग्रुप की आईडी (जहाँ मेंबर होना ज़रूरी है)
REQUIRED_GROUP = -1003820248096

# जिस बॉट से डिटेल लेनी है
TARGET_BOT = "@Randominsight69_bot"

# ओनर की Telegram User ID
OWNER_ID = 8512461438

# रेफरल डेटा स्टोर करने की फ़ाइल
REFERRAL_FILE = "referrals.json"
# ====================================================

user_client = TelegramClient("user_session", API_ID, API_HASH)

def load_referrals():
    if os.path.exists(REFERRAL_FILE):
        with open(REFERRAL_FILE, "r") as f:
            return json.load(f)
    return {}

def save_referrals(data):
    with open(REFERRAL_FILE, "w") as f:
        json.dump(data, f, indent=4)

def ensure_user_exists(user_id: int):
    """सुनिश्चित करें कि यूज़र डेटाबेस में है (ब्रॉडकास्ट लिस्ट के लिए)"""
    data = load_referrals()
    uid = str(user_id)
    if uid not in data:
        data[uid] = {"referrals": 0, "referred_by": None}
        save_referrals(data)

async def get_referral_count(user_id: int) -> int:
    data = load_referrals()
    return data.get(str(user_id), {}).get("referrals", 0)

async def increment_referral(referrer_id: int):
    data = load_referrals()
    ref_str = str(referrer_id)
    if ref_str not in data:
        data[ref_str] = {"referrals": 0, "referred_by": None}
    data[ref_str]["referrals"] += 1
    save_referrals(data)

async def set_referred_by(user_id: int, referrer_id: int):
    data = load_referrals()
    user_str = str(user_id)
    if user_str not in data:
        data[user_str] = {"referrals": 0, "referred_by": referrer_id}
    else:
        data[user_str]["referred_by"] = referrer_id
    save_referrals(data)
    await increment_referral(referrer_id)

async def is_user_in_group(user_id: int, bot) -> bool:
    try:
        member = await bot.get_chat_member(REQUIRED_GROUP, user_id)
        return member.status in ["member", "administrator", "creator"]
    except Exception:
        return False

def clean_reply(text: str) -> str:
    lines = text.split('\n')
    filtered = []
    for line in lines:
        low = line.lower()
        if 'powered by' in low or 'support' in low or '@duxxzx_info' in low:
            continue
        if line.strip() == '':
            continue
        filtered.append(line)
    if not filtered:
        return "[कोई डेटा नहीं मिला या सिर्फ फुटर था]"
    return '\n'.join(filtered)

# ------------------- ब्रॉडकास्ट (केवल ओनर) -------------------
async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != OWNER_ID:
        await update.message.reply_text("⛔ आप इस कमांड का उपयोग नहीं कर सकते।")
        return

    if not context.args:
        await update.message.reply_text("❗ उपयोग: /broadcast <संदेश>")
        return

    message = " ".join(context.args)
    data = load_referrals()
    user_ids = [int(uid) for uid in data.keys()]  # सभी रजिस्टर्ड यूज़र्स

    if not user_ids:
        await update.message.reply_text("कोई यूज़र नहीं मिला।")
        return

    sent = 0
    failed = 0
    await update.message.reply_text(f"📢 {len(user_ids)} यूज़र्स को ब्रॉडकास्ट शुरू...")

    for uid in user_ids:
        try:
            await context.bot.send_message(chat_id=uid, text=f"📢 **बॉट से संदेश:**\n{message}", parse_mode="Markdown")
            sent += 1
            await asyncio.sleep(0.05)  # थ्रॉटलिंग
        except Exception:
            failed += 1

    await update.message.reply_text(f"✅ समाप्त: {sent} भेजे, {failed} असफल।")

# ------------------- बॉट हैंडलर -------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    args = context.args

    # सुनिश्चित करें कि यूज़र डेटाबेस में है
    ensure_user_exists(user_id)

    if args and args[0].startswith("ref_"):
        referrer_id = int(args[0].split("_")[1])
        if referrer_id != user_id:
            await set_referred_by(user_id, referrer_id)
            await update.message.reply_text(f"✅ आप {referrer_id} के रेफरल से जुड़े! अब 2 दोस्तों को रेफर करें।")
        else:
            await update.message.reply_text("❌ आप खुद को रेफर नहीं कर सकते।")
        return

    in_group = await is_user_in_group(user_id, context.bot)
    ref_count = await get_referral_count(user_id)

    if not in_group:
        keyboard = [[InlineKeyboardButton("📢 ग्रुप जॉइन करें", url="https://t.me/+SCGgkU5lHV85NTA9")]]
        await update.message.reply_text(
            "⚠️ पहले ग्रुप में जॉइन होना ज़रूरी है:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    if ref_count < 2:
        bot_username = (await context.bot.get_me()).username
        ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"
        await update.message.reply_text(
            f"🔗 आपके पास अभी {ref_count}/2 रेफरल हैं।\n"
            f"2 दोस्तों को यह लिंक भेजें और बॉट स्टार्ट करने को कहें:\n\n"
            f"`{ref_link}`\n\n"
            f"रेफरल पूरे होने पर /fetch इस्तेमाल कर सकेंगे।",
            parse_mode="Markdown"
        )
        return

    await update.message.reply_text(
        "🎉 सभी शर्तें पूरी! अब /fetch <text> भेजें।\n"
        "मैं @Randominsight69_bot से जवाब लाऊंगा (बिना फुटर के)।"
    )

async def fetch(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    ensure_user_exists(user_id)  # यूज़र को लिस्ट में रखें

    in_group = await is_user_in_group(user_id, context.bot)
    ref_count = await get_referral_count(user_id)

    if not in_group:
        await update.message.reply_text("❌ आप ग्रुप के सदस्य नहीं हैं। /start करके जॉइन करें।")
        return
    if ref_count < 2:
        await update.message.reply_text(f"❌ आपके पास {ref_count}/2 रेफरल हैं। 2 दोस्तों को बॉट भेजें।")
        return

    if not context.args:
        await update.message.reply_text("कृपया /fetch के साथ कुछ लिखें, जैसे /fetch /pan ABCDE1234F")
        return

    query = " ".join(context.args)
    await update.message.reply_text("⏳ @Randominsight69_bot से डिटेल ली जा रही है...")

    try:
        async with user_client:
            entity = await user_client.get_entity(TARGET_BOT)
            await user_client.send_message(entity, query)
            await asyncio.sleep(4)
            async for msg in user_client.iter_messages(entity, limit=1):
                raw_reply = msg.text or "कोई टेक्स्ट जवाब नहीं मिला।"
                break
            else:
                raw_reply = "कोई जवाब नहीं मिला।"
        cleaned = clean_reply(raw_reply)
        await update.message.reply_text(f"📄 **जवाब:**\n{cleaned}")
    except Exception as e:
        await update.message.reply_text(f"❌ त्रुटि: {str(e)}")

# ------------------- मेन -------------------
async def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("fetch", fetch))
    app.add_handler(CommandHandler("broadcast", broadcast))  # ओनर कमांड

    await user_client.start()
    print("✅ Telethon यूज़र क्लाइंट तैयार है (आपके अकाउंट से कनेक्ट)")
    print("🤖 बॉट चल रहा है...")

    await app.initialize()
    await app.start()
    await app.updater.start_polling()
    await asyncio.Event().wait()

if __name__ == "__main__":
    asyncio.run(main())
