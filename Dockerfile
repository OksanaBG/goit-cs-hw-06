# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Встановлюємо лише необхідне
RUN pip install --no-cache-dir pymongo

# Копіюємо файли застосунку
COPY main.py index.html message.html error.html style.css logo.png ./

# Значення за замовчуванням
ENV HTTP_HOST=0.0.0.0 \
    HTTP_PORT=3000 \
    SOCKET_HOST=0.0.0.0 \
    SOCKET_PORT=5000 \
    SOCKET_PROTO=UDP \
    MONGO_URI=mongodb://mongo:27017 \
    MONGO_DB=messagesdb \
    MONGO_COLL=messages

# Не запускати під root — краще для безпеки
RUN useradd -ms /bin/bash appuser && chown -R appuser /app
USER appuser

EXPOSE 3000 5000/udp 5000

CMD ["python", "main.py"]