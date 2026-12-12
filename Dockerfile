FROM python:3.13-slim
WORKDIR /app
COPY service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY service service
COPY alembic.ini .
COPY migrations migrations
EXPOSE 8000
USER 10001:10001
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn service.main:app --host 0.0.0.0 --port 8000"]
