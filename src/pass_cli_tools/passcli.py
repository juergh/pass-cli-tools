"""pass-cli helpers."""

import json
import subprocess
import sys

ITEM_TYPES = {"Login": "login", "CreditCard": "credit-card", "Note": "note"}


class PassCliError(Exception):
    def __init__(self, message, returncode=1):
        super().__init__(message)
        self.returncode = returncode


def run_pass_cli(args, **kwargs):
    try:
        return subprocess.run(["pass-cli"] + args, text=True, check=False, **kwargs)
    except FileNotFoundError:
        print("EE: pass-cli not found", file=sys.stderr)
        sys.exit(127)


def run_pass_cli_json(cmd):
    """Run pass-cli and return its parsed JSON output."""
    result = run_pass_cli(cmd, stdout=subprocess.PIPE)
    if result.returncode:
        raise PassCliError(f"pass-cli {' '.join(cmd[:2])} failed with exit code {result.returncode}",
                           result.returncode)
    try:
        return json.loads(result.stdout)
    except ValueError as e:
        raise PassCliError(f"Unexpected pass-cli {' '.join(cmd[:2])} output ({type(e).__name__}: {e})") from e


def list_vaults():
    """Return the vaults as a list of {'name': ..., 'share_id': ...}."""
    data = run_pass_cli_json(["vault", "list", "--output", "json"])
    try:
        if not isinstance(data["vaults"], list):
            raise ValueError(f"expected a list of vaults, got {json.dumps(data['vaults'])}")
        vaults = [{"name": vault["name"], "share_id": vault["share_id"]} for vault in data["vaults"]]
        for vault in vaults:
            if not all(isinstance(value, str) for value in vault.values()):
                raise ValueError(f"expected vault name and share ID strings, got {json.dumps(vault)}")
        return vaults
    except (ValueError, KeyError, TypeError) as e:
        raise PassCliError(f"Unexpected pass-cli vault list output ({type(e).__name__}: {e})") from e


def list_items(vault_name=None, share_id=None, active_only=False):
    """Return the items of a vault, selected by name or share ID (the JSON output of pass-cli item list),
    including secrets."""
    cmd = ["item", "list", f"--share-id={share_id}" if share_id else f"--vault-name={vault_name}"]
    if active_only:
        cmd += ["--filter-state", "active"]
    cmd += ["--output", "json", "--show-secrets"]
    data = run_pass_cli_json(cmd)
    try:
        if not isinstance(data["items"], list):
            raise ValueError(f"expected a list of items, got {type(data['items']).__name__}")
        return data
    except (ValueError, KeyError, TypeError) as e:
        raise PassCliError(f"Unexpected pass-cli item list output ({type(e).__name__}: {e})") from e


def convert_item(item):
    """Convert an item (as in the JSON output of pass-cli item view and item list) into the template format, plus
    its type ('login', 'credit-card', 'note' or the pass-cli type of other items) and number of custom fields
    ('extra_fields').
    Raise ValueError, KeyError or TypeError if the item is not in the expected format."""
    content = item["content"]
    if not isinstance(content["content"], dict) or len(content["content"]) != 1:
        raise ValueError(f"expected a single item type, got {json.dumps(content['content'])}")
    [(key, data)] = content["content"].items()
    converted = {
        "type": ITEM_TYPES.get(key, key),
        "title": content["title"],
        "note": content["note"] or None,
        "extra_fields": len(content.get("extra_fields") or []),
    }
    if key == "Login":
        converted.update(
            {
                "username": data["username"] or None,
                "email": data["email"] or None,
                "password": data["password"] or None,
                "totp_uri": data["totp_uri"] or None,
                "urls": data["urls"],
            }
        )
    elif key == "CreditCard":
        converted.update(
            {
                "cardholder_name": data["cardholder_name"] or None,
                "number": data["number"] or None,
                "cvv": data["verification_number"] or None,
                "expiration_date": data["expiration_date"] or None,
                "pin": data["pin"] or None,
            }
        )
    return converted


def view_item(item_id, vault_name=None):
    """Read an item from Proton Pass and convert it with convert_item()."""
    cmd = ["item", "view", f"--item-id={item_id}", "--output", "json"]
    if vault_name:
        cmd.append(f"--vault-name={vault_name}")
    data = run_pass_cli_json(cmd)

    try:
        return convert_item(data["item"])
    except (ValueError, KeyError, TypeError) as e:
        raise PassCliError(f"Unexpected pass-cli item view output ({type(e).__name__}: {e})") from e
