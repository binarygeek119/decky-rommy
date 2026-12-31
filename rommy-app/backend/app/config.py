from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RommConfig(BaseModel):
    base_url: str = "http://localhost:8080"
    api_key: str = ""
    username: str = ""
    password: str = ""
    timeout_seconds: float = 30.0


class LibraryConfig(BaseModel):
    root: str = "/userdata"
    overwrite: bool = False
    ps2_rename_opl: bool = True
    ps2_gameids_path: str = "./resources/ps2_gameids.txt"


class SystemConversionConfig(BaseModel):
    enabled: bool = True
    default_format: str = ""
    auto_select: bool = False


class DownloadsConfig(BaseModel):
    max_concurrent: int = 2
    conversion_enabled: bool = False
    default_format: str = ""
    auto_select_default_format: bool = False
    system_formats: Dict[str, SystemConversionConfig] = Field(default_factory=dict)


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8080
    plugin_api_key: str = "change-me"


class UIConfig(BaseModel):
    featured_count: int = 15  # number of games shown in featured coverflow (clamped 10-30)


class RetroAchievementsConfig(BaseModel):
    api_key: str = ""
    username: str = ""
    base_url: str = "https://retroachievements.org/API"


class BiosTargetConfig(BaseModel):
    enabled: bool = False
    root: str = ""
    path: str = ""


class BiosConfig(BaseModel):
    main_dir: str = ""
    manifest_path: str = "./bios_manifest.yaml"  # local/user-provided manifest
    source_dir: str = ""  # optional local folder containing BIOS files referenced by manifest
    emudeck: BiosTargetConfig = Field(default_factory=lambda: BiosTargetConfig(enabled=False, path="Emulation/bios"))
    retrodeck: BiosTargetConfig = Field(default_factory=lambda: BiosTargetConfig(enabled=False, path="retrodeck/bios"))
    retroarch: BiosTargetConfig = Field(default_factory=lambda: BiosTargetConfig(enabled=False, path="retroarch/system"))
    launchbox_linux: BiosTargetConfig = Field(default_factory=lambda: BiosTargetConfig(enabled=False, path="launchbox/bios"))
    custom: BiosTargetConfig = Field(default_factory=lambda: BiosTargetConfig(enabled=False, path=""))


class SaveTargetConfig(BaseModel):
    enabled: bool = False
    root: str = ""
    path: str = ""


class SavesConfig(BaseModel):
    main_dir: str = ""
    default_target: str = "retroarch"
    emudeck: SaveTargetConfig = Field(default_factory=lambda: SaveTargetConfig(enabled=False, path="Emulation/saves"))
    retrodeck: SaveTargetConfig = Field(default_factory=lambda: SaveTargetConfig(enabled=False, path="retrodeck/saves"))
    retroarch: SaveTargetConfig = Field(default_factory=lambda: SaveTargetConfig(enabled=True, path="retroarch/saves"))
    launchbox_linux: SaveTargetConfig = Field(default_factory=lambda: SaveTargetConfig(enabled=False, path="launchbox/saves"))
    custom: SaveTargetConfig = Field(default_factory=lambda: SaveTargetConfig(enabled=False, path=""))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ROMMY_",
        env_nested_delimiter="__",
        nested_model_default_partial_update=True,
        extra="ignore",
    )

    romm: RommConfig = Field(default_factory=RommConfig)
    library: LibraryConfig = Field(default_factory=LibraryConfig)
    downloads: DownloadsConfig = Field(default_factory=DownloadsConfig)
    server: ServerConfig = Field(default_factory=ServerConfig)
    ui: UIConfig = Field(default_factory=UIConfig)
    retroachievements: RetroAchievementsConfig = Field(default_factory=RetroAchievementsConfig)
    bios: BiosConfig = Field(default_factory=BiosConfig)
    saves: SavesConfig = Field(default_factory=SavesConfig)

    # internal
    data_dir: str = "./data"

    @property
    def roms_root(self) -> Path:
        """Root where system folders live. If root already ends with 'roms', use it as-is."""
        root = Path(self.library.root).expanduser()
        if root.name == "roms":
            return root
        return root / "roms"

    @property
    def db_path(self) -> Path:
        p = Path(self.data_dir).expanduser()
        p.mkdir(parents=True, exist_ok=True)
        return p / "rommy.db"


def _load_yaml_config() -> dict[str, Any]:
    # explicit path wins, else config.yaml in cwd
    path = os.environ.get("ROMMY_CONFIG")
    candidates = [Path(path)] if path else [Path("config.yaml"), Path("config.yml")]
    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            data = yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
            if isinstance(data, dict):
                return data
    return {}


def config_path() -> Path:
    path = os.environ.get("ROMMY_CONFIG")
    if path:
        return Path(path)
    for candidate in (Path("config.yaml"), Path("config.yml")):
        if candidate.exists():
            return candidate
    return Path("config.yaml")


def load_settings() -> Settings:
    yaml_data = _load_yaml_config()
    # Env vars should override YAML. Pydantic-settings gives init kwargs highest priority,
    # so we merge: yaml as base, then overlay explicit ROMMY_* env vars.
    merged: dict[str, Any] = dict(yaml_data)
    env_prefix = "ROMMY_"
    # Apply env overrides for top-level simple keys and nested __ keys
    for key, val in os.environ.items():
        if not key.startswith(env_prefix):
            continue
        rest = key[len(env_prefix):]
        if not rest:
            continue
        parts = [p.lower() for p in rest.split("__")]
        if len(parts) == 1:
            merged[parts[0]] = val
        elif len(parts) == 2:
            section = merged.get(parts[0])
            if not isinstance(section, dict):
                section = dict(section) if section else {}
            section[parts[1]] = val
            merged[parts[0]] = section
    return Settings(**merged)


def save_settings(data: dict[str, Any]) -> Path:
    p = config_path()
    p.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=False), encoding="utf-8")
    return p

