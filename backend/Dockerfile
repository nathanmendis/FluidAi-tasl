FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Poetry
RUN curl -sSL https://install.python-poetry.org | python3 -
ENV PATH="/root/.local/bin:$PATH"

# Configure Poetry to not use virtual environments
RUN poetry config virtualenvs.create false

# Copy dependency files
COPY pyproject.toml poetry.lock* /app/

# Install dependencies (ignoring local project code copying for caching)
RUN poetry install --no-interaction --no-ansi --no-root

# Copy application files
COPY . /app

# Create output directory
RUN mkdir -p /app/outputs

# Expose backend port
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
