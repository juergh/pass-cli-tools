import datetime
import json

import pytest

from pass_cli_tools.cli import main

ITEMS = {
    "Personal": {"items": [{"id": "i1", "title": "GitHub"}], "folders": []},
    "My Vault": {"items": [], "folders": [{"folder_id": "f1", "folder_name": "Work", "parent_id": None}]},
    "-Dash": {"items": [{"id": "i2", "title": "Zürich"}], "folders": []},
}


def export(*args):
    return main(["export", *args])


def test_export_stdout(pass_cli, capfd):
    pass_cli.set_vaults(ITEMS)
    assert export() == 0
    out, err = capfd.readouterr()
    assert json.loads(out) == ITEMS
    assert list(json.loads(out)) == ["Personal", "My Vault", "-Dash"]
    assert "Zürich" in out
    assert err == ""
    assert pass_cli.calls() == [["vault", "list", "--output", "json"]] + [
        ["item", "list", f"--vault-name={name}", "--output", "json", "--show-secrets"] for name in ITEMS
    ]


def test_export_no_vaults(pass_cli, capfd):
    assert export() == 0
    assert json.loads(capfd.readouterr().out) == {}


@pytest.mark.parametrize("args", [[], ["-o", "backup.pgp"], ["--output", "-backup.pgp"]])
def test_export_encrypt(pass_cli, capfd, tmp_path, monkeypatch, args):
    monkeypatch.chdir(tmp_path)
    pass_cli.set_vaults(ITEMS)
    assert export("--encrypt", *args) == 0
    output = args[1] if args else f"ProtonPass_all_{datetime.date.today().isoformat()}.pgp"
    out, err = capfd.readouterr()
    assert out == ""
    assert f"II: Wrote {output}" in err
    assert pass_cli.gpg_args() == ["--symmetric", "--cipher-algo", "AES256", "--output", output]
    assert json.loads(pass_cli.gpg_input()) == ITEMS
    assert (tmp_path / output).read_text().startswith("encrypted:")


def test_output_requires_encrypt(pass_cli, capfd):
    with pytest.raises(SystemExit) as e:
        export("-o", "backup.pgp")
    assert e.value.code == 2
    assert "EE: -o/--output requires --encrypt" in capfd.readouterr().err
    assert pass_cli.calls() == []


def test_duplicate_vault_names(pass_cli, capfd):
    pass_cli.set("vaults.json", json.dumps({"vaults": [{"name": n, "share_id": f"s{i}"} for i, n in enumerate("ABA")]}))
    assert export() == 1
    out, err = capfd.readouterr()
    assert out == ""
    assert 'EE: Duplicate vault names: "A"' in err
    assert pass_cli.calls() == [["vault", "list", "--output", "json"]]


def test_vault_list_fails(pass_cli, capfd):
    pass_cli.set("vault-list.rc", "3")
    assert export() == 3
    assert "EE: pass-cli vault list failed with exit code 3" in capfd.readouterr().err


def test_item_list_fails(pass_cli, capfd):
    pass_cli.set_vaults(ITEMS)
    pass_cli.set("list.rc", "4")
    assert export("--encrypt") == 4
    out, err = capfd.readouterr()
    assert out == ""
    assert "EE: pass-cli item list failed with exit code 4" in err
    assert not (pass_cli.state / "gpg.args").exists()


@pytest.mark.parametrize(
    "vaults",
    ["not json", '{"vaults": {}}', '{"vaults": [{"title": "A"}]}', '{"vaults": [{"name": 1}]}', '[]'],
)
def test_unexpected_vault_list_output(pass_cli, capfd, vaults):
    pass_cli.set("vaults.json", vaults)
    assert export() == 1
    assert "EE: Unexpected pass-cli vault list output" in capfd.readouterr().err


def test_unexpected_item_list_output(pass_cli, capfd):
    pass_cli.set_vaults({"A": "not json"})
    assert export() == 1
    out, err = capfd.readouterr()
    assert out == ""
    assert "EE: Unexpected pass-cli item list output" in err


def test_gpg_fails(pass_cli, capfd, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    pass_cli.set("gpg.rc", "2")
    assert export("--encrypt") == 2
    assert "EE: gpg failed with exit code 2" in capfd.readouterr().err


def test_gpg_missing(pass_cli, capfd, monkeypatch):
    monkeypatch.setattr("pass_cli_tools.export.GPG_CMD", ["nonexistent-gpg"])
    with pytest.raises(SystemExit) as e:
        export("--encrypt")
    assert e.value.code == 127
    assert "EE: gpg not found" in capfd.readouterr().err
