import json
from datetime import datetime
from pathlib import Path

import pytest

from atjournal import desktop

NOW = datetime(2026, 12, 27, 9, 30, 0)


def make_bin(tmp_path: Path, suffix: str = ".exe") -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("paper-search-mcp", "atjournal-mcp"):
        (bin_dir / f"{name}{suffix}").write_text("")
    return bin_dir


def servers(bin_dir: Path, **kwargs) -> dict:
    defaults = dict(email=None, openalex_key=None, data_dir=Path("D"), export_dir=Path("E"))
    defaults.update(kwargs)
    return desktop.build_servers(bin_dir, **defaults)


def test_config_paths_windows_includes_store_build(tmp_path):
    local = tmp_path / "Local"
    (local / "Packages" / "Claude_pzs8sxrjxfjjc").mkdir(parents=True)
    (local / "Packages" / "SomethingElse_123").mkdir(parents=True)
    env = {"APPDATA": str(tmp_path / "Roaming"), "LOCALAPPDATA": str(local)}
    paths = desktop.config_paths("win32", env, tmp_path)
    assert paths == [
        tmp_path / "Roaming" / "Claude" / "claude_desktop_config.json",
        local / "Packages" / "Claude_pzs8sxrjxfjjc" / "LocalCache" / "Roaming" / "Claude" / "claude_desktop_config.json",
    ]


def test_config_paths_mac_and_linux(tmp_path):
    assert desktop.config_paths("darwin", {}, tmp_path) == [
        tmp_path / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    ]
    assert desktop.config_paths("linux", {}, tmp_path) == [
        tmp_path / ".config" / "Claude" / "claude_desktop_config.json"
    ]


def test_build_servers_uses_absolute_exe_paths_and_env(tmp_path):
    bin_dir = make_bin(tmp_path)
    result = servers(bin_dir, email="a@b.id", openalex_key="KEY", data_dir=tmp_path / "data")
    assert result["paper-search"]["command"] == str(bin_dir / "paper-search-mcp.exe")
    assert result["atjournal"]["command"] == str(bin_dir / "atjournal-mcp.exe")
    assert result["paper-search"]["args"] == [] and result["atjournal"]["args"] == []
    assert result["paper-search"]["env"] == {"PYTHONUTF8": "1", "UNPAYWALL_EMAIL": "a@b.id"}
    assert result["atjournal"]["env"] == {
        "PYTHONUTF8": "1",
        "ATJOURNAL_DATA_DIR": str(tmp_path / "data"),
        "ATJOURNAL_EXPORT_DIR": "E",
        "CONTACT_EMAIL": "a@b.id",
        "OPENALEX_API_KEY": "KEY",
    }


def test_build_servers_finds_unix_executables_and_omits_unset_values(tmp_path):
    bin_dir = make_bin(tmp_path, suffix="")
    result = servers(bin_dir)
    assert result["atjournal"]["command"] == str(bin_dir / "atjournal-mcp")
    assert "CONTACT_EMAIL" not in result["atjournal"]["env"]
    assert "OPENALEX_API_KEY" not in result["atjournal"]["env"]
    assert "UNPAYWALL_EMAIL" not in result["paper-search"]["env"]


def test_rerun_with_blank_values_removes_them_and_omitted_values_are_kept(tmp_path):
    bin_dir = make_bin(tmp_path)
    first = desktop.merge_config(None, servers(bin_dir, email="lama@contoh.id", openalex_key="KEY"))
    text = json.dumps(first)
    # Blank email (prompt skipped): both email variables go away; key not given: kept.
    merged = desktop.merge_config(text, servers(bin_dir, email=""))
    assert "CONTACT_EMAIL" not in merged["mcpServers"]["atjournal"]["env"]
    assert "UNPAYWALL_EMAIL" not in merged["mcpServers"]["paper-search"]["env"]
    assert merged["mcpServers"]["atjournal"]["env"]["OPENALEX_API_KEY"] == "KEY"
    # Blank key given explicitly: removed.
    merged = desktop.merge_config(text, servers(bin_dir, openalex_key=""))
    assert "OPENALEX_API_KEY" not in merged["mcpServers"]["atjournal"]["env"]
    assert merged["mcpServers"]["atjournal"]["env"]["CONTACT_EMAIL"] == "lama@contoh.id"
    assert None not in merged["mcpServers"]["atjournal"]["env"].values()


