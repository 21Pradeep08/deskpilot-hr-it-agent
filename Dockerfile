FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /desk
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY models.json download.py ./
RUN python download.py
COPY app ./app
COPY data ./data
COPY db ./db
COPY evaluation ./evaluation
COPY tests ./tests
RUN chown -R 10001 evaluation && mkdir -p /tmp/desk && chown 10001 /tmp/desk
ENV HOME=/tmp/desk PYTEST_ADDOPTS="-o cache_dir=/tmp/desk/pytest-cache"
USER 10001
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
