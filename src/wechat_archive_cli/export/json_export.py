from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Optional

from rich.console import Console

from wechat_archive_cli.decrypt import decrypt_db_to_plain_sqlite
from wechat_archive_cli.discover import discover_local
from wechat_archive_cli.util import ensure_dir, now_utc_compact


def _find_message_dbs(profile_root: Path) -> list[Path]:
    # Try newer db_storage layout first.
    dbs: list[Path] = []
    db_storage = profile_root / "db_storage"
    if db_storage.exists():
        for p in db_storage.rglob("*.db"):
            if p.name.startswith("message_") or p.name.startswith("msg_"):
                dbs.append(p)
    # Older Message folder
    msg_dir = profile_root / "Message"
    if msg_dir.exists():
        for p in msg_dir.glob("*.db"):
            if p.name.startswith("message_") or p.name.startswith("msg_"):
                dbs.append(p)
    # Dedup
    seen = set()
    out: list[Path] = []
    for p in dbs:
        s = str(p)
        if s in seen:
            continue
        seen.add(s)
        out.append(p)
    return out


def _export_table(conn: sqlite3.Connection, table: str, limit: int = 2000) -> list[dict[str, Any]]:
    cur = conn.cursor()
    # Safe-ish: table name comes from sqlite_master; we still quote it.
    cur.execute(f'SELECT * FROM "{table}" LIMIT ?', (limit,))
    cols = [d[0] for d in cur.description]
    out: list[dict[str, Any]] = []
    for row in cur.fetchall():
        out.append({cols[i]: row[i] for i in range(len(cols))})
    return out


def _pick_message_tables(conn: sqlite3.Connection) -> list[str]:
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]
    # Common patterns: Chat_*, MSG*, Message*, etc. Keep broad for v1.
    wanted: list[str] = []
    for t in tables:
        if t.startswith("Chat_") or t.startswith("chat_") or t.startswith("MSG") or t.startswith("Message"):
            wanted.append(t)
    # Fallback: if nothing matched, just export the first few tables for debugging.
    return wanted[:50] if wanted else tables[:20]


def export_json(console: Console, *, dest: Path, key_hex: str, profile_id: Optional[str]) -> Path:
    discovery = discover_local()
    profiles = discovery["profiles"]
    if not profiles:
        raise RuntimeError("No WeChat profiles found for export.")

    selected = None
    if profile_id:
        for p in profiles:
            if p["profile_id"] == profile_id:
                selected = p
                break
        if not selected:
            raise RuntimeError(f"profile_id not found: {profile_id}")
    else:
        selected = profiles[0]
        if len(profiles) > 1:
            console.print("[yellow]Multiple profiles found; exporting the first one. Use --profile-id to select.[/yellow]")

    profile_root = Path(selected["roots"][0])
    msg_dbs = _find_message_dbs(profile_root)
    if not msg_dbs:
        raise RuntimeError("No message databases found under the selected profile.")

    ts = now_utc_compact()
    exports_root = dest / "exports" / ts / "json"
    ensure_dir(exports_root)
    plain_root = dest / "exports" / ts / "plaintext_sqlite"
    ensure_dir(plain_root)

    console.print(f"[bold]Exporting[/bold] {len(msg_dbs)} message db(s) -> {exports_root}")

    summary: dict[str, Any] = {
        "timestamp_utc": ts,
        "profile_id": selected["profile_id"],
        "message_dbs": [],
    }

    for db in msg_dbs:
        plain_db = plain_root / f"{db.name}.plain.sqlite"
        decrypt_db_to_plain_sqlite(console, encrypted_db=db, key_hex=key_hex, out_plain_db=plain_db)

        conn = sqlite3.connect(plain_db.as_posix())
        try:
            tables = _pick_message_tables(conn)
            exported: dict[str, Any] = {"db": str(db), "plain_db": str(plain_db), "tables": []}
            for t in tables:
                rows = _export_table(conn, t, limit=2000)
                out_path = exports_root / f"{db.stem}__{t}.json"
                out_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                exported["tables"].append({"table": t, "rows": len(rows), "file": str(out_path)})
            summary["message_dbs"].append(exported)
        finally:
            conn.close()

    (exports_root / "_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return exports_root

