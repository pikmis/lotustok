#!/usr/bin/env python3
"""The MargyT bot.

Two things: whose TikTok profile is this -- the name, the picture and the
badges -- and here is an icon I drew.

It talks to Telegram by long polling rather than a webhook, which needs no
certificate and no port open -- the bot asks Telegram for what happened and
Telegram answers when something has. On a box that is already serving badges
over plain http, that is one less thing to get wrong.

The token lives in `bot.txt` beside the database, written by hand, never here.

On looking up a TikTok account by its @name: there is no API for that, so the
profile page is read and the id taken out of the blob the page carries for its
own use. That works today and is nobody's promise -- when it stops, the bot
says it cannot find them rather than pretending.
"""

import html
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "vendor"))

import ai
import badges as service
import patcher
import tiktok

TOKEN_FILE = os.path.join(HERE, "bot.txt")

#: where the badge service answers, for the avatar it passes on. Set in the
#: environment (LOTUSTOK_SITE) by the service file; nothing is assumed here
SITE = os.environ.get("LOTUSTOK_SITE", "").rstrip("/")

#: who receives an icon somebody offers: a Telegram id, LOTUSTOK_OWNER
OWNER = int(os.environ.get("LOTUSTOK_OWNER") or 0)

API = "https://api.telegram.org/bot%s/%s"

#: the LotusTok forum: join notices in General are taken down, and each newcomer
#: is greeted in the welcome topic
FORUM = -1004457074564
WELCOME_TOPIC = 387
FAQ = "https://t.me/LotusTokFAQ"
DOWNLOAD_POST = "https://t.me/LotusTok/36"
DOWNLOAD_FALLBACK = "https://tok.lotustok.bond/updates/version.json"

#: the name the assistant answers to, with an @ in front of it
BOT_NAME = "lotustokapp"

BROWSER = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
           " (KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def token():
    with open(TOKEN_FILE, encoding="utf-8") as handle:
        return handle.read().strip()


# ---------------------------------------------------------------- the store

def prepare():
    service.prepare()
    db = service.connect()
    db.execute("CREATE TABLE IF NOT EXISTS bot_badge_emoji ("
               "badge TEXT PRIMARY KEY, image_hash TEXT NOT NULL, emoji_id TEXT NOT NULL)")
    db.commit()
    db.close()


EMOJI_LOCK = threading.Lock()
EMOJI_SET = "lotustok_badges_%s_by_%s" % (OWNER, BOT_NAME)


