"""Passwords of the team accounts, stored only as a salted hash (never in clear).

The CRM screens ask each person for their own name and password. The customer space and the
website never do: the customer space is protected by its private link.
"""
import hashlib
import hmac
import secrets

ITERATIONS = 200_000          # slows down password guessing


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERATIONS)
    return f"{salt}${digest.hex()}"


def check_password(password: str, stored: str | None) -> bool:
    if not stored or "$" not in stored:
        return False
    salt = stored.split("$", 1)[0]
    try:
        return hmac.compare_digest(hash_password(password, salt), stored)
    except ValueError:            # damaged value in the database
        return False
