FROM python:3.12-slim

RUN pip install --no-cache-dir pandas==2.2.3 pytest==8.4.1 pytest-json-ctrf==0.3.5

WORKDIR /app
COPY raw/ /app/raw/
RUN mkdir -p /app/clean
