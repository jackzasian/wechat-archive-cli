from __future__ import annotations

import os
import shutil
from pathlib import Path

from rich.console import Console

from wechat_archive_cli.util import run, which


def _rm_tree(console: Console, p: Path) -> None:
    if not p.exists():
        return
    console.print(f"- Remove {p}")
    shutil.rmtree(p)


def clear_cache(console: Console, *, wipe_all: bool, reinstall: bool) -> None:
    """
    Safe-by-default cache clearing.

    - wipe_all: removes the full container data directories (destructive)
    - reinstall: tries brew cask reinstall if available
    """
    home = Path(os.path.expanduser("~")).resolve()
    container = home / "Library" / "Containers" / "com.tencent.xinWeChat"

    if not container.exists():
        console.print("[yellow]WeChat container not found. Nothing to clear.[/yellow]")
        return

    if wipe_all:
        console.print("[bold red]wipe-all enabled: removing WeChat container data[/bold red]")
        _rm_tree(console, container)
    else:
        # Conservative list: remove Caches and temp-like dirs.
        caches = container / "Data" / "Library" / "Caches"
        tmp = container / "Data" / "tmp"
        webkit = container / "Data" / "Library" / "WebKit"
        _rm_tree(console, caches)
        _rm_tree(console, tmp)
        _rm_tree(console, webkit)
        console.print("[green]Cache cleared (safe mode)[/green]")

    if reinstall:
        brew = which("brew")
        if not brew:
            console.print("[yellow]Homebrew not found; skipping reinstall.[/yellow]")
            return

        # Best-effort: cask name is commonly `wechat`.
        console.print("[bold]Attempting Homebrew cask reinstall[/bold]")
        try:
            run(["brew", "list", "--cask", "wechat"], check=True, capture=True)
            run(["brew", "reinstall", "--cask", "wechat"], check=True)
            console.print("[green]Reinstalled WeChat via Homebrew cask[/green]")
        except Exception:
            console.print(
                "[yellow]Could not reinstall via Homebrew cask automatically. "
                "If you installed WeChat manually, reinstall it from the official site.[/yellow]"
            )

