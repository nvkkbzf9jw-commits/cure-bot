import json
import os
import random
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
import discord
from discord.ext import commands

OWNER_ID = 1576330256799891711
SCORES_FILE = "scores.json"

WORD_BANK = [
    "نور", "سحاب", "بحر", "قلم", "ريح", "جبل", "ليل", "فجر", "سيف", "درع",
    "شمس", "قمر", "نجم", "برق", "رعد", "وادي", "سهل", "رمال", "صخر", "طريق",
    "سفر", "مرفا", "شراع", "موج", "غيم", "ظل", "فرح", "امل", "صبر", "حلم",
    "يقين", "عزم", "قوة", "سرعة", "دقة", "هدف", "فوز", "تحدي", "ميدان", "سباق",
    "كلمة", "حرف", "سطر", "صفحة", "كتاب", "دفتر", "رمز", "شفرة", "نظام", "محرك",
    "برج", "سوق", "بيت", "باب", "سقف", "جسر", "نهر", "عين", "غصن", "ثمر",
    "عطر", "عود", "بخور", "ذهب", "فضة", "ياقوت", "لولو", "عنبر", "مسك", "حرير",
    "صقر", "ذئب", "نمر", "اسد", "غزال", "حصان", "جمل", "حوت", "نسر", "بوم",
    "ربيع", "صيف", "خريف", "شتاء", "صباح", "مساء", "ساعة", "لحظة", "دقيقة", "يوم",
    "قلب", "عقل", "روح", "صوت", "صدى", "لحن", "وتر", "نغمة", "لون", "طيف",
]

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

bot_unlocked = False
approval_requested = False
blocked_users: set[int] = set()
active_games: dict[tuple[int, int], dict] = {}


class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"Cure bot is alive")

    def log_message(self, format, *args):
        return


