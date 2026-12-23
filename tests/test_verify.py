import pytest

from pass_cli_tools.cli import main


def login(username="u", email="", password="pw", totp_uri="", urls=()):
    return {"Login": {"username": username, "email": email, "password": password, "totp_uri": totp_uri,
                      "urls": list(urls), "passkeys": []}}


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
        ({"CreditCard": {}}, "", [], ["Unsupported item type: CreditCard"]),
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


def test_missing_item_id(pass_cli, capfd):
    with pytest.raises(SystemExit) as e:
        main(["verify"])
    assert e.value.code == 2
    assert "--item-id" in capfd.readouterr().err
