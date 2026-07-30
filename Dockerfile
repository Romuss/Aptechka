FROM python:3.12-slim

WORKDIR /app

# Timezone inside the container — must match TIMEZONE in .env so APScheduler
# and date.today() see the same clock as the configured queue hour.
ENV TZ=Europe/Moscow
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Install OS tzdata and set it (so date.today() in Docker uses MSK).
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime \
    && echo $TZ > /etc/timezone \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create data directory and non-root user
RUN mkdir -p /app/data \
    && useradd --create-home --uid 1000 appuser \
    && chown -R appuser:appuser /app

USER appuser

# Run bot via entrypoint that runs migrations then the bot
CMD ["python", "-m", "bot.main"]
