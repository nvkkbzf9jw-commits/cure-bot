import json
import os
import random
import threading
from flask import Flask
import discord
from discord.ext import commands

OWNER_ID = 1576330256799891711
STATE_FILE = "state.json"

WORDS = [
    "سحاب", "مطر", "برق", "جبل", "بحر", "قمر", "نجم", "صحراء", "واحة", "رياح",
    "صقر", "فجر", "غروب", "شراع", "طريق", "مصباح", "كتاب", "قلم", "مفتاح", "درع",
    "سيف", "حصان", "ربيع", "شتاء", "صيف", "خريف", "وادي", "مينا", "لؤلؤ", "ياقوت",
    "نخيل", "تمر", "قهوة", "فنجان", "مجلس", "ساعة", "بوصلة", "خريطة", "جزيرة", "موج",
]

app = Flask(__name__)

@app.route("/")
def home():
    return "Cure bot is alive", 200

def run_keep_alive():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

def load_state():
    default = {
        "unlocked": False,
        "paused": False,
        "approved_users": [OWNER_ID],
        "blocked_users": [],
        "pending_approvals": {},
        "scores": {},
    }
    if not os.path.exists(STATE_FILE):
        return default
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        for k, v in default.items():
            data.setdefault(k, v)
        if OWNER_ID not in data["approved_users"]:
            data["approved_users"].append(OWNER_ID)
        return data
    except Exception:
        return default

def save_state(data):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

state = load_state()

intents = discord.Intents.default()
intents.message_content = True
intents.dm_messages = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)
active_rounds = {}  # channel_id -> {"word": str, "target_user": int | None}

