from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Optional

import yaml


def _norm(value: str) -> str:
    """Normalize a platform slug/name for matching."""
    v = value.strip().lower()
    v = v.replace("_", "-").replace(" ", "-")
    v = re.sub(r"[^a-z0-9-]+", "-", v)
    v = re.sub(r"-+", "-", v).strip("-")
    return v


class BatoceraMap:
    def __init__(self, systems: Dict[str, dict]):
        self.systems = systems
        self._alias_to_folder: Dict[str, str] = {}
        for key, entry in systems.items():
            folder = entry.get("batocera") or key
            # the key itself is a valid alias
            for alias in [key, folder, *(entry.get("aliases") or [])]:
                n = _norm(str(alias))
                if n and n not in self._alias_to_folder:
                    self._alias_to_folder[n] = folder

    @classmethod
    def load_default(cls) -> "BatoceraMap":
        path = Path(__file__).with_name("batocera_systems.yaml")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return cls(data.get("systems") or {})

    def resolve(self, platform_slug: str = "", platform_name: str = "", fs_slug: str = "") -> str:
        """Resolve a RomM platform to a Batocera folder shortname.

        Resolution order: exact alias match on slug, then fs_slug, then name,
        then normalized slug as a safe fallback.
        """
        for candidate in (platform_slug, fs_slug, platform_name):
            if not candidate:
                continue
            n = _norm(candidate)
            if n in self._alias_to_folder:
                return self._alias_to_folder[n]
        # fallback: sanitized slug/name so we still write somewhere safe
        for candidate in (platform_slug, fs_slug, platform_name):
            if candidate:
                n = _norm(candidate)
                if n:
                    return n
        return "unknown"

    def is_known(self, folder: str) -> bool:
        return _norm(folder) in {_norm(v.get("batocera", k)) for k, v in self.systems.items()}

    def all_folders(self) -> list[str]:
        seen = []
        for key, entry in self.systems.items():
            folder = entry.get("batocera") or key
            if folder not in seen:
                seen.append(folder)
        return seen
