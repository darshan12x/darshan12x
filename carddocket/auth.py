"""LAN login. The password is stored as a hash in the private data folder, never in the unit file."""
import getpass, hashlib, hmac, os, secrets, sys, time
import settings

COOKIE = "carddocket"
ITER = 200_000
SESSION_SECS = 12 * 60 * 60


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), ITER).hex()
    return dict(salt=salt, hash=digest, iter=ITER)


def verify(password, record):
    if not record or not password:
        return False
    try:
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), record["salt"].encode(), int(record.get("iter") or ITER)).hex()
    except (KeyError, TypeError, ValueError):
        return False
    return hmac.compare_digest(digest, record.get("hash") or "")


def stored():
    return settings.read().get("login")


def password_ok(password):
    env = os.environ.get("CARDDOCKET_PASSWORD")
    if env:
        return hmac.compare_digest(hashlib.sha256(password.encode()).digest(), hashlib.sha256(env.encode()).digest())
    return verify(password, stored())


def configured():
    return bool(os.environ.get("CARDDOCKET_PASSWORD") or stored())


def save_password(password):
    if len(password) < 8:
        raise ValueError("Use a password of at least 8 characters")
    settings.change(login=hash_password(password))


class Sessions:
    def __init__(self):
        self._live = {}

    def open(self):
        token = secrets.token_urlsafe(32)
        self._live[token] = time.time() + SESSION_SECS
        return token

    def valid(self, token):
        until = self._live.get(token or "")
        if not until:
            return False
        if until < time.time():
            self._live.pop(token, None)
            return False
        return True

    def close(self, token):
        self._live.pop(token or "", None)


def cookie_token(header):
    for part in (header or "").split(";"):
        name, _, value = part.strip().partition("=")
        if name == COOKIE:
            return value
    return ""


def set_cookie(token):
    return f"{COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_SECS}"


def clear_cookie():
    return f"{COOKIE}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"


def set_password_cli():
    os.umask(0o077)
    first = getpass.getpass("New CardDocket login password: ")
    second = getpass.getpass("Again: ")
    if first != second:
        sys.exit("Those passwords did not match.")
    try:
        save_password(first)
    except ValueError as e:
        sys.exit(str(e))
    print(f"Password saved in {settings.DATA}. It is stored as a hash, not as the password itself.")
    return 0


if __name__ == "__main__":
    sys.exit(set_password_cli() if sys.argv[1:2] == ["set-password"] else 1)
