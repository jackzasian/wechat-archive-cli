from __future__ import annotations

import shlex
import tempfile
from pathlib import Path
from typing import Optional

from rich.console import Console

from wechat_archive_cli.util import ensure_dir, run, which


SQLCIPHER_PRAGMAS = [
    # Common defaults for modern WeChat SQLCipher DBs on macOS.
    "PRAGMA cipher_compatibility = 4;",
    "PRAGMA cipher_page_size = 4096;",
]


def decrypt_db_to_plain_sqlite(
    console: Console,
    *,
    encrypted_db: Path,
    key_hex: str,
    out_plain_db: Path,
    extra_pragmas: Optional[list[str]] = None,
) -> None:
    """
    Use `sqlcipher` CLI to export an encrypted database to a plaintext sqlite database.
    """
    if which("sqlcipher") is None:
        raise RuntimeError("sqlcipher is not installed or not in PATH. Install with: brew install sqlcipher")

    ensure_dir(out_plain_db.parent)
    if out_plain_db.exists():
        out_plain_db.unlink()

    pragmas = SQLCIPHER_PRAGMAS + (extra_pragmas or [])
    pragma_block = " ".join(pragmas)

    # Use a temp script to avoid shell-escaping pitfalls.
    script = f"""
PRAGMA key = "x'{key_hex}'";
{pragma_block}
ATTACH DATABASE '{out_plain_db.as_posix()}' AS plaintext KEY '';
SELECT sqlcipher_export('plaintext');
DETACH DATABASE plaintext;
"""
    with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as tf:
        tf.write(script)
        script_path = Path(tf.name)

    try:
        console.print(f"- Decrypting {encrypted_db} -> {out_plain_db}")
        run(["sqlcipher", encrypted_db.as_posix(), f".read {script_path.as_posix()}"], check=True, capture=True)
    except Exception as e:
        raise RuntimeError(
            "Failed to decrypt DB with sqlcipher. The key/pragmas may be wrong for this WeChat version."
        ) from e
    finally:
        try:
            script_path.unlink(missing_ok=True)  # py3.8+; ok on 3.10+
        except Exception:
            pass

