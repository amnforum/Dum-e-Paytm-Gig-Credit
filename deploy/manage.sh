#!/bin/bash
# Run a Django command on the server, with the server's settings: sudo /opt/gig-credit/deploy/manage.sh changepassword 9000000000
set -euo pipefail
set -a; . /etc/gig-credit.env; set +a
export DJANGO_SETTINGS_MODULE=portal.production PYTHONDONTWRITEBYTECODE=1
cd /opt/gig-credit/backend
exec runuser -u gigcredit -- ../.venv/bin/python manage.py "$@"
