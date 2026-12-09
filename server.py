"""SoundCloud -> Discord Rich Presence. Без сторонніх бібліотек."""
import json
import os
import re
import socket
import struct
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

CLIENT_ID = "ВСТАВ_СЮДИ_APPLICATION_ID"  # або впиши ID у файл client_id.txt поруч
PORT = 47601
_here = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
ID_FILE = os.path.join(_here, "client_id.txt")


def _read_id():
    """Дістає цифри ID з файлу, навіть якщо там лапки, пробіли чи інше кодування."""
    try:
        raw = open(ID_FILE, "rb").read()
    except OSError:
        return None
    for enc in ("utf-8-sig", "utf-16", "cp1251"):
        try:
            found = re.search(r"\d{15,25}", raw.decode(enc))
        except UnicodeError:
            continue
        if found:
            return found.group()
    return None


CLIENT_ID = _read_id() or CLIENT_ID
EXPIRE = 90         # секунд без сигналу від браузера -> прибрати статус


class Discord:
    def __init__(self):
        self.conn = None

    def _open(self):
        for i in range(10):
            try:
                if os.name == "nt":
                    return open(rf"\\?\pipe\discord-ipc-{i}", "r+b", buffering=0)
                base = os.environ.get("XDG_RUNTIME_DIR") or os.environ.get("TMPDIR") or "/tmp"
                s = socket.socket(socket.AF_UNIX)
                s.settimeout(5)
                s.connect(os.path.join(base, f"discord-ipc-{i}"))
                return s.makefile("rwb", buffering=0)
            except OSError:
                continue
        raise OSError("Discord не запущений")

    def _read(self, size):
        data = b""
        while len(data) < size:
            chunk = self.conn.read(size - len(data))
            if not chunk:
                raise OSError("Discord закрив з'єднання")
            data += chunk
        return data

    def _request(self, opcode, payload):
        body = json.dumps(payload).encode()
        self.conn.write(struct.pack("<II", opcode, len(body)) + body)
        op, size = struct.unpack("<II", self._read(8))
        reply = json.loads(self._read(size))
        if op == 2 or reply.get("evt") == "ERROR":
            raise OSError(f"Discord відповів помилкою: {reply}")

    def set_activity(self, activity):
        try:
            if self.conn is None:
                self.conn = self._open()
                self._request(0, {"v": 1, "client_id": CLIENT_ID})
                print("Підключено до Discord")
            self._request(1, {
                "cmd": "SET_ACTIVITY",
                "args": {"pid": os.getpid(), "activity": activity},
                "nonce": str(uuid.uuid4()),
            })
            return True
        except (OSError, ValueError) as e:
            print("Помилка:", e)
            if self.conn:
                self.conn.close()
            self.conn = None
            return False


discord = Discord()
state = {"key": None, "start": 0, "seen": 0}


def clear():
    if state["key"] and discord.set_activity(None):
        print("Статус прибрано")
    state["key"] = None


def update(data):
    if not data.get("playing"):
        clear()
        return
    title = str(data.get("title", ""))[:128].ljust(2)
    artist = str(data.get("artist", ""))[:128].ljust(2)
    position = float(data.get("position", 0))
    duration = float(data.get("duration", 0))
    now = time.time()
    state["seen"] = now
    start = int(now - position)
    key = (title, artist, int(duration))
    # Оновлюємо тільки при новому треку або перемотуванні
    if state["key"] == key and abs(start - state["start"]) <= 3:
        return
    activity = {"type": 2, "details": title, "state": artist,
                "timestamps": {"start": start}}
    if duration > 0:
        activity["timestamps"]["end"] = start + int(duration)
    art = str(data.get("art", ""))
    if art.startswith("https://") and len(art) <= 256:
        activity["assets"] = {"large_image": art}
    url = str(data.get("url", ""))
    if url.startswith("https://soundcloud.com/") and len(url) <= 512:
        activity["buttons"] = [{"label": "Слухати на SoundCloud", "url": url}]
    if discord.set_activity(activity):
        state.update(key=key, start=start)
        print(f"{artist} - {title}")


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def do_POST(self):
        # Заголовок не дає звичайним сайтам підміняти твій статус
        if self.headers.get("X-SC-Presence") != "1":
            self.send_error(403)
            return
        try:
            size = min(int(self.headers.get("Content-Length", 0)), 4096)
            data = json.loads(self.rfile.read(size))
            update(data)
        except (ValueError, TypeError, AttributeError, OverflowError):
            self.send_error(400)
            return
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


def ask_id():
    """Питає ID у вікні й зберігає його поруч з програмою."""
    while True:
        value = input("Встав Application ID з Discord Developer Portal і натисни Enter: ")
        value = value.strip().strip('"\'')
        if re.fullmatch(r"\d{15,25}", value):
            try:
                with open(ID_FILE, "w", encoding="utf-8") as f:
                    f.write(value)
            except OSError:
                print("Не вдалося зберегти, ID доведеться вводити знову наступного разу.")
            return value
        print("Це не схоже на ID: потрібні лише цифри (17-19 штук). Спробуй ще раз.")


def main():
    global CLIENT_ID
    if not CLIENT_ID.isdigit():
        try:
            CLIENT_ID = ask_id()
        except EOFError:
            return
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    server.timeout = 1
    print("Працює. Не закривай це вікно.")
    while True:
        server.handle_request()
        if state["key"] and time.time() - state["seen"] > EXPIRE:
            clear()


if __name__ == "__main__":
    main()
