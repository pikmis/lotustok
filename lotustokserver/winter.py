"""Shared winter tree. The event is open until an operator runs winter.py close."""
import base64
import json
import re
import secrets
import sqlite3
import time
from contextlib import closing

GOALS = [(100, 'Первая искра', 'First spark', 'Перша іскра'),
         (500, 'Снежное сияние', 'Snow glow', 'Сніжне сяйво'),
         (1000, 'Звезда ёлки', 'Tree star', 'Зірка ялинки')]
TASKS = [('visit', 1, 1), ('time', 600, 2), ('hang', 1, 1), ('time', 1800, 3)]


def prepare(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS winter_config(
            id INTEGER PRIMARY KEY CHECK(id=1), active INTEGER NOT NULL);
        INSERT OR IGNORE INTO winter_config VALUES (1,1);
        CREATE TABLE IF NOT EXISTS winter_player(
            uid TEXT PRIMARY KEY, nick TEXT NOT NULL DEFAULT '', avatar TEXT NOT NULL DEFAULT '',
            balance INTEGER NOT NULL DEFAULT 0 CHECK(balance >= 0), day INTEGER NOT NULL,
            seconds INTEGER NOT NULL DEFAULT 0, last INTEGER NOT NULL DEFAULT 0,
            today INTEGER NOT NULL DEFAULT 0, rewards INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS winter_tree(
            slot INTEGER PRIMARY KEY, uid TEXT NOT NULL, style INTEGER NOT NULL,
            placed INTEGER NOT NULL, request TEXT NOT NULL, UNIQUE(uid,request));
        CREATE INDEX IF NOT EXISTS winter_by_uid ON winter_tree(uid);
        CREATE TABLE IF NOT EXISTS winter_game(
            uid TEXT NOT NULL, game TEXT NOT NULL, round_id TEXT NOT NULL,
            started INTEGER NOT NULL, board TEXT NOT NULL, result TEXT,
            won_day INTEGER NOT NULL DEFAULT -1, best INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(uid, game));
    """)
    for goal, ru, en, uk in GOALS:
        key = 'winter_' + str(goal)
        db.execute("""INSERT OR IGNORE INTO badge
            (id,image,title,title_ru,title_uk,text,text_ru,text_uk)
            VALUES (?,?,?,?,?,?,?,?)""",
            (key, key+'.png', en, ru, uk, f'Decorated the LotusTok tree · {goal}',
             f'Участник общей ёлки LotusTok · {goal} игрушек',
             f'Учасник спільної ялинки LotusTok · {goal} прикрас'))
    db.commit()


def profile(body):
    nick, avatar = body.get('nick'), body.get('avatar', '')
    if not isinstance(nick, str) or not re.fullmatch(r'[a-zA-Z0-9_.]{1,40}', nick):
        return None
    if not isinstance(avatar, str) or len(avatar) > 7000:
        return None
    if avatar:
        try:
            raw = base64.b64decode(avatar, validate=True)
        except ValueError:
            return None
        if not raw.startswith(b'\xff\xd8\xff') or not raw.endswith(b'\xff\xd9'):
            return None
    return nick, avatar


def capacity(total):
    # Grow the pool before it fills, keeping every previous slot.
    return max(96, (total * 3 // 2 + 95) // 96 * 96)


def handle(connect, vouched, body):
    token = body.get('token')
    if not isinstance(token, str) or not token.isascii():
        return 403, {'error': 'prove'}
    with closing(connect()) as db, db:
        db.execute('BEGIN IMMEDIATE')
        uid = vouched(db, body)
        if not uid:
            return 403, {'error': 'prove'}
        if not db.execute('SELECT active FROM winter_config WHERE id=1').fetchone()[0]:
            return 410, {'error': 'closed'}
        return action(db, uid, body, int(time.time()))


def score_game(game, board, moves, elapsed):
    if not isinstance(moves, list) or len(moves) > 28:
        raise ValueError
    if game == 'pairs':
        matched = set()
        if len(moves) % 2:
            raise ValueError
        for a, b in zip(moves[::2], moves[1::2]):
            if (type(a) is not int or type(b) is not int or a == b or
                    not 0 <= a < 12 or not 0 <= b < 12 or a in matched or b in matched):
                raise ValueError
            if board[a] == board[b]:
                matched.update((a,b))
        if len(matched) != 12 and len(moves) != 28:
            raise ValueError
        return len(matched) == 12, len(moves)//2

    # Each item travels down its lane for 2.1 seconds, starting 700ms apart.
    if elapsed < 18:
        raise ValueError
    seen, points, last = set(), 0, -1
    for tap in moves:
        if not isinstance(tap, list) or len(tap) != 2:
            raise ValueError
        index, ms = tap
        if (type(index) is not int or type(ms) is not int or not 0 <= index < 24
                or index in seen or ms < last or not 0 <= ms-index*700 < 2100):
            raise ValueError
        last = ms
        seen.add(index)
        points = max(0, points + (1 if board[index] < 4 else -1))
    return points >= 12, points


def play(db, uid, body, now, day):
    game = body.get('game')
    if game not in ('pairs','catch'):
        return 400, {'error':'game'}
    if not db.execute('SELECT 1 FROM winter_player WHERE uid=?', (uid,)).fetchone():
        return 409, {'error':'join'}
    if body['op'] == 'game_start':
        rng = secrets.SystemRandom()
        if game == 'pairs':
            board = list(range(6))*2
            rng.shuffle(board)
        else:
            # Values 0..3 are gift lanes, 4..7 are coal lanes.
            coal = set(rng.sample(range(24), 6))
            board = []
            for i in range(24):
                lane = rng.choice([n for n in range(4) if not board or n != board[-1]%4])
                board.append(lane + (4 if i in coal else 0))
        rid = secrets.token_hex(16)
        db.execute("""INSERT INTO winter_game(uid,game,round_id,started,board) VALUES(?,?,?,?,?)
            ON CONFLICT(uid,game) DO UPDATE SET round_id=excluded.round_id,started=excluded.started,
            board=excluded.board,result=NULL""", (uid,game,rid,now,json.dumps(board)))
        return 200, dict(board=board, round=rid)

    row = db.execute("""SELECT started,board,result,won_day,best FROM winter_game
                        WHERE uid=? AND game=? AND round_id=?""",
                     (uid,game,body.get('round') if isinstance(body.get('round'),str) else '')).fetchone()
    if not row or now-row[0] > 900:
        return 409, {'error':'expired'}
    if row[2]:
        result = json.loads(row[2])
    else:
        try:
            won, score = score_game(game, json.loads(row[1]), body.get('moves'), now-row[0])
        except ValueError:
            return 400, {'error':'moves'}
        prize = int(won and row[3] != day)
        best = row[4]
        if won and (not best or (score < best if game == 'pairs' else score > best)):
            best = score
        result = dict(won=won,score=score,prize=prize,best=best)
        db.execute("""UPDATE winter_game SET result=?,won_day=?,best=? WHERE uid=? AND game=?""",
                   (json.dumps(result),day if won else row[3],best,uid,game))
        if prize:
            db.execute("UPDATE winter_player SET balance=balance+1 WHERE uid=?", (uid,))
    code, state = action(db,uid,{'op':'state','known':body.get('known')},now)
    return code, dict(state,gameResult=result)


def action(db, uid, body, now):
    op = body.get('op')
    day = (now + 10800) // 86400
    if op in ('game_start','game_finish'):
        return play(db, uid, body, now, day)
    slot = body.get('slot')
    if op == 'owner':
        if type(slot) is not int or not 0 <= slot < 2**31:
            return 400, {'error': 'slot'}
        row = db.execute("""SELECT nick,avatar,placed FROM winter_tree
            JOIN winter_player USING(uid) WHERE slot=?""", (slot,)).fetchone()
        if not row:
            return 404, {'error': 'empty'}
        return 200, dict(nick=row[0], avatar=row[1], placed=row[2])
    if op not in ('state', 'hang', 'start', 'beat', 'stop'):
        return 400, {'error': 'op'}

    data = db.execute('SELECT day,seconds,last,today,rewards,balance FROM winter_player WHERE uid=?',
                      (uid,)).fetchone()
    if not data:
        if op != 'state':
            return 409, {'error': 'join'}
        db.execute('INSERT INTO winter_player(uid,day) VALUES (?,?)', (uid, day))
        data = day, 0, 0, 0, 0, 0
    previous, seconds, last, today, rewards, balance = data
    if previous != day:
        seconds = today = rewards = 0
    if op in ('start', 'beat', 'stop'):
        # No phone-supplied duration. Gaps / background periods are never backfilled.
        if op != 'start' and last and 0 < now-last <= 45:
            seconds = min(1800, seconds + now-max(last, day*86400-10800))
        last = 0 if op == 'stop' else now
    if op == 'hang':
        style, request = body.get('style'), body.get('request')
        if (type(style) is not int or not 0 <= style < 6 or type(slot) is not int
                or not isinstance(request, str) or not re.fullmatch('[0-9a-f-]{36}', request)):
            return 400, {'error': 'invalid'}
        if not db.execute('SELECT 1 FROM winter_tree WHERE uid=? AND request=?', (uid, request)).fetchone():
            info = profile(body)
            if not info:
                return 400, {'error': 'profile'}
            if balance < 1:
                return 409, {'error': 'balance'}
            count = db.execute('SELECT count(*) FROM winter_tree').fetchone()[0]
            if not 0 <= slot < capacity(count):
                return 400, {'error': 'slot'}
            if db.execute('SELECT 1 FROM winter_tree WHERE slot=?', (slot,)).fetchone():
                return 409, {'error': 'taken'}
            db.execute("UPDATE winter_player SET nick=?,avatar=coalesce(nullif(?,''),avatar) WHERE uid=?",
                       (*info, uid))
            db.execute('INSERT INTO winter_tree VALUES (?,?,?,?,?)', (slot, uid, style, now, request))
            balance -= 1
            today += 1
            for goal, *_ in GOALS:
                if count+1 >= goal:
                    # At the crossing reward all contributors, then only new participants.
                    db.execute("""INSERT OR IGNORE INTO held(uid,badge,given_at)
                        SELECT DISTINCT uid,?,? FROM winter_tree WHERE """ +
                        ('1' if count+1 == goal else 'uid=?'),
                        ('winter_'+str(goal), now) if count+1 == goal else ('winter_'+str(goal), now, uid))
    tasks = []
    for i, (kind, target, prize) in enumerate(TASKS):
        # Foreground clock messages can arrive before the tree is opened today.
        value = {'visit': int(op in ('state', 'hang') or bool(rewards & (1 << i))),
                 'time': seconds, 'hang': today}[kind]
        if value >= target and not rewards & (1 << i):
            rewards |= 1 << i
            balance += prize
        tasks.append([kind, min(value,target), target, prize])
    db.execute("""UPDATE winter_player SET day=?,seconds=?,last=?,today=?,rewards=?,balance=?
        WHERE uid=?""", (day, seconds, last, today, rewards, balance, uid))
    if op not in ('state', 'hang'):
        return 200, {'done': seconds >= 1800, 'day': day}

    mine = db.execute('SELECT count(*) FROM winter_tree WHERE uid=?', (uid,)).fetchone()[0]
    count = db.execute('SELECT count(*) FROM winter_tree').fetchone()[0]
    games = {game: dict(best=best, rewarded=won_day == day) for game, best, won_day in
             db.execute("SELECT game,best,won_day FROM winter_game WHERE uid=?", (uid,))}
    result = dict(total=count, capacity=capacity(count), mine=mine, tasks=tasks, balance=balance, games=games,
                  goals=[[n, title] for n, title, *_ in GOALS],
                  top=db.execute("""SELECT nick,count(*) AS n FROM winter_tree
                      JOIN winter_player USING(uid) GROUP BY uid ORDER BY n DESC,min(placed),uid LIMIT 5""").fetchall())
    if body.get('known') != count:
        result['tree'] = db.execute('SELECT slot,style FROM winter_tree ORDER BY slot').fetchall()
    return 200, result


if __name__ == '__main__':
    import sys
    if sys.argv[1:] not in (['open'], ['close']):
        raise SystemExit('python3 winter.py open|close')
    with closing(sqlite3.connect('badges.db')) as conn, conn:
        conn.execute('UPDATE winter_config SET active=? WHERE id=1', (int(sys.argv[1]=='open'),))
