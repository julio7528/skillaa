#!/usr/bin/env python3
"""
Build/deploy an Automation Anywhere Task Bot hierarchy.

This script is generated for the USER to run manually. The assistant/agent must
not execute it. It updates existing repository file IDs only; it does not run bots
and does not create repository files (the create-file API contract has not yet
been supplied).

Install: pip install requests python-dotenv
Run:     python tools/build_hierarchy.py --manifest automation-manifest.json

Never place credentials in the manifest. Set AA_AUTH_TOKEN in .env.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def topological_order(bots: dict[str, Any]) -> list[str]:
    """Return dependencies (children) before their parent; reject cycles/missing IDs."""
    temporary: set[str] = set()
    permanent: set[str] = set()
    ordered: list[str] = []

    def visit(name: str) -> None:
        if name not in bots:
            raise ValueError(f"Dependency references unknown bot: {name}")
        if name in permanent:
            return
        if name in temporary:
            raise ValueError(f"Dependency cycle detected at bot: {name}")
        temporary.add(name)
        for child in bots[name].get("depends_on", []):
            visit(child)
        temporary.remove(name)
        permanent.add(name)
        ordered.append(name)

    for bot_name in bots:
        visit(bot_name)
    return ordered


def validate_manifest(manifest: dict[str, Any], base_dir: Path) -> tuple[dict[str, Any], list[str]]:
    bots = manifest.get("bots")
    if not isinstance(bots, dict) or not bots:
        raise ValueError("Manifest must contain a non-empty 'bots' object")

    for name, config in bots.items():
        if not isinstance(config, dict):
            raise ValueError(f"Bot config must be an object: {name}")
        json_path = base_dir / config["json"]
        if not json_path.is_file():
            raise FileNotFoundError(f"Missing JSON for {name}: {json_path}")
        load_json(json_path)
        # Existing file IDs are mandatory for this observed PUT endpoint.
        if not str(config.get("repository_file_id", "")).strip():
            raise ValueError(
                f"{name} has no repository_file_id. A create-file endpoint is not "
                "documented in this skill yet; do not guess one."
            )
        for child in config.get("depends_on", []):
            if child not in bots:
                raise ValueError(f"{name} depends on unknown bot {child}")

    return bots, topological_order(bots)


def main() -> int:
    parser = argparse.ArgumentParser(description="Update AA Task Bots child-first (no bot execution).")
    parser.add_argument("--manifest", default="automation-manifest.json")
    parser.add_argument("--dry-run", action="store_true", help="Validate and print planned order only.")
    args = parser.parse_args()

    base_dir = Path.cwd()
    manifest_path = Path(args.manifest)
    if not manifest_path.is_absolute():
        manifest_path = base_dir / manifest_path
    manifest = load_json(manifest_path)
    bots, order = validate_manifest(manifest, manifest_path.parent)

    print("Build/deployment order (children before parents):")
    for index, name in enumerate(order, start=1):
        print(f"  {index}. {name} -> {bots[name]['json']}")

    if args.dry_run:
        print("Dry run complete. No HTTP requests were sent.")
        return 0

    load_dotenv(base_dir / ".env")
    base_url = os.getenv("AA_BASE_URL", "").rstrip("/")
    token = os.getenv("AA_AUTH_TOKEN", "")
    if not base_url or not token:
        raise RuntimeError("Set AA_BASE_URL and AA_AUTH_TOKEN in .env")

    session = requests.Session()
    session.headers.update({
        "accept": "*/*",
        "content-type": "application/vnd.aa.taskbot",
        "x-authorization": token,
    })

    # No bot execution is performed. Only repository content PUTs are issued.
    for name in order:
        config = bots[name]
        json_path = manifest_path.parent / config["json"]
        bot_payload = load_json(json_path)
        file_id = str(config["repository_file_id"])
        url = f"{base_url}/v2/repository/files/{file_id}/content"
        response = session.put(
            url,
            params={"hasErrors": "true"},
            json=bot_payload,
            timeout=60,
        )
        if not response.ok:
            # Do not print request headers or token-bearing objects.
            raise RuntimeError(
                f"Update failed for {name}: HTTP {response.status_code}. "
                "Response body omitted; inspect it securely in your local environment."
            )
        print(f"Updated repository content: {name} (HTTP {response.status_code})")

    print("All configured existing bot files were updated. No bots were executed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
