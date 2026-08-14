"""
modules/auth.py

Basic username/password authentication backed by the SQLite auth_users
table. Passwords are never stored in plaintext - PBKDF2-HMAC-SHA256 with a
random per-user salt is used (stdlib-only, no extra dependency required).
"""

import hashlib
import hmac
import os
import secrets

from modules import db

PBKDF2_ITERATIONS = 200_000


def hash_password(password):
    """Returns a 'salt$hash' string suitable for storing in password_hash."""
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return f"{salt}${derived.hex()}"


def verify_password(password, stored_hash):
    """Compares a plaintext password against a stored 'salt$hash' value."""
    try:
        salt, hex_digest = stored_hash.split("$", 1)
    except (ValueError, AttributeError):
        return False

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return hmac.compare_digest(derived.hex(), hex_digest)


def register_user(username, password):
    """
    Creates a new auth_users row.
    Returns (success: bool, message: str).
    """
    username = (username or "").strip()

    if not username or not password:
        return False, "Username and password are required."

    if len(password) < 6:
        return False, "Password must be at least 6 characters long."

    if db.get_auth_user_by_username(username):
        return False, "That username is already taken."

    password_hash = hash_password(password)
    auth_user_id = db.create_auth_user(username, password_hash)

    if auth_user_id is None:
        return False, "That username is already taken."

    return True, "Account created successfully. You can now log in."


def login_user(username, password):
    """
    Verifies credentials.
    Returns (auth_user_id, username) on success, or (None, error_message) on failure.
    """
    username = (username or "").strip()

    user = db.get_auth_user_by_username(username)

    if user is None:
        return None, "Invalid username or password."

    if not user.get("is_active", 1):
        return None, "This account has been deactivated."

    if not verify_password(password, user["password_hash"]):
        return None, "Invalid username or password."

    return user["auth_user_id"], "Login successful."
