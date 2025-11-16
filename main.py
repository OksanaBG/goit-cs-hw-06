#!/usr/bin/env python3
import os
import sys
import json
import socket
import threading
import multiprocessing as mp
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from datetime import datetime

# --------------------- Конфігураційні параметри ----------------------
# Читаємо змінні оточення (або встановлюємо значення за замовчуванням)
HTTP_HOST = os.environ.get("HTTP_HOST", "0.0.0.0")
HTTP_PORT = int(os.environ.get("HTTP_PORT", "3000"))
SOCKET_HOST = os.environ.get("SOCKET_HOST", "0.0.0.0")
SOCKET_PORT = int(os.environ.get("SOCKET_PORT", "5000"))
SOCKET_PROTO = os.environ.get("SOCKET_PROTO", "UDP").upper()  # UDP або TCP

# Параметри підключення до MongoDB
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://mongo:27017")
MONGO_DB = os.environ.get("MONGO_DB", "messagesdb")
MONGO_COLL = os.environ.get("MONGO_COLL", "messages")

# Шлях до директорії з файлами
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


# --------------------- Socket-сервер (UDP або TCP) ---------------------
def run_socket_server():
    """
    Socket-сервер приймає сирі дані форми (HTTP POST → socket),
    перетворює їх у словник, додає дату та зберігає у MongoDB.
    """
    from pymongo import MongoClient

    # Підключення до MongoDB
    client = MongoClient(MONGO_URI)
    db = client[MONGO_DB]
    coll = db[MONGO_COLL]

    # ---------------- UDP-варіант ----------------
    if SOCKET_PROTO == "UDP":
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind((SOCKET_HOST, SOCKET_PORT))
        print(f"[socket] UDP server listening on {SOCKET_HOST}:{SOCKET_PORT}")

        try:
            while True:
                data, addr = sock.recvfrom(4096)

                # Перетворення form-data у словник
                q = parse_qs(data.decode('utf-8', errors='ignore'))

                doc = {
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f"),
                    "username": (q.get("username", [""])[0]).strip(),
                    "message": (q.get("message", [""])[0]).strip(),
                }

                # Збереження в MongoDB
                coll.insert_one(doc)
                print(f"[socket] Saved from {addr}: {doc}")

        except KeyboardInterrupt:
            print("[socket] Shutting down.")
        finally:
            sock.close()

    # ---------------- TCP-варіант ----------------
    else:
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((SOCKET_HOST, SOCKET_PORT))
        server.listen(10)

        print(f"[socket] TCP server listening on {SOCKET_HOST}:{SOCKET_PORT}")

        try:
            while True:
                conn, addr = server.accept()
                with conn:
                    chunks = []

                    # Збираємо всі байти повідомлення
                    while True:
                        buf = conn.recv(4096)
                        if not buf:
                            break
                        chunks.append(buf)

                    payload = b"".join(chunks)
                    q = parse_qs(payload.decode('utf-8', errors='ignore'))

                    doc = {
                        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f"),
                        "username": (q.get("username", [""])[0]).strip(),
                        "message": (q.get("message", [""])[0]).strip(),
                    }

                    coll.insert_one(doc)
                    print(f"[socket] Saved from {addr}: {doc}")

        except KeyboardInterrupt:
            print("[socket] Shutting down.")
        finally:
            server.close()


# -------------------------- HTTP-сервер --------------------------
class SimpleApp(BaseHTTPRequestHandler):

    # Допоміжна функція для читання файлів (HTML/CSS/PNG)
    def _read_file(self, relpath, binary=False):
        path = os.path.join(BASE_DIR, relpath.lstrip("/"))

        if not os.path.isfile(path):
            return None, None

        # Визначення MIME-типу
        ctype = "text/plain; charset=utf-8"
        if path.endswith(".html"):
            ctype = "text/html; charset=utf-8"
        elif path.endswith(".css"):
            ctype = "text/css; charset=utf-8"
        elif path.endswith(".png"):
            ctype = "image/png"

        # Відкриваємо файл: текстовий або бінарний
        mode = "rb" if binary or path.endswith(".png") else "r"

        with open(path, mode) as f:
            data = f.read()

        return ctype, data

    # Відправлення сторінки помилки 404
    def send_error_page(self, code=404):
        ctype, data = self._read_file("error.html")

        if ctype and data:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.end_headers()

            if isinstance(data, str):
                data = data.encode("utf-8")

            self.wfile.write(data)

        else:
            # Резервний варіант, якщо файл відсутній
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Not Found")

    # ------------------ Обробка GET-запитів ------------------
    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path

        # Статичні маршрути
        if route in ("/", "/index.html"):
            ctype, data = self._read_file("index.html")

        elif route == "/message.html":
            ctype, data = self._read_file("message.html")

        elif route == "/style.css":
            ctype, data = self._read_file("style.css")

        elif route == "/logo.png":
            ctype, data = self._read_file("logo.png", binary=True)

        else:
            return self.send_error_page(404)

        if ctype is None:
            return self.send_error_page(404)

        # Відправлення відповіді
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.end_headers()

        if isinstance(data, str):
            data = data.encode("utf-8")

        self.wfile.write(data) 
    # ------------------ Обробка POST-запитів ------------------
    def do_POST(self):
        parsed = urlparse(self.path)

        # Обробляється лише /message
        if parsed.path != "/message":
            return self.send_error_page(404)

        # Зчитуємо тіло форми
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)

        # Надсилаємо дані на socket-сервер
        proto = os.environ.get("SOCKET_PROTO", "UDP").upper()

        if proto == "UDP":
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.sendto(
                body,
                (
                    os.environ.get("SOCKET_TARGET_HOST", "127.0.0.1"),
                    int(os.environ.get("SOCKET_TARGET_PORT", SOCKET_PORT)),
                )
            )
            s.close()

        else:  # TCP
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect(
                (
                    os.environ.get("SOCKET_TARGET_HOST", "127.0.0.1"),
                    int(os.environ.get("SOCKET_TARGET_PORT", SOCKET_PORT)),
                )
            )
            s.sendall(body)
            s.close()

        # Після відправлення переадресовуємо користувача назад на /
        self.send_response(302)
        self.send_header("Location", "/?sent=1")
        self.end_headers()


# Функція запуску HTTP-сервера
def run_http_server():
    server = HTTPServer((HTTP_HOST, HTTP_PORT), SimpleApp)
    print(f"[http] HTTP server listening on {HTTP_HOST}:{HTTP_PORT}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        print("[http] HTTP server stopped.")


# ----------------------------- main() -----------------------------
def main():
    # Запуск сокет-сервера у окремому процесі
    p = mp.Process(target=run_socket_server, daemon=True)
    p.start()

    # Запуск HTTP-сервера у головному процесі
    try:
        run_http_server()
    finally:
        p.terminate()
        p.join()


if __name__ == "__main__":
    main()
