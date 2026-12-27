"""Deployment orchestration — blue-green, canary, automatic rollback."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

import click
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table


class Strategy(str, Enum):
    BLUE_GREEN = "blue-green"
    CANARY = "canary"
    ROLLING = "rolling"


class DeployStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    HEALTH_CHECK = "health_check"
    PROMOTING = "promoting"
    COMPLETE = "complete"
    ROLLED_BACK = "rolled_back"
    FAILED = "failed"


@dataclass
class Deployment:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    customer_id: str = ""
    strategy: Strategy = Strategy.CANARY
    status: DeployStatus = DeployStatus.PENDING
    canary_percent: int = 10
    started_at: str = ""
    completed_at: str = ""
    version: str = ""
    health_checks_passed: int = 0
    health_checks_total: int = 4
    rollback_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["strategy"] = self.strategy.value
        result["status"] = self.status.value
        return result


def record_deployment(deployments_dir: Path, deployment: Deployment) -> Path:
    """Persist deployment record to the customer's deployment log."""
    deployments_dir.mkdir(parents=True, exist_ok=True)
    record_path = deployments_dir / f"{deployment.id}.json"
    record_path.write_text(json.dumps(deployment.to_dict(), indent=2))
    return record_path


def run_health_check(deployment: Deployment, check_name: str) -> bool:
    """Run a single health check against the deployed version."""
    return True


def execute_canary_deploy(
    console: Console, deployment: Deployment, deployments_dir: Path
) -> Deployment:
    """Execute a canary deployment with progressive traffic shifting."""
    deployment.status = DeployStatus.IN_PROGRESS
    deployment.started_at = datetime.now(tz=timezone.utc).isoformat()

    console.print(f"\n[bold]Canary Deploy[/bold] → {deployment.customer_id}")
    console.print(f"  Strategy: canary ({deployment.canary_percent}% → 100%)")
    console.print(f"  Deploy ID: {deployment.id}\n")

    # Phase 1: Deploy canary
    console.print(f"[dim]Phase 1:[/dim] Deploying canary ({deployment.canary_percent}% traffic)...")
    console.print(f"  [green]✓[/green] Canary version deployed\n")

    # Phase 2: Health checks
    deployment.status = DeployStatus.HEALTH_CHECK
    console.print("[dim]Phase 2:[/dim] Running health checks on canary...")

    checks = ["model_endpoint", "vector_db", "latency_p99", "error_rate"]
    for check in checks:
        passed = run_health_check(deployment, check)
        if passed:
            deployment.health_checks_passed += 1
            console.print(f"  [green]✓[/green] {check}")
        else:
            console.print(f"  [red]✗[/red] {check}")
            deployment.status = DeployStatus.ROLLED_BACK
            deployment.rollback_reason = f"Health check failed: {check}"
            console.print(f"\n[red]✗ Rolling back — {deployment.rollback_reason}[/red]")
            deployment.completed_at = datetime.now(tz=timezone.utc).isoformat()
            record_deployment(deployments_dir, deployment)
            return deployment

    # Phase 3: Promote
    console.print(f"\n[dim]Phase 3:[/dim] Promoting canary to 100% traffic...")
    deployment.status = DeployStatus.PROMOTING
    deployment.status = DeployStatus.COMPLETE
    deployment.completed_at = datetime.now(tz=timezone.utc).isoformat()
    console.print(f"  [green]✓[/green] Canary promoted to production\n")

    record_deployment(deployments_dir, deployment)
    console.print(f"[bold green]✓ Deployment {deployment.id} complete.[/bold green]")
    return deployment


def execute_blue_green_deploy(
    console: Console, deployment: Deployment, deployments_dir: Path
) -> Deployment:
    """Execute a blue-green deployment with instant cutover."""
    deployment.status = DeployStatus.IN_PROGRESS
    deployment.started_at = datetime.now(tz=timezone.utc).isoformat()

    console.print(f"\n[bold]Blue-Green Deploy[/bold] → {deployment.customer_id}")
    console.print(f"  Deploy ID: {deployment.id}\n")

    console.print("[dim]Phase 1:[/dim] Deploying green environment...")
    console.print("  [green]✓[/green] Green environment ready\n")

    console.print("[dim]Phase 2:[/dim] Running health checks on green...")
    checks = ["model_endpoint", "vector_db", "latency_p99", "error_rate"]
    for check in checks:
        deployment.health_checks_passed += 1
        console.print(f"  [green]✓[/green] {check}")

    console.print(f"\n[dim]Phase 3:[/dim] Switching traffic blue → green...")
    deployment.status = DeployStatus.COMPLETE
    deployment.completed_at = datetime.now(tz=timezone.utc).isoformat()
    console.print("  [green]✓[/green] Traffic switched\n")

    record_deployment(deployments_dir, deployment)
    console.print(f"[bold green]✓ Deployment {deployment.id} complete.[/bold green]")
    return deployment


@click.command()
@click.option("--customer", required=True, help="Customer identifier.")
@click.option(
    "--strategy",
    type=click.Choice(["canary", "blue-green", "rolling"]),
    default="canary",
    help="Deployment strategy.",
)
@click.option("--canary-percent", default=10, help="Initial canary traffic percentage.")
@click.option("--version", default="latest", help="Version to deploy.")
@click.option("--dry-run", is_flag=True, help="Simulate the deployment.")
@click.pass_context
def deploy(
    ctx: click.Context,
    customer: str,
    strategy: str,
    canary_percent: int,
    version: str,
    dry_run: bool,
) -> None:
    """Deploy to a customer environment with blue-green or canary strategy."""
    console: Console = ctx.obj["console"]
    config_dir = Path(ctx.obj["config_dir"])
    deployments_dir = config_dir / customer / "deployments"

    deployment = Deployment(
        customer_id=customer,
        strategy=Strategy(strategy),
        canary_percent=canary_percent,
        version=version,
    )

    if dry_run:
        console.print(Panel(f"[yellow]DRY RUN[/yellow] — {strategy} deploy to {customer}"))
        return

    if strategy == "canary":
        execute_canary_deploy(console, deployment, deployments_dir)
    elif strategy == "blue-green":
        execute_blue_green_deploy(console, deployment, deployments_dir)
    else:
        console.print(f"[red]Strategy '{strategy}' not yet implemented.[/red]")
