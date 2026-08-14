"""
modules/conversation_manager.py

Conversation persistence backed by SQLite (see modules/db.py).

Previously this class read/wrote sessions/<user_id>/<session_id>/conversation.json.
That JSON persistence has been replaced with SQLite. Existing JSON files are
left on disk untouched (not deleted), but no new data is written to them.

Public method signatures (save_message, load_history, get_history_text) are
unchanged so the rest of the app (Orchestrator, app.py) does not need to
change how it calls this class.
"""

import streamlit as st

from modules import db


class ConversationManager:

    def __init__(self):
        pass

    def _get_auth_user_id(self):
        """
        Resolves the currently authenticated account id from Streamlit
        session state. This is what scopes all conversation data to the
        logged-in user so one account can never see another account's data.
        """
        try:
            return st.session_state.get("auth_user_id")
        except Exception:
            return None

    def _resolve_session_db_id(self, user_id, session_id):
        """
        Maps the app-level (user_id, session_id) pair - where user_id is the
        free-text patient identifier entered in the UI and session_id is the
        session_number (1, 2, 3, ...) - to the underlying SQLite
        users.user_id / sessions.session_id primary keys, creating rows as
        needed.
        """
        auth_user_id = self._get_auth_user_id()

        db_user_id = db.get_or_create_user(auth_user_id, user_id)
        db_session_id = db.get_or_create_session(db_user_id, session_id)

        return db_session_id

    def load_history(self, user_id, session_id):
        print("\nLOADING HISTORY FOR:")
        print("USER:", user_id, "SESSION:", session_id)

        db_session_id = self._resolve_session_db_id(user_id, session_id)
        history = db.load_history(db_session_id)

        print("MESSAGES LOADED:")
        print(len(history))

        return history

    def save_message(self, user_id, session_id, role, content):
        print("\nSAVE MESSAGE CALLED")
        print("USER:", user_id)
        print("ROLE:", role)
        print("CONTENT:", content)

        db_session_id = self._resolve_session_db_id(user_id, session_id)
        db.save_message(db_session_id, role, content)

        print("MESSAGE SAVED TO SQLITE (session_id=%s)" % db_session_id)

    def get_history_text(self, user_id, session_id):
        print("\nLOADING HISTORY TEXT FOR:")
        print("USER:", user_id, "SESSION:", session_id)

        history = self.load_history(user_id, session_id)

        print("\nHISTORY LENGTH:")
        print(len(history))  # debug

        conversation = []

        for msg in history:
            role = msg.get("role")
            content = msg.get("content", "")
            if role == "user":
                conversation.append(f"USER MESSAGE: {content}")
            elif role == "assistant":
                conversation.append(
                    f"ASSISTANT RESPONSE (NOT A FACT SOURCE): {content}"
                )

        text = "\n".join(conversation)

        return text
