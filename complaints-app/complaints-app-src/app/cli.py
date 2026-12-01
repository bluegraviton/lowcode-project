"""Operator commands (F-7): provision-user, load-holidays and seed."""

import click
from flask import Flask
from flask.cli import with_appcontext

from app.config import PASSWORD_MIN_LENGTH, ROLES
from app.core.errors import ValidationFailed
from app.core.holidays import services as holiday_services
from app.features.auth import services
from app.features.complaints import services as complaint_services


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


@click.command("load-holidays")
@with_appcontext
def load_holidays() -> None:
    """Load the version-controlled Irish holiday dataset (safe to run again)."""
    result = holiday_services.load_holidays()
    click.echo(f"{result.inserted} inserted, {result.already_present} already present.")


def _check_password(value: str) -> str:
    if len(value) < PASSWORD_MIN_LENGTH:
        raise click.BadParameter(f"Use at least {PASSWORD_MIN_LENGTH} characters.")
    return value


@click.command("seed")
@with_appcontext
def seed() -> None:
    """Load the synthetic sample users and complaints (safe to run again).

    Run load-holidays first. A hidden password prompt appears only if a sample
    user has to be created; the password is never a command-line argument.
    """
    password = None
    missing = complaint_services.missing_sample_users()
    if missing:
        click.echo(f"Sample users to create: {', '.join(missing)}")
        password = click.prompt(
            "Password for the new sample users",
            hide_input=True,
            confirmation_prompt=True,
            value_proc=_check_password,
        )
    try:
        result = complaint_services.seed_sample_data(password)
    except ValidationFailed as error:
        raise click.ClickException(str(error)) from error
    click.echo(
        f"Users: {result.users_created} created, {result.users_reused} reused. "
        f"{result.complaints_created} complaints created, "
        f"{result.complaints_skipped} already present."
    )


def register(app: Flask) -> None:
    """Register the operator commands on the app."""
    app.cli.add_command(provision_user)
    app.cli.add_command(load_holidays)
    app.cli.add_command(seed)
