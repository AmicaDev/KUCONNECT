release: USE_DIRECT_DB=True python manage.py migrate --no-input
web: gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers ${WEB_CONCURRENCY:-2} --timeout 90 --access-logfile - --error-logfile -