def start_keep_alive() -> None:
    port = int(os.getenv("PORT", "8080"))
    server = HTTPServer(("0.0.0.0", port), KeepAliveHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()


def load_scores() -> dict:
    if not os.path.exists(SCORES_FILE):
        return {}
    try:
        with open(SCORES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_scores(data: dict) -> None:
    with open(SCORES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def normalize_answer(text: str) -> str:
    text = text.strip()
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    text = text.replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    text = re.sub(r"[،,]+", " ، ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_cmd_name(raw: str) -> str:
    cmd = raw.lstrip("!").strip()
    return cmd.replace("إيقاف", "ايقاف")


def parse_target_id(raw: str) -> int | None:
    match = re.search(r"\d{15,22}", raw)
    return int(match.group(0)) if match else None


def record_score(count: int, user_id: int, username: str, elapsed: float) -> int:
    scores = load_scores()
    key = str(count)
    entries = scores.get(key, [])
    rounded = round(elapsed, 3)

    entries.append({
        "user_id": user_id,
        "username": username,
        "time": rounded,
    })
    entries.sort(key=lambda x: x["time"])
    entries = entries[:10]
    scores[key] = entries
    save_scores(scores)

    for idx, item in enumerate(entries, start=1):
        if item["user_id"] == user_id and item["time"] == rounded:
            return idx
    return len(entries)


async def send_owner_approval_dm() -> None:
    global approval_requested
    if approval_requested or bot_unlocked:
        return
    try:
        owner = bot.get_user(OWNER_ID) or await bot.fetch_user(OWNER_ID)
        if owner:
            await owner.send(
                "🔒 بوت **كيور (Cure)** مقفول حاليًا بعد التشغيل.\n"
                "أرسل **موافق** هنا لتفعيل البوت والسماح بالأوامر."
            )
            approval_requested = True
    except Exception as e:
        print(f"تعذر إرسال رسالة التفعيل للمالك: {e}")


async def send_help(channel: discord.abc.Messageable) -> None:
    embed = discord.Embed(
        title="شرح بوت كيور (Cure)",
        color=discord.Color.blurple(),
        description=(
            "• **`طش [4-50]`**: يولّد كلمات عشوائية بدون تشكيل أو همزات مفصولة بـ ` ، ` لقياس سرعة الكتابة.\n"
            "• **`تك`**: يولّد 3 إلى 5 كلمات مع عدد تكرار مثل `**قوي(2)**` لقياس سرعة التكرار.\n"
            "• **`توب [4-50]`**: يعرض أسرع 10 لاعبين لعدد كلمات محدد.\n"
            "• **`شرح`**: يعرض هذا الشرح.\n\n"
            "**أوامر المالك (تعمل بـ `!` أو بدونها):**\n"
            "• `وقف` / `منع` / `ايقاف` `@user أو ID`\n"
            "• `سماح` / `فتح` `@user أو ID`\n"
            "• `قفل`"
        ),
    )
    await channel.send(embed=embed)


async def start_tash(channel: discord.abc.Messageable, author: discord.abc.User, count: int) -> None:
    if count < 4 or count > 50:
        await channel.send("⚠️ العدد يجب أن يكون بين **4** و **50**.")
        return

    words = [random.choice(WORD_BANK) for _ in range(count)]
    display = " ، ".join(f"**{w}**" for w in words)
    expected = " ".join(words)

    guild_channel_key = (getattr(channel, "id", 0), author.id)
    active_games[guild_channel_key] = {
        "mode": "tash",
        "count": count,
        "expected": expected,
        "start": time.perf_counter(),
    }

    await channel.send(f"🎯 {author.mention} اكتب بسرعة:\n{display}")


async def start_tak(channel: discord.abc.Messageable, author: discord.abc.User) -> None:
    count = random.randint(3, 5)
    items = []
    expected_parts = []

    for _ in range(count):
        word = random.choice(WORD_BANK)
        repeat = random.randint(2, 4)
        items.append(f"**{word}({repeat})**")
        expected_parts.extend([word] * repeat)

    display = " ، ".join(items)
    expected = " ".join(expected_parts)

    active_games[(getattr(channel, "id", 0), author.id)] = {
        "mode": "tak",
        "count": count,
        "expected": expected,
        "start": time.perf_counter(),
    }

    await channel.send(f"🔁 {author.mention} كرّر حسب العدد داخل القوس:\n{display}")


async def send_top(channel: discord.abc.Messageable, count: int) -> None:
    if count < 4 or count > 50:
        await channel.send("⚠️ العدد يجب أن يكون بين **4** و **50**.")
        return

    scores = load_scores().get(str(count), [])
    if not scores:
        await channel.send(f"لا توجد نتائج مسجلة لـ **{count}** كلمات بعد.")
        return

    lines = [
        f"**{i}.** {entry['username']} — **{entry['time']:.3f}s**"
        for i, entry in enumerate(scores[:10], start=1)
    ]
    embed = discord.Embed(
        title=f"🏆 أسرع 10 لاعبين — {count} كلمات",
        description="\n".join(lines),
        color=discord.Color.gold(),
    )
    await channel.send(embed=embed)


@bot.event
async def on_ready():
    print(f"تم تسجيل الدخول باسم {bot.user} ({bot.user.id})")
    await send_owner_approval_dm()


@bot.event
async def on_message(message: discord.Message):
    global bot_unlocked

    if message.author.bot:
        return

    content = message.content.strip()
    if not content:
        return

    # موافقة المالك في الخاص لتفعيل البوت
    if message.guild is None and message.author.id == OWNER_ID:
        if normalize_answer(content) == "موافق":
            bot_unlocked = True
            await message.channel.send("✅ تم تفعيل بوت **كيور** بنجاح.")
            return

    parts = content.split()
    cmd = normalize_cmd_name(parts[0])

    # أوامر الإدارة الخاصة بالمالك فقط
    if message.author.id == OWNER_ID:
        if cmd in ("وقف", "منع", "ايقاف") and len(parts) >= 2:
            target_id = parse_target_id(parts[1])
            if target_id:
                blocked_users.add(target_id)
                await message.channel.send(f"⛔ تم إيقاف المستخدم `{target_id}` عن استخدام البوت.")
            else:
                await message.channel.send("⚠️ حدد منشن أو ID صحيح.")
            return

        if cmd in ("سماح", "فتح") and len(parts) >= 2:
            target_id = parse_target_id(parts[1])
            if target_id:
                blocked_users.discard(target_id)
                await message.channel.send(f"✅ تم السماح للمستخدم `{target_id}` باستخدام البوت.")
            else:
                await message.channel.send("⚠️ حدد منشن أو ID صحيح.")
            return

        if cmd == "قفل":
            bot_unlocked = False
            await message.channel.send("🔒 تم قفل البوت.")
            return

    # التحقق من حالة التفعيل والحظر
    if not bot_unlocked:
        if cmd in ("طش", "تك", "توب", "شرح"):
            await send_owner_approval_dm()
        return

    if message.author.id in blocked_users:
        return

    # الأوامر بدون علامة !
    if cmd == "شرح" and len(parts) == 1:
        await send_help(message.channel)
        return

    if cmd == "طش":
        count = 10
        if len(parts) >= 2 and parts[1].isdigit():
            count = int(parts[1])
        await start_tash(message.channel, message.author, count)
        return

    if cmd == "تك" and len(parts) == 1:
        await start_tak(message.channel, message.author)
        return

    if cmd == "توب":
        count = 10
        if len(parts) >= 2 and parts[1].isdigit():
            count = int(parts[1])
        await send_top(message.channel, count)
        return

    # فحص إجابة لعبة جارية
    if message.guild is not None:
        key = (message.channel.id, message.author.id)
        game = active_games.get(key)
        if game:
            elapsed = time.perf_counter() - game["start"]
            expected_norm = normalize_answer(game["expected"])
            actual_norm = normalize_answer(content)

            if actual_norm == expected_norm:
                del active_games[key]
                if game["mode"] == "tash":
                    rank = record_score(game["count"], message.author.id, message.author.display_name, elapsed)
                    await message.reply(
                        f"⚡ ممتاز {message.author.mention}! الوقت: **{elapsed:.3f}s** | الترتيب في **{game['count']}**: **#{rank}**",
                        mention_author=False,
                    )
                else:
                    await message.reply(
                        f"⚡ ممتاز {message.author.mention}! أنهيت التكرار في **{elapsed:.3f}s**.",
                        mention_author=False,
                    )


def run_bot() -> None:
    start_keep_alive()
    token = os.getenv("DISCORD_TOKEN", "").strip()
    if not token:
        raise RuntimeError("المتغير البيئي DISCORD_TOKEN غير مضبوط.")

    while True:
        try:
            bot.run(token, reconnect=True)
        except Exception as e:
            print(f"انقطع الاتصال، إعادة المحاولة خلال 5 ثوانٍ: {e}")
            time.sleep(5)


if __name__ == "__main__":
    run_bot()
