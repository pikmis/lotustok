"""Exercise the production winter API with a disposable database."""
import base64
import concurrent.futures
from contextlib import closing
import pathlib
import secrets
import sqlite3
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lotustokserver"))
import winter
import badges
sys.path.pop(0)


class WinterTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = pathlib.Path(folder.name) / "winter.db"
        self.users = ["100001", "100002", "100003"]
        self.tokens = {uid: secrets.token_hex(16) for uid in self.users}
        with closing(self.connect()) as db:
            db.executescript("""
                CREATE TABLE owner(uid TEXT PRIMARY KEY, token TEXT, proved INTEGER);
                CREATE TABLE badge(id TEXT PRIMARY KEY,image,title,title_ru,title_uk,text,text_ru,text_uk);
                CREATE TABLE held(uid,badge,given_at, PRIMARY KEY(uid,badge));
            """)
            db.executemany("INSERT INTO owner VALUES(?,?,?)",
                           [(u,self.tokens[u],int(i<2)) for i,u in enumerate(self.users)])
            winter.prepare(db)

    def connect(self):
        return sqlite3.connect(self.path)

    def call(self, op, user=0, **args):
        uid = self.users[user]
        body = dict(uid=uid, token=self.tokens[uid], op=op)
        body.update(args)
        return winter.handle(self.connect, badges.vouched, body)

    def place(self, slot=0, user=0, **args):
        data = dict(style=4, slot=slot, nick="lotus"+str(user), request=str(uuid.uuid4()))
        data.update(args)
        return self.call("hang", user, **data)

    def test_proof_enforced_everywhere(self):
        for op in ["state","start","stop","beat","owner","hang","game_start","game_finish"]:
            self.assertEqual(self.call(op,2)[0],403)
            self.assertEqual(self.call(op,token="")[0],403)
        with closing(self.connect()) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM winter_player").fetchone()[0],0)

    def test_time_and_daily_reset(self):
        with patch.object(winter.time, "time", return_value=100000) as clock:
            self.assertEqual(self.call("state")[1]["balance"],1)
            self.call("start")
            clock.return_value += 100
            self.call("beat", seconds=90000)
            self.assertEqual(self.call("state")[1]["tasks"][1][1],0)
            for i in range(72):
                clock.return_value += 25
                self.call("beat")
            self.assertEqual(self.call("state")[1]["balance"],6)
            self.assertEqual(self.call("state")[1]["balance"],6)
            clock.return_value += 86400
            result = self.call("state")[1]
            self.assertEqual(result["balance"],7)
            self.assertEqual(result["tasks"][1][1],0)

    def test_snapshot_and_retries(self):
        self.call("state")
        request = str(uuid.uuid4())
        pic = base64.b64encode(bytes.fromhex("ffd8ffe0ffd9")).decode()
        self.assertEqual(self.place(avatar="invalid")[0],400)
        self.assertEqual(self.place(request=request,avatar=pic)[1]["balance"],1)
        self.assertEqual(self.place(request=request)[1]["total"],1)
        result = self.call("owner",1,slot=0)[1]
        self.assertEqual((result["nick"],result["avatar"]),("lotus0",pic))
        self.assertNotIn("uid", result)
        self.assertEqual(self.place(1)[1]["balance"],0)
        self.assertEqual(self.place(2)[0],409)
        self.assertNotIn("tree", self.call("state",known=2)[1])

    def test_exact_time_thresholds_and_pause(self):
        with patch.object(winter.time, "time", return_value=100000) as clock:
            self.call("state")
            self.call("start")
            for second in range(25, 1801):
                if second % 25 and second not in (599, 1799):
                    continue
                clock.return_value = 100000 + second
                self.call("beat")
                if second in (599, 600, 1799, 1800):
                    expected = 1 + 2 * (second >= 600) + 3 * (second >= 1800)
                    self.assertEqual(self.call("state")[1]["balance"], expected)
            self.call("stop")
            clock.return_value += 20
            self.call("beat")
            self.assertEqual(self.call("state")[1]["balance"], 6)
            self.call("state", 1)
            self.call("start", 1)
            clock.return_value += 9
            self.call("stop", 1)
            clock.return_value += 20
            self.call("beat", 1)
            self.assertEqual(self.call("state", 1)[1]["tasks"][1][1], 9)

    def test_midnight_visit_requires_opening_tree(self):
        midnight = 86400 * 2 - 10800
        with patch.object(winter.time, "time", return_value=midnight - 10) as clock:
            self.call("state")
            self.place()
            self.call("start")
            clock.return_value = midnight + 5
            self.call("beat")
            with closing(self.connect()) as db:
                self.assertEqual(db.execute("SELECT balance,seconds,today,rewards FROM winter_player")
                                 .fetchone(), (1, 5, 0, 0))
            self.assertEqual(self.call("state")[1]["balance"], 2)
            self.assertEqual(self.call("state")[1]["balance"], 2)
            self.assertEqual(self.place(1)[1]["balance"], 2)

    def test_late_joiner_and_all_badges(self):
        self.call("state")
        self.call("state", 1)
        with closing(self.connect()) as db:
            db.executemany("INSERT INTO winter_tree VALUES(?,?,?,?,?)",
                           [(i,self.users[0],0,0,str(i)) for i in range(999)])
            db.commit()
            self.assertEqual(self.place(999)[0], 200)
            self.assertEqual(db.execute("SELECT count(*) FROM held").fetchone()[0], 3)
            self.assertEqual(self.place(1000, 1)[0], 200)
            self.assertEqual(self.place(1001, 1)[0], 200)
            self.assertEqual(db.execute("SELECT badge,count(*) FROM held GROUP BY badge ORDER BY badge")
                             .fetchall(), [("winter_100",2),("winter_1000",2),("winter_500",2)])

    def test_pairs_rewards_and_replay(self):
        with patch.object(winter.time, "time", return_value=100000) as clock:
            self.call("state")
            for i, expected in enumerate([2, 2, 4]):
                if i == 2:
                    clock.return_value += 86400
                start = self.call("game_start",game="pairs")[1]
                board = start["board"]
                self.assertEqual(sorted(board),sorted(list(range(6))*2))
                moves = sorted(range(12),key=board.__getitem__)
                fields = dict(game="pairs",round=start["round"])
                self.assertEqual(self.call("game_finish",moves=[0,0],**fields)[0],400)
                self.assertEqual(self.call("game_finish",moves=moves,**fields)[1]["balance"],expected)
                result = self.call("game_finish",moves=moves,**fields)[1]
                self.assertEqual(result["balance"],expected)
                self.assertEqual(result["gameResult"]["prize"],int(i!=1))
                self.assertEqual(result["games"]["pairs"]["best"],6)

    def test_catch_timing_points_and_owner(self):
        with patch.object(winter.time, "time", return_value=100000) as clock:
            self.call("state")
            self.call("state",1)
            for points in [11,12,18]:
                start = self.call("game_start",game="catch")[1]
                good = [[i,i*700+550] for i,v in enumerate(start["board"]) if v<4]
                self.assertEqual(len(good),18)
                fields = dict(game="catch",round=start["round"])
                self.assertEqual(self.call("game_finish",moves=good,**fields)[0],400)
                clock.return_value += 20
                self.assertEqual(self.call("game_finish",1,moves=good,**fields)[0],409)
                for invalid in [[[1,20]],[[0,2100]],good[:1]*12]:
                    self.assertEqual(self.call("game_finish",moves=invalid,**fields)[0],400)
                out = self.call("game_finish",moves=good[:points],**fields)[1]
                self.assertEqual(out["balance"],1+int(points>=12))
                self.assertEqual(out["gameResult"]["won"],points>=12)
            self.assertEqual(out["games"]["catch"]["best"],18)
            self.assertEqual(winter.score_game("catch",[0,5],[[0,400],[1,1000]],20),(False,0))

    def test_games_expire_and_stop_with_event(self):
        self.call("state")
        start = self.call("game_start",game="pairs")[1]
        fields = dict(game="pairs",round=start["round"],moves=[])
        with closing(self.connect()) as db:
            db.execute("UPDATE winter_game SET started=started-901")
            db.commit()
            self.assertEqual(self.call("game_finish",**fields)[0],409)
            db.execute("UPDATE winter_config SET active=0")
            db.commit()
            self.assertEqual(self.call("game_start",game="pairs")[0],410)
            self.assertEqual(self.call("game_finish",**fields)[0],410)

    def test_competing_users(self):
        self.call("state")
        self.call("state",1)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda i: self.place(0,i)[0],range(2)))
        self.assertEqual(sorted(results),[200,409])
        self.assertEqual(self.call("state")[1]["total"],1)

    def test_goals_and_shutdown(self):
        self.call("state")
        self.call("state",1)
        with closing(self.connect()) as db:
            db.executemany("INSERT INTO winter_tree VALUES(?,?,?,?,?)",
                           [(i,self.users[0],0,0,str(i)) for i in range(99)])
            db.commit()
            self.assertEqual(self.place(99,1)[0],200)
            self.assertEqual(db.execute("SELECT count(*) FROM held").fetchone()[0],2)
            self.assertEqual(self.place(100,1)[0],200)
            self.assertEqual(db.execute("SELECT count(*) FROM held").fetchone()[0],2)
            db.execute("UPDATE winter_config SET active=0")
            db.commit()
            winter.prepare(db)
            self.assertEqual(self.call("state")[0],410)
            self.assertEqual(self.place(101)[0],410)
