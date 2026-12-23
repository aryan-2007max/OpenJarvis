import ctypes
import datetime
import os
import re
import threading
import urllib.parse
import webbrowser
from pathlib import Path

APPS = {"notepad": "notepad", "calculator": "calc", "chrome": "chrome",
        "file explorer": "explorer", "settings": "ms-settings:"}
SITES = {"youtube": "https://youtube.com", "gmail": "https://mail.google.com",
         "whatsapp": "https://web.whatsapp.com", "google": "https://google.com"}
KEYS = {"volume up": (0xAF, 5), "volume down": (0xAE, 5), "mute": (0xAD, 1),
        "unmute": (0xAD, 1), "pause": (0xB3, 1), "resume": (0xB3, 1),
        "next song": (0xB0, 1)}


def _tap(*codes):
    for c in codes:
        ctypes.windll.user32.keybd_event(c, 0, 0, 0)
    for c in reversed(codes):
        ctypes.windll.user32.keybd_event(c, 0, 2, 0)


def _ring():
    import winsound
    for _ in range(5):
        winsound.Beep(1000, 500)


def _installed_apps():
    import json
    import subprocess
    apps = {}
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
             "Get-StartApps | ConvertTo-Json"],
            capture_output=True, encoding="utf-8", timeout=30).stdout
        items = json.loads(out)
        for a in items if isinstance(items, list) else [items]:
            apps[a["Name"].lower()] = (a["Name"], "shell:AppsFolder\\" + a["AppID"])
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    home = Path.home()
    for desk in (home / "Desktop", home / "OneDrive" / "Desktop",
                 Path("C:/Users/Public/Desktop")):
        for f in list(desk.glob("*.lnk")) + list(desk.glob("*.url")):
            apps.setdefault(f.stem.lower(), (f.stem, str(f)))
    return {k: v for k, v in apps.items() if "uninstall" not in k}


def _find_app(name):
    import difflib
    name = re.sub(r"^(?:the|my) ", "", name)
    apps = _installed_apps()
    if name in apps:
        return apps[name]
    partial = [k for k in apps if re.search(rf"\b{re.escape(name)}\b", k)]
    if partial:
        return apps[min(partial, key=len)]
    close = difflib.get_close_matches(name, list(apps), n=1, cutoff=0.8)
    return apps[close[0]] if close else None


def _fetch(url):
    from urllib.request import Request, urlopen
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=8) as response:
        return response.read()


def _headlines():
    import xml.etree.ElementTree as ET
    try:
        root = ET.fromstring(_fetch(
            "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"))
        titles = [i.findtext("title", "").rsplit(" - ", 1)[0]
                  for i in root.findall("./channel/item")[:3]]
    except (OSError, ET.ParseError):
        return "I could not fetch the news, sir."
    return "Top headlines. " + ". ".join(titles) + "."


def _briefing():
    now = datetime.datetime.now()
    parts = [now.strftime("Good day, sir. It is %A, %d %B, %I:%M %p.")]
    try:
        weather = _fetch("https://wttr.in/Lucknow?format=%C,+%t").decode("utf-8")
        parts.append("Weather in Lucknow: " + weather.replace("+", "").strip() + ".")
    except OSError:
        parts.append("The weather is unavailable.")
    parts.append(_headlines())
    notes = Path.home() / "Documents" / "Notes" / "notes.txt"
    if notes.exists():
        lines = notes.read_text("utf-8-sig", errors="replace").split("\n")
        recent = [x.strip() for x in lines if x.strip()][-3:]
        if recent:
            parts.append("Your latest notes: " + ". ".join(recent) + ".")
    return " ".join(parts)


