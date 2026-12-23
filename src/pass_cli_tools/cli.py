"""pass-cli-item command line interface."""

import argparse
import sys

from . import create, verify


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, f"EE: {message}\n")


def add_create_parser(subparsers):
    parser = subparsers.add_parser(
        "create",
        help="Create a login or note item.",
        description="Create a Proton Pass login item. If none of --username, --email, --password, --totp-uri and "
        + "--url are provided, a note item is created instead.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--vault-name", help="Name of the vault to create the item in. Defaults to pass-cli's default vault."
    )
    parser.add_argument("--title", required=True, help="Title of the item.")
    parser.add_argument("--username", help="Username for the login.")
    parser.add_argument("--email", help="Email for the login.")
    parser.add_argument(
        "--password",
        help="Password for the login. Requires --username or --email. Use '-' to read it from stdin (unlike "
        + "pass-cli). If not provided and --username or --email is, $PROTON_PASS_PASSWORD is used, or the "
        + "password is prompted for if stdin is a terminal.",
    )
    parser.add_argument("--totp-uri", help="TOTP URI (otpauth://totp/...) or base32 secret for the login.")
    parser.add_argument("--url", action="append", default=[], help="Associated URL. Can be provided multiple times.")
    parser.add_argument(
        "--extra-field",
        metavar="TITLE=VALUE",
        type=create.extra_field,
        action="append",
        default=[],
        help="Extra field, appended to the note after a '---' line as a deb822-style (debian/control) field "
        + "'TITLE: VALUE'. TITLE must be unique (case-insensitive), must not start with whitespace, contain line "
        + "breaks or ': ', or end with ':'. VALUE must not contain a line that is exactly '.'. Can be provided "
        + "multiple times.",
    )
    parser.add_argument(
        "--note",
        help="Note for the item. Must not contain a line that is exactly '---'. Extra fields are appended after a "
        + "'---' line.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Print the template (with secrets masked) instead of creating the item.",
    )
    mode.add_argument(
        "--verify",
        action="store_true",
        help="Read the created item back from Proton Pass and verify it against the input and the item rules.",
    )
    parser.set_defaults(func=create.run, parser=parser)


def add_verify_parser(subparsers):
    parser = subparsers.add_parser(
        "verify",
        help="Verify a login or note item.",
        description="Verify a Proton Pass login or note item: logins must follow the rules of the create command, "
        + "items must not have custom fields, and the note must be in the format written by the create command.",
        allow_abbrev=False,
    )
    parser.add_argument("--item-id", required=True, help="ID of the item to verify.")
    parser.add_argument(
        "--vault-name", help="Name of the vault containing the item. Defaults to pass-cli's default vault."
    )
    parser.set_defaults(func=verify.run, parser=parser)


def main(argv=None):
    parser = ArgumentParser(description="Create and verify Proton Pass items using pass-cli.", allow_abbrev=False)
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    add_create_parser(subparsers)
    add_verify_parser(subparsers)
    args = parser.parse_args(argv)

    try:
        return args.func(args)
    except create.UsageError as e:
        args.parser.error(str(e))


if __name__ == "__main__":
    sys.exit(main())
