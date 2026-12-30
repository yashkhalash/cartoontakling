FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY server.py voice.py brain.py ears.py live.py speakers.py phrases.json ./
COPY web ./web
COPY fixed_lines ./fixed_lines
USER nobody
CMD ["python", "server.py"]
