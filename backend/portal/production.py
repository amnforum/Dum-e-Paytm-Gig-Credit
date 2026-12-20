"""Settings for the public server. Secrets and the address come from /etc/gig-credit.env on the server."""

import os

from portal.settings import *  # noqa: F403

DEBUG = False
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
HOST = os.environ["PORTAL_HOST"]
ALLOWED_HOSTS = [HOST]
CSRF_TRUSTED_ORIGINS = [f"https://{HOST}"]

# Caddy handles HTTPS and passes requests on from the same computer.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# Outside the code folder, so that uploading a new version never replaces the accounts.
DATABASES = {"default": {
    "ENGINE": "django.db.backends.sqlite3", "NAME": "/var/lib/gig-credit/db.sqlite3", "OPTIONS": {"timeout": 20}}}

REST_FRAMEWORK = REST_FRAMEWORK | {  # noqa: F405
    "NUM_PROXIES": 1,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle", "rest_framework.throttling.UserRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"login": "20/min", "anon": "120/min", "user": "120/min"},
}
