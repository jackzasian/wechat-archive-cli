from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List


@dataclass(frozen=True)
class Profile:
    profile_id: str
    roots: List[str]


def _expand(p: str) -> Path:
    return Path(os.path.expanduser(p)).resolve()


def _dedupe_paths(paths: List[Path]) -> List[Path]:
    seen: set[str] = set()
    out: List[Path] = []
    for p in paths:
        s = str(p)
        if s in seen:
            continue
        seen.add(s)
        out.append(p)
    return out


def discover_local() -> Dict[str, Any]:
    """
    macOS discovery only (v1).

    WeChat has had multiple on-disk layouts across versions. We treat anything that looks like an account root
    (contains db_storage or Message/Contact/Group folders) as a candidate profile.
    """
    warnings: List[str] = []
    candidates: List[Path] = []

    # Newer layout (often): Documents/xwechat_files/<profile>/
    base_new = _expand("~/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files")
    if base_new.exists():
        for child in sorted(base_new.glob("*")):
            if not child.is_dir():
                continue
            # Account root usually contains db_storage
            if (child / "db_storage").exists() or any((child / "db_storage").glob("**/*.db")):
                candidates.append(child)

    # Older layout: Application Support/.../<version>/<profile>/
    base_old = _expand("~/Library/Containers/com.tencent.xinWeChat/Data/Library/Application Support/com.tencent.xinWeChat")
    if base_old.exists():
        for version_dir in sorted(base_old.glob("*")):
            if not version_dir.is_dir():
                continue
            for profile_dir in sorted(version_dir.glob("*")):
                if not profile_dir.is_dir():
                    continue
                if (profile_dir / "Message").exists() or (profile_dir / "Contact").exists() or (profile_dir / "Group").exists():
                    candidates.append(profile_dir)

    candidates = _dedupe_paths(candidates)
    profiles: List[Profile] = []
    for p in candidates:
        roots: List[str] = []
        # Snapshot roots: prefer copying the whole profile dir.
        roots.append(str(p))

        profiles.append(Profile(profile_id=p.name, roots=roots))

    if not profiles:
        warnings.append(
            "No WeChat profiles found under the standard macOS container paths. "
            "Ensure WeChat for macOS is installed and has been logged in at least once."
        )

    return {
        "platform": "macos",
        "profiles": [{"profile_id": pr.profile_id, "roots": pr.roots} for pr in profiles],
        "known_locations": {"xwechat_files": str(base_new), "app_support": str(base_old)},
        "warnings": warnings,
    }

