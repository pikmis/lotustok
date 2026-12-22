"""The private bot admin flow, exercised against an isolated SQLite database."""

import importlib.util
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch


BOT_PATH = os.environ.get(
    "LOTUSTOK_BOT_UNDER_TEST",
    os.path.join(os.path.dirname(__file__), "..", "lotustokserver", "bot.py"),
)
spec = importlib.util.spec_from_file_location("bot_under_test", BOT_PATH)
bot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bot)


class BotAdminTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db = bot.service.DB
        self.old_owner = bot.OWNER
        bot.service.DB = os.path.join(self.temp.name, "badges.db")
        bot.OWNER = 7
        bot.ADMIN_INPUT.clear()
        db = bot.service.connect()
        db.executescript("""
            CREATE TABLE badge (id TEXT PRIMARY KEY, title TEXT, title_ru TEXT);
            CREATE TABLE held (uid TEXT, badge TEXT, given_at INTEGER,
                               shown INTEGER DEFAULT 1, place INTEGER DEFAULT 0,
                               PRIMARY KEY(uid, badge));
            CREATE TABLE crash (id INTEGER PRIMARY KEY, at INTEGER, mod TEXT,
                                what TEXT, body TEXT);
            INSERT INTO badge VALUES ('supporter', 'Supporter', 'Поддержавший');
            INSERT INTO crash VALUES (1, 1760000000, '1.0', 'old', '{}');
        """)
        db.close()

    def tearDown(self):
        bot.service.DB = self.old_db
        bot.OWNER = self.old_owner
        self.temp.cleanup()

    @staticmethod
    def query(user, data):
        return {"id": "query", "data": data, "from": {"id": user},
                "message": {"chat": {"id": 7, "type": "private"}, "message_id": 10}}

    def test_only_owner_can_change_badges(self):
        self.assertFalse(bot.admin_allowed(7, 8, "private"))
        self.assertFalse(bot.admin_allowed(7, 7, "group"))
        with patch.object(bot, "call", return_value={"ok": True}):
            bot.admin_callback(self.query(8, "admin:do:g:123456:supporter"))
        db = bot.service.connect()
        self.assertEqual(db.execute("SELECT COUNT(*) FROM held").fetchone()[0], 0)
        db.close()

    def test_confirmed_grant_and_take_are_audited(self):
        with patch.object(bot, "call", return_value={"ok": True}):
            self.assertIn("Подтвердить", bot.admin_confirm("123456", "supporter", "g"))
            bot.admin_callback(self.query(7, "admin:do:g:123456:supporter"))
            bot.admin_callback(self.query(7, "admin:do:t:123456:supporter"))
        db = bot.service.connect()
        self.assertEqual(db.execute("SELECT COUNT(*) FROM held").fetchone()[0], 0)
        self.assertEqual(db.execute("SELECT action FROM bot_admin_audit ORDER BY at, rowid")
                         .fetchall(), [("grant",), ("take",)])
        db.close()

    def test_badge_emoji_appears_beside_its_name(self):
        db = bot.service.connect()
        db.execute("CREATE TABLE bot_badge_emoji (badge TEXT PRIMARY KEY,"
                   " image_hash TEXT NOT NULL, emoji_id TEXT NOT NULL)")
        db.execute("INSERT INTO bot_badge_emoji VALUES ('supporter', 'hash', '123456789')")
        db.commit()
        db.close()
        self.assertIn('<tg-emoji emoji-id="123456789">',
                      bot.admin_badges("123456", "g"))
        self.assertIn('<tg-emoji emoji-id="123456789">',
                      bot.admin_confirm("123456", "supporter", "g"))

    def test_crash_alerts_only_new_reports_once(self):
        bot.init_crash_cursor()
        db = bot.service.connect()
        db.execute("INSERT INTO crash VALUES (2, 1760000100, '1.1', 'new', '{}')")
        db.commit()
        db.close()
        sent = []
        with patch.object(bot, "say", side_effect=lambda chat, text: sent.append(text) or {"ok": True}):
            bot.notify_crashes()
            bot.notify_crashes()
        self.assertEqual(len(sent), 1)
        self.assertIn("#2", sent[0])


if __name__ == "__main__":
    unittest.main()
