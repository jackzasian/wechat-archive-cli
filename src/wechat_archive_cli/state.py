from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class StateStore:
    dest: Path

    @property
    def state_dir(self) -> Path:
        return self.dest / "state"

    @property
    def key_file(self) -> Path:
        return self.state_dir / "sqlcipher_key.hex"

    def save_key_hex(self, key_hex: str) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.key_file.write_text(key_hex.strip().lower() + "\n", encoding="utf-8")

    def load_key_hex(self) -> Optional[str]:
        if not self.key_file.exists():
            return None
        v = self.key_file.read_text(encoding="utf-8").strip()
        return v or None

