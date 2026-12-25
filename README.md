# pass-cli-tools

Create and verify Proton Pass login, credit card and note items, and export all vaults, using
[pass-cli](https://protonpass.github.io/pass-cli/).

## Install

```sh
uv tool install -e .
```

## Usage

```sh
# Create a login (or a note, if none of the login and credit card options are given)
pass-cli-item create --title GitHub --username me --url https://github.com --extra-field "Account ID=12345"

# Read the password from stdin instead of the command line, and verify the created item
pass-cli-item create --title GitHub --username me --password - --verify

# Create a credit card (if any of --cardholder-name, --number, --cvv, --expiration-date and --pin are given),
# reading the PIN from stdin
pass-cli-item create --title "Main Card" --cardholder-name "Jane Doe" --number "4111 1111 1111 1111" \
    --cvv 123 --expiration-date 2027-12 --pin -

# Print the template (with secrets masked) without creating anything
pass-cli-item create --title "Server notes" --note "Rack 4" -n

# Verify an existing item
pass-cli-item verify --item-id ITEM_ID

# Verify all items of all vaults, or of one vault
pass-cli-item verify
pass-cli-item verify --vault-name Personal

# Export all vaults (including secrets) as JSON to stdout
pass-cli-item export

# Export all vaults encrypted with gpg to ProtonPass_all_YYYY-MM-DD.pgp, or to the given file
pass-cli-item export --encrypt
pass-cli-item export --encrypt -o backup.pgp
```

`verify` checks that:

- the item is a login, a credit card or a note;
- a login with a password also has a username or email;
- a login has at least one of username, email, password, TOTP or URLs (otherwise it should be a note);
- a credit card has at least one of cardholder name, number, CVV, expiration date or PIN (otherwise it should be a
  note);
- the item has no pass-cli custom fields;
- the note is in the format written by `create`.

Without `--item-id`, `verify` checks all active (not trashed) items, skipping items that are not logins, credit
cards or notes, prints the problems of each invalid item and a summary, and exits with 1 if any item is invalid.
With `-v`, it also prints the valid and skipped items, with their type (e.g. `skipped (alias)`).

`export` writes a JSON object keyed by vault name, with the `pass-cli item list --show-secrets` output of each
vault as the value. Vault names must be unique. With `--encrypt`, the export is encrypted with
`gpg --symmetric --cipher-algo AES256`, which prompts for the passphrase.

## Note format

Extra fields are stored in the note, after a `---` line, as deb822-style (debian/control) fields:

```
Free text
---
Title: value
Multi-line:
 line 1
 .
 line 3
```

A note without fields has no `---` line, a note without free text starts with `---`. The free text must not
contain a `---` line. Titles must be unique (case-insensitive), must not start with whitespace, contain line
breaks or `: `, or end with `:`. Values must not contain a line that is exactly `.`.

## Development

```sh
uv run pytest
```
