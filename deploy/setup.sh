#!/bin/bash
# Prepare a new Ubuntu server once. After this, it installs every new version by itself.
# Needs /etc/gig-credit.env with PORTAL_HOST, DJANGO_SECRET_KEY and, if wanted, the OPENAI_ settings.
# Run on the server: sudo bash setup.sh
set -euo pipefail
REPO=https://github.com/amnforum/Dum-e-Paytm-Gig-Credit.git
export DEBIAN_FRONTEND=noninteractive

if ! swapon --show | grep -q /swapfile; then  # Extra memory on disk, because the server has only 1 GB
    fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
    grep -q /swapfile /etc/fstab || echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi
apt-get update -q
apt-get install -yq python3-venv caddy git curl

id gigcredit &>/dev/null || useradd --system --home /var/lib/gig-credit --shell /usr/sbin/nologin gigcredit
install -d -o gigcredit -g gigcredit -m 750 /var/lib/gig-credit
chown root:root /etc/gig-credit.env && chmod 600 /etc/gig-credit.env

for port in 80 443; do
    iptables -C INPUT -p tcp --dport $port -j ACCEPT 2>/dev/null || iptables -I INPUT 5 -p tcp --dport $port -j ACCEPT
done
netfilter-persistent save
install -d /etc/systemd/system/caddy.service.d
printf '[Service]\nEnvironment=PORTAL_HOST=%s\n' "$(grep ^PORTAL_HOST= /etc/gig-credit.env | cut -d= -f2)" \
    > /etc/systemd/system/caddy.service.d/host.conf

install -d /opt/gig-credit && cd /opt/gig-credit
[ -d .git ] || { git init -q -b live && git remote add origin "$REPO"; }
[ -d .venv ] || python3 -m venv .venv
git fetch -q origin live
git show FETCH_HEAD:deploy/update.sh > /run/gig-credit-update.sh
bash /run/gig-credit-update.sh
deploy/manage.sh setup_demo  # The admin has no password until you set one: deploy/manage.sh changepassword 9000000000

systemctl enable -q --now gig-credit caddy gig-credit-update.timer
echo "Ready"
