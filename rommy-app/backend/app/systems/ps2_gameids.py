from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Optional, Tuple

# OPL ID: 4 chars, underscore, 3 digits, dot, 2 digits (e.g. SCES_509.69)
OPL_ID_RE = re.compile(r"^(?P<id>[A-Z0-9]{4}_[0-9]{3}\.[0-9]{2})\.(?P<rest>.+)$", re.IGNORECASE)


def load_gameid_map(path: Path) -> Dict[str, str]:
    """Load OPL gameid map. Each line: '<ID> <Human Name>'."""
    mapping: Dict[str, str] = {}
    if not path.exists():
        return mapping
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        # first token is the ID
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        game_id, name = parts[0].strip().upper(), parts[1].strip()
        if OPL_ID_RE.match(game_id + ".x"):
            # valid-looking id
            mapping[game_id] = name
        else:
            # still accept it; IDs are generally in this shape but be permissive
            if re.match(r"^[A-Z0-9]{4}_[0-9]{3}\.[0-9]{2}$", game_id, re.IGNORECASE):
                mapping[game_id] = name
    return mapping


def split_name_ext(filename: str) -> Tuple[str, str]:
    """Split filename into (name, ext) preserving compound extensions like nothing special;
    we just split on the last dot. Returns ext including the dot, or ''."""
    if "." not in filename:
        return filename, ""
    name, ext = filename.rsplit(".", 1)
    return name, "." + ext


def sanitize_filename(name: str) -> str:
    # remove path separators and control chars
    name = re.sub(r"[\\/\x00-\x1f\x7f]", " ", name)
    name = re.sub(r'[<>:"|?*]', " ", name)
    name = re.sub(r"\s+", " ", name).strip().strip(".")
    return name or "unnamed"


def rename_ps2_opl_filename(filename: str, gameids: Dict[str, str]) -> str:
    """Rename an OPL-style PS2 filename to a human-readable name.

    Examples:
      SCES_509.69.Kingdom Hearts.iso -> Kingdom Hearts.iso
    If the ID is known in gameids, use the canonical name; otherwise strip the ID prefix.
    If the filename is not OPL-formatted, return it unchanged.
    """
    m = OPL_ID_RE.match(filename)
    if not m:
        return filename

    game_id = m.group("id").upper()
    rest = m.group("rest")  # e.g. "Kingdom Hearts.iso" or "iso" etc.

    # rest contains the embedded name + extension
    embedded_name, ext = split_name_ext(rest)
    # Sometimes OPL names can be just the id with ext (rare) or have odd forms
    canonical = gameids.get(game_id)
    if canonical:
        human = canonical
    else:
        # Fall back to the embedded name (already human-ish in many collections)
        human = embedded_name

    human = sanitize_filename(human)
    if not ext:
        # no extension in rest; nothing sensible to append
        return human
    return human + ext
