from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from rich.console import Console

from wechat_archive_cli.discover import discover_local
from wechat_archive_cli.util import copytree_any, ensure_dir, iter_files, now_utc_compact, sha256_file


@dataclass(frozen=True)
class SnapshotResult:
    snapshot_dir: Path
    manifest_path: Path


def archive_to_dest(console: Console, dest: Path, profile_id: Optional[str]) -> SnapshotResult:
    discovery = discover_local()
    profiles = discovery["profiles"]
    if not profiles:
        raise RuntimeError("No WeChat profiles found to archive.")

    selected_profiles: list[dict] = []
    if profile_id:
        for p in profiles:
            if p["profile_id"] == profile_id:
                selected_profiles = [p]
                break
        if not selected_profiles:
            raise RuntimeError(f"profile_id not found: {profile_id}")
    else:
        # Safer default: archive ALL detected profiles (covers multi-account and mixed layouts).
        selected_profiles = list(profiles)

    ts = now_utc_compact()
    snapshots_dir = dest / "snapshots"
    manifests_dir = dest / "manifests"
    ensure_dir(snapshots_dir)
    ensure_dir(manifests_dir)

    snapshot_dir = snapshots_dir / ts
    ensure_dir(snapshot_dir)

    copied_roots: list[dict] = []
    for prof in selected_profiles:
        pid = prof["profile_id"]
        console.print(f"[bold]Archiving[/bold] profile_id={pid} -> {snapshot_dir}")
        for root_str in prof["roots"]:
            root = Path(root_str)
            if not root.exists():
                console.print(f"[yellow]Skip missing[/yellow]: {root}")
                continue
            dst = snapshot_dir / "profiles" / pid / root.name
            ensure_dir(dst.parent)
            console.print(f"- Copy {root} -> {dst}")
            copytree_any(root, dst)
            copied_roots.append({"profile_id": pid, "src": str(root), "dst": str(dst)})

    # Lightweight manifest: full hashes for db files only, sizes for everything else.
    db_hashes: list[dict] = []
    total_files = 0
    total_bytes = 0
    for file in iter_files(snapshot_dir):
        try:
            st = file.stat()
        except FileNotFoundError:
            continue
        if not file.is_file():
            continue
        total_files += 1
        total_bytes += st.st_size
        if file.suffix == ".db":
            db_hashes.append(
                {
                    "path": str(file.relative_to(snapshot_dir)),
                    "sha256": sha256_file(file),
                    "bytes": st.st_size,
                }
            )

    manifest = {
        "timestamp_utc": ts,
        "platform": discovery["platform"],
        "profile_id": profile_id,
        "profiles_archived": [p["profile_id"] for p in selected_profiles],
        "copied_roots": copied_roots,
        "counts": {"files": total_files, "bytes": total_bytes, "db_files_hashed": len(db_hashes)},
        "db_hashes": db_hashes,
        "known_locations": discovery.get("known_locations"),
        "env": {"user": os.environ.get("USER")},
    }
    manifest_path = manifests_dir / f"{ts}.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Update latest pointer file (avoid symlink portability issues).
    (dest / "latest").write_text(ts + "\n", encoding="utf-8")

    return SnapshotResult(snapshot_dir=snapshot_dir, manifest_path=manifest_path)

