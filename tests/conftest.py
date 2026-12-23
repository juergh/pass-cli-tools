import json
import os
from pathlib import Path

import pytest

FAKE_PASS_CLI = Path(__file__).parent / "fake-pass-cli"
FAKE_GPG = Path(__file__).parent / "fake-gpg"


class FakePassCli:
    def __init__(self, state):
        self.state = state

    def calls(self):
        path = self.state / "calls.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]

    def created(self):
        return json.loads((self.state / "template").read_text())

    def set(self, name, value):
        (self.state / name).write_text(value)

    def set_view(self, content, title="T", note="", extra_fields=()):
        view = {"item": {"content": {"title": title, "note": note, "content": content,
                                     "extra_fields": list(extra_fields)}}}
        self.set("view.json", json.dumps(view))

    def set_vaults(self, items):
        """Set the vaults (in order) and their 'item list' output, a dict or a raw string."""
        self.set("vaults.json", json.dumps({"vaults": [{"name": name, "share_id": f"s{i}"}
                                                       for i, name in enumerate(items)]}))
        self.set("items.json", json.dumps(items))

    def gpg_args(self):
        return json.loads((self.state / "gpg.args").read_text())

    def gpg_input(self):
        return (self.state / "gpg.in").read_text()


@pytest.fixture
def pass_cli(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    state = tmp_path / "state"
    bin_dir.mkdir()
    state.mkdir()
    (bin_dir / "pass-cli").symlink_to(FAKE_PASS_CLI)
    (bin_dir / "gpg").symlink_to(FAKE_GPG)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_PASS_CLI_STATE", str(state))
    monkeypatch.delenv("PROTON_PASS_PASSWORD", raising=False)
    return FakePassCli(state)
