"""Deployment status — show rollout state per customer."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

import click
from rich.console import Console
from rich.table import Table


class DeployState(str, Enum):
    PENDING = "pending"
    DEPLOYING = "deploying"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    FAILED = "failed"


@dataclass
class CustomerStatus:
    customer_id: str
    state: DeployState
    version: str
    last_deploy: float
    checks_passed: int = 0
    checks_total: int = 0
    error: str | None = None


def load_status_file(status_path: Path) -> list[CustomerStatus]:
    if not status_path.exists():
        return []
    data = json.loads(status_path.read_text())
    return [CustomerStatus(**entry) for entry in data]


def save_status_file(status_path: Path, statuses: list[CustomerStatus]) -> None:
    data = [
        {
            "customer_id": s.customer_id,
            "state": s.state.value,
            "version": s.version,
            "last_deploy": s.last_deploy,
            "checks_passed": s.checks_passed,
            "checks_total": s.checks_total,
            "error": s.error,
        }
        for s in statuses
    ]
    status_path.write_text(json.dumps(data, indent=2))


def aggregate_health(statuses: list[CustomerStatus]) -> dict[str, Any]:
    total = len(statuses)
    if total == 0:
        return {"total": 0, "healthy_pct": 0}
    healthy = sum(1 for s in statuses if s.state == DeployState.HEALTHY)
    degraded = sum(1 for s in statuses if s.state == DeployState.DEGRADED)
    failed = sum(1 for s in statuses if s.state == DeployState.FAILED)
    return {
        "total": total,
        "healthy": healthy,
        "degraded": degraded,
        "failed": failed,
        "healthy_pct": round(healthy / total * 100, 1),
    }


@click.command()
@click.option("--json-output", is_flag=True, help="Output as JSON.")
@click.option("--customer", default=None, help="Filter by customer ID.")
@click.pass_context
def status(ctx: click.Context, json_output: bool, customer: str | None) -> None:
    """Show deployment status for all customers."""
    console: Console = ctx.obj["console"]
    config_dir = Path(ctx.obj["config_dir"])
    status_path = config_dir / "deploy_status.json"

    statuses = load_status_file(status_path)

    if customer:
        statuses = [s for s in statuses if s.customer_id == customer]

    if json_output:
        agg = aggregate_health(statuses)
        agg["customers"] = [
            {"id": s.customer_id, "state": s.state.value, "version": s.version}
            for s in statuses
        ]
        click.echo(json.dumps(agg, indent=2))
        return

    if not statuses:
        console.print("[yellow]No deployment status found.[/yellow]")
        return

    table = Table(title="Deployment Status")
    table.add_column("Customer", style="cyan")
    table.add_column("State")
    table.add_column("Version")
    table.add_column("Health Checks", justify="right")
    table.add_column("Last Deploy")

    state_colors = {
        DeployState.HEALTHY: "green",
        DeployState.DEPLOYING: "yellow",
        DeployState.DEGRADED: "dark_orange",
        DeployState.PENDING: "dim",
        DeployState.FAILED: "red",
    }

    for s in statuses:
        color = state_colors.get(s.state, "white")
        ago = time.time() - s.last_deploy
        if ago < 3600:
            time_str = f"{int(ago // 60)}m ago"
        elif ago < 86400:
            time_str = f"{int(ago // 3600)}h ago"
        else:
            time_str = f"{int(ago // 86400)}d ago"

        health = f"{s.checks_passed}/{s.checks_total}" if s.checks_total else "—"
        table.add_row(
            s.customer_id,
            f"[{color}]{s.state.value}[/{color}]",
            s.version,
            health,
            time_str,
        )

    console.print(table)

    agg = aggregate_health(statuses)
    console.print(f"\n[bold]Fleet health:[/bold] {agg['healthy_pct']}% healthy ({agg['healthy']}/{agg['total']})")
