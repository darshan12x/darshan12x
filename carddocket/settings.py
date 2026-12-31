"""Where everything private lives: one folder that only you can read. Nothing is ever written next to the code."""
import json, os, threading

DATA = os.path.expanduser(os.environ.get("CARDDOCKET_DATA") or "~/.carddocket")
LOCK = threading.Lock()


def path(name):
    os.makedirs(DATA, mode=0o700, exist_ok=True)
    return os.path.join(DATA, name)


def save(name, data):
    """Readable by you only, and never half written."""
    p = path(name)
    with os.fdopen(os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
        f.write(data if isinstance(data, bytes) else json.dumps(data).encode())
    os.replace(p + ".tmp", p)


def load(name):
    try:
        with open(path(name)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def read():
    return load("settings.json")


def change(**new):
    with LOCK:
        save("settings.json", {k: v for k, v in dict(read(), **new).items() if v is not None})
