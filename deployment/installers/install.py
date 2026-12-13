#!/usr/bin/env python3
"""Controlled overlay installer for the Zabbix Fleet Dashboard module."""

import argparse
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE = REPO_ROOT / "deployment/zabbix_modules/fleet_dashboard"
TARGET = Path("/usr/share/zabbix/modules/fleet_dashboard")
BACKUP_ROOT = Path("/var/backups/zabbix-fleet-dashboard")

BACKUP_PATTERN = re.compile(r"(\.bak(?:[-_.]|$)|\.before_)", re.IGNORECASE)


def collect_files():
    if not SOURCE.is_dir():
        raise RuntimeError(f"Source module not found: {SOURCE}")

    active_files = [
        "manifest.json",
        "Access.php",
                "Module.php",
        "actions/Api.php",
        "actions/Asset.php",
        "actions/Dashboard.php",
        "views/fleet.dashboard.php",
    ]

    files = [SOURCE / name for name in active_files]

    dist_root = SOURCE / "dist"
    if not dist_root.is_dir() or dist_root.is_symlink():
        raise RuntimeError("Frontend dist directory is missing or invalid.")

    for path in sorted(dist_root.rglob("*")):
        if path.is_symlink():
            raise RuntimeError(f"Symlinks are not allowed in dist: {path}")
        if path.is_file():
            files.append(path)

    missing = [str(p.relative_to(SOURCE)) for p in files if not p.is_file()]
    if missing:
        raise RuntimeError("Required source files missing: " + ", ".join(missing))

    if not (SOURCE / "dist/index.html").is_file():
        raise RuntimeError("Frontend dist/index.html is missing.")

    return files


def copy_overlay(files, target):
    target.mkdir(parents=True, exist_ok=True)
    os.chown(target, 0, 0)
    os.chmod(target, 0o755)

    dist_target = target / "dist"
    if dist_target.is_symlink():
        raise RuntimeError(f"Refusing to replace symlink: {dist_target}")
    if dist_target.exists():
        shutil.rmtree(dist_target)

    directories = {target}
    for source_file in files:
        relative = source_file.relative_to(SOURCE)
        destination = target / relative

        parent = destination.parent
        missing_parents = []
        current = parent
        while current != target and not current.exists():
            missing_parents.append(current)
            current = current.parent

        for directory in reversed(missing_parents):
            directory.mkdir(exist_ok=True)
            os.chown(directory, 0, 0)
            os.chmod(directory, 0o755)
            directories.add(directory)

        if destination.exists() and destination.is_dir():
            raise RuntimeError(f"Expected a file but found a directory: {destination}")

        shutil.copy2(source_file, destination)
        os.chown(destination, 0, 0)
        os.chmod(destination, 0o644)

    for directory in directories:
        os.chown(directory, 0, 0)
        os.chmod(directory, 0o755)


def main():
    parser = argparse.ArgumentParser(
        description="Install/update the Fleet Dashboard Zabbix module."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Perform installation. Without this option, only show the plan.",
    )
    args = parser.parse_args()

    try:
        files = collect_files()
        print(f"Source: {SOURCE}")
        print(f"Target: {TARGET}")
        print(f"Files to copy: {len(files)}")
        for path in files:
            print(f"  {path.relative_to(SOURCE)}")

        if not args.apply:
            print("\nDRY-RUN: no files changed. Use --apply to install.")
            return 0

        if os.geteuid() != 0:
            raise RuntimeError("Installation requires root. Run with sudo.")

        if TARGET.exists() and (not TARGET.is_dir() or TARGET.is_symlink()):
            raise RuntimeError(f"Target is not a normal directory: {TARGET}")

        TARGET.parent.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        rollback_parent = Path(tempfile.mkdtemp(
            prefix=".fleet-dashboard-rollback-",
            dir=str(TARGET.parent)
        ))
        rollback_copy = rollback_parent / "module"
        had_previous = TARGET.exists()

        backup_path = None
        try:
            if had_previous:
                shutil.copytree(TARGET, rollback_copy, symlinks=True)

                BACKUP_ROOT.mkdir(parents=True, exist_ok=True)
                backup_path = BACKUP_ROOT / (
                    f"fleet_dashboard-{timestamp}-{os.getpid()}"
                )
                shutil.copytree(TARGET, backup_path, symlinks=True)
                print(f"BACKUP: {backup_path}")

            legacy_assets = TARGET / "assets"

            if legacy_assets.is_symlink():
                raise RuntimeError(
                    f"Refusing to remove legacy assets symlink: {legacy_assets}"
                )

            if legacy_assets.exists():
                if not legacy_assets.is_dir():
                    raise RuntimeError(
                        f"Legacy assets path is not a directory: {legacy_assets}"
                    )
                shutil.rmtree(legacy_assets)
                print(f"REMOVED LEGACY ASSETS: {legacy_assets}")

            copy_overlay(files, TARGET)
            print(f"INSTALLED: {TARGET}")
            print("NOTE: Existing files not present in source were preserved.")

        except Exception:
            print("ERROR: installation failed; restoring previous module.",
                  file=sys.stderr)
            if TARGET.exists():
                shutil.rmtree(TARGET)
            if had_previous and rollback_copy.exists():
                shutil.copytree(rollback_copy, TARGET, symlinks=True)
            raise
        finally:
            shutil.rmtree(rollback_parent, ignore_errors=True)

        return 0

    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