def handle(text):
    """Run a fixed PC command. Return the reply, or None to ask the AI."""
    t = re.sub(r"[^a-z0-9 ]", " ", text.lower())
    t = re.sub(r"\b(hello|hey|hi|jarvis|please|sir|can you|could you)\b", " ", t)
    t = " ".join(t.split())
    if t in ("good morning", "morning briefing", "brief me", "daily briefing"):
        return _briefing()
    if t in ("news", "today s news", "what s the news", "what is the news",
             "what is the news for today", "what is the news of today in india"):
        return _headlines()
    t = t.replace("you tube", "youtube").replace("what s app", "whatsapp")
    t = re.sub(r" (for me|right now|now|app)\b", "", t)
    t = re.sub(r"^(?:i want you to|i want to|will you|would you) ", "", t)
    t = re.sub(r"^(.+?)(?: \1)+$", r"\1", t)
    t = re.sub(r"\b(k series|k sariya|k saria|kesaria|kesria)\b", "kesariya", t)
    if re.search(r"song (?:from|on) youtube$", t) and not re.match(r"(?:open|play) ", t):
        t = "play " + t
    if t.startswith("play ") and "youtube" not in t:
        q = re.sub(r"\b(?:(?:on|in|from) spotify|spotify|the|song|for me)\b", " ", t[5:])
        q = " ".join(q.split())
        if q:
            from openjarvis.cli.jarvis_spotify import play_song
            return play_song(q)
    m = re.fullmatch(r"play (.+) (?:on|in|from) spotify", t)
    if m:
        os.startfile("spotify:search:" + urllib.parse.quote(m.group(1)))
        return f"Searching Spotify for {m.group(1)}, sir."
    if t.startswith("open "):
        found = _find_app(t[5:])
        if found:
            os.startfile(found[1])
            return f"Opening {found[0]}, sir."
    m = re.match(r"(?:open|play) (.+)", t)
    if m and re.search(r"\b(song|songs|music|youtube)\b", t):
        q = re.sub(r"\b(?:(?:on|in|from) youtube|youtube|the|a|song|for me)\b", " ", m.group(1))
        q = " ".join(q.split())
        url = "https://www.youtube.com"
        if q:
            url += "/results?search_query=" + urllib.parse.quote_plus(q)
        if q:
            try:
                from urllib.request import Request, urlopen
                req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
                page = urlopen(req, timeout=10).read().decode("utf-8", "ignore")
                found = re.search(r'"videoRenderer":\{"videoId":"([\w-]{11})"', page)
                if found:
                    url = "https://www.youtube.com/watch?v=" + found.group(1)
            except OSError:
                pass
        webbrowser.open(url)
        return f"Opening YouTube for {q or 'you'}, sir."
    if t.startswith("open "):
        name = t[5:]
        if name in APPS:
            os.startfile(APPS[name])
        elif name in SITES:
            webbrowser.open(SITES[name])
        else:
            return None
        return f"Opening {name}, sir."
    m = re.fullmatch(r"(?:play (.+) on youtube|search youtube for (.+))", t)
    if m:
        q = urllib.parse.quote_plus(m.group(1) or m.group(2))
        webbrowser.open("https://www.youtube.com/results?search_query=" + q)
        return "Here are the YouTube results, sir."
    if t in KEYS:
        code, times = KEYS[t]
        for _ in range(times):
            _tap(code)
        return "Done, sir."
    if t in ("what time is it", "what is the time", "what s the time"):
        return datetime.datetime.now().strftime("It is %I:%M %p, sir.")
    if t in ("what is the date", "what s the date", "what is today s date"):
        return datetime.date.today().strftime("It is %A, %d %B %Y, sir.")
    if t in ("battery", "battery status", "how much battery is left"):
        status = (ctypes.c_ubyte * 12)()
        ctypes.windll.kernel32.GetSystemPowerStatus(status)
        if status[2] > 100:
            return "I cannot read the battery, sir."
        return f"Battery is at {status[2]} percent, sir."
    if t in ("lock the computer", "lock my computer", "lock the pc"):
        ctypes.windll.user32.LockWorkStation()
        return "Locking, sir."
    if t in ("take a screenshot", "take screenshot"):
        _tap(0x5B, 0x2C)
        return "Screenshot saved in Pictures, sir."
    m = re.fullmatch(r"(?:take a note|note down) (.+)", t)
    if m:
        folder = Path.home() / "Documents" / "Notes"
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / "notes.txt", "a", encoding="utf-8") as f:
            f.write(m.group(1) + "\n")
        return "Noted, sir."
    m = re.fullmatch(r"set (?:a )?timer for (\d+) (second|minute)s?", t)
    if m:
        secs = int(m.group(1)) * (60 if m.group(2) == "minute" else 1)
        timer = threading.Timer(secs, _ring)
        timer.daemon = True
        timer.start()
        return f"Timer set for {m.group(1)} {m.group(2)}s, sir."
    return None
