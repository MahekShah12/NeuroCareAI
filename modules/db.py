"""
modules/db.py

SQLite persistence layer for NeuroCare AI.

Replaces the previous JSON-file based persistence (sessions/<user_id>/...)
for conversation history and MemoryAgent memory, and adds storage for
authentication, patient profiles, and MedicalAgent results.

All queries are parameterized. Foreign keys are enforced.

NOTE:
- Existing JSON files under sessions/ are left untouched on disk (not
  deleted) so no historical data is lost. New writes go to SQLite only.
"""

import sqlite3
import json
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "neurocare.db")


def get_connection():
    """
    Returns a new SQLite connection with foreign keys enabled.
    A fresh connection per call is used because Streamlit can execute
    callbacks on different threads across reruns, and sqlite3 connections
    are not safe to share across threads by default.
    """
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """
    Creates all required tables if they do not already exist.
    Safe to call on every app startup.
    """
    conn = get_connection()
    try:
        cur = conn.cursor()

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_users (
                auth_user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                is_active INTEGER NOT NULL DEFAULT 1
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                age INTEGER,
                gender TEXT,
                auth_user_id INTEGER NOT NULL,
                external_user_id TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                last_active_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (auth_user_id) REFERENCES auth_users (auth_user_id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_number INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users (user_id),
                UNIQUE (user_id, session_number)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (session_id) REFERENCES sessions (session_id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS medical_results (
                result_id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                symptoms TEXT,
                findings TEXT,
                abnormalities TEXT,
                lab_values TEXT,
                summary TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (session_id) REFERENCES sessions (session_id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS memories (
                memory_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_id INTEGER,
                memory_data TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users (user_id),
                FOREIGN KEY (session_id) REFERENCES sessions (session_id)
            )
            """
        )

        conn.commit()
        _migrate_users_table(conn)
    finally:
        conn.close()


def _migrate_users_table(conn):
    """
    Upgrades a `users` table created by an earlier version of this app
    (which had UNIQUE(auth_user_id, external_user_id) and no
    last_active_at column) to the current schema, without losing any
    existing rows, sessions, conversations, medical_results, or memories.

    Safe / idempotent - does nothing if the table is already current.
    """
    cur = conn.cursor()

    cur.execute("PRAGMA table_info(users)")
    columns = [row["name"] for row in cur.fetchall()]

    if "last_active_at" in columns:
        # Already migrated (or created fresh with the current schema).
        return

    cur.execute("ALTER TABLE users RENAME TO users_old")

    cur.execute(
        """
        CREATE TABLE users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            age INTEGER,
            gender TEXT,
            auth_user_id INTEGER NOT NULL,
            external_user_id TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            last_active_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (auth_user_id) REFERENCES auth_users (auth_user_id)
        )
        """
    )

    cur.execute(
        """
        INSERT INTO users
            (user_id, name, age, gender, auth_user_id, external_user_id, created_at, last_active_at)
        SELECT
            user_id, name, age, gender, auth_user_id, external_user_id, created_at, created_at
        FROM users_old
        """
    )

    cur.execute("DROP TABLE users_old")
    conn.commit()

def create_auth_user(username, password_hash):
    """Inserts a new auth user. Returns auth_user_id, or None if username taken."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        try:
            cur.execute(
                "INSERT INTO auth_users (username, password_hash) VALUES (?, ?)",
                (username, password_hash),
            )
            conn.commit()
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None
    finally:
        conn.close()


def get_auth_user_by_username(username):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT auth_user_id, username, password_hash, is_active FROM auth_users WHERE username = ?",
            (username,),
        )
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


# --------------------------------------------------------------------------
# users (patient profile) helpers
# --------------------------------------------------------------------------

def check_user_id_identity(auth_user_id, external_user_id, name, gender):
    """
    Enforces that a given User ID (external_user_id) belongs to exactly ONE
    patient per account, instead of silently being reusable by a different
    name/gender. Call this BEFORE running an analysis, so a genuine ID
    collision is caught with a clear message rather than quietly creating a
    second hidden patient behind the same ID (which is what previously
    confused the session/history logic).

    Returns:
      {"ok": True}
          - this User ID has never been used, OR it matches the name/gender
            already on file for it - safe to proceed.
      {"ok": False, "existing_name": ..., "existing_gender": ...}
          - this User ID already belongs to a different patient. The caller
            should block the run and show an error using the returned
            existing_name/existing_gender.
    """
    external_user_id = str(external_user_id).strip()
    norm_name = (name or "").strip().lower()
    norm_gender = (gender or "").strip().lower()

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT DISTINCT name, gender FROM users
            WHERE auth_user_id = ? AND external_user_id = ?
            """,
            (auth_user_id, external_user_id),
        )
        rows = cur.fetchall()

        if not rows:
            return {"ok": True}

        for r in rows:
            existing_name = (r["name"] or "").strip().lower()
            existing_gender = (r["gender"] or "").strip().lower()
            if existing_name == norm_name and existing_gender == norm_gender:
                return {"ok": True}

        first = rows[0]
        return {
            "ok": False,
            "existing_name": first["name"],
            "existing_gender": first["gender"],
        }
    finally:
        conn.close()


def get_or_create_user(auth_user_id, external_user_id, name=None, age=None, gender=None):
    """
    Resolves the free-text patient identifier (external_user_id, e.g. the
    'User ID' text field in the UI) to a row in `users`, scoped to the
    currently authenticated account (auth_user_id).

    IMPORTANT - patient identity rule:
    The same User ID text is only considered the SAME patient if the name
    AND gender also match (case/whitespace-insensitively). If someone
    reuses a User ID but enters a different name or gender, that is treated
    as a DIFFERENT patient with their own fresh history - it will never be
    merged with, or see, the other patient's symptoms/findings/memory.

    Two calling patterns:
    - name is provided (e.g. from Patient Information -> Run Analysis):
      strict match on (auth_user_id, external_user_id, name, gender).
      A new row is created if no existing patient matches all three.
    - name is omitted (e.g. from the Chat page, which only has the User ID
      text in session state): resolves to whichever patient under that
      User ID was most recently active. Since chat is only usable after an
      analysis has just been run in the same browser session, this always
      lands on the correct, just-analyzed patient.

    Returns the integer users.user_id primary key.
    """
    if auth_user_id is None:
        raise ValueError("auth_user_id is required to resolve or create a user record")

    external_user_id = str(external_user_id).strip()
    now_name = (name or "").strip().lower()
    now_gender = (gender or "").strip().lower()

    conn = get_connection()
    try:
        cur = conn.cursor()

        if name is not None:
            # Strict identity match: same User ID text + same name + same
            # gender only. A mismatch on name or gender means this is a
            # different patient, so a new row is created rather than
            # reusing (and silently merging into) an existing one.
            cur.execute(
                """
                SELECT user_id FROM users
                WHERE auth_user_id = ? AND external_user_id = ?
                  AND LOWER(TRIM(COALESCE(name, ''))) = ?
                  AND LOWER(TRIM(COALESCE(gender, ''))) = ?
                """,
                (auth_user_id, external_user_id, now_name, now_gender),
            )
            row = cur.fetchone()

            if row is None:
                cur.execute(
                    """
                    INSERT INTO users
                        (name, age, gender, auth_user_id, external_user_id, last_active_at)
                    VALUES (?, ?, ?, ?, ?, datetime('now'))
                    """,
                    (name, age, gender, auth_user_id, external_user_id),
                )
                conn.commit()
                return cur.lastrowid

            user_id = row["user_id"]
            cur.execute(
                """
                UPDATE users
                SET age = COALESCE(?, age),
                    last_active_at = datetime('now')
                WHERE user_id = ?
                """,
                (age, user_id),
            )
            conn.commit()
            return user_id

        # No name supplied - fall back to the most recently active patient
        # under this User ID (used by chat / memory lookups that only carry
        # the raw User ID text, not the full identity).
        cur.execute(
            """
            SELECT user_id FROM users
            WHERE auth_user_id = ? AND external_user_id = ?
            ORDER BY last_active_at DESC, user_id DESC
            LIMIT 1
            """,
            (auth_user_id, external_user_id),
        )
        row = cur.fetchone()

        if row is not None:
            return row["user_id"]

        # Nothing exists yet under this User ID at all - create a bare
        # placeholder record (name/gender will be filled in once an
        # analysis actually runs for this patient).
        cur.execute(
            """
            INSERT INTO users
                (name, age, gender, auth_user_id, external_user_id, last_active_at)
            VALUES (NULL, NULL, NULL, ?, ?, datetime('now'))
            """,
            (auth_user_id, external_user_id),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


# --------------------------------------------------------------------------
# sessions helpers
# --------------------------------------------------------------------------

def get_or_create_session(user_id, session_number):
    """
    Resolves (user_id, session_number) to a row in `sessions`, creating it
    if necessary. Idempotent across Streamlit reruns thanks to the UNIQUE
    (user_id, session_number) constraint.

    Returns the integer sessions.session_id primary key.
    """
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT session_id FROM sessions WHERE user_id = ? AND session_number = ?",
            (user_id, session_number),
        )
        row = cur.fetchone()
        if row:
            return row["session_id"]

        try:
            cur.execute(
                "INSERT INTO sessions (user_id, session_number) VALUES (?, ?)",
                (user_id, session_number),
            )
            conn.commit()
            return cur.lastrowid
        except sqlite3.IntegrityError:
            # Created concurrently (e.g. rapid Streamlit rerun) - fetch it.
            cur.execute(
                "SELECT session_id FROM sessions WHERE user_id = ? AND session_number = ?",
                (user_id, session_number),
            )
            row = cur.fetchone()
            return row["session_id"]
    finally:
        conn.close()


# --------------------------------------------------------------------------
# conversations helpers
# --------------------------------------------------------------------------

def save_message(session_id, role, content):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO conversations (session_id, role, content) VALUES (?, ?, ?)",
            (session_id, role, content),
        )
        conn.commit()
    finally:
        conn.close()


def load_history(session_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT role, content, created_at
            FROM conversations
            WHERE session_id = ?
            ORDER BY message_id ASC
            """,
            (session_id,),
        )
        rows = cur.fetchall()
        return [
            {
                "role": r["role"],
                "content": r["content"],
                "message_length": len(r["content"] or ""),
            }
            for r in rows
        ]
    finally:
        conn.close()


# --------------------------------------------------------------------------
# medical_results helpers
# --------------------------------------------------------------------------

def save_medical_result(session_id, symptoms, findings, abnormalities, lab_values, summary):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO medical_results
                (session_id, symptoms, findings, abnormalities, lab_values, summary)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                json.dumps(symptoms or []),
                json.dumps(findings or []),
                json.dumps(abnormalities or []),
                json.dumps(lab_values or {}),
                summary or "",
            ),
        )
        conn.commit()
    finally:
        conn.close()


