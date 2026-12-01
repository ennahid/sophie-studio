FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY sophie ./sophie
COPY assets ./assets
COPY pyproject.toml .
RUN pip install --no-cache-dir --no-deps -e .
CMD ["sophie", "--help"]
