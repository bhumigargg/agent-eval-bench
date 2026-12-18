FROM python:3.12-slim

RUN command -v git >/dev/null || (apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*)
RUN pip install --no-cache-dir pytest==8.4.1 pytest-json-ctrf==0.3.5 \
 && git config --global user.name "Agent" && git config --global user.email "agent@example.com" \
 && git config --global --add safe.directory '*'

WORKDIR /app
COPY repo.bundle /tmp/repo.bundle
RUN git clone -q -b main /tmp/repo.bundle /app/repo \
 && git -C /app/repo remote remove origin \
 && rm /tmp/repo.bundle
