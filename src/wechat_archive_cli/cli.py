from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from wechat_archive_cli.archive import archive_to_dest
from wechat_archive_cli.clear_cache import clear_cache
from wechat_archive_cli.discover import discover_local
from wechat_archive_cli.export.json_export import export_json
from wechat_archive_cli.key_extract.assisted import assisted_key_extract
from wechat_archive_cli.state import StateStore


app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()


@app.command()
def discover(json_output: bool = typer.Option(False, "--json", help="Print JSON output")) -> None:
    """Discover local WeChat data locations on macOS."""
    result = discover_local()
    if json_output:
        console.print_json(json.dumps(result, ensure_ascii=False))
        raise typer.Exit(0)

    console.print("[bold]WeChat discovery (macOS)[/bold]")
    console.print(f"- Profiles found: [bold]{len(result['profiles'])}[/bold]")
    for p in result["profiles"]:
        console.print(f"  - profile_id={p['profile_id']}")
        for root in p["roots"]:
            console.print(f"    - root: {root}")
    if result["warnings"]:
        console.print("\n[bold yellow]Warnings[/bold yellow]")
        for w in result["warnings"]:
            console.print(f"- {w}")


key_app = typer.Typer(no_args_is_help=True)
app.add_typer(key_app, name="key-extract")


@key_app.command("assisted")
def key_extract_assisted(
    dest: Path = typer.Option(..., "--dest", help="Archive destination root"),
    paste_path: Optional[Path] = typer.Option(
        None, "--paste-file", help="Path to text file containing lldb output to parse"
    ),
) -> None:
    """Guided flow to obtain the SQLCipher raw key from lldb output."""
    dest = dest.expanduser().resolve()
    state = StateStore(dest)
    key_hex = assisted_key_extract(console=console, paste_path=paste_path)
    state.save_key_hex(key_hex)
    console.print(f"[green]Saved key[/green] to {state.key_file}")


@app.command()
def archive(
    dest: Path = typer.Option(..., "--dest", help="Archive destination root (e.g. /Volumes/Disk/WeChatArchive)"),
    profile_id: Optional[str] = typer.Option(None, "--profile-id", help="Specific profile_id from discover"),
) -> None:
    """Archive all detected WeChat files and write a manifest."""
    dest = dest.expanduser().resolve()
    snapshot = archive_to_dest(console=console, dest=dest, profile_id=profile_id)
    console.print(f"[green]Snapshot created[/green]: {snapshot.snapshot_dir}")


@app.command()
def export(
    dest: Path = typer.Option(..., "--dest", help="Archive destination root"),
    format: str = typer.Option("json", "--format", help="Export format (json)"),
    profile_id: Optional[str] = typer.Option(None, "--profile-id", help="Specific profile_id from discover"),
) -> None:
    """Decrypt databases (via sqlcipher) and export readable logs."""
    dest = dest.expanduser().resolve()
    state = StateStore(dest)
    key_hex = state.load_key_hex()
    if not key_hex:
        raise typer.BadParameter("No key found. Run `wechat-archive key-extract assisted --dest ...` first.")

    if format != "json":
        raise typer.BadParameter("Only --format json is supported in v1.")

    out_dir = export_json(console=console, dest=dest, key_hex=key_hex, profile_id=profile_id)
    console.print(f"[green]Exported JSON[/green] to {out_dir}")


@app.command("clear-cache")
def clear_cache_cmd(
    wipe_all: bool = typer.Option(False, "--wipe-all", help="Dangerous: remove WeChat container data directories"),
    reinstall: bool = typer.Option(False, "--reinstall", help="Attempt reinstall (Homebrew cask if available)"),
) -> None:
    """Clear WeChat caches, optionally wipe container data and reinstall."""
    clear_cache(console=console, wipe_all=wipe_all, reinstall=reinstall)


def main() -> None:
    app()


if __name__ == "__main__":
    main()

