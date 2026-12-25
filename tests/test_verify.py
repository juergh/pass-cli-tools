import pytest

from pass_cli_tools.cli import main


def login(username="u", email="", password="pw", totp_uri="", urls=()):
    return {"Login": {"username": username, "email": email, "password": password, "totp_uri": totp_uri,
                      "urls": list(urls), "passkeys": []}}


def card(cardholder_name="", number="", cvv="", expiration_date="", pin="1234"):
    return {"CreditCard": {"cardholder_name": cardholder_name, "card_type": "Unspecified", "number": number,
                           "verification_number": cvv, "expiration_date": expiration_date, "pin": pin}}


def verify(*args):
    return main(["verify", "--item-id", "item123", *args])


@pytest.mark.parametrize(
    "content, note, item_type",
    [
        ({"Note": None}, "", "note"),
        ({"Note": None}, "hi\n---\nA: b\nMulti:\n l1\n .\n l3", "note"),
        (login(), "---\nA: b", "login"),
        (login(username="", password="", urls=["https://x"]), "", "login"),
        (login(username="", password="", totp_uri="otpauth://totp/x?secret=AB"), "", "login"),
        (card(), "---\nA: b", "credit-card"),
        (card("Jane", "4111111111111111", "123", "2027-12", ""), "", "credit-card"),
    ],
)
def test_valid(pass_cli, capfd, content, note, item_type):
    pass_cli.set_view(content, note=note)
    assert verify("--vault-name", "V") == 0
    assert f"II: Item item123 ({item_type}) is valid" in capfd.readouterr().err
    assert pass_cli.calls() == [["item", "view", "--item-id=item123", "--output", "json", "--vault-name=V"]]


@pytest.mark.parametrize(
    "content, note, extra_fields, messages",
    [
        (login(username=""), "", [], ["Login has a password but no username or email"]),
        (login(username="", password=""), "", [], ["should be a note item"]),
        (login(urls=[""], username="", password=""), "", [], ["should be a note item"]),
        ({"Note": None}, "a\n---\nA: b ", [], ["Line 3: fields are not in the standard format"]),
        ({"Note": None}, "", [{}, {}], ["Item has 2 custom field(s); extra fields belong in the note"]),
        (
            login(username=""),
            "---",
            [{}],
            ["custom field(s)", "password but no username", "'---' line without fields"],
        ),
        (card(pin=""), "", [], ["Credit card has no cardholder name, number, CVV, expiration date or PIN (should "
                                + "be a note item)"]),
        (card(), "a\n---", [{}], ["custom field(s)", "'---' line without fields"]),
        ({"Alias": {}}, "", [], ["Unsupported item type: Alias"]),
    ],
)
def test_invalid(pass_cli, capfd, content, note, extra_fields, messages):
    pass_cli.set_view(content, note=note, extra_fields=extra_fields)
    assert verify() == 1
    err = capfd.readouterr().err
    for message in messages:
        assert message in err
    assert "EE: Item item123 is not valid" in err


def test_secrets_not_printed(pass_cli, capfd):
    pass_cli.set_view(login(username="", password="s3cret"))
    assert verify() == 1
    assert "s3cret" not in capfd.readouterr().err


@pytest.mark.parametrize(
    "view",
    [
        "not json",
        '{"item": {}}',
        '{"item": {"content": {"title": "T", "note": "", "content": "Note"}}}',
        '{"item": {"content": {"title": "T", "note": "", "content": {"Note": null, "Login": {}}}}}',
        '{"item": {"content": {"title": "T", "note": "", "content": {"Login": {}}}}}',
    ],
)
def test_unexpected_output(pass_cli, capfd, view):
    pass_cli.set("view.json", view)
    assert verify() == 1
    assert "EE: Unexpected pass-cli item view output" in capfd.readouterr().err


def test_view_fails(pass_cli, capfd):
    pass_cli.set("view.rc", "5")
    assert verify() == 5
    assert "EE: pass-cli item view failed with exit code 5" in capfd.readouterr().err


def test_dash_item_id(pass_cli, capfd):
    pass_cli.set_view({"Note": None})
    assert main(["verify", "--item-id", "-yJH5n==", "--vault-name", "-V"]) == 0
    assert "II: Item -yJH5n== (note) is valid" in capfd.readouterr().err
    assert pass_cli.calls() == [["item", "view", "--item-id=-yJH5n==", "--output", "json", "--vault-name=-V"]]


@pytest.mark.parametrize("argv", [["-h"], ["verify", "--help"], ["create", "-h"]])
def test_help(pass_cli, capfd, argv):
    assert main(argv) == 0
    assert "Usage: pass-cli-item" in capfd.readouterr().out
    assert pass_cli.calls() == []


def test_missing_command(capfd):
    with pytest.raises(SystemExit) as e:
        main([])
    assert e.value.code == 2
    assert "EE: Missing command" in capfd.readouterr().err


def test_missing_item_id_value(pass_cli, capfd):
    with pytest.raises(SystemExit) as e:
        main(["verify", "--item-id"])
    assert e.value.code == 2
    assert "Option '--item-id' requires an argument" in capfd.readouterr().err
    assert pass_cli.calls() == []


def item(item_id, content, title="T", note="", extra_fields=(), state="Active"):
    """Return an item as in the output of pass-cli item list --show-secrets."""
    return {"id": item_id, "share_id": "s", "vault_id": "v", "state": state, "flags": [],
            "content": {"title": title, "note": note, "item_uuid": "u", "content": content,
                        "extra_fields": list(extra_fields)}}


def items(*entries):
    return {"items": list(entries), "folders": []}


def verify_all(*args):
    return main(["verify", *args])


