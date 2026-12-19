#!/usr/bin/env bash

set -u

SERVICES=(
    postgresql.service
    zabbix-server.service
    apache2.service
    fleet-http.service
    fleet-health.service
    fleet-events.service
    fleet-camera-snapshot.service
)

if [[ "$EUID" -ne 0 ]]; then
    echo "ERROR: Run with sudo."
    exit 1
fi

FAILED=0

echo "===== Fleet Monitoring Services Check ====="

for service in "${SERVICES[@]}"; do
    echo
    echo "Checking: $service"

    if ! systemctl cat "$service" >/dev/null 2>&1; then
        echo "SKIPPED: Service unit not found."
        continue
    fi

    if systemctl is-active --quiet "$service"; then
        echo "OK: Already active."
        continue
    fi

    echo "Starting: $service"

    if systemctl start "$service"; then
        sleep 2
    fi

    if systemctl is-active --quiet "$service"; then
        echo "OK: Started successfully."
    else
        echo "FAILED: Could not activate $service"
        systemctl --no-pager --full status "$service" || true
        FAILED=1
    fi
done

echo
echo "===== Final Status ====="

for service in "${SERVICES[@]}"; do
    if systemctl cat "$service" >/dev/null 2>&1; then
        if systemctl is-active --quiet "$service"; then
            echo "ACTIVE   $service"
        else
            echo "INACTIVE $service"
            FAILED=1
        fi
    fi
done

if [[ "$FAILED" -eq 0 ]]; then
    echo "SUCCESS: All available services are active."
else
    echo "WARNING: Some services are inactive."
fi

exit "$FAILED"
