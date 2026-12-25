"""pass-cli-item command line interface."""

import sys
from types import SimpleNamespace

import click

from . import create, export, verify

CONTEXT_SETTINGS = {"help_option_names": ["-h", "--help"]}


class ExtraField(click.ParamType):
    name = "TITLE=VALUE"

    def convert(self, value, param, ctx):
        if isinstance(value, tuple):
            return value
        try:
            return create.extra_field(value)
        except ValueError as e:
            self.fail(str(e), param, ctx)


@click.group(
    "pass-cli-item",
    context_settings=CONTEXT_SETTINGS,
    no_args_is_help=False,
    help="Create, verify and export Proton Pass items using pass-cli.",
)
def cli():
    pass


@cli.command(
    "create",
    short_help="Create a login, credit card or note item.",
    help="Create a Proton Pass login item. If any of --cardholder-name, --number, --cvv, --expiration-date and "
    + "--pin are provided, a credit card item is created instead. If none of the login or credit card options "
    + "are provided, a note item is created.",
)
@click.option("--vault-name", help="Name of the vault to create the item in. Defaults to pass-cli's default vault.")
@click.option("--title", required=True, help="Title of the item.")
@click.option("--username", help="Username for the login.")
@click.option("--email", help="Email for the login.")
@click.option(
    "--password",
    help="Password for the login. Requires --username or --email. Use '-' to read it from stdin (unlike "
    + "pass-cli). If not provided and --username or --email is, $PROTON_PASS_PASSWORD is used, or the "
    + "password is prompted for if stdin is a terminal.",
)
@click.option("--totp-uri", help="TOTP URI (otpauth://totp/...) or base32 secret for the login.")
@click.option("--url", multiple=True, help="Associated URL. Can be provided multiple times.")
@click.option("--cardholder-name", help="Name printed on the credit card.")
@click.option(
    "--number", help="Credit card number. Spaces and hyphens are removed, otherwise it must contain only digits."
)
@click.option("--cvv", help="Credit card verification number.")
@click.option("--expiration-date", metavar="YYYY-MM", help="Credit card expiration date, e.g. 2027-12.")
@click.option("--pin", help="Credit card PIN. Use '-' to read it from stdin.")
@click.option(
    "--extra-field",
    type=ExtraField(),
    metavar="TITLE=VALUE",
    multiple=True,
    help="Extra field, appended to the note after a '---' line as a deb822-style (debian/control) field "
    + "'TITLE: VALUE'. TITLE must be unique (case-insensitive), must not start with whitespace, contain line "
    + "breaks or ': ', or end with ':'. VALUE must not contain a line that is exactly '.'. Can be provided "
    + "multiple times.",
)
@click.option(
    "--note",
    help="Note for the item. Must not contain a line that is exactly '---'. Extra fields are appended after a "
    + "'---' line.",
)
@click.option(
    "-n", "--dry-run", is_flag=True, help="Print the template (with secrets masked) instead of creating the item."
)
@click.option(
    "--verify",
    is_flag=True,
    help="Read the created item back from Proton Pass and verify it against the input and the item rules. "
    + "Not allowed with --dry-run.",
)
@click.pass_context
def create_command(ctx, **kwargs):
    if kwargs["dry_run"] and kwargs["verify"]:
        raise click.UsageError("-n/--dry-run is not allowed with --verify", ctx)
    args = SimpleNamespace(**kwargs)
    args.url = list(args.url)
    args.extra_field = list(args.extra_field)
    try:
        return create.run(args)
    except create.UsageError as e:
        raise click.UsageError(str(e), ctx) from e


@cli.command(
    "verify",
    short_help="Verify a login, credit card or note item, or all items.",
    help="Verify a Proton Pass login, credit card or note item: logins and credit cards must follow the rules of "
    + "the create command, items must not have custom fields, and the note must be in the format written by the "
    + "create command. If --item-id is not provided, all active items of all vaults (or of the vault given by "
    + "--vault-name) are verified, skipping items that are not logins, credit cards or notes.",
)
@click.option("--item-id", help="ID of the item to verify. Verifies all items if not provided.")
@click.option(
    "--vault-name",
    help="Name of the vault containing the item (defaults to pass-cli's default vault), or of the vault to verify "
    + "all items of (defaults to all vaults).",
)
@click.option(
    "-v",
    "--verbose",
    is_flag=True,
    help="When verifying all items, also print the valid and skipped items (with their type).",
)
def verify_command(**kwargs):
    return verify.run(SimpleNamespace(**kwargs))


@cli.command(
    "export",
    short_help="Export all vaults.",
    help="Export the items of all vaults, including secrets, as a JSON object keyed by vault name. Each value is "
    + "the JSON output of 'pass-cli item list' for that vault. The export is written to stdout unless --encrypt "
    + "is provided.",
)
@click.option(
    "--encrypt",
    is_flag=True,
    help="Encrypt the export with 'gpg --symmetric --cipher-algo AES256' (gpg prompts for the passphrase) and "
    + "write it to a file instead of stdout.",
)
@click.option(
    "-o",
    "--output",
    metavar="PATH",
    help="File to write the encrypted export to. Requires --encrypt. Defaults to ProtonPass_all_YYYY-MM-DD.pgp.",
)
@click.pass_context
def export_command(ctx, **kwargs):
    if kwargs["output"] is not None and not kwargs["encrypt"]:
        raise click.UsageError("-o/--output requires --encrypt", ctx)
    return export.run(SimpleNamespace(**kwargs))


def main(argv=None):
    try:
        return cli.main(argv, prog_name="pass-cli-item", standalone_mode=False)
    except click.UsageError as e:
        if e.ctx is not None:
            click.echo(e.ctx.get_usage(), err=True)
        click.echo(f"EE: {e.format_message()}", err=True)
        sys.exit(e.exit_code)
    except click.ClickException as e:
        click.echo(f"EE: {e.format_message()}", err=True)
        sys.exit(e.exit_code)
    except click.Abort:
        click.echo("EE: Aborted", err=True)
        sys.exit(1)


if __name__ == "__main__":
    sys.exit(main())
