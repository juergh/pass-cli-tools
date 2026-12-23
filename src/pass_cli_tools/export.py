"""Export all vaults."""

import datetime
import json
import subprocess
import sys

from .passcli import PassCliError, list_items, list_vaults

GPG_CMD = ["gpg", "--symmetric", "--cipher-algo", "AES256"]


def default_output():
    return f"ProtonPass_all_{datetime.date.today().isoformat()}.pgp"


def export_vaults():
    """Return the items of all vaults, keyed by vault name. Vault names must be unique, otherwise the export
    would be ambiguous."""
    names = [vault["name"] for vault in list_vaults()]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise PassCliError(f"Duplicate vault names: {', '.join(json.dumps(name) for name in duplicates)}")
    return {name: list_items(vault_name=name) for name in names}


def encrypt(data, output):
    """Encrypt the data with gpg and write it to the output file. Return the gpg exit code."""
    try:
        result = subprocess.run(GPG_CMD + ["--output", output], input=data, text=True, encoding="utf-8",
                                check=False)
    except FileNotFoundError:
        print("EE: gpg not found", file=sys.stderr)
        sys.exit(127)
    if result.returncode:
        print(f"EE: gpg failed with exit code {result.returncode}", file=sys.stderr)
        return result.returncode
    print(f"II: Wrote {output}", file=sys.stderr)
    return 0


def run(args):
    try:
        vaults = export_vaults()
    except PassCliError as e:
        print(f"EE: {e}", file=sys.stderr)
        return e.returncode

    data = json.dumps(vaults, indent=2, ensure_ascii=False) + "\n"
    if args.encrypt:
        return encrypt(data, args.output or default_output())

    sys.stdout.write(data)
    sys.stdout.flush()
    return 0