def normalize_ar(text: str) -> str:
    replacements = {
        "أ": "ا", "إ": "ا", "آ": "ا",
        "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    diacritics = "ًٌٍَُِّْـ"
    for ch in diacritics:
        text = text.replace(ch, "")
    return " ".join(text.strip().split())

def is_owner(user_id: int) -> bool:
    return user_id == OWNER_ID

def extract_target_id(message: discord.Message, parts: list[str]):
    if message.mentions:
        return message.mentions[0].id
    for p in parts[1:]:
        digits = "".join(c for c in p if c.isdigit())
        if len(digits) >= 15:
            return int(digits)
    return None

async def handle_owner_dm(message: discord.Message):
    content = normalize_ar(message.content)
    parts = content.split()

    if content in ("موافق", "نعم", "ايه", "اي"):
        pending = state["pending_approvals"]
        if not pending:
            state["unlocked"] = True
            save_state(state)
            await message.channel.send("تم فتح النظام.")
            return
        last_uid_str = list(pending.keys())[-1]
        uid = int(last_uid_str)
        info = pending.pop(last_uid_str)
        if uid not in state["approved_users"]:
            state["approved_users"].append(uid)
        if uid in state["blocked_users"]:
            state["blocked_users"].remove(uid)
        state["unlocked"] = True
        save_state(state)
        await message.channel.send(f"تمت الموافقة على {uid}.")
        ch_id = info.get("channel_id")
        if ch_id:
            ch = bot.get_channel(ch_id)
            if ch:
                word = random.choice(WORDS)
                active_rounds[ch_id] = {"word": word, "target_user": uid}
                await ch.send(word)
        return

    if content in ("لا", "رفض"):
        pending = state["pending_approvals"]
        if pending:
            last_uid_str = list(pending.keys())[-1]
            uid = int(last_uid_str)
            pending.pop(last_uid_str)
            if uid not in state["blocked_users"]:
                state["blocked_users"].append(uid)
            save_state(state)
            await message.channel.send(f"تم رفض ومنع {uid}.")
        else:
            await message.channel.send("لا يوجد طلب معلق.")
        return

    if parts and parts[0] == "منع":
        uid = extract_target_id(message, parts)
        if not uid:
            await message.channel.send("اكتب: منع @شخص أو منع ID")
            return
        if uid == OWNER_ID:
            await message.channel.send("لا يمكن منع المالك.")
            return
        if uid not in state["blocked_users"]:
            state["blocked_users"].append(uid)
        if uid in state["approved_users"]:
            state["approved_users"].remove(uid)
        state["pending_approvals"].pop(str(uid), None)
        save_state(state)
        await message.channel.send(f"تم منع {uid}.")
        return

    if parts and parts[0] == "فتح":
        uid = extract_target_id(message, parts)
        if uid:
            if uid in state["blocked_users"]:
                state["blocked_users"].remove(uid)
            if uid not in state["approved_users"]:
                state["approved_users"].append(uid)
            state["paused"] = False
            state["unlocked"] = True
            save_state(state)
            await message.channel.send(f"تم فتح البوت للمستخدم {uid}.")
        else:
            state["paused"] = False
            state["unlocked"] = True
            save_state(state)
            await message.channel.send("تم فتح البوت.")
        return

    if parts and parts[0] == "ايقاف":
        state["paused"] = True
        active_rounds.clear()
        save_state(state)
        await message.channel.send("تم إيقاف البوت.")

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} ({bot.user.id})")

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    if isinstance(message.channel, discord.DMChannel):
        if is_owner(message.author.id):
            await handle_owner_dm(message)
        return

    raw = message.content.strip()
    norm = normalize_ar(raw)
    parts = norm.split()
    uid = message.author.id

    # أوامر المالك في السيرفر
    if is_owner(uid):
        if parts and parts[0] == "منع":
            target = extract_target_id(message, parts)
            if target and target != OWNER_ID:
                if target not in state["blocked_users"]:
                    state["blocked_users"].append(target)
                if target in state["approved_users"]:
                    state["approved_users"].remove(target)
                state["pending_approvals"].pop(str(target), None)
                save_state(state)
                await message.channel.send("تم المنع.")
            return

        if parts and parts[0] == "ايقاف":
            state["paused"] = True
            active_rounds.clear()
            save_state(state)
            await message.channel.send("تم الإيقاف.")
            return

        if parts and parts[0] == "فتح":
            target = extract_target_id(message, parts)
            if target:
                if target in state["blocked_users"]:
                    state["blocked_users"].remove(target)
                if target not in state["approved_users"]:
                    state["approved_users"].append(target)
            state["paused"] = False
            state["unlocked"] = True
            save_state(state)
            await message.channel.send("تم الفتح.")
            return

    # التحقق من المنع أو الإيقاف
    if uid in state["blocked_users"]:
        return

    if state["paused"] and not is_owner(uid):
        return

    # التحقق من إجابة الجولة الحالية (الكلمة فقط)
    round_info = active_rounds.get(message.channel.id)
    if round_info and normalize_ar(raw) == normalize_ar(round_info["word"]):
        active_rounds.pop(message.channel.id, None)
        scores = state["scores"]
        key = str(uid)
        scores[key] = scores.get(key, 0) + 1
        save_state(state)
        await message.channel.send(f"{message.author.mention} ({scores[key]})")
        return

    # أمر طش بدون بريفكس
    if norm == "طش" or norm.startswith("طش "):
        if not is_owner(uid) and uid not in state["approved_users"]:
            state["pending_approvals"][str(uid)] = {
                "name": str(message.author),
                "channel_id": message.channel.id,
            }
            save_state(state)
            try:
                owner = await bot.fetch_user(OWNER_ID)
                await owner.send(
                    f"طلب استخدام البوت\n"
                    f"الاسم: {message.author}\n"
                    f"الآيدي: {uid}\n"
                    f"رد بـ: موافق أو لا"
                )
            except Exception as e:
                print(f"DM error: {e}")
            return

        word = random.choice(WORDS)
        active_rounds[message.channel.id] = {"word": word, "target_user": uid}
        await message.channel.send(word)  # الكلمات فقط بدون أي نص إضافي
        return

    # أمر توب
    if norm == "توب":
        scores = state["scores"]
        if not scores:
            await message.channel.send("لا توجد نقاط.")
            return
        top = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:10]
        lines = [f"{i+1}. <@{u}> — {s}" for i, (u, s) in enumerate(top)]
        await message.channel.send("\n".join(lines))
        return

    # أمر شرح
    if norm == "شرح":
        await message.channel.send("طش | توب | منع | ايقاف | فتح")
        return

if __name__ == "__main__":
    threading.Thread(target=run_keep_alive, daemon=True).start()
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN is missing")
    bot.run(token)