def list_call(vault):
    return ["item", "list", vault, "--filter-state", "active", "--output", "json", "--show-secrets"]


def test_all_valid(pass_cli, capfd):
    pass_cli.set_vaults({
        "Personal": items(item("i1", login()), item("i2", {"Note": None}, note="hi\n---\nA: b")),
        "-Work vault": items(item("i3", login(username="", password="", urls=["https://x"]))),
    })
    assert verify_all() == 0
    assert capfd.readouterr().err == "II: Checked 3 items in 2 vaults: 3 valid, 0 invalid, 0 skipped (not a login, " \
        + "note or credit card)\n"
    assert pass_cli.calls() == [["vault", "list", "--output", "json"], list_call("--share-id=s0"),
                                list_call("--share-id=s1")]


def test_all_mixed(pass_cli, capfd):
    pass_cli.set_vaults({
        "Personal": items(
            item("i1", login(username=""), title="GitHub"),
            item("i2", {"Alias": {}}, title="Alias"),
            item("i3", {"Note": None}, note="---\nA: b ", extra_fields=[{}], title="Server"),
        ),
        "Work": items(item("i4", {"SshKey": {}}), item("i5", {"Note": None}), item("i6", login(), state="Trashed",
                                                                                   note="---"),
                      item("i7", card(pin=""), title="Card")),
    })
    assert verify_all() == 1
    err = capfd.readouterr().err
    assert err.splitlines() == [
        "EE: Personal / GitHub (i1): Login has a password but no username or email",
        "EE: Personal / Server (i3): Item has 1 custom field(s); extra fields belong in the note",
        "EE: Personal / Server (i3): Line 2: fields are not in the standard format (expected 'A: b', got 'A: b ')",
        "EE: Work / Card (i7): Credit card has no cardholder name, number, CVV, expiration date or PIN (should be a "
        + "note item)",
        "II: Checked 6 items in 2 vaults: 1 valid, 3 invalid, 2 skipped (not a login, note or credit card)",
    ]


def test_all_verbose(pass_cli, capfd):
    pass_cli.set_vaults({
        "Personal": items(
            item("i1", login(), title="GitHub"),
            item("i2", {"Alias": {}}, title="me@alias"),
            item("i3", {"Note": None}, extra_fields=[{}], title="Server"),
        ),
        "Work": items(item("i4", {"SshKey": {}}, title="Deploy"), item("i5", card(), title="Card"),
                      item("i6", {"Note": None}, title="Notes")),
    })
    assert verify_all("-v") == 1
    assert capfd.readouterr().err.splitlines() == [
        "II: Personal / GitHub (i1): valid (login)",
        "II: Personal / me@alias (i2): skipped (alias)",
        "EE: Personal / Server (i3): Item has 1 custom field(s); extra fields belong in the note",
        "II: Work / Deploy (i4): skipped (ssh-key)",
        "II: Work / Card (i5): valid (credit-card)",
        "II: Work / Notes (i6): valid (note)",
        "II: Checked 6 items in 2 vaults: 3 valid, 1 invalid, 2 skipped (not a login, note or credit card)",
    ]


def test_verbose_single_item(pass_cli, capfd):
    pass_cli.set_view({"Note": None})
    assert verify("--verbose") == 0
    assert capfd.readouterr().err == "II: Item item123 (note) is valid\n"


def test_all_one_vault(pass_cli, capfd):
    pass_cli.set_vaults({"A": items(item("i1", login(username=""))), "-B": items(item("i2", login()))})
    assert verify_all("--vault-name", "-B") == 0
    assert "II: Checked 1 item in 1 vault: 1 valid, 0 invalid, 0 skipped" in capfd.readouterr().err
    assert pass_cli.calls() == [list_call("--vault-name=-B")]


def test_all_no_vaults(pass_cli, capfd):
    assert verify_all() == 0
    assert "II: Checked 0 items in 0 vaults: 0 valid, 0 invalid, 0 skipped" in capfd.readouterr().err


@pytest.mark.parametrize(
    "entry, message",
    [
        ({"id": "i1", "content": {"title": "Bad", "content": {"Note": None}}}, "Personal / Bad (i1): Unexpected item "
         + "data (KeyError: 'note')"),
        ("not an item", "Personal / ? (?): Unexpected item data (TypeError:"),
        (item("i1", {"Note": None}, note=5), "Personal / T (i1): Unexpected item data (AttributeError:"),
    ],
)
def test_all_unexpected_item(pass_cli, capfd, entry, message):
    pass_cli.set_vaults({"Personal": items(entry, item("i2", {"Note": None}))})
    assert verify_all() == 1
    err = capfd.readouterr().err
    assert f"EE: {message}" in err
    assert "1 valid, 1 invalid" in err


@pytest.mark.parametrize("output", ["not json", '{"folders": []}', '{"items": {}}'])
def test_all_unexpected_item_list_output(pass_cli, capfd, output):
    pass_cli.set_vaults({"Personal": output})
    assert verify_all() == 1
    assert "EE: Unexpected pass-cli item list output" in capfd.readouterr().err


def test_all_vault_list_fails(pass_cli, capfd):
    pass_cli.set("vault-list.rc", "6")
    assert verify_all() == 6
    assert "EE: pass-cli vault list failed with exit code 6" in capfd.readouterr().err


def test_all_item_list_fails(pass_cli, capfd):
    pass_cli.set_vaults({"Personal": items()})
    pass_cli.set("list.rc", "7")
    assert verify_all() == 7
    err = capfd.readouterr().err
    assert "EE: pass-cli item list failed with exit code 7" in err
    assert "II: Checked" not in err
