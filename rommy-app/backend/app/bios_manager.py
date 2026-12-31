from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from .config import Settings


def _sha1(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


class BiosManager:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _manifest_path(self) -> Path:
        p = Path(self.settings.bios.manifest_path).expanduser()
        if not p.is_absolute():
            p = Path.cwd() / p
        return p

    def load_manifest(self) -> Dict[str, Any]:
        p = self._manifest_path()
        if not p.exists():
            return {"items": [], "missing_manifest": True, "manifest_path": str(p)}
        data = yaml.safe_load(p.read_text(encoding='utf-8')) or {}
        if isinstance(data, list):
            data = {"items": data}
        if not isinstance(data, dict):
            data = {"items": []}
        data.setdefault("items", [])
        data["manifest_path"] = str(p)
        data["missing_manifest"] = False
        return data

    def enabled_targets(self) -> List[Dict[str, Any]]:
        b = self.settings.bios
        targets = [
            ("emudeck", b.emudeck),
            ("retrodeck", b.retrodeck),
            ("retroarch", b.retroarch),
            ("launchbox_linux", b.launchbox_linux),
            ("custom", b.custom),
        ]
        out = []
        main = Path(b.main_dir).expanduser() if b.main_dir else None
        for name, t in targets:
            if not t.enabled:
                continue
            raw = (t.path or "").strip()
            if not raw:
                continue
            target_root = Path(t.root).expanduser() if getattr(t, 'root', '') else main
            p = Path(raw).expanduser()
            if not p.is_absolute() and target_root:
                p = target_root / p
            out.append({"name": name, "path": str(p), "root": str(target_root) if target_root else ""})
        return out

    def _resolve_source(self, file_entry: Dict[str, Any]) -> Optional[Path]:
        # local/user-provided only
        src = file_entry.get("source_path") or file_entry.get("path")
        if not src:
            return None
        p = Path(str(src)).expanduser()
        if p.is_absolute() and p.exists():
            return p
        # try relative to source_dir
        sd = (self.settings.bios.source_dir or "").strip()
        if sd:
            base = Path(sd).expanduser()
            cand = base / p
            if cand.exists():
                return cand
        # try relative to manifest dir
        cand = self._manifest_path().parent / p
        if cand.exists():
            return cand
        # try relative to cwd
        cand = Path.cwd() / p
        if cand.exists():
            return cand
        return None

    def list_items(self) -> Dict[str, Any]:
        manifest = self.load_manifest()
        targets = self.enabled_targets()
        items = []
        for item in manifest.get("items", []) or []:
            if not isinstance(item, dict):
                continue
            files_out = []
            all_installed = True
            any_installed = False
            for f in (item.get("files") or []):
                if not isinstance(f, dict):
                    continue
                filename = f.get("filename") or (Path(str(f.get("source_path") or "")).name)
                target_status = []
                file_installed_all = True
                for t in targets:
                    dest = Path(t["path"]) / filename
                    exists = dest.exists() and dest.is_file()
                    file_installed_all = file_installed_all and exists
                    any_installed = any_installed or exists
                    target_status.append({"target": t["name"], "path": str(dest), "installed": exists})
                all_installed = all_installed and file_installed_all if targets else False
                files_out.append({
                    "filename": filename,
                    "sha1": f.get("sha1"),
                    "md5": f.get("md5"),
                    "size": f.get("size"),
                    "source_available": self._resolve_source(f) is not None,
                    "targets": target_status,
                    "installed_all_targets": file_installed_all if targets else False,
                })
            items.append({
                "id": item.get("id") or item.get("name"),
                "name": item.get("name") or item.get("id"),
                "system": item.get("system"),
                "required": bool(item.get("required", False)),
                "notes": item.get("notes"),
                "files": files_out,
                "installed": all_installed if targets and files_out else False,
                "partially_installed": any_installed and not (all_installed if targets and files_out else False),
            })
        return {
            "items": items,
            "manifest_path": manifest.get("manifest_path"),
            "missing_manifest": manifest.get("missing_manifest", False),
            "targets": targets,
            "note": "No copyrighted BIOS files are bundled/downloaded. Manifest must reference local/user-provided files.",
        }

    def install_item(self, item_id: str) -> Dict[str, Any]:
        manifest = self.load_manifest()
        targets = self.enabled_targets()
        if not targets:
            raise ValueError("No enabled BIOS targets configured")
        found = None
        for item in manifest.get("items", []) or []:
            if isinstance(item, dict) and str(item.get("id") or item.get("name")) == str(item_id):
                found = item
                break
        if not found:
            raise ValueError("BIOS item not found")

        results = []
        for f in (found.get("files") or []):
            if not isinstance(f, dict):
                continue
            src = self._resolve_source(f)
            if not src:
                results.append({"filename": f.get("filename"), "ok": False, "error": "Source file not found (local/user-provided required)"})
                continue
            filename = f.get("filename") or src.name
            # optional hash check
            expected_sha1 = f.get("sha1")
            if expected_sha1:
                actual = _sha1(src)
                if actual.lower() != str(expected_sha1).lower():
                    results.append({"filename": filename, "ok": False, "error": f"SHA1 mismatch: {actual}"})
                    continue
            for t in targets:
                dest = Path(t["path"]) / filename
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
                results.append({"filename": filename, "target": t["name"], "path": str(dest), "ok": True})
        return {"ok": all(r.get("ok") for r in results) if results else False, "results": results}
