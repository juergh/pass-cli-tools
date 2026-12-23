"""Verify a login or note item, or all items."""

import sys

from .note import check_note
from .passcli import PassCliError, convert_item, list_items, list_vaults, view_item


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
    """Return a list of problems with an item converted by convert_item()."""
    if item["type"] not in ("login", "note"):
        return [f"Unsupported item type: {item['type']}"]

    problems = []
    if item["extra_fields"]:
        problems.append(f"Item has {item['extra_fields']} custom field(s); extra fields belong in the note")
    if item["type"] == "login":
        problems += check_login(item)
    problems += check_note(item["note"])
    return problems


def describe(vault_name, raw):
    """Return 'VAULT / TITLE (ID)' for an item of pass-cli item list, as far as it can be read."""
    raw = raw if isinstance(raw, dict) else {}
    content = raw.get("content") if isinstance(raw.get("content"), dict) else {}
    title = content.get("title") if isinstance(content.get("title"), str) else "?"
    item_id = raw.get("id") if isinstance(raw.get("id"), str) else "?"
    return f"{vault_name} / {title} ({item_id})"


def verify_all(vault_name=None):
    """Verify all active items of all vaults, or of the given vault. Items that are not logins or notes are
    skipped."""
    if vault_name:
        vaults = [{"name": vault_name, "share_id": None}]
    else:
        vaults = list_vaults()

    valid = invalid = skipped = 0
    for vault in vaults:
        data = list_items(vault_name=vault["name"], share_id=vault["share_id"], active_only=True)
        for raw in data["items"]:
            try:
                item = convert_item(raw)
                if item["type"] not in ("login", "note"):
                    skipped += 1
                    continue
                problems = check_item(item)
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                problems = [f"Unexpected item data ({type(e).__name__}: {e})"]

            if problems:
                invalid += 1
                for problem in problems:
                    print(f"EE: {describe(vault['name'], raw)}: {problem}", file=sys.stderr)
            else:
                valid += 1

    total = valid + invalid + skipped
    vaults_text = f"{len(vaults)} vault" + ("" if len(vaults) == 1 else "s")
    print(f"II: Checked {total} item{'' if total == 1 else 's'} in {vaults_text}: {valid} valid, {invalid} "
          + f"invalid, {skipped} skipped (not a login or note)", file=sys.stderr)
    return 1 if invalid else 0


def run(args):
    try:
        if args.item_id is None:
            return verify_all(args.vault_name)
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
