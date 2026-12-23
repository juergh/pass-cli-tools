"""Verify a login or note item."""

import sys

from .note import check_note
from .passcli import PassCliError, view_item


def check_login(item):
    """Return a list of problems with the login fields of an item, using the rules of the create command."""
    has_account = item["username"] or item["email"]
    problems = []
    if item["password"] and not has_account:
        problems.append("Login has a password but no username or email")
    if not (has_account or item["password"] or item["totp_uri"] or any(item["urls"])):
        problems.append("Login has no username, email, password, TOTP or URLs (should be a note item)")
    return problems


def check_item(item):
    """Return a list of problems with an item read by view_item()."""
    if item["type"] not in ("login", "note"):
        return [f"Unsupported item type: {item['type']}"]

    problems = []
    if item["extra_fields"]:
        problems.append(f"Item has {item['extra_fields']} custom field(s); extra fields belong in the note")
    if item["type"] == "login":
        problems += check_login(item)
    problems += check_note(item["note"])
    return problems


def run(args):
    try:
        item = view_item(args.item_id, args.vault_name)
    except PassCliError as e:
        print(f"EE: {e}", file=sys.stderr)
        return e.returncode

    problems = check_item(item)
    if problems:
        for problem in problems:
            print(f"EE: {problem}", file=sys.stderr)
        print(f"EE: Item {args.item_id} is not valid", file=sys.stderr)
        return 1

    print(f"II: Item {args.item_id} ({item['type']}) is valid", file=sys.stderr)
    return 0
