#!/bin/sh
set -eu
test "$(id -u)" = 0 || { echo 'Chạy bằng sudo'; exit 1; }
apt-get update
apt-get install -y python3 python3-venv sqlite3
"${PYTHON:-python3}" -c 'import sys; assert sys.version_info >= (3,11), "Cần Python 3.11+; xem README cho Ubuntu 22.04"'
id vpbgw >/dev/null 2>&1 || useradd --system --home /var/lib/vpb-gateway --shell /usr/sbin/nologin vpbgw
install -d /opt/vpb-gateway /etc/vpb-gateway
install -d -m 0700 -o vpbgw -g vpbgw /var/lib/vpb-gateway
"${PYTHON:-python3}" -m venv /opt/vpb-gateway/.venv
/opt/vpb-gateway/.venv/bin/pip install --require-hashes -r requirements-build.lock
/opt/vpb-gateway/.venv/bin/pip install --no-build-isolation --require-hashes -r requirements.lock
/opt/vpb-gateway/.venv/bin/pip install --no-deps --no-build-isolation --force-reinstall .
test -e /etc/vpb-gateway/config.toml || install -m 0640 -o root -g vpbgw deploy/config.example.toml /etc/vpb-gateway/config.toml
test -e /etc/vpb-gateway/firebase.env || install -m 0640 -o root -g vpbgw deploy/firebase.env.example /etc/vpb-gateway/firebase.env
install -m 0755 deploy/vpbgw /usr/local/bin/vpbgw
install -d -m 0750 -o root -g vpbgw /etc/vpb-gateway/formats /etc/vpb-gateway/formats/examples
install -m 0640 -o root -g vpbgw formats/*.json /etc/vpb-gateway/formats/examples/
install -m 0644 deploy/vpb-gateway.service deploy/vpb-gateway-backup.service deploy/vpb-gateway-backup.timer deploy/vpb-gateway-prune.service deploy/vpb-gateway-prune.timer /etc/systemd/system/
install -m 0755 deploy/backup.sh /opt/vpb-gateway/backup.sh
systemctl daemon-reload
systemctl enable --now vpb-gateway-backup.timer vpb-gateway-prune.timer
cat <<'MSG'
Đã cài xong phần mềm. Các bước tiếp theo:
  (Cách nhanh hơn: chạy setup.sh để được hỏi từng bước.)
  1. sudo nano /etc/vpb-gateway/firebase.env   (điền 4 biến Firebase)
  2. sudo nano /etc/vpb-gateway/config.toml    (tuỳ chọn: Telegram, số tài khoản)
  3. sudo -u vpbgw vpbgw doctor
  4. sudo -u vpbgw vpbgw register --key KEY_CHIA_SE_BIEN_DONG
  5. sudo -u vpbgw vpbgw routes add --name shop --prefix DH --webhook https://ten-mien-cua-ban/webhook
  6. sudo systemctl enable --now vpb-gateway
Hướng dẫn đầy đủ: README.md
MSG
