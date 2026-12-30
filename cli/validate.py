"""Validate customer configs before deployment."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import click
import yaml
from rich.console import Console
from rich.table import Table


REQUIRED_FIELDS = ["model", "rag"]
VALID_PROVIDERS = {"anthropic", "openai", "cohere", "google", "azure"}
VALID_VECTOR_DBS = {"qdrant", "pinecone", "weaviate", "chroma", "pgvector"}


def validate_customer_config(customer_id: str, config: dict[str, Any]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []

    for field in REQUIRED_FIELDS:
        if field not in config:
            errors.append({"field": field, "message": f"Missing required field: {field}", "severity": "error"})

    model = config.get("model", {})
    if model:
        provider = model.get("provider", "")
        if provider and provider not in VALID_PROVIDERS:
            errors.append({
                "field": "model.provider",
                "message": f"Unknown provider '{provider}'. Valid: {', '.join(sorted(VALID_PROVIDERS))}",
                "severity": "error",
            })
        temp = model.get("temperature")
        if temp is not None and not (0.0 <= temp <= 2.0):
            errors.append({
                "field": "model.temperature",
                "message": f"Temperature {temp} out of range [0.0, 2.0]",
                "severity": "error",
            })
        max_tokens = model.get("max_tokens")
        if max_tokens is not None and max_tokens < 1:
            errors.append({
                "field": "model.max_tokens",
                "message": f"max_tokens must be positive, got {max_tokens}",
                "severity": "error",
            })

    rag = config.get("rag", {})
    if rag:
        vector_db = rag.get("vector_db", "")
        if vector_db and vector_db not in VALID_VECTOR_DBS:
            errors.append({
                "field": "rag.vector_db",
                "message": f"Unknown vector_db '{vector_db}'. Valid: {', '.join(sorted(VALID_VECTOR_DBS))}",
                "severity": "warning",
            })
        top_k = rag.get("top_k")
        if top_k is not None and (top_k < 1 or top_k > 100):
            errors.append({
                "field": "rag.top_k",
                "message": f"top_k={top_k} should be between 1 and 100",
                "severity": "warning",
            })

    guardrails = config.get("guardrails", {})
    if guardrails:
        max_cost = guardrails.get("max_cost_per_query")
        if max_cost is not None and max_cost <= 0:
            errors.append({
                "field": "guardrails.max_cost_per_query",
                "message": f"max_cost_per_query must be positive, got {max_cost}",
                "severity": "error",
            })

    return errors


@click.command()
@click.option("--customer", default=None, help="Validate a specific customer config.")
@click.option("--all", "check_all", is_flag=True, help="Validate all customer configs.")
@click.pass_context
def validate(ctx: click.Context, customer: str | None, check_all: bool) -> None:
    """Validate customer configs for correctness before deployment."""
    console: Console = ctx.obj["console"]
    config_dir = Path(ctx.obj["config_dir"])

    if not customer and not check_all:
        console.print("[red]Specify --customer <id> or --all[/red]")
        raise SystemExit(1)

    if not config_dir.exists():
        console.print(f"[red]Config directory not found: {config_dir}[/red]")
        raise SystemExit(1)

    customers: dict[str, dict[str, Any]] = {}
    for customer_dir in sorted(config_dir.iterdir()):
        config_file = customer_dir / "config.yaml"
        if config_file.exists():
            customers[customer_dir.name] = yaml.safe_load(config_file.read_text())

    if customer:
        if customer not in customers:
            console.print(f"[red]Customer {customer} not found[/red]")
            raise SystemExit(1)
        customers = {customer: customers[customer]}

    total_errors = 0
    for cid, cfg in customers.items():
        errors = validate_customer_config(cid, cfg)
        error_count = sum(1 for e in errors if e["severity"] == "error")
        warn_count = sum(1 for e in errors if e["severity"] == "warning")
        total_errors += error_count

        if errors:
            table = Table(title=f"{cid} — {error_count} errors, {warn_count} warnings")
            table.add_column("Severity", width=8)
            table.add_column("Field", style="cyan")
            table.add_column("Message")

            for err in errors:
                color = "red" if err["severity"] == "error" else "yellow"
                table.add_row(f"[{color}]{err['severity']}[/{color}]", err["field"], err["message"])
            console.print(table)
            console.print()
        else:
            console.print(f"[green]✓ {cid} — valid[/green]")

    if total_errors > 0:
        console.print(f"\n[red]{total_errors} validation error(s) found[/red]")
        raise SystemExit(1)
    else:
        console.print(f"\n[green]All configs valid[/green]")
