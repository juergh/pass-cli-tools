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


def view_item(item_id, vault_name=None):
    """Read an item from Proton Pass and convert it into the template format, plus its type ('login', 'note' or
    the pass-cli type of other items) and number of custom fields ('extra_fields')."""
    cmd = ["item", "view", f"--item-id={item_id}", "--output", "json"]
    if vault_name:
        cmd.append(f"--vault-name={vault_name}")
    result = run_pass_cli(cmd, stdout=subprocess.PIPE)
    if result.returncode:
        raise PassCliError(f"pass-cli item view failed with exit code {result.returncode}", result.returncode)

    try:
        content = json.loads(result.stdout)["item"]["content"]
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
