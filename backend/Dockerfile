FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Bağımlılıkları kur
COPY requirements.txt /app/
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

# Uygulama kodunu kopyala
COPY . /app/

# Non-root kullanıcı oluştur ve dizin izinlerini ayarla
RUN addgroup --system appgroup \
    && adduser --system --ingroup appgroup --no-create-home appuser \
    && sed -i 's/\r$//' /app/entrypoint.sh \
    && chmod +x /app/entrypoint.sh \
    && mkdir -p /app/staticfiles /app/media \
    && SECRET_KEY=build-time-collectstatic-placeholder-secret-key-0123456789 \
       DEBUG=False \
       ALLOWED_HOSTS=localhost \
       python manage.py collectstatic --noinput \
    && chown -R appuser:appgroup /app/staticfiles /app/media

USER appuser

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
