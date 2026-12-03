FROM python:3.11-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN groupadd -g 10001 legacy && useradd -u 10001 -g legacy -M legacy
COPY app ./app
COPY legacy ./legacy
COPY legacy.sha256 .
RUN sha256sum -c legacy.sha256 && chmod -R a-w legacy && chmod -R a+rX legacy
USER 10001:10001
EXPOSE 8080
CMD ["uvicorn","app.server:app","--host","0.0.0.0","--port","8080","--workers","1"]
