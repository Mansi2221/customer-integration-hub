"""CLI entrypoint for Customer Integration Hub."""

from __future__ import annotations

import click
from rich.console import Console

from cli.audit import audit
from cli.deploy import deploy
from cli.health import health
from cli.onboard import onboard
from cli.sync import sync
from cli.status import status
from cli.validate import validate

console = Console()


@click.group()
@click.version_option(package_name="customer-integration-hub")
@click.option("--config-dir", default="configs", help="Root directory for customer configs.")
@click.pass_context
def cli(ctx: click.Context, config_dir: str) -> None:
    """Customer Integration Hub — manage AI deployments across customer environments."""
    ctx.ensure_object(dict)
    ctx.obj["config_dir"] = config_dir
    ctx.obj["console"] = console


cli.add_command(onboard)
cli.add_command(health)
cli.add_command(sync)
cli.add_command(deploy)
cli.add_command(audit)
cli.add_command(validate)
cli.add_command(status)

if __name__ == "__main__":
    cli()
