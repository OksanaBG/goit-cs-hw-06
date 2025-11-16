# Mini Network App (HTTP + Socket + MongoDB) 
Простий вебзастосунок **без використання фреймворків**, що складається з:

- HTTP-сервера на **порту 3000**
- Socket-сервера (за замовчуванням **UDP**) на **порту 5000**
- Повертає сторінки: `index.html`, `message.html`, `error.html`
- Видає статичні ресурси: `style.css`, `logo.png`
- Обробляє POST `/message`, пересилаючи тіло форми через сокет на Socket-сервер
- Socket-сервер конвертує дані у словник, додає `"date": datetime.now()`, зберігає у MongoDB


---

##  Docker Compose (рекомендовано)

```bash
docker-compose up --build
```

- Застосунок: http://localhost:3000  
- MongoDB: `mongodb://localhost:27017`  
- Дані зберігаються у **іменованому томі** `mongo_data`
---

## Локальний запуск (Python)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install pymongo
python main.py
```

Відкрити у браузері:  
http://localhost:3000

---

##  Docker

Зібрати та запустити один контейнер:

```bash
docker build -t mininetapp:latest .
docker run --rm -p 3000:3000 -p 5000:5000/udp   -e MONGO_URI="mongodb://host.docker.internal:27017"   mininetapp:latest
```

> У цьому режимі необхідно, щоб MongoDB була доступна за адресою `MONGO_URI`.

---

##  Формат збереження документа у MongoDB

```json
{
  "date": "2022-10-29 20:20:58.020261",
  "username": "krabaton",
  "message": "First message"
}
```

Кожен новий POST-запит створює новий документ із актуальною часовою міткою `"date"`.

---

##  Примітки

- Для помилки 404 повертається `error.html`
- Підтримуються статичні файли: `/style.css`, `/logo.png`
- Перемикання сокет-протоколу на TCP:
  ```bash
  export SOCKET_PROTO=TCP
  ```
- Відкриті порти: **3000**, **5000/udp**

---


