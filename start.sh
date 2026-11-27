#!/usr/bin/env bash
# Render start command:  ./start.sh
# Applies database migrations, then starts the production web server.
set -o errexit
python manage.py migrate --noinput
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 2 --timeout 120
