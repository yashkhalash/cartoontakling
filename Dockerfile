FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY server.py voice.py brain.py ears.py ./
COPY web ./web
USER nobody
CMD ["python", "server.py"]