def emoji_image(raw):
    """Fit a badge image onto a transparent 100x100 custom emoji canvas."""
    from PIL import Image, ImageOps
    with Image.open(io.BytesIO(raw)) as source:
        source.seek(0)
        image = source.convert("RGBA")
    image = ImageOps.contain(image, (100, 100), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    canvas.alpha_composite(image, ((100 - image.width) // 2, (100 - image.height) // 2))
    output = io.BytesIO()
    canvas.save(output, format="PNG", optimize=True)
    return output.getvalue()


def emoji_set():
    answer = call("getStickerSet", name=EMOJI_SET)
    return answer.get("result") if answer.get("ok") else None


def ensure_badge_emoji(badge_id, image_name):
    """Upload one changed badge to the bot's emoji set and remember its ID."""
    if not OWNER or not image_name or os.path.basename(image_name) != image_name:
        return ""
    path = os.path.join(HERE, "icons", image_name.split("?", 1)[0])
    if not os.path.isfile(path) or os.path.getsize(path) > 5 * 1024 * 1024:
        return ""
    with open(path, "rb") as handle:
        raw = handle.read()
    digest = hashlib.sha256(raw).hexdigest()
    db = service.connect()
    try:
        row = db.execute("SELECT image_hash, emoji_id FROM bot_badge_emoji WHERE badge = ?",
                         (badge_id,)).fetchone()
        if row and row[0] == digest:
            return row[1]
        shared = db.execute("SELECT emoji_id FROM bot_badge_emoji WHERE image_hash = ? LIMIT 1",
                            (digest,)).fetchone()
        if shared:
            db.execute("INSERT INTO bot_badge_emoji (badge, image_hash, emoji_id) VALUES (?, ?, ?)"
                       " ON CONFLICT(badge) DO UPDATE SET image_hash=excluded.image_hash,"
                       " emoji_id=excluded.emoji_id", (badge_id, digest, shared[0]))
            db.commit()
            return shared[0]
    finally:
        db.close()
    try:
        png = emoji_image(raw)
    except Exception as trouble:
        print("emoji image %s: %s" % (badge_id, trouble), flush=True)
        return ""
    uploaded = upload("uploadStickerFile", "sticker", badge_id + ".png", png,
                      user_id=str(OWNER), sticker_format="static")
    file_id = (uploaded.get("result") or {}).get("file_id")
    if not file_id:
        return ""
    sticker = {"sticker": file_id, "format": "static", "emoji_list": ["🌸"]}
    before = emoji_set()
    if before:
        added = call("addStickerToSet", user_id=OWNER, name=EMOJI_SET, sticker=sticker)
    else:
        added = call("createNewStickerSet", user_id=OWNER, name=EMOJI_SET,
                     title="LotusTok · значки", stickers=[sticker], sticker_type="custom_emoji")
    if not added.get("ok"):
        return ""
    after = emoji_set()
    if not after:
        return ""
    existing = {item.get("custom_emoji_id") for item in (before or {}).get("stickers", [])}
    fresh = [item.get("custom_emoji_id") for item in after.get("stickers", [])
             if item.get("custom_emoji_id") and item.get("custom_emoji_id") not in existing]
    if not fresh:
        print("emoji %s: new sticker ID not found" % badge_id, flush=True)
        return ""
    emoji_id = fresh[-1]
    db = service.connect()
    try:
        db.execute("INSERT INTO bot_badge_emoji (badge, image_hash, emoji_id) VALUES (?, ?, ?)"
                   " ON CONFLICT(badge) DO UPDATE SET image_hash=excluded.image_hash,"
                   " emoji_id=excluded.emoji_id", (badge_id, digest, emoji_id))
        db.commit()
    finally:
        db.close()
    return emoji_id


def sync_badge_emojis():
    with EMOJI_LOCK:
        db = service.connect()
        try:
            rows = db.execute("SELECT id, image FROM badge WHERE image <> '' ORDER BY id").fetchall()
        finally:
            db.close()
        for badge_id, image_name in rows:
            try:
                ensure_badge_emoji(badge_id, image_name)
            except Exception as trouble:
                print("emoji sync %s: %s" % (badge_id, trouble), flush=True)


def emoji_worker():
    while True:
        sync_badge_emojis()
        time.sleep(60)


def badges_of(uid):
    """Which badges an account wears, in its own order.

    Only the ones it shows. Somebody who turned a badge off turned it off for
    everybody, and answering here with the full list, helpfully marked
    "скрыт", handed it back out again.
    """
    db = service.connect()
    rows = db.execute(
        "SELECT b.id, b.text_ru, b.text FROM held h"
        " JOIN badge b ON b.id = h.badge WHERE h.uid = ? AND h.shown = 1"
        " ORDER BY h.place, h.badge", (uid,)).fetchall()
    db.close()
    return [{"id": r[0], "text": r[1] or r[2] or r[0]} for r in rows]


# ------------------------------------------------------------ looking up

def account(which, patience=20):
    """An account from an id or an @name, as far as anything can tell.

    An id is taken as it is: TikTok will not confirm one and nothing here
    needs it to. A name is looked up on the profile page, which is the only
    way there is.
    """
    which = which.strip().lstrip("@")
    if which.isdigit() and 6 <= len(which) <= 24:
        return {"uid": which, "username": "", "nickname": "", "avatar": ""}
    return by_name(which, patience)


#: names looked up lately -- name -> (when, profile or None)
SEEN = {}
KEEPS = 300
FORGETS = 60

#: as many names as are worth keeping at once
MANY = 2000


def keep(name, who):
    """Remember a lookup, and throw out what has gone stale.

    An inline search asks on every key pressed, so this fills with half-typed
    names; nothing here ever emptied it.
    """
    now = time.time()
    SEEN[name] = (now, who)
    if len(SEEN) > MANY:
        for older in [key for key, (when, found) in SEEN.items()
                      if now - when > (KEEPS if found else FORGETS)]:
            SEEN.pop(older, None)
    while len(SEEN) > MANY:
        SEEN.pop(next(iter(SEEN)), None)


def remembered(name):
    found = SEEN.get(name.lower())
    if not found:
        return False, None
    when, who = found
    if time.time() - when > (KEEPS if who else FORGETS):
        return False, None
    return True, who


def by_name(name, patience=20):
    """The account behind an @name, read off its profile page.

    Answers are kept for a few minutes because a name is asked for far more
    often than it changes: an inline search asks again on every key pressed,
    and reading the page every time is what made the bot stop answering
    anything at all.
    """
    if not tiktok.named(name):
        return None
    known, who = remembered(name)
    if known:
        return who

    try:
        request = urllib.request.Request(
            "https://www.tiktok.com/@" + urllib.parse.quote(name),
            headers={"User-Agent": BROWSER, "Accept-Language": "en"})
        with urllib.request.urlopen(request, timeout=patience) as answer:
            page = answer.read(900000).decode("utf-8", "replace")
    except Exception:
        return None

    who = read_profile(page, name)
    keep(name.lower(), who)
    return who


def read_profile(page, name):
    """What the page says about an account.

    The page carries a blob of json for its own use, and everything a
    profile shows is in it: the name, the picture, the words under it, how
    many follow and how much was liked. It is read as json while the blob
    is where it has always been, and by pattern when it is not -- an id
    alone is worth more than nothing, and guessing the rest is not.
    """
    found = re.search(r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"'
                      r' type="application/json">(.*?)</script>', page, re.S)
    if found:
        try:
            info = (json.loads(found.group(1))["__DEFAULT_SCOPE__"]
                    ["webapp.user-detail"]["userInfo"])
            user = info.get("user") or {}
            counts = info.get("stats") or info.get("statsV2") or {}
            if user.get("id"):
                return {
                    "uid": str(user["id"]),
                    "username": user.get("uniqueId") or name,
                    "nickname": user.get("nickname") or "",
                    "avatar": (user.get("avatarMedium")
                               or user.get("avatarThumb") or ""),
                    "about": (user.get("signature") or "").strip(),
                    "verified": bool(user.get("verified")),
                    "private": bool(user.get("privateAccount")),
                    "followers": counts.get("followerCount"),
                    "likes": counts.get("heartCount") or counts.get("heart"),
                    "videos": counts.get("videoCount"),
                }
        except Exception:
            pass

    found = (re.search(r'"user":\{"id":"(\d+)"', page)
             or re.search(r'"id":"(\d{6,24})","shortId"', page))
    if not found:
        return None
    return {
        "uid": found.group(1),
        "username": name,
        "nickname": one(page, r'"nickname":"(.*?)"'),
        "avatar": one(page, r'"avatarMedium":"(.*?)"').replace("\\u002F", "/"),
    }


def one(page, pattern):
    found = re.search(pattern, page)
    if not found:
        return ""
    try:
        return json.loads('"%s"' % found.group(1))
    except Exception:
        return found.group(1)


# ------------------------------------------------------------ what is said

def badge_lines(uid):
    worn = badges_of(uid)
    if not worn:
        return "Значков нет."
    out = []
    for badge in worn:
        out.append("• %s" % html.escape(badge["text"]))
    return "\n".join(out)


#: as much as a caption will hold
CAPTION = 1024

#: as much of somebody's own words as is worth repeating
ROOMY = 300


def heap(count):
    """A number with room to breathe, so it can be read at a glance."""
    try:
        return "{:,}".format(int(count)).replace(",", "\u2009")
    except (TypeError, ValueError):
        return ""


def profile_card(who):
    named = who.get("nickname") or who.get("username") or ""
    head = ("<b>%s</b>" % html.escape(named) if named
            else "<code>%s</code>" % html.escape(who["uid"]))
    if who.get("verified"):
        head += " ✔"

    under = []
    if who.get("username"):
        under.append("@%s" % html.escape(who["username"]))
    if named:
        under.append("<code>%s</code>" % html.escape(who["uid"]))
    if who.get("private"):
        under.append("закрытый")

    counted = []
    for number, word in ((who.get("followers"), "подписчиков"),
                         (who.get("likes"), "лайков"),
                         (who.get("videos"), "видео")):
        shown = heap(number)
        if shown:
            counted.append("%s %s" % (shown, word))

    about = (who.get("about") or "").strip()
    if len(about) > ROOMY:
        about = about[:ROOMY].rstrip() + "…"

    lines = ["◉ " + head]
    if under:
        lines.append(" · ".join(under))
    if counted:
        lines += ["", "<b>Статистика</b>", " · ".join(counted)]
    if about:
        lines += ["", "<b>О себе</b>", html.escape(about)]
    lines += ["", "<b>Значки</b>", badge_lines(who["uid"])]

    # a caption is refused past its length, and cutting mid-tag would be
    # refused for worse reasons, so whole lines go instead
    while len("\n".join(lines)) > CAPTION and len(lines) > 2:
        lines.pop()
        lines[-1] = "…"
    return "\n".join(lines)


def rich_profile(who, avatar_id=""):
    """Native Telegram card with a compact statistics table and optional photo."""
    pieces = []
    if avatar_id:
        pieces.append('<img src="tg://photo?id=avatar"/>')
    details = []
    if who.get("username"):
        details.append("@" + html.escape(who["username"]))
    if who.get("verified"):
        details.append("✓")
    details.append("ID <code>%s</code>" % html.escape(who["uid"]))
    if who.get("private"):
        details.append("закрытый профиль")
    pieces.append("<p>%s</p>" % " · ".join(details))
    stats = [("Подписчики", who.get("followers")),
             ("Лайки", who.get("likes")),
             ("Видео", who.get("videos"))]
    rows = ["<tr><td>%s</td><td align=\"right\"><b>%s</b></td></tr>" %
            (label, html.escape(heap(value))) for label, value in stats if heap(value)]
    if rows:
        pieces.append("<table bordered compact>%s</table>" % "".join(rows))
    about = (who.get("about") or "").strip()
    if about:
        pieces.append("<details><summary>О себе</summary><p>%s</p></details>" %
                      html.escape(about[:ROOMY]))
    worn = badges_of(who["uid"])
    if worn:
        pieces.append("<p><b>Значки</b></p><ul>%s</ul>" % "".join(
            "<li>%s</li>" % html.escape(badge["text"]) for badge in worn))
    else:
        pieces.append("<p><b>Значки</b> · пока нет</p>")
    if who.get("username"):
        url = "https://www.tiktok.com/@" + urllib.parse.quote(who["username"])
        pieces.append('<tg-button-row><tg-button type="url" url="%s">%s Открыть TikTok</tg-button></tg-button-row>' %
                      (html.escape(url, quote=True), premium("links")))
    rich = {"html": "".join(pieces)}
    if avatar_id:
        rich["media"] = [{"id": "avatar", "media": {"type": "photo", "media": avatar_id}}]
    return rich


# ------------------------------------------------------------- the talking

def why(trouble):
    """What Telegram actually objected to.

    A refusal arrives as a 400 with the reason in the body, and reading only
    the status line turns every different mistake into the same "Bad Request"
    -- which is how a broken picture looked like a broken message for an hour.
    """
    body = getattr(trouble, "read", None)
    if body:
        try:
            said = json.loads(body().decode("utf-8", "replace"))
            return said.get("description") or said
        except Exception:
            pass
    return trouble


#: what the update being handled came from, for the answer to go back to
CURRENT = threading.local()


def here(chat):
    """The fields an answer needs to land where the question was asked.

    In a group that keeps topics every message belongs to one, and an answer
    without a topic goes to General -- which can be closed, and then it is
    refused outright rather than landing somewhere odd. Only the chat the
    question came from gets this; a forward to the owner must not.
    """
    topic = getattr(CURRENT, "topic", None)
    if topic and chat == getattr(CURRENT, "chat", None):
        return {"message_thread_id": topic}
    return {}


def call(what, **fields):
    data = json.dumps(fields).encode("utf-8")
    request = urllib.request.Request(
        API % (token(), what), data=data,
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=70) as answer:
            return json.loads(answer.read().decode("utf-8"))
    except Exception as trouble:
        if what != "getUpdates":
            print("%s: %s" % (what, why(trouble)), flush=True)
        return {}


def upload(what, field, name, blob, **fields):
    """A method call carrying a file, as multipart -- the only way to hand
    Telegram bytes rather than an address it has to fetch itself."""
    line = "----margyt%d" % time.time_ns()
    body = bytearray()
    for key, value in fields.items():
        body += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
                 % (line, key, value)).encode("utf-8")
    body += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\n"
             "Content-Type: application/octet-stream\r\n\r\n" % (line, field, name)).encode("utf-8")
    body += blob + ("\r\n--%s--\r\n" % line).encode("utf-8")

    request = urllib.request.Request(
        API % (token(), what), data=bytes(body),
        headers={"Content-Type": "multipart/form-data; boundary=" + line})
    try:
        with urllib.request.urlopen(request, timeout=90) as answer:
            return json.loads(answer.read().decode("utf-8"))
    except Exception as trouble:
        print("%s: %s" % (what, why(trouble)), flush=True)
        return {}


def picture(url):
    """The avatar itself, fetched here.

    Handing Telegram the address does not work -- it comes back with "failed
    to get HTTP URL content", because the CDN does not serve whoever Telegram
    is. Reading it the way the profile page was read does work, so the bytes
    go up with the message instead of an address.
    """
    if not url.startswith("http"):
        return None
    try:
        request = urllib.request.Request(url, headers={
            "User-Agent": BROWSER, "Referer": "https://www.tiktok.com/",
            "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
        with urllib.request.urlopen(request, timeout=25) as answer:
            if not (answer.headers.get("Content-Type") or "").startswith("image/"):
                return None
            blob = answer.read(4 * 1024 * 1024)
    except Exception:
        return None
    return blob or None


def say(chat, text, reply=None):
    """Use native rich messages for the bot's text responses."""
    body = "<p>" + text.replace("\n\n", "</p><p>").replace("\n", "<br>") + "</p>"
    return call("sendRichMessage", chat_id=chat, rich_message={"html": body},
                **here(chat), **({"reply_parameters": {"message_id": reply}} if reply else {}))


MENU_EMOJI = {
    "brand": "5386685177336473885",
    "download": "5379887743050492448",
    "profile": "5380105038330896250",
    "verify": "5379827463184500286",
    "faq": "5379870954023332771",
    "links": "5379887743050492448",
    "back": "5380005459514145857",
}
MENU_FALLBACK = {"brand": "🌸", "download": "📦", "profile": "👤",
                 "verify": "✅", "faq": "❓", "links": "🔗", "back": "⬅️"}


def premium(name):
    return '<tg-emoji emoji-id="%s">%s</tg-emoji>' % (MENU_EMOJI[name], MENU_FALLBACK[name])


def button(text, action, emoji=None):
    label = (premium(emoji) + " " if emoji else "") + text
    return '<tg-button type="callback_data" data="menu:%s">%s</tg-button>' % (action, label)


def back_button():
    return '<tg-button-row>%s</tg-button-row>' % button("Назад", "home", "back")


def release():
    """Read the published release, without holding up /start if the site is down."""
    url = (SITE + "/updates/version.json") if SITE else DOWNLOAD_FALLBACK
    try:
        with urllib.request.urlopen(url, timeout=3) as answer:
            modified = answer.headers.get("Last-Modified")
            data = json.load(answer)
        updated = (parsedate_to_datetime(modified)
                   .astimezone(timezone(timedelta(hours=5)))
                   .strftime("%d.%m.%Y · %H:%M ЕКБ")) if modified else "—"
        return str(data.get("version") or "актуальная"), DOWNLOAD_POST, updated
    except Exception:
        pass
    return "актуальная", DOWNLOAD_POST, "—"


def menu(page="home"):
    version, download, updated = release() if page in ("home", "links") else (None, None, None)
    if page == "home":
        return ("<h3>%s LotusTok</h3>"
                "<p>Твой TikTok с новыми возможностями и значками.</p>"
                "<table bordered compact>"
                "<tr><td>Версия</td><td><b>%s</b></td></tr>"
                "<tr><td>Обновлено</td><td>%s</td></tr>"
                "</table>"
                "<tg-button-row><tg-button type=\"url\" style=\"primary\" url=\"%s\">"
                "%s Скачать %s</tg-button></tg-button-row>"
                "<tg-button-row>%s%s</tg-button-row>"
                "<tg-button-row>%s%s</tg-button-row>" % (
                    premium("brand"), html.escape(version), html.escape(updated),
                    html.escape(download, quote=True), premium("download"), html.escape(version),
                    button("Профиль", "profile", "profile"), button("Верификация", "verify", "verify"),
                    button("FAQ", "faq", "faq"), button("Ссылки", "links", "links")))
    elif page == "profile":
        body = ("<p>Пришли ник или числовой TikTok ID следующим сообщением. "
                "Покажу аватар, статистику и видимые значки.</p>"
                "<p>В любом чате работает поиск: <code>@lotustokapp ник</code>.</p>")
    elif page == "verify":
        body = ("<p>Открой «Подтвердить аккаунт» в LotusTok, скопируй код "
                "и пришли его следующим сообщением: <code>XXXX-XXXX</code>.</p>"
                "<p>Код отправляй только в личный чат с ботом.</p>")
    elif page == "faq":
        body = ("<p>Ответы на частые вопросы собраны в FAQ LotusTok.</p>"
                '<tg-button-row><tg-button type="url" url="%s">%s Открыть FAQ</tg-button></tg-button-row>'
                % (html.escape(FAQ, quote=True), premium("faq")))
    else:
        body = ("<p>Всё главное о LotusTok в одном месте.</p>"
                '<tg-button-row><tg-button type="url" style="primary" url="%s">%s Скачать %s</tg-button></tg-button-row>'
                '<tg-button-row><tg-button type="url" url="%s">%s FAQ</tg-button>'
                '<tg-button type="url" url="https://t.me/LotusTok">Сообщество</tg-button></tg-button-row>'
                % (html.escape(download, quote=True), premium("download"), html.escape(version),
                   html.escape(FAQ, quote=True), premium("faq")))
    titles = {"profile": premium("profile") + " Профиль TikTok",
              "verify": premium("verify") + " Подтверждение аккаунта",
              "faq": premium("faq") + " Помощь",
              "links": premium("links") + " Ссылки LotusTok"}
    return "<h3>%s</h3>%s%s" % (titles[page], body, back_button())


def show_menu(chat, page="home", message_id=None):
    rich = {"html": menu(page)}
    if message_id:
        return call("editMessageText", chat_id=chat, message_id=message_id,
                    rich_message=rich)
    return call("sendRichMessage", chat_id=chat, rich_message=rich, **here(chat))


# A menu selection lets a private chat accept the next plain text input.
MENU_INTENT = {}
MENU_INTENT_SECONDS = 600


def menu_intent(chat, user):
    value = MENU_INTENT.get((chat, user))
    if value and time.time() - value[1] < MENU_INTENT_SECONDS:
        return value[0]
    MENU_INTENT.pop((chat, user), None)
    return None


def menu_callback(query):
    data = query.get("data") or ""
    if not data.startswith("menu:"):
        return
    call("answerCallbackQuery", callback_query_id=query["id"])
    page = data[5:]
    if page not in {"home", "profile", "verify", "faq", "links"}:
        return
    message = query.get("message") or {}
    chat = (message.get("chat") or {}).get("id")
    if chat and message.get("message_id"):
        result = show_menu(chat, page, message["message_id"])
        if result.get("ok") and (message.get("chat") or {}).get("type") == "private":
            user = (query.get("from") or {}).get("id")
            if user:
                if page in {"profile", "verify"}:
                    MENU_INTENT[(chat, user)] = (page, time.time())
                else:
                    MENU_INTENT.pop((chat, user), None)


# The admin surface is private and checks the sender on every update.
ADMIN_INPUT = {}
ADMIN_INPUT_SECONDS = 600
ADMIN_BADGE_PAGE = 10


def admin_allowed(chat, user, chat_type):
    return bool(OWNER and user == OWNER and chat_type == "private" and chat == OWNER)


def admin_emoji(emoji_id):
    return '<tg-emoji emoji-id="%s">🌸</tg-emoji> ' % emoji_id if emoji_id else ""


def admin_button(label, action, style="", emoji_id=""):
    styled = ' style="%s"' % style if style else ""
    return '<tg-button type="callback_data"%s data="admin:%s">%s%s</tg-button>' % (
        styled, html.escape(action, quote=True), admin_emoji(emoji_id), html.escape(label))


def admin_row(*buttons):
    return "<tg-button-row>%s</tg-button-row>" % "".join(buttons)


def admin_home():
    web = ('<tg-button-row><tg-button type="url" url="%s">Открыть веб-панель</tg-button></tg-button-row>'
           % html.escape(SITE + "/admin", quote=True)) if SITE else ""
    return ("<h3>⚙️ LotusTok · админ</h3>"
            "<p>Быстрые действия с аккаунтами и значками.</p>"
            + admin_row(admin_button("🔎 Найти аккаунт", "lookup"))
            + admin_row(admin_button("⚠️ Последние сбои", "crashes")) + web)


def admin_render(chat, body, message_id=None):
    fields = {"chat_id": chat, "rich_message": {"html": body}}
    if message_id:
        return call("editMessageText", message_id=message_id, **fields)
    return call("sendRichMessage", **fields)


def admin_badge_rows(uid):
    db = service.connect()
    db.execute("CREATE TABLE IF NOT EXISTS bot_badge_emoji ("
               "badge TEXT PRIMARY KEY, image_hash TEXT NOT NULL, emoji_id TEXT NOT NULL)")
    rows = db.execute(
        "SELECT b.id, COALESCE(NULLIF(b.title_ru,''), NULLIF(b.title,''), b.id),"
        " CASE WHEN h.uid IS NULL THEN 0 ELSE 1 END, COALESCE(e.emoji_id, '')"
        " FROM badge b LEFT JOIN held h ON h.badge = b.id AND h.uid = ?"
        " LEFT JOIN bot_badge_emoji e ON e.badge = b.id"
        " ORDER BY b.id", (uid,)).fetchall()
    db.commit()
    db.close()
    return rows


def admin_account(uid, name=""):
    rows = admin_badge_rows(uid)
    held = [admin_emoji(row[3]) + html.escape(row[1]) for row in rows if row[2]]
    label = ("<p>%s</p>" % html.escape(name)) if name else ""
    return ("<h3>🔎 Аккаунт</h3><p>ID <code>%s</code></p>%s"
            "<p><b>Значки:</b> %s</p>%s%s%s" % (
                html.escape(uid), label, ", ".join(held) if held else "нет",
                admin_row(admin_button("➕ Выдать значок", "grant:%s:0" % uid)),
                admin_row(admin_button("➖ Снять значок", "take:%s:0" % uid)) if held else "",
                admin_row(admin_button("← Админка", "home"))))


def admin_badges(uid, mode, offset=0):
    rows = admin_badge_rows(uid)
    options = [row for row in rows if (not row[2] if mode == "g" else row[2])
               and re.fullmatch(r"[A-Za-z0-9_-]{1,20}", row[0])]
    offset = max(0, min(offset, max(0, len(options) - 1)))
    heading = "Выдать" if mode == "g" else "Снять"
    body = "<h3>%s значок</h3><p>ID <code>%s</code></p>" % (heading, html.escape(uid))
    for badge_id, title, _held, emoji_id in options[offset:offset + ADMIN_BADGE_PAGE]:
        body += admin_row(admin_button(title[:36], "confirm:%s:%s:%s" % (mode, uid, badge_id),
                                       emoji_id=emoji_id))
    if not options:
        body += "<p>Подходящих значков нет.</p>"
    nav = []
    if offset:
        nav.append(admin_button("← Раньше", "%s:%s:%d" % ("grant" if mode == "g" else "take", uid,
                                                          max(0, offset - ADMIN_BADGE_PAGE))))
    if offset + ADMIN_BADGE_PAGE < len(options):
        nav.append(admin_button("Дальше →", "%s:%s:%d" % ("grant" if mode == "g" else "take", uid,
                                                          offset + ADMIN_BADGE_PAGE)))
    if nav:
        body += admin_row(*nav)
    return body + admin_row(admin_button("← Аккаунт", "account:%s" % uid))


def admin_confirm(uid, badge_id, mode):
    db = service.connect()
    db.execute("CREATE TABLE IF NOT EXISTS bot_badge_emoji ("
               "badge TEXT PRIMARY KEY, image_hash TEXT NOT NULL, emoji_id TEXT NOT NULL)")
    row = db.execute("SELECT COALESCE(NULLIF(b.title_ru,''), NULLIF(b.title,''), b.id),"
                     " COALESCE(e.emoji_id, '') FROM badge b"
                     " LEFT JOIN bot_badge_emoji e ON e.badge = b.id"
                     " WHERE b.id = ?", (badge_id,)).fetchone()
    db.close()
    if not row:
        return "<p>Значок не найден.</p>" + admin_row(admin_button("← Админка", "home"))
    verb = "выдать" if mode == "g" else "снять"
    return ("<h3>Подтвердить действие</h3><p>%s <b>%s</b> для ID <code>%s</code>?</p>%s%s" % (
        verb.capitalize(), admin_emoji(row[1]) + html.escape(row[0]), html.escape(uid),
        admin_row(admin_button("Подтвердить", "do:%s:%s:%s" % (mode, uid, badge_id), "primary")),
        admin_row(admin_button("Отмена", "account:%s" % uid))))


def admin_apply(uid, badge_id, mode):
    db = service.connect()
    try:
        if not db.execute("SELECT 1 FROM badge WHERE id = ?", (badge_id,)).fetchone():
            return "Значок уже удалён."
        before = db.total_changes
        if mode == "g":
            db.execute("INSERT OR IGNORE INTO held (uid, badge, given_at) VALUES (?, ?, ?)",
                       (uid, badge_id, int(time.time())))
        else:
            db.execute("DELETE FROM held WHERE uid = ? AND badge = ?", (uid, badge_id))
        changed = db.total_changes > before
        if changed:
            db.execute("CREATE TABLE IF NOT EXISTS bot_admin_audit ("
                       "at INTEGER NOT NULL, actor INTEGER NOT NULL, action TEXT NOT NULL,"
                       "uid TEXT NOT NULL, badge TEXT NOT NULL)")
            db.execute("INSERT INTO bot_admin_audit VALUES (?, ?, ?, ?, ?)",
                       (int(time.time()), OWNER, "grant" if mode == "g" else "take", uid, badge_id))
        db.commit()
        return ("Значок выдан." if mode == "g" else "Значок снят.") if changed else "Изменений нет."
    finally:
        db.close()


def admin_crashes():
    reports = service.crashes(5)
    body = "<h3>⚠️ Последние сбои</h3>"
    if not reports:
        body += "<p>Отчётов пока нет.</p>"
    for report in reports:
        when = datetime.fromtimestamp(report["at"], timezone(timedelta(hours=5))).strftime("%d.%m %H:%M")
        summary = "#%s · %s ЕКБ · %s" % (report["id"], when, report["mod"] or "?")
        detail = (report["what"] or "?") + "\n" + (report["body"] or "")[:500]
        body += "<details><summary>%s</summary><pre>%s</pre></details>" % (
            html.escape(summary), html.escape(detail))
    return body + admin_row(admin_button("← Админка", "home"))


def admin_callback(query):
    data = query.get("data") or ""
    if not data.startswith("admin:"):
        return False
    message = query.get("message") or {}
    chat_info = message.get("chat") or {}
    chat = chat_info.get("id")
    user = (query.get("from") or {}).get("id")
    if not admin_allowed(chat, user, chat_info.get("type")):
        call("answerCallbackQuery", callback_query_id=query["id"], text="Недоступно")
        return True
    call("answerCallbackQuery", callback_query_id=query["id"])
    parts = data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    body = None
    if action == "home":
        ADMIN_INPUT.pop((chat, user), None)
        body = admin_home()
    elif action == "lookup":
        ADMIN_INPUT[(chat, user)] = ("lookup", time.time())
        body = "<h3>🔎 Найти аккаунт</h3><p>Пришли TikTok ID или ник следующим сообщением.</p>" + admin_row(admin_button("← Админка", "home"))
    elif action == "crashes":
        body = admin_crashes()
    elif action == "account" and len(parts) == 3 and re.fullmatch(r"\d{6,24}", parts[2]):
        body = admin_account(parts[2])
    elif action in ("grant", "take") and len(parts) == 4 and re.fullmatch(r"\d{6,24}", parts[2]) and parts[3].isdigit():
        body = admin_badges(parts[2], "g" if action == "grant" else "t", min(int(parts[3]), 1000))
    elif action in ("confirm", "do") and len(parts) == 5:
        _prefix, _action, mode, uid, badge_id = parts
        if mode in ("g", "t") and re.fullmatch(r"\d{6,24}", uid) and re.fullmatch(r"[A-Za-z0-9_-]{1,20}", badge_id):
            if action == "confirm":
                body = admin_confirm(uid, badge_id, mode)
            else:
                outcome = admin_apply(uid, badge_id, mode)
                body = "<p>%s</p>%s" % (html.escape(outcome), admin_account(uid))
    if body and message.get("message_id"):
        admin_render(chat, body, message["message_id"])
    return True


def init_crash_cursor():
    """Start at the newest existing report on first setup, avoiding old alerts."""
    if not OWNER:
        return
    db = service.connect()
    try:
        db.execute("CREATE TABLE IF NOT EXISTS bot_admin_state (key TEXT PRIMARY KEY, value INTEGER NOT NULL)")
        row = db.execute("SELECT value FROM bot_admin_state WHERE key = 'last_crash'").fetchone()
        if row is None:
            newest = db.execute("SELECT COALESCE(MAX(id), 0) FROM crash").fetchone()[0]
            db.execute("INSERT INTO bot_admin_state VALUES ('last_crash', ?)", (newest,))
        db.commit()
    finally:
        db.close()


def notify_crashes():
    if not OWNER:
        return
    db = service.connect()
    try:
        row = db.execute("SELECT value FROM bot_admin_state WHERE key = 'last_crash'").fetchone()
        if row is None:
            return
        reports = db.execute("SELECT id, at, mod, what FROM crash WHERE id > ?"
                             " ORDER BY id LIMIT 10", (row[0],)).fetchall()
        for crash_id, at, mod, what in reports:
            when = datetime.fromtimestamp(at, timezone(timedelta(hours=5))).strftime("%d.%m %H:%M")
            text = ("⚠️ <b>Новый отчёт о сбое #%d</b>\n\n%s ЕКБ · %s\n%s" % (
                crash_id, when, html.escape(mod or "?"), html.escape((what or "?")[:250])))
            if not say(OWNER, text).get("ok"):
                break
            db.execute("UPDATE bot_admin_state SET value = ? WHERE key = 'last_crash'", (crash_id,))
            db.commit()
    finally:
        db.close()


def show(chat, who, reply=None):
    avatar_url = who.get("avatar") or ""
    cached = service.face_told(avatar_url) if avatar_url else ""
    fields = {"chat_id": chat, "rich_message": rich_profile(who, cached), **here(chat)}
    if reply:
        fields["reply_parameters"] = {"message_id": reply}
    if cached:
        answer = call("sendRichMessage", **fields)
    else:
        blob = picture(avatar_url)
        if blob:
            fields["rich_message"] = rich_profile(who, "attach://avatar")
            answer = upload("sendRichMessage", "avatar", "avatar.jpg", blob,
                            **{key: json.dumps(value, ensure_ascii=False)
                               if isinstance(value, (dict, list)) else str(value)
                               for key, value in fields.items()})
        else:
            fields["rich_message"] = rich_profile(who)
            answer = call("sendRichMessage", **fields)
    if not answer.get("ok") and fields["rich_message"].get("media"):
        fields["rich_message"] = rich_profile(who)
        answer = call("sendRichMessage", **fields)
    if not answer.get("ok"):
        say(chat, profile_card(who), reply)


def handle(update):
    if "callback_query" in update:
        if admin_callback(update["callback_query"]):
            return
        return menu_callback(update["callback_query"])
    if "inline_query" in update:
        return inline(update["inline_query"])

    message = update.get("message") or update.get("channel_post")
    if not message:
        return

    chat = message["chat"]["id"]
    if chat == FORUM and message.get("new_chat_members"):
        return welcome(message)
    if chat == FORUM and message.get("left_chat_member"):
        return goodbye(message)
    CURRENT.chat = chat
    CURRENT.topic = (message.get("message_thread_id")
                     if message.get("is_topic_message") else None)
    from_who = message.get("from") or {}
    text = (message.get("text") or message.get("caption") or "").strip()
    low = text.lower()
    private = message["chat"].get("type") == "private"
    intent = menu_intent(chat, from_who.get("id")) if private else None

    if low == "/admin" or low.startswith("/admin@"):
        if admin_allowed(chat, from_who.get("id"), message["chat"].get("type")):
            ADMIN_INPUT.pop((chat, from_who["id"]), None)
            return admin_render(chat, admin_home())
        return

    admin_state = ADMIN_INPUT.get((chat, from_who.get("id")))
    if (admin_allowed(chat, from_who.get("id"), message["chat"].get("type"))
            and admin_state and admin_state[0] == "lookup" and text
            and not low.startswith("/") and time.time() - admin_state[1] < ADMIN_INPUT_SECONDS):
        ADMIN_INPUT.pop((chat, from_who["id"]), None)
        who = account(text)
        if not who:
            return admin_render(chat, "<h3>Аккаунт не найден</h3><p>Проверь ник или ID.</p>"
                                + admin_row(admin_button("🔎 Повторить", "lookup")))
        name = who.get("nickname") or who.get("username") or ""
        return admin_render(chat, admin_account(who["uid"], name))

    # A picture is an offered icon only where it can be nothing else: in a
    # private chat, or with the word in the caption. In a group every photo
    # anybody posts is not an offer, and answering each one with instructions
    # is the bot being in the way.
    if message.get("document") or message.get("photo"):
        private = (message["chat"].get("type") == "private")
        if private or low.startswith("иконка") or low.startswith("icon"):
            return offered(message, chat, from_who, text)
        return

    # Somebody signing in to the patcher app: it opened the bot with a
    # one-time code, and pressing Start is how the code learns who they are.
    if low.startswith("/start p_"):
        code = text.split("p_", 1)[1].strip()
        name = from_who.get("first_name") or from_who.get("username") or ""
        if from_who.get("id") and patcher.claim(code, from_who["id"], name):
            return say(chat, "✓ <b>Вход подтверждён</b>\n\nВозвращайся в <b>LotusTok Patcher</b>.")
        return say(chat, "⌛ <b>Срок входа истёк</b>\n\nНажми «Войти через Telegram» "
                         "в патчере ещё раз.")

    # The owner says which group is the supporters' one, from inside it.
    if low.split("@")[0] == "/supporters":
        # An admin who posts as the group itself has no name to be known by,
        # and saying nothing left the owner guessing why nothing happened.
        if message.get("sender_chat") or from_who.get("id") == 1087968824:
            return say(chat, "◇ <b>Нужен личный профиль</b>\n\nНапиши это от своего имени, не анонимно: "
                             "я должен видеть, что это владелец.")
        if from_who.get("id") != OWNER:
            return
        if message["chat"].get("type") == "private":
            return say(chat, "◇ <b>Группа поддержки</b>\n\nНапиши команду в группе поддержавших, куда я добавлен.")
        patcher.set_group(chat)
        return say(chat, "✓ <b>Группа сохранена</b>\n\nТеперь это группа поддержавших.")

    # Proving an account: the code the app showed, typed here. Only in a
    # private chat -- in a group everybody would read it.
    verify_command = re.match(r"^(/verify|/вериф|вериф)(@\w+)?(\s|$)", low)
    if verify_command or (private and intent == "verify" and text and not low.startswith("/")):
        if message["chat"].get("type") != "private":
            return say(chat, "✓ <b>Подтверждение аккаунта</b>\n\nОтправь код мне в личные сообщения — его нельзя показывать другим.",
                       message["message_id"])
        typed = (text.split(maxsplit=1)[1].strip() if len(text.split()) > 1 else "") if verify_command else text
        if not typed:
            return say(chat, "✓ <b>Нужен код из приложения</b>\n\nПришли его так: <code>XXXX-XXXX</code>",
                       message["message_id"])
        name = from_who.get("username") or from_who.get("first_name") or ""
        status, _uid = service.redeem(typed, from_who.get("id") or 0, name)
        answers = {
            "ok": "✓ <b>Аккаунт подтверждён</b>\n\nВернись в LotusTok и нажми «Проверить».",
            "none": "⌛ <b>Код не найден</b>\n\nТакого кода нет или он устарел. Открой «Подтвердить аккаунт» "
                    "в LotusTok и возьми новый.",
            "bound": "◇ <b>Аккаунт уже привязан</b>\n\nЭтот аккаунт уже подтверждён с другого Telegram. "
                     "Если это ошибка, напиши владельцу.",
            "many": "◇ <b>Достигнут лимит</b>\n\nК одному Telegram можно привязать не больше трёх аккаунтов.",
            "slow": "⌛ <b>Слишком много попыток</b>\n\nПодожди час и попробуй снова.",
        }
        return say(chat, answers.get(status, answers["none"]), message["message_id"])

    if low in ("/start", "/help", "помощь"):
        if private:
            MENU_INTENT.pop((chat, from_who.get("id")), None)
        return show_menu(chat)

    # One name to ask about, and it is the TikTok one. A telegram name is a
    # different thing that happens to look the same, and having both meant
    # guessing which was meant.
    profile_command = low.startswith("профиль") or low.startswith("/profile")
    if profile_command or (private and intent == "profile" and text and not low.startswith("/")
                           and not low.startswith("иконка") and low not in START + STOP):
        which = (text.split(maxsplit=1)[1].strip() if len(text.split()) > 1 else "") if profile_command else text
        if not which:
            return say(chat, "◉ <b>Поиск профиля</b>\n\nПришли ник или TikTok ID следующим сообщением.",
                       message["message_id"])
        who = account(which)
        if not who:
            return say(chat, "◉ <b>Профиль не найден</b>\n\nПроверь ник или пришли числовой TikTok ID.", message["message_id"])
        return show(chat, who, message["message_id"])

    if low.startswith("иконка"):
        return say(chat, "◇ <b>Предложить иконку</b>\n\nПришли картинку <b>документом</b>, а в подписи — "
                         "свой айди в тиктоке.")

    # The assistant talks only once somebody asks it to: a command starts a
    # conversation with that person in this chat, and it ends with another command
    # or when it has been quiet for a while.
    key = (chat, from_who.get("id") or 0)
    # the assistant is for private messages only: in a group it does not answer at all
    if message["chat"].get("type") != "private":
        return None
    if low in START or low.startswith(START_WORDS):
        rest = text.split(maxsplit=1)[1].strip() if len(text.split()) > 1 else ""
        ai.start(key)
        if not rest:
            return say(chat, "✦ <b>ИИ-помощник</b>\n\nЗадавай вопросы про LotusTok. "
                             "Чтобы закончить, напиши <code>ии-стоп</code>.",
                       message["message_id"])
        return assistant(message, chat, from_who, rest)
    if low in STOP:
        ai.stop(key)
        return say(chat, "✓ <b>Диалог завершён</b>\n\nЕсли понадоблюсь — напиши <code>/ai</code>.", message["message_id"])
    if ai.talking(key):
        return assistant(message, chat, from_who, text)


#: the words that start and end a conversation with the assistant
START = ("ии-помощь", "/ai", "/ии")
START_WORDS = tuple(word + " " for word in START)
STOP = ("ии-стоп", "/ai_stop", "/ии_стоп")


def assistant(message, chat, from_who, question):
    """Answer one question of a conversation, with a note that it is an AI and may be wrong."""
    who = from_who.get("id") or 0
    if not ai.allowed(str(who)):
        return say(chat, "⌛ <b>Небольшая пауза</b>\n\nТы уже много спросил за пару минут. Подожди немного и спроси снова.",
                   message["message_id"])
    answer, problems = ai.ask(question, (chat, who))
    if answer is None:
        if OWNER:
            say(OWNER, "ИИ не ответил.\nВопрос: %s\nПричины:\n%s" % (
                html.escape(question[:300]),
                html.escape("\n".join(problems) or "неизвестно")))
        return say(chat, "⌛ <b>Помощник временно недоступен</b>\n\nПопробуй чуть позже.",
                   message["message_id"])
    return say(chat, "✦ <b>ИИ-помощник</b>\n\n%s\n\n<i>%s</i>" % (html.escape(answer), html.escape(ai.NOTE)),
               message["message_id"])


def welcome(message):
    """A join notice in the forum: take it out of General, and greet the newcomer."""
    thread = message.get("message_thread_id")
    if not thread or thread == 1:
        call("deleteMessage", chat_id=FORUM, message_id=message["message_id"])
    for who in message.get("new_chat_members") or []:
        if who.get("is_bot"):
            continue
        name = html.escape(who.get("first_name") or who.get("username") or "друг")
        text = ('<h3>✦ Добро пожаловать в LotusTok!</h3>'
                '<p>Привет, <a href="tg://user?id=%d">%s</a>! Начни с нашего '
                '<a href="%s">FAQ</a>.</p>' % (who["id"], name, FAQ))
        call("sendRichMessage", chat_id=FORUM, message_thread_id=WELCOME_TOPIC,
             rich_message={"html": text})
    return None


def goodbye(message):
    """A leave notice in the forum: take it out of General, and say goodbye in the welcome topic."""
    thread = message.get("message_thread_id")
    if not thread or thread == 1:
        call("deleteMessage", chat_id=FORUM, message_id=message["message_id"])
    who = message.get("left_chat_member") or {}
    if who.get("is_bot") or not who.get("id"):
        return None
    name = html.escape(who.get("first_name") or who.get("username") or "друг")
    text = ('<h3>◇ До встречи!</h3><p><a href="tg://user?id=%d">%s</a>, ждём тебя обратно.</p>' % (who["id"], name))
    call("sendRichMessage", chat_id=FORUM, message_thread_id=WELCOME_TOPIC,
         rich_message={"html": text})
    return None


def offered(message, chat, from_who, caption):
    """An icon somebody drew, on its way to whoever decides."""
    which = ""
    for piece in caption.replace(",", " ").split():
        if piece.strip().isdigit() and 6 <= len(piece.strip()) <= 24:
            which = piece.strip()
            break

    if not which:
        return say(chat, "◇ <b>Нужен TikTok ID</b>\n\nДобавь в подпись свой числовой ID — иначе непонятно, "
                         "кому потом выдавать значок.", message["message_id"])

    who = "@" + from_who["username"] if from_who.get("username") else str(from_who.get("id"))
    call("forwardMessage", chat_id=OWNER, from_chat_id=chat,
         message_id=message["message_id"])
    say(OWNER, "◇ <b>Предложена иконка</b>\n\nОт %s\nTikTok ID: <code>%s</code>" % (html.escape(who), which))
    return say(chat, "✓ <b>Иконка отправлена</b>\n\nЕсли возьмём её, значок за иконку будет твоим.",
               message["message_id"])


def inline(query):
    which = (query.get("query") or "").strip()
    results = []
    if which:
        # an inline answer is due in seconds and then thrown away, so a slow
        # page is given up on rather than waited for
        who = account(which, patience=5)
        if who:
            worn = badges_of(who["uid"])
            title = who.get("nickname") or ("@" + who["username"] if who.get("username")
                                            else who["uid"])
            about = ("%d значк(ов)" % len(worn)) if worn else "значков нет"
            if who.get("followers") is not None:
                about = "%s подписчиков · %s" % (heap(who["followers"]), about)
            card = profile_card(who)
            told = service.face_told(who.get("avatar") or "") if who.get("avatar") else ""
            if told:
                results.append({
                    "type": "photo",
                    "id": who["uid"][:60],
                    "photo_file_id": told,
                    "title": title,
                    "description": about,
                    "caption": card,
                    "parse_mode": "HTML",
                })
            else:
                results.append({
                    "type": "article",
                    "id": who["uid"][:60],
                    "title": title,
                    "description": about,
                    "input_message_content": {
                        "message_text": card,
                        "parse_mode": "HTML",
                        "disable_web_page_preview": True,
                    },
                })
    call("answerInlineQuery", inline_query_id=query["id"], results=results,
         cache_time=30, is_personal=False)


#: how many updates may be in hand at once
ROOM = threading.BoundedSemaphore(8)


def apart(update):
    """One update, out of everybody else's way.

    Reading a profile page takes seconds, and doing it in the polling loop
    meant one inline search held up every message behind it. Each update is
    answered on its own thread, with a limit so a flood cannot make
    thousands of them.
    """
    try:
        handle(update)
    except Exception as trouble:
        print("update %s: %s" % (update.get("update_id"), trouble), flush=True)
    finally:
        ROOM.release()


def main():
    prepare()
    init_crash_cursor()
    if OWNER:
        threading.Thread(target=emoji_worker, daemon=True).start()
    print("bot up", flush=True)
    offset = 0
    while True:
        answer = call("getUpdates", offset=offset, timeout=50,
                      allowed_updates=["message", "inline_query", "callback_query"])
        for update in answer.get("result", []):
            offset = update["update_id"] + 1
            ROOM.acquire()
            threading.Thread(target=apart, args=(update,), daemon=True).start()
        notify_crashes()
        if not answer:
            time.sleep(3)


if __name__ == "__main__":
    main()
