import os
import socket
import time

import psycopg2
from flask import Flask, jsonify, request

app = Flask(__name__)

SELECT_SQL = (
    "SELECT id, title, created_at "
    "FROM tasks ORDER BY id DESC"
)
CREATE_SQL = (
    "CREATE TABLE IF NOT EXISTS tasks ("
    "id SERIAL PRIMARY KEY, "
    "title TEXT NOT NULL, "
    "created_at TIMESTAMP DEFAULT NOW())"
)
INSERT_SQL = (
    "INSERT INTO tasks (title) "
    "VALUES (%s) RETURNING id"
)


def read_password():
    path = os.environ.get(
        "DB_PASSWORD_FILE", "/run/secrets/db_password"
    )
    with open(path) as f:
        return f.read().strip()


def get_conn():
    return psycopg2.connect(
        host=os.environ.get("DB_HOST", "db"),
        dbname=os.environ.get("DB_NAME", "feladatok"),
        user=os.environ.get("DB_USER", "app"),
        password=read_password(),
        connect_timeout=3,
    )


def init_db():
    for _ in range(30):
        try:
            with get_conn() as conn, conn.cursor() as cur:
                cur.execute(CREATE_SQL)
            return
        except psycopg2.OperationalError:
            time.sleep(2)


@app.get("/api/health")
def health():
    return jsonify(
        status="ok", served_by=socket.gethostname()
    )


@app.get("/api/tasks")
def list_tasks():
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(SELECT_SQL)
        rows = cur.fetchall()
    tasks = []
    for r in rows:
        tasks.append({
            "id": r[0],
            "title": r[1],
            "created_at": r[2].isoformat() + "Z",
        })
    return jsonify(
        tasks=tasks, served_by=socket.gethostname()
    )


@app.post("/api/tasks")
def add_task():
    data = request.get_json(silent=True) or {}
    title = data.get("title", "").strip()
    if not title:
        return jsonify(error="Üres feladat"), 400
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(INSERT_SQL, (title,))
        new_id = cur.fetchone()[0]
    return jsonify(
        id=new_id,
        title=title,
        served_by=socket.gethostname(),
    ), 201


init_db()
