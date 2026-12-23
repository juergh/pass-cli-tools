"""pass-cli helpers."""

import json
import subprocess
import sys

ITEM_TYPES = {"Login": "login", "Note": "note"}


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
    """Return the names of all vaults."""
    data = run_pass_cli_json(["vault", "list", "--output", "json"])
    try:
        if not isinstance(data["vaults"], list):
            raise ValueError(f"expected a list of vaults, got {json.dumps(data['vaults'])}")
        names = [vault["name"] for vault in data["vaults"]]
        if not all(isinstance(name, str) for name in names):
            raise ValueError(f"expected vault names, got {json.dumps(names)}")
        return names
    except (ValueError, KeyError, TypeError) as e:
        raise PassCliError(f"Unexpected pass-cli vault list output ({type(e).__name__}: {e})") from e


def list_items(vault_name):
    """Return the items of a vault (the JSON output of pass-cli item list), including secrets."""
    return run_pass_cli_json(["item", "list", f"--vault-name={vault_name}", "--output", "json", "--show-secrets"])


def view_item(item_id, vault_name=None):
    """Read an item from Proton Pass and convert it into the template format, plus its type ('login', 'note' or
    the pass-cli type of other items) and number of custom fields ('extra_fields')."""
    cmd = ["item", "view", f"--item-id={item_id}", "--output", "json"]
    if vault_name:
        cmd.append(f"--vault-name={vault_name}")
    data = run_pass_cli_json(cmd)

    try:
        content = data["item"]["content"]
        if not isinstance(content["content"], dict) or len(content["content"]) != 1:
            raise ValueError(f"expected a single item type, got {json.dumps(content['content'])}")
        [(key, data)] = content["content"].items()
        item = {
            "type": ITEM_TYPES.get(key, key),
            "title": content["title"],
            "note": content["note"] or None,
            "extra_fields": len(content.get("extra_fields") or []),
        }
        if key == "Login":
            item.update(
                {
                    "username": data["username"] or None,
                    "email": data["email"] or None,
                    "password": data["password"] or None,
                    "totp_uri": data["totp_uri"] or None,
                    "urls": data["urls"],
                }
            )
        return item
    except (ValueError, KeyError, TypeError) as e:
        raise PassCliError(f"Unexpected pass-cli item view output ({type(e).__name__}: {e})") from e