def test_build_servers_reports_missing_program(tmp_path, monkeypatch):
    monkeypatch.setattr(desktop.shutil, "which", lambda name: None)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    with pytest.raises(desktop.ConfigError, match="paper-search-mcp"):
        servers(bin_dir)


def test_build_servers_rejects_bad_email(tmp_path):
    with pytest.raises(desktop.ConfigError, match="email"):
        servers(make_bin(tmp_path), email="bukan-email")


def test_merge_keeps_other_settings_and_manual_env(tmp_path):
    existing = {
        "preferences": {"theme": "dark"},
        "mcpServers": {
            "filesystem": {"command": "npx", "args": ["-y", "x"]},
            "atjournal": {"command": "old.exe", "args": [], "env": {"OPENALEX_API_KEY": "MANUAL", "PYTHONUTF8": "0"}},
            "paper-search": {"command": "old.exe", "env": {"DOAJ_API_KEY": "DOAJ"}},
        },
    }
    new = servers(make_bin(tmp_path))
    merged = desktop.merge_config(json.dumps(existing), new)
    assert merged["preferences"] == {"theme": "dark"}
    assert merged["mcpServers"]["filesystem"] == existing["mcpServers"]["filesystem"]
    assert merged["mcpServers"]["atjournal"]["command"] == new["atjournal"]["command"]
    assert merged["mcpServers"]["atjournal"]["env"]["OPENALEX_API_KEY"] == "MANUAL"
    assert merged["mcpServers"]["atjournal"]["env"]["PYTHONUTF8"] == "1"
    assert merged["mcpServers"]["paper-search"]["env"]["DOAJ_API_KEY"] == "DOAJ"
    assert set(merged["mcpServers"]) == {"filesystem", "atjournal", "paper-search"}


@pytest.mark.parametrize("text", [None, "", "  \n"])
def test_merge_starts_from_empty_config(text, tmp_path):
    merged = desktop.merge_config(text, servers(make_bin(tmp_path)))
    assert set(merged) == {"mcpServers"}


@pytest.mark.parametrize("text", ["{not json", "[1, 2]", '{"mcpServers": []}'])
def test_merge_refuses_broken_config(text, tmp_path):
    with pytest.raises(desktop.ConfigError):
        desktop.merge_config(text, servers(make_bin(tmp_path)))


def test_write_config_creates_new_file_without_backup(tmp_path):
    path = tmp_path / "Claude" / "claude_desktop_config.json"
    status, backup = desktop.write_config(path, servers(make_bin(tmp_path)), NOW)
    assert status == "dibuat" and backup is None
    data = json.loads(path.read_bytes().decode("utf-8"))
    assert set(data["mcpServers"]) == {"paper-search", "atjournal"}


def test_write_config_backs_up_and_handles_bom(tmp_path):
    path = tmp_path / "claude_desktop_config.json"
    original = '{"mcpServers": {"other": {"command": "x"}}}'
    path.write_bytes(b"\xef\xbb\xbf" + original.encode("utf-8"))
    status, backup = desktop.write_config(path, servers(make_bin(tmp_path)), NOW)
    assert status == "diperbarui"
    assert backup == tmp_path / "claude_desktop_config.json.backup-20261227-093000"
    assert backup.read_bytes() == b"\xef\xbb\xbf" + original.encode("utf-8")
    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert set(json.loads(raw)["mcpServers"]) == {"other", "paper-search", "atjournal"}


