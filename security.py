
import secrets
import hashlib
import hmac


def generate_session_token():
    return secrets.token_urlsafe(32)


def hash_session_token(token):
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def verify_session_token(token, stored_hash):
    return hmac.compare_digest(
        hash_session_token(token),
        stored_hash
    )
