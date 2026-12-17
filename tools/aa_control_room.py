#!/usr/bin/env python3
"""Read-only Automation 360 Control Room inspection helpers.

Reads AA_BASE_URL and AA_AUTH_TOKEN from .env. This helper only performs GET
requests for Global Value metadata, repository file metadata, and dependencies.
It never downloads bot content, updates bots, or runs bots.

Install: pip install requests python-dotenv
Examples:
  python tools/aa_control_room.py global-values
  python tools/aa_control_room.py bot 102825716
  python tools/aa_control_room.py dependencies 102825716 --recursive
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


class ControlRoomClient:
    def __init__(self, base_url: str, token: str, timeout: int = 30) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "accept": "application/json",
            "x-authorization": token,
        })

    def get_json(self, path: str) -> dict[str, Any]:
        response = self.session.get(
            f"{self.base_url}{path}", timeout=self.timeout
        )
        if not response.ok:
            raise RuntimeError(f"Control Room GET failed: HTTP {response.status_code} ({path})")
        try:
            payload = response.json()
        except ValueError as exc:
            raise RuntimeError(f"Control Room returned non-JSON content for {path}") from exc
        if not isinstance(payload, dict):
            raise RuntimeError(f"Unexpected response shape for {path}: expected JSON object")
        return payload

    def list_global_values(self) -> list[dict[str, Any]]:
        payload = self.get_json("/v1/globalvalues/basic/list")
        values = payload.get("list")
        if not isinstance(values, list):
            raise RuntimeError("Global Values response does not contain a 'list' array")
        return values

    def get_bot_metadata(self, file_id: str) -> dict[str, Any]:
        return self.get_json(f"/v2/repository/files/{file_id}")

    def get_bot_dependencies(self, file_id: str) -> list[dict[str, Any]]:
        payload = self.get_json(f"/v2/repository/files/{file_id}/dependencies")
        dependencies = payload.get("dependencies")
        if not isinstance(dependencies, list):
            raise RuntimeError("Dependencies response does not contain a 'dependencies' array")
        return dependencies

    def get_recursive_dependencies(self, root_file_id: str) -> list[dict[str, Any]]:
        """Walk dependency endpoints recursively; return unique file records."""
        visited: set[str] = set()
        records: list[dict[str, Any]] = []
        pending = [str(root_file_id)]
        while pending:
            current_id = pending.pop(0)
            if current_id in visited:
                continue
            visited.add(current_id)
            for item in self.get_bot_dependencies(current_id):
                if not isinstance(item, dict):
                    continue
                dependency_id = str(item.get("id", "")).strip()
                if dependency_id and dependency_id not in {r.get("id") for r in records}:
                    records.append(item)
                # Recursively inspect Task Bots; avoid non-bot files.
                if dependency_id and item.get("type") == "application/vnd.aa.taskbot" and dependency_id not in visited:
                    pending.append(dependency_id)
        return records


def safe_print(payload: Any) -> None:
    """Print JSON while redacting common credential and signed-URL fields."""
    sensitive = {"x-authorization", "authorization", "cookie", "set-cookie", "token", "access_token"}

    def redact(value: Any) -> Any:
        if isinstance(value, dict):
            result = {}
            for key, child in value.items():
                if key.lower() in sensitive:
                    result[key] = "[REDACTED]"
                elif key.lower() == "url" and isinstance(child, str) and "download" in child.lower():
                    result[key] = "[DOWNLOAD URL REDACTED]"
                else:
                    result[key] = redact(child)
            return result
        if isinstance(value, list):
            return [redact(item) for item in value]
        return value

    print(json.dumps(redact(payload), ensure_ascii=False, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only Automation 360 Control Room inspection")
    parser.add_argument("command", choices=["global-values", "bot", "dependencies"])
    parser.add_argument("file_id", nargs="?", help="Repository file ID for bot/dependencies commands")
    parser.add_argument("--recursive", action="store_true", help="Recursively inspect Task Bot dependencies")
    parser.add_argument("--env-file", default=".env")
    args = parser.parse_args()

    load_dotenv(Path(args.env_file))
    base_url = os.getenv("AA_BASE_URL", "").strip()
    token = os.getenv("AA_AUTH_TOKEN", "").strip()
    if not base_url or not token:
        raise RuntimeError("Set AA_BASE_URL and AA_AUTH_TOKEN in .env")
    if args.command in {"bot", "dependencies"} and not args.file_id:
        parser.error(f"{args.command} requires file_id")

    client = ControlRoomClient(base_url, token)
    if args.command == "global-values":
        safe_print({"list": client.list_global_values()})
    elif args.command == "bot":
        safe_print(client.get_bot_metadata(args.file_id))
    else:
        data = (
            client.get_recursive_dependencies(args.file_id)
            if args.recursive else client.get_bot_dependencies(args.file_id)
        )
        safe_print({"dependencies": data})
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