def test_write_config_is_idempotent(tmp_path):
    path = tmp_path / "claude_desktop_config.json"
    new = servers(make_bin(tmp_path))
    desktop.write_config(path, new, NOW)
    before = path.read_bytes()
    status, backup = desktop.write_config(path, new, NOW)
    assert status == "sudah sesuai" and backup is None
    assert path.read_bytes() == before
    assert list(tmp_path.glob("*.backup-*")) == []


def test_write_config_leaves_broken_file_untouched(tmp_path):
    path = tmp_path / "claude_desktop_config.json"
    path.write_text("{oops")
    with pytest.raises(desktop.ConfigError):
        desktop.write_config(path, servers(make_bin(tmp_path)), NOW)
    assert path.read_text() == "{oops"
    assert list(tmp_path.glob("*.backup-*")) == []


def test_main_writes_every_config_path(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ATJOURNAL_DATA_DIR", str(tmp_path / "data"))
    bin_dir = make_bin(tmp_path)
    first, second = tmp_path / "a" / "c.json", tmp_path / "b" / "c.json"
    code = desktop.main([
        "--bin-dir", str(bin_dir), "--export-dir", str(tmp_path / "dl"),
        "--config", str(first), "--config", str(second),
    ])
    assert code == 0
    for path in (first, second):
        env = json.loads(path.read_text())["mcpServers"]["atjournal"]["env"]
        assert env["ATJOURNAL_DATA_DIR"] == str(tmp_path / "data")
        assert env["ATJOURNAL_EXPORT_DIR"] == str(tmp_path / "dl")
    assert "Claude Desktop" in capsys.readouterr().out


def test_main_returns_error_code_on_broken_config(tmp_path, capsys):
    path = tmp_path / "c.json"
    path.write_text("{oops")
    code = desktop.main(["--bin-dir", str(make_bin(tmp_path)), "--config", str(path)])
    assert code == 1
    assert "GAGAL" in capsys.readouterr().out


def test_main_succeeds_when_one_of_several_configs_is_broken(tmp_path, capsys):
    good, broken = tmp_path / "a" / "c.json", tmp_path / "b" / "c.json"
    broken.parent.mkdir()
    broken.write_text("{oops")
    code = desktop.main(["--bin-dir", str(make_bin(tmp_path)), "--config", str(good), "--config", str(broken)])
    assert code == 0
    assert "atjournal" in json.loads(good.read_text())["mcpServers"]
    assert broken.read_text() == "{oops"
    out = capsys.readouterr().out
    assert "PERINGATAN" in out and str(broken) in out


def test_main_parses_blank_email_flag(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"mcpServers": {"atjournal": {"command": "x", "env": {"CONTACT_EMAIL": "lama@contoh.id"}}}}))
    # PowerShell 5.1 drops empty native arguments, so the installer passes --email=
    assert desktop.main(["--bin-dir", str(make_bin(tmp_path)), "--email=", "--config", str(path)]) == 0
    assert "CONTACT_EMAIL" not in json.loads(path.read_text())["mcpServers"]["atjournal"]["env"]


def test_paper_search_keys_follow_the_same_rules(tmp_path):
    bin_dir = make_bin(tmp_path)
    first = desktop.merge_config(None, servers(bin_dir, semantic_key="S2", doaj_key="DJ"))
    assert first["mcpServers"]["paper-search"]["env"]["SEMANTIC_SCHOLAR_API_KEY"] == "S2"
    assert first["mcpServers"]["paper-search"]["env"]["DOAJ_API_KEY"] == "DJ"
    merged = desktop.merge_config(json.dumps(first), servers(bin_dir, doaj_key=""))
    assert merged["mcpServers"]["paper-search"]["env"]["SEMANTIC_SCHOLAR_API_KEY"] == "S2"
    assert "DOAJ_API_KEY" not in merged["mcpServers"]["paper-search"]["env"]
