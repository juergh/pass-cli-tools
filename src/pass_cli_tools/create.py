"""Create a login or note item."""

import argparse
import getpass
import json
import os
import subprocess
import sys

from .note import build_note
from .passcli import PassCliError, run_pass_cli, view_item
from .verify import check_item

SECRET_KEYS = ("password", "totp_uri")
MASK = "********"


class UsageError(Exception):
    pass


def extra_field(spec):
    """Parse TITLE=VALUE. The title ends at the first '=', so the value may contain '='."""
    title, sep, value = spec.partition("=")
    if not sep:
        raise argparse.ArgumentTypeError(f"Invalid extra field (expected TITLE=VALUE): {spec}")
    return title, value


def get_password(arg):
    """Avoid passing the password on the command line: '--password -' reads it from stdin, otherwise fall
    back to $PROTON_PASS_PASSWORD or prompt for it. Only called for logins with a username or email."""
    if arg == "-":
        return sys.stdin.readline().rstrip("\n")
    if arg is not None:
        return arg
    if "PROTON_PASS_PASSWORD" in os.environ:
        return os.environ["PROTON_PASS_PASSWORD"]
    if sys.stdin.isatty():
        return getpass.getpass("Password: ")
    return None


def build_template(args):
    """Return the item type ('login' or 'note') and the pass-cli template. A note item is created if none of
    the login options are provided."""
    if not args.title:
        raise UsageError("--title must not be empty")

    has_account = bool(args.username or args.email)
    if args.password and not has_account:
        raise UsageError("--password requires --username or --email")

    try:
        note = build_note(args.note, args.extra_field)
    except ValueError as e:
        raise UsageError(str(e)) from e

    if not (has_account or args.password or args.totp_uri or any(args.url)):
        return "note", {"title": args.title, "note": note}

    return "login", {
        "title": args.title,
        "username": args.username or None,
        "email": args.email or None,
        "password": (get_password(args.password) if has_account else None) or None,
        "totp_uri": args.totp_uri or None,
        "urls": args.url,
        "note": note,
    }


def mask(template):
    """Return a copy of the template with secret values masked."""
    masked = dict(template)
    for key in SECRET_KEYS:
        if masked.get(key):
            masked[key] = MASK
    return masked


def compare(expected, stored):
    """Return a list of differences between the input template and the stored item."""
    diffs = []
    for key in expected:
        if expected[key] != stored[key]:
            if key in SECRET_KEYS:
                diffs.append(f"{key}: stored value differs from input")
            else:
                diffs.append(f"{key}: expected {json.dumps(expected[key])}, got {json.dumps(stored[key])}")
    return diffs


def verify(item_type, template, item_id, vault_name):
    """Read the created item back and verify it against the input and the item rules."""
    try:
        stored = view_item(item_id, vault_name)
    except PassCliError as e:
        print(f"EE: {e}", file=sys.stderr)
        print(f"EE: Item {item_id} was created but could not be verified", file=sys.stderr)
        return 1

    if stored["type"] != item_type:
        problems = [f"type: expected {item_type}, got {stored['type']}"]
    else:
        problems = compare(template, stored) + check_item(stored)
    if problems:
        for problem in problems:
            print(f"EE: {problem}", file=sys.stderr)
        print(f"EE: Item {item_id} was created but failed verification", file=sys.stderr)
        return 1

    print("II: Verified", file=sys.stderr)
    return 0


def run(args):
    item_type, template = build_template(args)

    if args.dry_run:
        print(f"II: Item type: {item_type}", file=sys.stderr)
        print(json.dumps(mask(template), indent=2))
        return 0

    cmd = ["item", "create", item_type]
    if args.vault_name:
        cmd += ["--vault-name", args.vault_name]
    cmd += ["--from-template", "-"]

    if not args.verify:
        return run_pass_cli(cmd, input=json.dumps(template)).returncode

    result = run_pass_cli(cmd, input=json.dumps(template), stdout=subprocess.PIPE)
    sys.stdout.write(result.stdout)
    sys.stdout.flush()
    if result.returncode:
        return result.returncode

    item_id = result.stdout.strip()
    if not item_id or len(item_id.split()) != 1:
        print(f"EE: Unexpected pass-cli item create output: {result.stdout!r}", file=sys.stderr)
        return 1

    return verify(item_type, template, item_id, args.vault_name)
