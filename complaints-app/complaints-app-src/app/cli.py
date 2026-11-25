"""Operator commands (F-7). In S1 there is one: provision-user."""

import click
from flask import Flask
from flask.cli import with_appcontext

from app.config import ROLES
from app.core.errors import ValidationFailed
from app.features.auth import services


@click.command("provision-user")
@click.option("--name", required=True, help="Full name of the user.")
@click.option("--email", required=True, help="Login email address.")
@click.option("--role", type=click.Choice(ROLES), required=True, help="User role.")
@with_appcontext
def provision_user(name: str, email: str, role: str) -> None:
    """Create a user. The password is asked for with a hidden prompt (R-SEC-01)."""
    password = click.prompt("Password", hide_input=True, confirmation_prompt=True)
    try:
        user = services.provision_user(name, email, role, password)
    except ValidationFailed as error:
        raise click.ClickException(str(error)) from error
    click.echo(f"Created {user.role} user {user.name} (id {user.id}).")


def register(app: Flask) -> None:
    """Register the operator commands on the app."""
    app.cli.add_command(provision_user)
