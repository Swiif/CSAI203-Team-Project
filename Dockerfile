FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_CONFIG=production \
    DATABASE_PATH=/app/data/quizapp.db \
    PORT=5050

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY deployment/ ./deployment/
RUN mkdir -p /app/data
VOLUME ["/app/data"]

EXPOSE 5050

# --preload builds the app (and sets up the database) once, before the workers start.
# SECRET_KEY must be passed at run time:  docker run -e SECRET_KEY=... -p 5050:5050 quizapp
CMD ["sh", "-c", "gunicorn --chdir src --preload --bind 0.0.0.0:${PORT} --workers 2 app:app"]
