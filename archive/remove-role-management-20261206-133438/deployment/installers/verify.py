#!/usr/bin/env python3
"""Verify the Fleet Dashboard module source or installed package."""

import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE = REPO_ROOT / "deployment/zabbix_modules/fleet_dashboard"
INSTALLED = Path("/usr/share/zabbix/modules/fleet_dashboard")

REQUIRED_FILES = [
    "manifest.json",
    "Access.php",
    "RoleManagement.php",
    "Module.php",
    "actions/Api.php",
    "actions/Asset.php",
    "actions/Dashboard.php",
    "views/fleet.dashboard.php",
    "dist/index.html",
]


def verify(root):
    errors = []

    if not root.is_dir():
        return [f"Module directory does not exist: {root}"]

    for relative in REQUIRED_FILES:
        path = root / relative
        if not path.is_file():
            errors.append(f"Missing file: {relative}")

    manifest_path = root / "manifest.json"
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest.get("id") != "fleet_dashboard":
                errors.append("Manifest id is not fleet_dashboard.")
            actions = manifest.get("actions", {})
            for action in ("fleet.api", "fleet.dashboard", "fleet.asset"):
                if action not in actions:
                    errors.append(f"Manifest action missing: {action}")
        except (ValueError, OSError) as exc:
            errors.append(f"Invalid manifest.json: {exc}")

    index_path = root / "dist/index.html"
    if index_path.is_file():
        html = index_path.read_text(encoding="utf-8")
        asset_paths = re.findall(
            r'(?:src|href)="zabbix\.php\?action=fleet\.asset&amp;file=([^"]+)"',
            html
        )
        if not asset_paths:
            errors.append("No fleet.asset JS/CSS references found in dist/index.html.")

        for relative in asset_paths:
            asset = root / "dist" / relative
            if not asset.is_file():
                errors.append(f"Referenced build asset missing: {relative}")

    asset_controller = root / "actions/Asset.php"
    if asset_controller.is_file():
        content = asset_controller.read_text(encoding="utf-8")
        if "dirname(__DIR__).'/dist'" not in content:
            errors.append("Asset.php does not resolve the module-local dist directory.")

    return errors


def main():
    parser = argparse.ArgumentParser(description="Verify Fleet Dashboard module files.")
    parser.add_argument(
        "--installed",
        action="store_true",
        help="Verify the installed Zabbix module instead of repository source.",
    )
    args = parser.parse_args()

    root = INSTALLED if args.installed else SOURCE
    print(f"Checking: {root}")

    errors = verify(root)
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        print(f"Verification failed: {len(errors)} issue(s).")
        return 1

    print("PASS: required module files, manifest and build assets are valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
