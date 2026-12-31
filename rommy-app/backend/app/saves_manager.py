from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import Settings
from .romm_client import RommClient


class SavesManager:
    def __init__(self, settings: Settings, romm: RommClient):
        self.settings = settings
        self.romm = romm

    def enabled_targets(self) -> List[Dict[str, Any]]:
        s = self.settings.saves
        main = Path(s.main_dir).expanduser() if s.main_dir else None
        targets = [
            ("emudeck", s.emudeck),
            ("retrodeck", s.retrodeck),
            ("retroarch", s.retroarch),
            ("launchbox_linux", s.launchbox_linux),
            ("custom", s.custom),
        ]
        out = []
        for name, t in targets:
            if not t.enabled:
                continue
            raw = (t.path or "").strip()
            if not raw:
                continue
            root = Path(t.root).expanduser() if getattr(t, "root", "") else main
            p = Path(raw).expanduser()
            if not p.is_absolute() and root:
                p = root / p
            out.append({"name": name, "path": str(p), "root": str(root) if root else ""})
        return out

    def _target_dirs(self, target: Optional[str]) -> List[Path]:
        targets = self.enabled_targets()
        if not targets:
            raise ValueError("No enabled save targets configured. Enable a target and set its path in Settings > Saves.")
        if target:
            for t in targets:
                if t["name"] == target:
                    return [Path(t["path"])]
            raise ValueError(f"Save target '{target}' not found or not enabled. Enabled targets: {', '.join(t['name'] for t in targets)}")
        # no specific target = sync all enabled
        return [Path(t["path"]) for t in targets]

    def _target_dir(self, target: Optional[str]) -> Path:
        return self._target_dirs(target)[0]

    async def list_rom_saves(self, rom_id: int) -> List[Dict[str, Any]]:
        # RomM API: /api/saves?rom_id=...
        data = await self.romm._get("/api/saves", params={"rom_id": rom_id})
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for k in ("items", "saves", "data"):
                if isinstance(data.get(k), list):
                    return data[k]
        return []

    async def download_latest_for_rom(self, rom_id: int, target: Optional[str] = None) -> Dict[str, Any]:
        saves = await self.list_rom_saves(rom_id)
        if not saves:
            raise ValueError("No save found in RomM for this game")
        # pick latest by updated_at/created_at/id
        def key(s):
            return str(s.get("updated_at") or s.get("created_at") or s.get("id") or "")
        save = sorted(saves, key=key, reverse=True)[0]
        save_id = save.get("id")
        file_name = save.get("file_name") or save.get("name") or f"save_{save_id}.sav"
        if not save_id:
            raise ValueError("Save has no id")
        dest_dir = self._target_dir(target)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / file_name
        url = f"{self.romm.base_url}/api/saves/{save_id}/content"
        client = await self.romm._get_client()
        with open(dest, "wb") as f:
            async with client.stream("GET", url) as r:
                r.raise_for_status()
                async for chunk in r.aiter_bytes(chunk_size=1024 * 256):
                    if chunk:
                        f.write(chunk)
        return {"ok": True, "save_id": save_id, "file_name": file_name, "path": str(dest), "target_dir": str(dest_dir)}

    async def sync_pull(self, target: Optional[str] = None) -> Dict[str, Any]:
        # MVP: list all saves from RomM and download missing ones into enabled target dirs
        data = await self.romm._get("/api/saves")
        saves = data if isinstance(data, list) else (data.get("items") or data.get("saves") or [])
        downloaded = 0
        skipped = 0
        errors = []
        dirs = []
        for dest_dir in self._target_dirs(target):
            dest_dir.mkdir(parents=True, exist_ok=True)
            dirs.append(str(dest_dir))
            for s in saves:
                try:
                    sid = s.get("id")
                    fname = s.get("file_name") or s.get("name")
                    if not sid or not fname:
                        continue
                    dest = dest_dir / fname
                    if dest.exists() and dest.stat().st_size > 0:
                        skipped += 1
                        continue
                    url = f"{self.romm.base_url}/api/saves/{sid}/content"
                    client = await self.romm._get_client()
                    with open(dest, "wb") as f:
                        async with client.stream("GET", url) as r:
                            r.raise_for_status()
                            async for chunk in r.aiter_bytes(chunk_size=1024 * 256):
                                if chunk:
                                    f.write(chunk)
                    downloaded += 1
                except Exception as e:
                    errors.append(str(e))
        return {"ok": True, "downloaded": downloaded, "skipped": skipped, "errors": errors[:20], "target_dirs": dirs}

    async def sync_push(self, target: Optional[str] = None) -> Dict[str, Any]:
        # MVP: upload local save files not obviously present on RomM (by filename)
        data = await self.romm._get("/api/saves")
        saves = data if isinstance(data, list) else (data.get("items") or data.get("saves") or [])
        remote_names = {str(s.get("file_name") or s.get("name")) for s in saves}
        uploaded = 0
        skipped = 0
        errors = []
        dirs = []
        client = await self.romm._get_client()
        for src_dir in self._target_dirs(target):
            if not src_dir.exists():
                errors.append(f"Missing directory: {src_dir}")
                continue
            dirs.append(str(src_dir))
            for p in src_dir.iterdir():
                if not p.is_file():
                    continue
                if p.name in remote_names:
                    skipped += 1
                    continue
                try:
                    # MVP upload: POST /api/saves (RomM expects multipart; rom_id may be required in real setups)
                    with open(p, "rb") as f:
                        files = {"saveFile": (p.name, f, "application/octet-stream")}
                        r = await client.post(f"{self.romm.base_url}/api/saves", files=files)
                    if r.status_code >= 400:
                        errors.append(f"{p.name}: {r.status_code}")
                    else:
                        uploaded += 1
                        remote_names.add(p.name)
                except Exception as e:
                    errors.append(f"{p.name}: {e}")
        return {"ok": len(errors) == 0, "uploaded": uploaded, "skipped": skipped, "errors": errors[:20], "target_dirs": dirs}