# --------------------------------------------------------------------------
# memories helpers (backs MemoryAgent)
# --------------------------------------------------------------------------

def save_memory(user_id, session_id, memory_data):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO memories (user_id, session_id, memory_data) VALUES (?, ?, ?)",
            (user_id, session_id, json.dumps(memory_data)),
        )
        conn.commit()
    finally:
        conn.close()


def load_latest_memory(user_id):
    """Returns the most recently saved memory_data dict for this user, or None."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT memory_data FROM memories
            WHERE user_id = ?
            ORDER BY memory_id DESC
            LIMIT 1
            """,
            (user_id,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        return json.loads(row["memory_data"])
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Cross-session lookups (used by the Chat Agent to answer questions about
# previous sessions accurately, straight from SQLite rather than only the
# in-memory capsule).
# --------------------------------------------------------------------------

def get_medical_results_for_user(user_id, exclude_session_number=None):
    """
    Returns every medical_results row ever saved for this user (across all of
    their sessions), oldest first, each tagged with its session_number so the
    Chat Agent can distinguish "current" from "previous" sessions and answer
    comparison questions accurately.
    """
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                s.session_number AS session_number,
                m.symptoms AS symptoms,
                m.findings AS findings,
                m.abnormalities AS abnormalities,
                m.lab_values AS lab_values,
                m.summary AS summary,
                m.created_at AS created_at
            FROM medical_results m
            JOIN sessions s ON s.session_id = m.session_id
            WHERE s.user_id = ?
            ORDER BY s.session_number ASC, m.result_id ASC
            """,
            (user_id,),
        )
        rows = cur.fetchall()

        results = []
        for r in rows:
            if exclude_session_number is not None and r["session_number"] == exclude_session_number:
                continue
            results.append(
                {
                    "session_number": r["session_number"],
                    "symptoms": json.loads(r["symptoms"] or "[]"),
                    "findings": json.loads(r["findings"] or "[]"),
                    "abnormalities": json.loads(r["abnormalities"] or "[]"),
                    "lab_values": json.loads(r["lab_values"] or "{}"),
                    "summary": r["summary"] or "",
                    "created_at": r["created_at"],
                }
            )
        return results
    finally:
        conn.close()


def get_conversation_history_for_user(user_id, exclude_session_number=None, limit_per_session=200):
    """
    Returns conversation messages across ALL of a user's sessions, grouped by
    session_number, oldest session first. Used so the Chat Agent can answer
    "what did we discuss last time" style questions grounded in real data
    while regular per-session chat history (get_history_text) stays isolated
    to the current session for the LLM's main working context.
    """
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT s.session_number AS session_number, c.role AS role, c.content AS content
            FROM conversations c
            JOIN sessions s ON s.session_id = c.session_id
            WHERE s.user_id = ?
            ORDER BY s.session_number ASC, c.message_id ASC
            """,
            (user_id,),
        )
        rows = cur.fetchall()

        by_session = {}
        for r in rows:
            sn = r["session_number"]
            if exclude_session_number is not None and sn == exclude_session_number:
                continue
            by_session.setdefault(sn, [])
            if len(by_session[sn]) < limit_per_session:
                by_session[sn].append({"role": r["role"], "content": r["content"]})

        return [
            {"session_number": sn, "messages": msgs}
            for sn, msgs in sorted(by_session.items())
        ]
    finally:
        conn.close()
