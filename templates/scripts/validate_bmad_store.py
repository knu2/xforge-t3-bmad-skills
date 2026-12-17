#!/usr/bin/env python3
"""Validate a BMAD v7.1+ store (`_bmad-output`) using the project's `tickets.py`.

Usage (from the app repository root):
    python3 validate_bmad_store.py [--project-root .] [--store-root _bmad-output] [--strict-trace]

Exits 0 when every `program-*`, `initiative-*`, and `backlog` container passes
`tickets.py status` and `tickets.py next` with zero `problems`, `unpinned_after`,
`undeclared_after`, or `order_conflict` entries (plus `tickets.py trace` on
BMAD v7.2+, advisory unless `--strict-trace` is passed); exits 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ISSUE_KEYS = ("problems", "unpinned_after", "undeclared_after", "order_conflict")
TRACE_ISSUE_KEYS = (
    "uncovered_ids",
    "dangling_covers",
    "covers_drift",
    "unmapped_okrs",
    "missing_context",
)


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


def supports_trace(tickets_py: Path) -> bool:
    proc = subprocess.run(
        ["uv", "run", str(tickets_py), "trace", "--help"],
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0


def validate(
    project_root: Path,
    store_root: Path,
    *,
    strict_trace: bool = False,
    skip_trace: bool = False,
) -> int:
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

    has_trace = (not skip_trace) and supports_trace(tickets_py)
    failures: list[str] = []
    advisories: list[str] = []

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

        if has_trace:
            trace_cmd = [
                "uv",
                "run",
                str(tickets_py),
                "--project-root",
                str(project_root),
                "--no-workspace",
                "trace",
                str(target),
            ]
            tproc = subprocess.run(trace_cmd, capture_output=True, text=True)
            if tproc.returncode != 0:
                msg = (
                    f"[{rel}] tickets.py trace exited {tproc.returncode}:\n"
                    f"{tproc.stderr or tproc.stdout}"
                )
                (failures if strict_trace else advisories).append(msg)
            else:
                try:
                    tdata = json.loads(tproc.stdout)
                    if not tdata.get("clean", True):
                        details = {
                            k: tdata[k] for k in TRACE_ISSUE_KEYS if tdata.get(k)
                        }
                        msg = (
                            f"[{rel}] tickets.py trace reported non-clean coverage: "
                            f"{json.dumps(details)}"
                        )
                        (failures if strict_trace else advisories).append(msg)
                except json.JSONDecodeError as exc:
                    msg = f"[{rel}] tickets.py trace returned invalid JSON: {exc}"
                    (failures if strict_trace else advisories).append(msg)

        print(f"OK: {rel}")

    if advisories:
        print("\nBMad traceability advisories (pass --strict-trace to enforce):")
        for item in advisories:
            print(f" - {item}")

    if failures:
        print("\nBMad store validation FAILED:", file=sys.stderr)
        for item in failures:
            print(f" - {item}", file=sys.stderr)
        return 1

    trace_note = " (with trace)" if has_trace else ""
    print(f"\nValidated {len(targets)} BMad container(s) cleanly{trace_note}.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a BMAD v7.1+ store.")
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
    parser.add_argument(
        "--strict-trace",
        action="store_true",
        help="Fail when BMAD v7.2+ `tickets.py trace` reports `clean: false`.",
    )
    parser.add_argument(
        "--skip-trace",
        action="store_true",
        help="Skip `tickets.py trace` even when available.",
    )
    args = parser.parse_args()
    project_root = args.project_root.resolve()
    store_root = (args.store_root or (project_root / "_bmad-output")).resolve()
    return validate(
        project_root,
        store_root,
        strict_trace=args.strict_trace,
        skip_trace=args.skip_trace,
    )


if __name__ == "__main__":
    raise SystemExit(main())
