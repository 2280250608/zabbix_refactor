#!/usr/bin/env python3
"""Install project systemd units without enabling or starting services."""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "deployment/systemd"
TARGET = Path("/etc/systemd/system")
UNITS = (
    "fleet-http.service",
    "fleet-health.service",
    "fleet-events.service",
    "fleet-camera-snapshot.service",
)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        files = []
        for name in UNITS:
            src = SOURCE / name
            if not src.is_file() or src.is_symlink():
                raise RuntimeError("Invalid source: " + str(src))
            content = src.read_bytes()
            if b"[Unit]" not in content or b"[Service]" not in content or b"ExecStart=" not in content:
                raise RuntimeError("Invalid Unit content: " + name)
            dst = TARGET / name
            if dst.exists() and (dst.is_symlink() or not dst.is_file()):
                raise RuntimeError("Refusing non-regular target: " + str(dst))
            state = "new" if not dst.exists() else (
                "unchanged" if dst.read_bytes() == content else "update"
            )
            print("{}: {}".format(name, state))
            files.append((name, content, dst))
        if not args.apply:
            print("DRY-RUN: no changes made.")
            return 0
        if os.geteuid() != 0:
            raise RuntimeError("Run with sudo.")
        TARGET.mkdir(parents=True, exist_ok=True)
        for name, content, dst in files:
            if dst.exists() and dst.read_bytes() == content:
                continue
            fd, temp_name = tempfile.mkstemp(prefix="."+name+".", dir=str(TARGET))
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.chown(temp_name, 0, 0)
                os.chmod(temp_name, 0o644)
                os.replace(temp_name, str(dst))
            finally:
                if os.path.exists(temp_name):
                    os.unlink(temp_name)
            print("INSTALLED: " + str(dst))
        result = subprocess.run(
            ["systemctl", "daemon-reload"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            universal_newlines=True
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "daemon-reload failed")
        print("SYSTEMD_RELOADED")
        print("No service was enabled, started, stopped or restarted.")
        return 0
    except Exception as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
