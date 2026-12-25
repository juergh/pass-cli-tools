import io
import json

import pytest

from pass_cli_tools.cli import main


def create(*args):
    return main(["create", "--title", "T", *args])


def test_note_item(pass_cli):
    assert create("--note", "hi", "--extra-field", "A=b=c") == 0
    assert pass_cli.calls() == [["item", "create", "note", "--from-template", "-"]]
    assert pass_cli.created() == {"type": "note", "template": {"title": "T", "note": "hi\n---\nA: b=c"}}


def test_note_item_empty_values(pass_cli):
    assert create("--username", "", "--url", "", "--vault-name", "V") == 0
    assert pass_cli.calls() == [["item", "create", "note", "--vault-name=V", "--from-template", "-"]]
    assert pass_cli.created()["template"] == {"title": "T", "note": None}


def test_note_item_ignores_env_password(pass_cli, monkeypatch):
    monkeypatch.setenv("PROTON_PASS_PASSWORD", "envpw")
    assert create() == 0
    assert pass_cli.created()["type"] == "note"


@pytest.mark.parametrize(
    "args, password",
    [
        (["--username", "u"], "envpw"),
        (["--email", "e", "--password", "pw"], "pw"),
        (["--url", "https://x"], None),
        (["--totp-uri", "JBSWY3DPEHPK3PXP"], None),
    ],
)
def test_login_item(pass_cli, monkeypatch, args, password):
    monkeypatch.setenv("PROTON_PASS_PASSWORD", "envpw")
    assert create(*args) == 0
    created = pass_cli.created()
    assert created["type"] == "login"
    assert created["template"]["password"] == password


def test_password_from_stdin(pass_cli, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO("secret\n"))
    assert create("--username", "u", "--password", "-") == 0
    assert pass_cli.created()["template"]["password"] == "secret"


def test_card_item(pass_cli):
    args = ["--vault-name", "V", "--cardholder-name", "Jane Doe", "--number", "4111 1111-1111 1111", "--cvv", "123",
            "--expiration-date", "2027-12", "--pin", "1234", "--note", "hi"]
    assert create(*args) == 0
    assert pass_cli.calls() == [["item", "create", "credit-card", "--vault-name=V", "--from-template", "-"]]
    assert pass_cli.created()["template"] == {"title": "T", "cardholder_name": "Jane Doe", "number": "4111111111111111",
                                              "cvv": "123", "expiration_date": "2027-12", "pin": "1234", "note": "hi"}


@pytest.mark.parametrize(
    "args, key",
    [
        (["--cardholder-name", "Jane"], "cardholder_name"),
        (["--number", "4111"], "number"),
        (["--cvv", "123"], "cvv"),
        (["--expiration-date", "2000-01"], "expiration_date"),
        (["--pin", "1234", "--username", ""], "pin"),
    ],
)
def test_card_item_single_option(pass_cli, args, key):
    assert create(*args) == 0
    created = pass_cli.created()
    assert created["type"] == "credit-card"
    assert [k for k, v in created["template"].items() if v is not None] == ["title", key]


def test_pin_from_stdin(pass_cli, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO("4321\n"))
    assert create("--pin", "-") == 0
    assert pass_cli.created()["template"]["pin"] == "4321"


def test_empty_pin_from_stdin(pass_cli, monkeypatch, capfd):
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    with pytest.raises(SystemExit) as e:
        create("--pin", "-", "--cvv", "123")
    assert e.value.code == 2
    assert "--pin: empty PIN read from stdin" in capfd.readouterr().err
    assert pass_cli.calls() == []


def test_dash_values(pass_cli):
    args = ["--vault-name", "-V", "--username", "-u", "--password", "-pw", "--url", "-x", "--extra-field", "-A=-b",
            "--note", "- item"]
    assert create(*args) == 0
    assert pass_cli.calls() == [["item", "create", "login", "--vault-name=-V", "--from-template", "-"]]
    assert pass_cli.created()["template"] == {"title": "T", "username": "-u", "email": None, "password": "-pw",
                                              "totp_uri": None, "urls": ["-x"], "note": "- item\n---\n-A: -b"}


@pytest.mark.parametrize(
    "args, message",
    [
        (["--password", "pw"], "--password requires --username or --email"),
        (["--password", "pw", "--url", "https://x"], "--password requires --username or --email"),
        (["--note", "a\n---\nb"], "must not contain a line that is exactly '---'"),
        (["--extra-field", "A"], "expected TITLE=VALUE"),
        (["--extra-field", "=b"], "Missing extra field title"),
        (["--extra-field", "A: B=c"], "must not contain ': '"),
        (["--extra-field", "A=x\n.\ny"], "line that is exactly '.'"),
        (["--extra-field", "A=b", "--extra-field", "a=c"], "Duplicate extra field title"),
        (["--pin", "1234", "--username", "u"], "--pin are not allowed with --username, --email, --password"),
        (["--cvv", "123", "--url", "https://x"], "are not allowed with"),
        (["--cardholder-name", "J", "--totp-uri", "JBSWY3DPEHPK3PXP"], "are not allowed with"),
        (["--number", "4111x"], "Invalid --number (must contain only digits, spaces and hyphens): '4111x'"),
        (["--number", " - "], "Invalid --number"),
        (["--expiration-date", "2027-1"], "Invalid --expiration-date (expected YYYY-MM, e.g. 2027-12): '2027-1'"),
        (["--expiration-date", "12/27"], "Invalid --expiration-date"),
        (["--expiration-date", "2027-13"], "Invalid --expiration-date"),
        (["--expiration-date", "1999-12"], "Invalid --expiration-date"),
        (["-n", "--verify"], "-n/--dry-run is not allowed with --verify"),
        (["--verify", "--dry-run"], "-n/--dry-run is not allowed with --verify"),
        (["--username"], "Option '--username' requires an argument"),
        (["--bogus"], "No such option '--bogus'"),
    ],
)
def test_usage_errors(pass_cli, capfd, args, message):
    with pytest.raises(SystemExit) as e:
        create(*args)
    assert e.value.code == 2
    assert message in capfd.readouterr().err
    assert pass_cli.calls() == []


