"""O'yin mantig'i va ma'lumotlar bazasi (Telegramga bog'liq emas)."""
import json
import os
import random
import sqlite3
from pathlib import Path

BASE = Path(__file__).parent
QUESTIONS = json.loads((BASE / "questions.json").read_text(encoding="utf-8"))


class Game:
    def __init__(self, path=os.getenv("DB_PATH") or BASE / "game.db"):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY, name TEXT, score INTEGER NOT NULL DEFAULT 0,
            current TEXT, options TEXT);
        CREATE TABLE IF NOT EXISTS answered(
            user_id INTEGER, question TEXT, PRIMARY KEY(user_id, question));
        CREATE INDEX IF NOT EXISTS by_score ON users(score DESC);
        """)
        self.by_text = {q["q"]: i for i, q in enumerate(QUESTIONS)}

    def add_user(self, uid, name):
        with self.db:
            self.db.execute(
                "INSERT INTO users(id, name) VALUES(?, ?) "
                "ON CONFLICT(id) DO UPDATE SET name=excluded.name", (uid, name))

    def next_question(self, uid):
        """(savol, variantlar) yoki savollar tugagan bo'lsa None."""
        row = self.db.execute(
            "SELECT current, options FROM users WHERE id=?", (uid,)).fetchone()
        if row and row[0] in self.by_text:          # javob berilmagan savol
            return row[0], json.loads(row[1])
        done = {r[0] for r in self.db.execute(
            "SELECT question FROM answered WHERE user_id=?", (uid,))}
        if len(done) >= len(QUESTIONS):
            return None
        for _ in range(20):                         # tez yo'l
            q = random.choice(QUESTIONS)
            if q["q"] not in done:
                break
        else:
            left = [x for x in QUESTIONS if x["q"] not in done]
            if not left:
                return None
            q = random.choice(left)
        options = [q["a"], *q["w"]]
        random.shuffle(options)
        with self.db:
            self.db.execute("UPDATE users SET current=?, options=? WHERE id=?",
                            (q["q"], json.dumps(options, ensure_ascii=False), uid))
        return q["q"], options

    def qid(self, question):
        return self.by_text[question]

    def answer(self, uid, qid, choice):
        """(to'g'rimi, javob, izoh) yoki eskirgan tugma bo'lsa None."""
        row = self.db.execute(
            "SELECT current, options FROM users WHERE id=?", (uid,)).fetchone()
        if not row or not row[0] or not 0 <= qid < len(QUESTIONS):
            return None
        q = QUESTIONS[qid]
        if row[0] != q["q"]:
            return None
        options = json.loads(row[1])
        if not 0 <= choice < len(options):
            return None
        ok = options[choice] == q["a"]
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO answered VALUES(?, ?)", (uid, q["q"]))
            self.db.execute(
                "UPDATE users SET score=score+?, current=NULL, options=NULL WHERE id=?",
                (10 if ok else 0, uid))
        return ok, q["a"], q["i"]

    def score(self, uid):
        row = self.db.execute("SELECT score FROM users WHERE id=?", (uid,)).fetchone()
        return row[0] if row else 0

    def top(self, limit=10):
        return self.db.execute(
            "SELECT name, score FROM users ORDER BY score DESC LIMIT ?", (limit,)).fetchall()

    def reset(self, uid):
        with self.db:
            self.db.execute("DELETE FROM answered WHERE user_id=?", (uid,))
            self.db.execute(
                "UPDATE users SET score=0, current=NULL, options=NULL WHERE id=?", (uid,))
