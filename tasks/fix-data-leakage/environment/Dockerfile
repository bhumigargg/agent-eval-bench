FROM python:3.12-slim

RUN pip install --no-cache-dir pandas==2.2.3 numpy==2.1.3 scikit-learn==1.5.2 \
    pytest==8.4.1 pytest-json-ctrf==0.3.5

WORKDIR /app
COPY train.py /app/train.py
COPY data/ /app/data/
