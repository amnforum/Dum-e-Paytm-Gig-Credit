#!/bin/bash
# Install the newest version of the `live` branch. A timer runs this every minute. It does only what the change needs.
set -euo pipefail
cd /opt/gig-credit
exec 9>/run/gig-credit-update.lock
flock -n 9 || exit 0

git fetch -q origin live
new=$(git rev-parse FETCH_HEAD)
old=$(cat .git/installed 2>/dev/null || true)
[ "$new" = "$old" ] && exit 0
[ "$new" = "$(cat .git/broken 2>/dev/null)" ] && exit 0  # Already tried, and it did not start

changed() { [ -z "$old" ] || ! git diff --quiet "$old" "$new" -- "$@"; }
healthy() {
    for _ in $(seq 30); do
        curl -sf -o /dev/null -H "Host: $PORTAL_HOST" -H "X-Forwarded-Proto: https" http://127.0.0.1:8000/api/session && return
        sleep 2
    done
    return 1
}
install_version() {  # Bash does not stop at errors inside an `if`, so each step that can fail says so.
    git reset -q --hard "$1" || return 1
    chmod -R a+rX backend frontend deploy
    if changed deploy/requirements.txt; then .venv/bin/pip install -q --no-cache-dir -r deploy/requirements.txt || return 1; fi
    if changed backend/credit/migrations; then deploy/manage.sh migrate --noinput || return 1; fi
    if changed deploy/gig-credit.service deploy/gig-credit-update.service deploy/gig-credit-update.timer; then
        install -m 644 deploy/*.service deploy/*.timer /etc/systemd/system/
        systemctl daemon-reload
    fi
    if changed deploy/Caddyfile; then
        install -m 644 deploy/Caddyfile /etc/caddy/Caddyfile
        systemctl restart caddy
    fi
    if changed backend deploy/requirements.txt deploy/gig-credit.service; then systemctl restart gig-credit; fi
}

PORTAL_HOST=$(grep ^PORTAL_HOST= /etc/gig-credit.env | cut -d= -f2)
if install_version "$new" && healthy; then
    echo "$new" > .git/installed
    echo "Installed $(cat source.txt)"
else
    echo "$new" > .git/broken
    echo "This version did not start. Going back to the one before" >&2
    if [ -n "$old" ]; then git reset -q --hard "$old"; systemctl restart gig-credit; fi
    exit 1
fi
