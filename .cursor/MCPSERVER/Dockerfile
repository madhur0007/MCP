FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir uv \
    && uv venv \
    && uv pip install -r requirements.txt

COPY server.py .

EXPOSE 8000

CMD ["/app/.venv/bin/python", "server.py"]
