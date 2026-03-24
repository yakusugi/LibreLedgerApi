#!/bin/bash
# Run this ONCE on the server to set up everything.
# Usage: bash setup-server.sh <db_password> <django_secret_key>

set -e

DB_PASSWORD=${1:?"Usage: $0 <db_password> <django_secret_key>"}
SECRET_KEY=${2:?"Usage: $0 <db_password> <django_secret_key>"}
SERVER_IP="172.105.194.243"

echo "=== [1/8] Installing system packages ==="
apt-get update -q
apt-get install -y python3 python3-pip python3-venv \
    libmysqlclient-dev pkg-config mysql-server nginx certbot python3-certbot-nginx

echo "=== [2/8] Setting up MySQL ==="
mysql -u root <<EOF
CREATE DATABASE IF NOT EXISTS libreledger_api CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'libreledger_user'@'localhost' IDENTIFIED BY '${DB_PASSWORD}';
GRANT ALL PRIVILEGES ON libreledger_api.* TO 'libreledger_user'@'localhost';
FLUSH PRIVILEGES;
EOF

echo "=== [3/8] Setting up project directory ==="
mkdir -p /opt/libreledger-api
mkdir -p /var/log/libreledger-api

echo "=== [4/8] Creating .env file ==="
cat > /opt/libreledger-api/.env <<EOF
SECRET_KEY=${SECRET_KEY}
DEBUG=False
ALLOWED_HOSTS=api.libreledger.com,${SERVER_IP}
DB_NAME=libreledger_api
DB_USER=libreledger_user
DB_PASSWORD=${DB_PASSWORD}
DB_HOST=localhost
DB_PORT=3306
GOOGLE_SERVICE_ACCOUNT_JSON=/opt/libreledger-api/service-account.json
SKIP_PLAY_VERIFY=0
EOF

echo "=== [5/8] Creating Python virtual environment ==="
python3 -m venv /opt/libreledger-api/venv
/opt/libreledger-api/venv/bin/pip install --quiet --upgrade pip
/opt/libreledger-api/venv/bin/pip install --quiet -r /opt/libreledger-api/requirements.txt

echo "=== [6/8] Running migrations ==="
cd /opt/libreledger-api
/opt/libreledger-api/venv/bin/python manage.py migrate
/opt/libreledger-api/venv/bin/python manage.py collectstatic --noinput

echo "=== [7/8] Setting up systemd service ==="
cp /opt/libreledger-api/deploy/libreledger-api.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable libreledger-api
systemctl start libreledger-api

echo "=== [8/8] Setting up nginx ==="
cp /opt/libreledger-api/deploy/nginx-api.conf /etc/nginx/sites-available/libreledger-api
ln -sf /etc/nginx/sites-available/libreledger-api /etc/nginx/sites-enabled/libreledger-api
nginx -t && systemctl reload nginx

echo ""
echo "✅ Server setup complete!"
echo ""
echo "Next steps:"
echo "  1. Point api.libreledger.com DNS → ${SERVER_IP}"
echo "  2. Run: certbot --nginx -d api.libreledger.com"
echo "  3. Upload service-account.json to /opt/libreledger-api/"
echo "  4. Create a Django admin user: cd /opt/libreledger-api && venv/bin/python manage.py createsuperuser"
