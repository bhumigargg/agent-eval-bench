FROM python:3.12-slim

# No sqlite3 CLI on purpose: Python's built-in sqlite3 module is all you need.
RUN pip install --no-cache-dir pytest==8.4.1 pytest-json-ctrf==0.3.5

WORKDIR /app
COPY shop.db /app/shop.db
