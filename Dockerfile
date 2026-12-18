FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PORT=8000
EXPOSE 8000
# pass the key at runtime: docker run -e ANTHROPIC_API_KEY=... -p 8000:8000 unicel-ai
CMD ["sh", "-c", "uvicorn server:app --host 0.0.0.0 --port ${PORT}"]
