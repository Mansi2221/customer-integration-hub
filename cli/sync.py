"""Config sync — diff customer config vs golden template, apply updates."""

from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import click
import yaml
from deepdiff import DeepDiff
from rich.console import Console
from rich.syntax import Syntax
from rich.table import Table


def load_config(path: Path) -> dict[str, Any]:
    """Load a YAML config file."""
    return yaml.safe_load(path.read_text()) or {}


def compute_diff(current: dict[str, Any], golden: dict[str, Any]) -> DeepDiff:
    """Compute the structural diff between current and golden configs."""
    return DeepDiff(current, golden, ignore_order=True, verbose_level=2)


def create_backup(config_path: Path) -> Path:
    """Create a timestamped backup of the current config."""
    timestamp = datetime.now(tz=timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = config_path.parent / f"config.{timestamp}.bak.yaml"
    shutil.copy2(config_path, backup_path)
    return backup_path


def apply_golden_config(config_path: Path, golden: dict[str, Any]) -> None:
    """Overwrite the customer config with the golden template values."""
    current = load_config(config_path)
    merged = deep_merge(current, golden)
    config_path.write_text(yaml.dump(merged, default_flow_style=False, sort_keys=False))


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge override into base, preserving customer-specific fields."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def render_diff(console: Console, diff: DeepDiff) -> None:
    """Display config differences as a formatted table."""
    table = Table(title="Config Differences")
    table.add_column("Type", style="cyan")
    table.add_column("Path")
    table.add_column("Current", style="red")
    table.add_column("Golden", style="green")

    if "values_changed" in diff:
        for path, change in diff["values_changed"].items():
            table.add_row(
                "changed",
                path,
                str(change.get("old_value", "")),
                str(change.get("new_value", "")),
            )

    if "dictionary_item_added" in diff:
        for path in diff["dictionary_item_added"]:
            table.add_row("added", str(path), "—", str(diff["dictionary_item_added"][path]))

    if "dictionary_item_removed" in diff:
        for path in diff["dictionary_item_removed"]:
            table.add_row("removed", str(path), str(diff["dictionary_item_removed"][path]), "—")

    if table.row_count == 0:
        console.print("[green]✓ Config is in sync with the golden template.[/green]")
    else:
        console.print(table)


def find_rollback_candidates(customer_dir: Path) -> list[Path]:
    """List available config backups for rollback, newest first."""
    return sorted(customer_dir.glob("config.*.bak.yaml"), reverse=True)


@click.command()
@click.option("--customer", required=True, help="Customer identifier.")
@click.option("--golden", default="templates/customer_config.yaml", help="Path to golden config.")
@click.option("--apply", "do_apply", is_flag=True, help="Apply the golden config (creates backup).")
@click.option("--rollback", is_flag=True, help="Restore the most recent backup.")
@click.pass_context
def sync(
    ctx: click.Context, customer: str, golden: str, do_apply: bool, rollback: bool
) -> None:
    """Sync customer config against the golden template."""
    console: Console = ctx.obj["console"]
    config_dir = Path(ctx.obj["config_dir"])
    customer_dir = config_dir / customer
    config_path = customer_dir / "config.yaml"

    if rollback:
        candidates = find_rollback_candidates(customer_dir)
        if not candidates:
            console.print("[red]No backups found for rollback.[/red]")
            raise SystemExit(1)
        backup = candidates[0]
        shutil.copy2(backup, config_path)
        console.print(f"[green]✓ Rolled back to {backup.name}[/green]")
        return

    if not config_path.exists():
        console.print(f"[red]Config not found: {config_path}[/red]")
        raise SystemExit(1)

    golden_path = Path(golden)
    if not golden_path.exists():
        console.print(f"[red]Golden config not found: {golden_path}[/red]")
        raise SystemExit(1)

    current = load_config(config_path)
    golden_config = load_config(golden_path)

    diff = compute_diff(current, golden_config)
    render_diff(console, diff)

    if do_apply and diff:
        backup = create_backup(config_path)
        console.print(f"\n[dim]Backup created: {backup}[/dim]")
        apply_golden_config(config_path, golden_config)
        console.print(f"[green]✓ Golden config applied to {customer}[/green]")
