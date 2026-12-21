#!/usr/bin/env python3
"""Validate a BMAD v7.1.0 store (`_bmad-output`) using the project's `tickets.py`.

Usage (from the app repository root):
    python3 validate_bmad_store.py [--project-root .] [--store-root _bmad-output]

Exits 0 when every `program-*`, `initiative-*`, and `backlog` container passes
`tickets.py status` and `tickets.py next` with zero `problems`, `unpinned_after`,
`undeclared_after`, or `order_conflict` entries; exits 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ISSUE_KEYS = ("problems", "unpinned_after", "undeclared_after", "order_conflict")


def discover_containers(store_root: Path) -> list[Path]:
    return sorted(
        p
        for p in store_root.iterdir()
        if p.is_dir()
        and (
            p.name.startswith("program-")
            or p.name.startswith("initiative-")
            or p.name == "backlog"
        )
    )


def validate(project_root: Path, store_root: Path) -> int:
    tickets_py = project_root / "_bmad" / "method" / "scripts" / "tickets.py"
    if not tickets_py.is_file():
        print(f"ERROR: {tickets_py} not found", file=sys.stderr)
        return 1

    if not store_root.is_dir():
        print(f"ERROR: store directory {store_root} not found", file=sys.stderr)
        return 1

    targets = discover_containers(store_root)
    if not targets:
        print("No program-*, initiative-*, or backlog directories found.")
        return 0

    failures: list[str] = []
    for target in targets:
        rel = target.relative_to(store_root)
        for cmd_name in ("status", "next"):
            cmd = [
                "uv",
                "run",
                str(tickets_py),
                "--project-root",
                str(project_root),
                "--no-workspace",
                cmd_name,
                str(target),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                failures.append(
                    f"[{rel}] tickets.py {cmd_name} exited {proc.returncode}:\n"
                    f"{proc.stderr or proc.stdout}"
                )
                continue

            try:
                data = json.loads(proc.stdout)
            except json.JSONDecodeError as exc:
                failures.append(
                    f"[{rel}] tickets.py {cmd_name} returned invalid JSON: {exc}"
                )
                continue

            for key in ISSUE_KEYS:
                val = data.get(key)
                if val:
                    failures.append(
                        f"[{rel}] tickets.py {cmd_name} reported {key}: {json.dumps(val)}"
                    )

        print(f"OK: {rel}")

    if failures:
        print("\nBMad store validation FAILED:", file=sys.stderr)
        for item in failures:
            print(f" - {item}", file=sys.stderr)
        return 1

    print(f"\nValidated {len(targets)} BMad container(s) cleanly.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a BMAD v7.1.0 store.")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path("."),
        help="Path to the app repo holding _bmad/ (default: .)",
    )
    parser.add_argument(
        "--store-root",
        type=Path,
        default=None,
        help="Path to the BMad store directory (default: <project-root>/_bmad-output)",
    )
    args = parser.parse_args()
    project_root = args.project_root.resolve()
    store_root = (args.store_root or (project_root / "_bmad-output")).resolve()
    return validate(project_root, store_root)


if __name__ == "__main__":
    raise SystemExit(main())
