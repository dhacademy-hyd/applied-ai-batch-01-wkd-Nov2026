#!/bin/bash
set -eu
cd /opt/copilot
set -a
source /etc/copilot.conf
set +a
curl -fsS "https://truststore.pki.rds.amazonaws.com/$AWS_REGION/$AWS_REGION-bundle.pem" -o rds-ca.pem
if [ -n "${1:-}" ]; then
    venv/bin/python deploy/bootstrap.py "$1"
fi
id copilot >/dev/null 2>&1 || useradd --system --shell /sbin/nologin copilot
install -d -o copilot -g copilot /var/lib/copilot
cat >/etc/systemd/system/copilot.service <<'UNIT'
[Unit]
Description=Enterprise Search Copilot
After=network-online.target
Wants=network-online.target
[Service]
User=copilot
WorkingDirectory=/opt/copilot/backend
EnvironmentFile=/etc/copilot.conf
Environment=HOME=/var/lib/copilot
Environment=COPILOT_RUNTIME=/var/lib/copilot
ExecStartPre=/opt/copilot/venv/bin/python -m copilot.index
ExecStart=/opt/copilot/venv/bin/python -m uvicorn copilot.api:app --host 127.0.0.1 --port 8000 --no-access-log
TimeoutStartSec=600
Restart=on-failure
RestartSec=20
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/var/lib/copilot
PrivateTmp=true
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable copilot
systemctl restart copilot
