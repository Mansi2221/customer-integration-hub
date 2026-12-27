"""Audit trail — config changes, deployment history, compliance reports."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table


@click.command()
@click.option("--customer", required=True, help="Customer identifier.")
@click.option("--days", default=30, help="Number of days to look back.")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["table", "markdown", "json"]),
    default="table",
)
@click.option("--output", "output_path", default=None, help="Write report to file.")
@click.pass_context
def audit(
    ctx: click.Context,
    customer: str,
    days: int,
    output_format: str,
    output_path: str | None,
) -> None:
    """Generate audit trail for a customer's deployments and config changes."""
    console: Console = ctx.obj["console"]
    config_dir = Path(ctx.obj["config_dir"])
    customer_dir = config_dir / customer

    if not customer_dir.exists():
        console.print(f"[red]Customer directory not found: {customer_dir}[/red]")
        raise SystemExit(1)

    console.print(Panel(f"[bold]Audit Report — {customer}[/bold]\nLast {days} days"))

    # Collect deployment records
    deployments = collect_deployments(customer_dir / "deployments")
    config_backups = collect_config_changes(customer_dir)

    if output_format == "table":
        render_deployment_table(console, deployments)
        render_config_change_table(console, config_backups)
        render_compliance_summary(console, customer, deployments, config_backups)
    elif output_format == "markdown":
        report = generate_markdown_report(customer, days, deployments, config_backups)
        if output_path:
            Path(output_path).write_text(report)
            console.print(f"[green]✓ Report written to {output_path}[/green]")
        else:
            console.print(report)
    elif output_format == "json":
        data = {
            "customer": customer,
            "generated_at": datetime.now(tz=timezone.utc).isoformat(),
            "days": days,
            "deployments": deployments,
            "config_changes": [str(p) for p in config_backups],
        }
        output = json.dumps(data, indent=2)
        if output_path:
            Path(output_path).write_text(output)
        else:
            console.print(output)


def collect_deployments(deployments_dir: Path) -> list[dict[str, Any]]:
    """Load all deployment records from JSON files."""
    if not deployments_dir.exists():
        return []
    records = []
    for record_file in sorted(deployments_dir.glob("*.json")):
        records.append(json.loads(record_file.read_text()))
    return records


def collect_config_changes(customer_dir: Path) -> list[Path]:
    """Find all config backup files indicating a config change."""
    return sorted(customer_dir.glob("config.*.bak.yaml"), reverse=True)


def render_deployment_table(console: Console, deployments: list[dict[str, Any]]) -> None:
    """Display deployment history as a table."""
    table = Table(title="Deployment History")
    table.add_column("ID", style="cyan")
    table.add_column("Strategy")
    table.add_column("Status")
    table.add_column("Version")
    table.add_column("Started")
    table.add_column("Health")

    for dep in deployments:
        status = dep.get("status", "unknown")
        color = {
            "complete": "green",
            "rolled_back": "red",
            "failed": "red",
            "in_progress": "yellow",
        }.get(status, "white")

        passed = dep.get("health_checks_passed", 0)
        total = dep.get("health_checks_total", 4)

        table.add_row(
            dep.get("id", "?"),
            dep.get("strategy", "?"),
            f"[{color}]{status}[/{color}]",
            dep.get("version", "?"),
            dep.get("started_at", "?")[:19],
            f"{passed}/{total}",
        )

    console.print(table)
    console.print()


def render_config_change_table(console: Console, backups: list[Path]) -> None:
    """Display config change history."""
    table = Table(title="Config Change History")
    table.add_column("Backup File", style="cyan")
    table.add_column("Timestamp")

    for backup in backups[:10]:
        parts = backup.stem.replace("config.", "").replace(".bak", "")
        table.add_row(backup.name, parts)

    if not backups:
        table.add_row("[dim]No config changes recorded[/dim]", "")

    console.print(table)
    console.print()


def render_compliance_summary(
    console: Console,
    customer: str,
    deployments: list[dict[str, Any]],
    backups: list[Path],
) -> None:
    """Show a compliance checklist."""
    total_deploys = len(deployments)
    successful = sum(1 for d in deployments if d.get("status") == "complete")
    rolled_back = sum(1 for d in deployments if d.get("status") == "rolled_back")

    table = Table(title="Compliance Summary")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right")

    table.add_row("Total deployments", str(total_deploys))
    table.add_row("Successful", f"[green]{successful}[/green]")
    table.add_row("Rolled back", f"[red]{rolled_back}[/red]" if rolled_back else "0")
    table.add_row(
        "Success rate",
        f"{(successful / total_deploys * 100):.0f}%" if total_deploys else "N/A",
    )
    table.add_row("Config changes tracked", str(len(backups)))
    table.add_row("Deployment records retained", str(total_deploys))

    console.print(table)


def generate_markdown_report(
    customer: str,
    days: int,
    deployments: list[dict[str, Any]],
    backups: list[Path],
) -> str:
    """Generate a Markdown-formatted audit report."""
    lines = [
        f"# Audit Report — {customer}",
        f"**Period:** Last {days} days",
        f"**Generated:** {datetime.now(tz=timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        "## Deployment History",
        "",
        "| ID | Strategy | Status | Version | Started |",
        "|-----|----------|--------|---------|---------|",
    ]

    for dep in deployments:
        lines.append(
            f"| {dep.get('id', '?')} | {dep.get('strategy', '?')} | "
            f"{dep.get('status', '?')} | {dep.get('version', '?')} | "
            f"{dep.get('started_at', '?')[:19]} |"
        )

    lines.extend([
        "",
        "## Config Changes",
        "",
        f"Total config backups: {len(backups)}",
        "",
        "## Summary",
        "",
        f"- Total deployments: {len(deployments)}",
        f"- Successful: {sum(1 for d in deployments if d.get('status') == 'complete')}",
        f"- Rolled back: {sum(1 for d in deployments if d.get('status') == 'rolled_back')}",
    ])

    return "\n".join(lines)
