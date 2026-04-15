from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from rich.console import Console


_HEX_BYTE_RE = re.compile(r"0x([0-9a-fA-F]{2})")


def _parse_lldb_bytes_dump(text: str) -> Optional[str]:
    """
    Parse output similar to:

    0x000000000000: 0xab 0xcd 0xef ...
    0x000000000008: 0x12 0x34 ...

    Returns 64 hex chars (32 bytes) if found.
    """
    # Only parse the byte area (to avoid matching the address like 0x000000000008).
    bytes_hex: list[str] = []
    for line in text.splitlines():
        if ":" not in line:
            continue
        _addr, rhs = line.split(":", 1)
        bytes_hex.extend(_HEX_BYTE_RE.findall(rhs))
    if len(bytes_hex) < 32:
        return None
    key = "".join(bytes_hex[:32]).lower()
    if len(key) != 64:
        return None
    return key


def assisted_key_extract(console: Console, paste_path: Optional[Path]) -> str:
    console.print("[bold]Assisted key extraction (macOS)[/bold]")
    console.print(
        "\nThis tool can’t safely auto-attach to WeChat on every macOS setup.\n"
        "It will guide you to run lldb and then paste the key dump here.\n"
    )
    console.print("[bold]Steps[/bold]")
    console.print("1) Open WeChat (recommended: open but not logged in yet).")
    console.print("2) In Terminal, run:")
    console.print("   - `lldb -p $(pgrep WeChat)`")
    console.print("   - `br set -n sqlite3_key`")
    console.print("   - `c`")
    console.print("3) Log in to WeChat when prompted, then lldb should break and print a key buffer.")
    console.print("4) Copy the dump block (the lines containing `0x..: 0x.. 0x.. ...`).")

    text = ""
    if paste_path:
        text = paste_path.read_text(encoding="utf-8", errors="replace")
    else:
        console.print("\nPaste the lldb dump now, then press Ctrl-D when finished:\n")
        try:
            while True:
                line = input()
                text += line + "\n"
        except EOFError:
            pass

    key = _parse_lldb_bytes_dump(text)
    if not key:
        raise ValueError("Could not parse a 32-byte key from pasted text.")
    console.print("[green]Parsed key successfully[/green]")
    return key

