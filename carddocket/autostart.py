"""Start CardDocket by itself when you log in.   ./start install [--lan] [--tailscale]   and   ./start uninstall"""
import os, subprocess, sys
from xml.sax.saxutils import escape
import settings

HERE, LABEL = os.path.dirname(os.path.abspath(__file__)), "app.carddocket"
PLIST = os.path.expanduser(f"~/Library/LaunchAgents/{LABEL}.plist")
UNIT = os.path.expanduser("~/.config/systemd/user/carddocket.service")


def quiet(*cmd):
    return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def command(args):
    return [sys.executable, "-B", os.path.join(HERE, "server.py"), "--no-browser"] + [a for a in args if a in ("--tailscale", "--lan")]


def plist(args):
    log = escape(settings.path("log.txt"))
    env = "".join(f"<key>{k}</key><string>{escape(os.environ[k])}</string>" for k in ("CARDDOCKET_DATA", "CARDDOCKET_PORT", "CARDDOCKET_HOST", "CARDDOCKET_HOSTS", "CARDDOCKET_LAN") if os.environ.get(k))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>{LABEL}</string>
<key>ProgramArguments</key><array>{"".join(f"<string>{escape(c)}</string>" for c in command(args))}</array>
<key>EnvironmentVariables</key><dict>{env}</dict>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/><key>Umask</key><integer>63</integer>
<key>StandardOutPath</key><string>{log}</string><key>StandardErrorPath</key><string>{log}</string>
</dict></plist>
"""


def unit(args):
    env = "".join(f'Environment="{k}={os.environ[k]}"\n' for k in ("CARDDOCKET_DATA", "CARDDOCKET_PORT", "CARDDOCKET_HOST", "CARDDOCKET_HOSTS", "CARDDOCKET_LAN") if os.environ.get(k))
    run = " ".join('"' + c.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$") + '"' for c in command(args))
    return f"[Unit]\nDescription=CardDocket\nAfter=network-online.target\n\n[Service]\n{env}ExecStart={run}\nRestart=on-failure\nUMask=0077\n\n[Install]\nWantedBy=default.target\n"


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def install(args):
    if sys.platform == "darwin":
        home = os.path.expanduser("~")
        if HERE.startswith(("/Volumes/", *(f"{home}/{d}/" for d in ("Desktop", "Documents", "Downloads")))):
            sys.exit("macOS does not let background apps read this folder. Move carddocket to your home folder, for example ~/carddocket, and run this again.")
        write(PLIST, plist(args))
        quiet("launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}")
        ok = quiet("launchctl", "bootstrap", f"gui/{os.getuid()}", PLIST) or quiet("launchctl", "bootstrap", f"gui/{os.getuid()}", PLIST)
    else:
        write(UNIT, unit(args))
        ok = quiet("systemctl", "--user", "daemon-reload") and quiet("systemctl", "--user", "enable", "--now", "carddocket.service")
    print("CardDocket now starts when you log in:  http://localhost:%s" % (os.environ.get("CARDDOCKET_PORT") or 4840) if ok else "Your system did not accept it. CardDocket still works with ./start")
    return 0 if ok else 1


def uninstall():
    if sys.platform == "darwin":
        quiet("launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}")
        path = PLIST
    else:
        quiet("systemctl", "--user", "disable", "--now", "carddocket.service")
        path = UNIT
    if os.path.exists(path):
        os.remove(path)
    print(f"CardDocket no longer starts by itself. Your data is still in {settings.DATA}")
    return 0


if __name__ == "__main__":
    sys.exit(install(sys.argv[2:]) if sys.argv[1:2] == ["install"] else uninstall())
