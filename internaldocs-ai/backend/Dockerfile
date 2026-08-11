FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# sentence-transformers depends on torch. Installing the CPU-only wheel
# explicitly avoids pip pulling multi-GB CUDA libraries we'll never use
# inside a container with no GPU.
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY . .

# Applying migrations before serving is a realistic pattern: it means the
# schema is never out of sync with the code that just started running.
# $PORT is set by hosting platforms like Render (defaults to 8000 for local
# docker-compose, which doesn't set it); --reload only makes sense with
# APP_ENV=development, since it costs file-watching overhead in production.
CMD ["sh", "-c", "alembic upgrade head && if [ \"$APP_ENV\" = development ]; then exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --reload; else exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}; fi"]
