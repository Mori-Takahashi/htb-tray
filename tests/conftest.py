import pytest

from htb_tray import core


@pytest.fixture(autouse=True)
def _isolated_config(tmp_path, monkeypatch):
    conf_dir = tmp_path / "conf"
    monkeypatch.setattr(core, "CONF_DIR", conf_dir)
    monkeypatch.setattr(core, "CONF_FILE", conf_dir / "config.json")
