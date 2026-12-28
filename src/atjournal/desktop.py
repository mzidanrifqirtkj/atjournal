"""Register the paper-search and atjournal MCP servers in Claude Desktop's config file.

Run by the Windows installer (install/install-windows.ps1) after both tools are
installed with `uv tool install`. Safe to re-run: other settings and servers in
the file are kept, a timestamped backup is made before any change, and a file
that is not valid JSON is never overwritten.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from .config import load_settings

CONFIG_NAME = "claude_desktop_config.json"
PROGRAMS = {"paper-search": "paper-search-mcp", "atjournal": "atjournal-mcp"}


class ConfigError(Exception):
    """A problem the person running the installer has to fix by hand."""


def config_paths(platform: str = sys.platform, env: Mapping[str, str] = os.environ, home: Path | None = None) -> list[Path]:
    """Where Claude Desktop may read its config on this machine."""
    home = home or Path.home()
    if platform == "win32":
        appdata = env.get("APPDATA") or str(home / "AppData" / "Roaming")
        paths = [Path(appdata) / "Claude" / CONFIG_NAME]
        # The Microsoft Store (MSIX) build reads a virtualized copy of AppData
        # inside its package folder instead of %APPDATA%.
        local = Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local")
        for package in sorted((local / "Packages").glob("Claude_*")):
            paths.append(package / "LocalCache" / "Roaming" / "Claude" / CONFIG_NAME)
        return paths
    if platform == "darwin":
        return [home / "Library" / "Application Support" / "Claude" / CONFIG_NAME]
    base = env.get("XDG_CONFIG_HOME") or str(home / ".config")
    return [Path(base) / "Claude" / CONFIG_NAME]


def find_executable(name: str, bin_dir: Path | None) -> Path | None:
    if bin_dir:
        for candidate in (bin_dir / f"{name}.exe", bin_dir / name):
            if candidate.is_file():
                return candidate
    found = shutil.which(name)
    return Path(found) if found else None


def build_servers(
    bin_dir: Path | None,
    *,
    email: str | None,
    openalex_key: str | None,
    data_dir: Path,
    export_dir: Path,
    semantic_key: str | None = None,
    doaj_key: str | None = None,
) -> dict[str, dict[str, Any]]:
    """The two mcpServers entries, with absolute program paths.

    Claude Desktop starts servers with a reduced environment, so every path the
    atjournal server needs is passed explicitly instead of relying on
    %LOCALAPPDATA% or %USERPROFILE% being set.

    email and the keys: None keeps whatever the existing config has, an
    empty string removes it, anything else sets it. In the returned env a value
    of None marks a variable to remove; merge_config drops those.
    """
    if email is not None:
        email = email.strip()
        if email and ("@" not in email or " " in email):
            raise ConfigError(f"Alamat email tidak valid: {email!r}")
    commands = {}
    for key, program in PROGRAMS.items():
        path = find_executable(program, bin_dir)
        if path is None:
            raise ConfigError(f"Program {program} tidak ditemukan. Jalankan ulang pemasangan dari awal.")
        commands[key] = str(path)

    paper_env: dict[str, str | None] = {"PYTHONUTF8": "1"}
    atjournal_env: dict[str, str | None] = {
        "PYTHONUTF8": "1",
        "ATJOURNAL_DATA_DIR": str(data_dir),
        "ATJOURNAL_EXPORT_DIR": str(export_dir),
    }
    if email is not None:
        paper_env["UNPAYWALL_EMAIL"] = email or None
        atjournal_env["CONTACT_EMAIL"] = email or None
    for env, name, value in (
        (atjournal_env, "OPENALEX_API_KEY", openalex_key),
        (paper_env, "SEMANTIC_SCHOLAR_API_KEY", semantic_key),
        (paper_env, "DOAJ_API_KEY", doaj_key),
    ):
        if value is not None:
            env[name] = value.strip() or None
    return {
        "paper-search": {"command": commands["paper-search"], "args": [], "env": paper_env},
        "atjournal": {"command": commands["atjournal"], "args": [], "env": atjournal_env},
    }


def merge_config(text: str | None, servers: Mapping[str, dict[str, Any]]) -> dict[str, Any]:
    """Return the config with our servers set; everything else is kept.

    Environment variables someone added by hand to our entries (for example an
    API key) survive a re-run unless the installer sets or removes the same
    variable (an env value of None means remove).
    """
    if text is None or not text.strip():
        data: dict[str, Any] = {}
    else:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ConfigError(f"File pengaturan Claude Desktop rusak (baris {exc.lineno}); tidak diubah.") from exc
        if not isinstance(data, dict):
            raise ConfigError("File pengaturan Claude Desktop bukan objek JSON; tidak diubah.")
    current = data.get("mcpServers")
    if current is None:
        current = {}
    if not isinstance(current, dict):
        raise ConfigError('Bagian "mcpServers" di file pengaturan Claude Desktop rusak; tidak diubah.')
    merged = dict(current)
    for name, entry in servers.items():
        old = current.get(name)
        old_env = old.get("env") if isinstance(old, dict) else None
        env = {**(old_env if isinstance(old_env, dict) else {}), **entry.get("env", {})}
        merged[name] = {**entry, "env": {k: v for k, v in env.items() if v is not None}}
    data["mcpServers"] = merged
    return data


def write_config(path: Path, servers: Mapping[str, dict[str, Any]], now: datetime) -> tuple[str, Path | None]:
    """Merge our servers into one config file. Returns (status, backup path)."""
    text = path.read_text(encoding="utf-8-sig") if path.exists() else None
    data = merge_config(text, servers)
    if text is not None and text.strip() and json.loads(text) == data:
        return "sudah sesuai", None

    backup = None
    if text is not None and text.strip():
        backup = path.with_name(f"{path.name}.backup-{now:%Y%m%d-%H%M%S}")
        shutil.copy2(path, backup)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    # Plain UTF-8 without BOM: Claude Desktop's JSON parser rejects a BOM.
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return ("diperbarui" if text is not None else "dibuat"), backup


def main(argv: list[str] | None = None) -> int:
    """CLI: atjournal-setup-desktop [--bin-dir DIR] [--email ADDR] [--openalex-key KEY]"""
    parser = argparse.ArgumentParser(
        prog="atjournal-setup-desktop",
        description="Daftarkan server paper-search dan atjournal di Claude Desktop.",
    )
    parser.add_argument("--bin-dir", type=Path, help="folder program dari `uv tool dir --bin`")
    parser.add_argument(
        "--email",
        help="email kontak untuk OpenAlex/Crossref/Unpaywall; --email= menghapusnya, tanpa opsi ini nilai lama dipakai",
    )
    parser.add_argument(
        "--openalex-key",
        help="kunci API OpenAlex; --openalex-key= menghapusnya, tanpa opsi ini nilai lama dipakai",
    )
    parser.add_argument("--semantic-key", help="kunci API Semantic Scholar untuk paper-search; aturannya sama")
    parser.add_argument("--doaj-key", help="kunci API DOAJ untuk paper-search; aturannya sama")
    parser.add_argument("--export-dir", type=Path, help="folder tujuan file sitasi .ris (bawaan: Downloads)")
    parser.add_argument("--config", type=Path, action="append", help="file pengaturan tujuan (bisa diulang)")
    args = parser.parse_args(argv)

    settings = load_settings()
    try:
        servers = build_servers(
            args.bin_dir,
            email=args.email,
            openalex_key=args.openalex_key,
            semantic_key=args.semantic_key,
            doaj_key=args.doaj_key,
            data_dir=settings.data_dir,
            export_dir=args.export_dir or settings.export_dir,
        )
    except ConfigError as exc:
        print(f"GAGAL: {exc}")
        return 1

    # On Windows a machine can hold both the installer copy and a Microsoft Store
    # copy of the config. One that cannot be written is only a warning as long as
    # another one was written.
    written = 0
    now = datetime.now()
    for path in args.config or config_paths():
        try:
            status, backup = write_config(path, servers, now)
        except (ConfigError, OSError) as exc:
            print(f"PERINGATAN: {path} tidak diubah: {exc}")
            continue
        written += 1
        print(f"Pengaturan {status}: {path}")
        if backup:
            print(f"  Cadangan file lama: {backup}")
    if not written:
        print("GAGAL: tidak ada file pengaturan Claude Desktop yang bisa diubah.")
        return 1
    print("Selesai. Tutup Claude Desktop sepenuhnya (juga dari ikon di pojok kanan bawah), lalu buka lagi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