def test_empty_title(pass_cli, capfd):
    with pytest.raises(SystemExit):
        main(["create", "--title", ""])
    assert "--title must not be empty" in capfd.readouterr().err


@pytest.mark.parametrize(
    "args, item_type, expected",
    [
        (["--note", "hi"], "note", {"title": "T", "note": "hi"}),
        (
            ["--username", "u", "--password", "pw", "--totp-uri", "otpauth://totp/x?secret=AB"],
            "login",
            {"title": "T", "username": "u", "email": None, "password": "********", "totp_uri": "********",
             "urls": [], "note": None},
        ),
        (
            ["--cardholder-name", "Jane", "--number", "4111", "--cvv", "123", "--pin", "1234"],
            "credit-card",
            {"title": "T", "cardholder_name": "Jane", "number": "********", "cvv": "********",
             "expiration_date": None, "pin": "********", "note": None},
        ),
    ],
)
def test_dry_run(pass_cli, capfd, args, item_type, expected):
    assert create("-n", *args) == 0
    out, err = capfd.readouterr()
    assert json.loads(out) == expected
    assert f"II: Item type: {item_type}" in err
    assert pass_cli.calls() == []


@pytest.mark.parametrize(
    "args",
    [
        ["--note", "hi", "--extra-field", "A=l1\n\nl3"],
        ["--email", "e", "--password", "pw", "--url", "https://x", "--extra-field", "A=b"],
        ["--number", "4111 1111", "--expiration-date", "2027-12", "--pin", "1234", "--extra-field", "A=b"],
    ],
)
def test_verify(pass_cli, capfd, args):
    assert create("--verify", *args) == 0
    out, err = capfd.readouterr()
    assert out == "item123\n"
    assert "II: Verified" in err
    assert pass_cli.calls()[1] == ["item", "view", "--item-id=item123", "--output", "json"]


def test_verify_mismatch(pass_cli, capfd):
    pass_cli.set_view({"Login": {"username": "x", "email": "", "password": "other", "totp_uri": "", "urls": []}})
    assert create("--verify", "--username", "u", "--password", "pw") == 1
    err = capfd.readouterr().err
    assert 'EE: username: expected "u", got "x"' in err
    assert "EE: password: stored value differs from input" in err
    assert "other" not in err
    assert "EE: Item item123 was created but failed verification" in err


def test_verify_card_mismatch(pass_cli, capfd):
    pass_cli.set_view({"CreditCard": {"cardholder_name": "Jane", "card_type": "Unspecified", "number": "4111",
                                      "verification_number": "999", "expiration_date": "", "pin": "0000"}})
    assert create("--verify", "--cardholder-name", "Jane", "--number", "4111", "--cvv", "123", "--pin", "1234") == 1
    err = capfd.readouterr().err
    assert "EE: cvv: stored value differs from input" in err
    assert "EE: pin: stored value differs from input" in err
    assert "number" not in err
    assert "999" not in err and "0000" not in err
    assert "EE: Item item123 was created but failed verification" in err


def test_verify_wrong_type(pass_cli, capfd):
    pass_cli.set_view({"Login": {"username": "u", "email": "", "password": "", "totp_uri": "", "urls": []}})
    assert create("--verify", "--note", "hi") == 1
    assert "EE: type: expected note, got login" in capfd.readouterr().err


def test_verify_custom_fields(pass_cli, capfd):
    pass_cli.set_view({"Note": None}, note="hi", extra_fields=[{"name": "x"}])
    assert create("--verify", "--note", "hi") == 1
    assert "custom field(s)" in capfd.readouterr().err


def test_verify_view_fails(pass_cli, capfd):
    pass_cli.set("view.rc", "3")
    assert create("--verify") == 1
    err = capfd.readouterr().err
    assert "pass-cli item view failed with exit code 3" in err
    assert "EE: Item item123 was created but could not be verified" in err


def test_verify_unexpected_create_output(pass_cli, capfd):
    pass_cli.set("create.out", "created item123\n")
    assert create("--verify") == 1
    assert "Unexpected pass-cli item create output" in capfd.readouterr().err


def test_create_fails(pass_cli):
    pass_cli.set("create.rc", "4")
    assert create() == 4
    assert create("--verify") == 4


def test_pass_cli_missing(monkeypatch, tmp_path, capfd):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(SystemExit) as e:
        create()
    assert e.value.code == 127
    assert "EE: pass-cli not found" in capfd.readouterr().err
