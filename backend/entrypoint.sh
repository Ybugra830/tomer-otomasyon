#!/bin/sh
set -e

python manage.py migrate --noinput

exec gunicorn tomer_core.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 3 \
    --threads 4 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile -
