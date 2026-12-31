from __future__ import annotations

import asyncio
import hashlib
import json
import mimetypes
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import aiosqlite
import httpx

from .config import Settings
from .romm_client import RommClient

CACHE_TTL_SECONDS = 24 * 60 * 60


def _safe_ext_from_url(url: str, content_type: str = "") -> str:
    # try content-type
    if content_type:
        ct = content_type.split(";")[0].strip().lower()
        ext = mimetypes.guess_extension(ct) or ""
        if ext == ".jpe":
            ext = ".jpg"
        if ext:
            return ext
    # try url path
    try:
        p = urlparse(url)
        name = Path(p.path).name
        if "." in name:
            ext = "." + name.rsplit(".", 1)[1].lower()
            if len(ext) <= 5 and ext.isalnum() or ext in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
                return ext
    except Exception:
        pass
    return ".img"


class FeaturedCache:
    def __init__(self, settings: Settings, romm: RommClient):
        self.settings = settings
        self.romm = romm
        self.cache_dir = Path(settings.data_dir).expanduser() / "cache" / "featured"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()

    async def init_db(self) -> None:
        async with aiosqlite.connect(self.settings.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS featured_cache (
                    rom_id INTEGER PRIMARY KEY,
                    position INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    image_map_json TEXT NOT NULL,
                    fetched_at REAL NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS featured_cache_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            await db.commit()

    async def _meta_get(self, key: str) -> Optional[str]:
        async with aiosqlite.connect(self.settings.db_path) as db:
            cur = await db.execute("SELECT value FROM featured_cache_meta WHERE key=?", (key,))
            row = await cur.fetchone()
            return row[0] if row else None

    async def _meta_set(self, key: str, value: str) -> None:
        async with aiosqlite.connect(self.settings.db_path) as db:
            await db.execute(
                "INSERT INTO featured_cache_meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )
            await db.commit()

    def _is_fresh(self, fetched_at: Optional[float]) -> bool:
        if not fetched_at:
            return False
        return (time.time() - fetched_at) < CACHE_TTL_SECONDS

    async def clear(self) -> None:
        async with aiosqlite.connect(self.settings.db_path) as db:
            await db.execute("DELETE FROM featured_cache")
            await db.execute("DELETE FROM featured_cache_meta WHERE key IN ('fetched_at')")
            await db.commit()
        # remove files
        if self.cache_dir.exists():
            for p in self.cache_dir.iterdir():
                if p.is_file():
                    try:
                        p.unlink()
                    except Exception:
                        pass

    async def _download_image(self, url: str) -> Optional[str]:
        """Download image to cache dir. Returns local filename or None."""
        if not url:
            return None
        # normalize RomM-local paths
        fetch_url = url
        if url.startswith("/"):
            fetch_url = self.romm.base_url + url

        name_hash = hashlib.sha1(url.encode("utf-8")).hexdigest()[:20]
        # determine extension later; use temp
        tmp = self.cache_dir / (name_hash + ".tmp")
        try:
            client = await self.romm._get_client()
            async with client.stream("GET", fetch_url, follow_redirects=True) as r:
                if r.status_code >= 400:
                    return None
                content_type = r.headers.get("content-type", "")
                ext = _safe_ext_from_url(fetch_url, content_type)
                final = self.cache_dir / (name_hash + ext)
                if final.exists() and final.stat().st_size > 0:
                    return final.name
                with open(tmp, "wb") as f:
                    async for chunk in r.aiter_bytes(chunk_size=65536):
                        if chunk:
                            f.write(chunk)
            if tmp.exists() and tmp.stat().st_size > 0:
                os.replace(tmp, final)
                return final.name
            if tmp.exists():
                tmp.unlink()
        except Exception:
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass
        return None

    def _local_asset_url(self, filename: str) -> str:
        return f"/api/cache/featured/{filename}"

    async def _cache_images_for_rom(self, rom: Dict[str, Any]) -> Dict[str, str]:
        """Cache relevant images and return map of original_url -> local_url."""
        urls: List[str] = []
        # cover candidates
        for k in ("path_cover_large", "path_cover_small", "url_cover"):
            v = rom.get(k)
            if isinstance(v, str) and v:
                urls.append(v)
        # screenshots
        merged = rom.get("merged_screenshots") or []
        if isinstance(merged, list):
            for v in merged[:5]:
                if isinstance(v, str) and v:
                    urls.append(v)
        # de-dup preserve order
        seen = set()
        uniq = []
        for u in urls:
            if u not in seen:
                seen.add(u)
                uniq.append(u)

        mapping: Dict[str, str] = {}
        # download sequentially to be gentle
        for url in uniq:
            local = await self._download_image(url)
            if local:
                mapping[url] = self._local_asset_url(local)
        return mapping

    def _rewrite_rom_urls(self, rom: Dict[str, Any], image_map: Dict[str, str]) -> Dict[str, Any]:
        r = json.loads(json.dumps(rom))  # deep copy
        for k in ("path_cover_large", "path_cover_small", "url_cover"):
            v = r.get(k)
            if isinstance(v, str) and v in image_map:
                r[k] = image_map[v]
        merged = r.get("merged_screenshots")
        if isinstance(merged, list):
            r["merged_screenshots"] = [image_map.get(v, v) if isinstance(v, str) else v for v in merged]
        # also map metadatum screenshot/cover urls if present (used by some frontends)
        meta = r.get("metadatum")
        if isinstance(meta, dict):
            for k in list(meta.keys()):
                v = meta.get(k)
                if isinstance(v, str) and v in image_map:
                    meta[k] = image_map[v]
        r["_cached"] = True
        return r

    async def get_featured(self, count: int) -> Dict[str, Any]:
        count = max(10, min(30, int(count)))
        await self.init_db()
        async with self._lock:
            fetched_at_raw = await self._meta_get("fetched_at")
            fetched_at = float(fetched_at_raw) if fetched_at_raw else None
            if self._is_fresh(fetched_at):
                cached = await self._read_cached(count)
                if cached:
                    return {"items": cached, "cached": True, "fetched_at": fetched_at, "expires_in": int(CACHE_TTL_SECONDS - (time.time() - fetched_at))}

            # refresh
            try:
                refreshed = await self._refresh(count)
                return {"items": refreshed, "cached": False, "fetched_at": time.time(), "expires_in": CACHE_TTL_SECONDS}
            except Exception as e:
                # fall back to stale cache if available
                cached = await self._read_cached(count)
                if cached:
                    return {"items": cached, "cached": True, "stale": True, "error": str(e), "fetched_at": fetched_at}
                raise

    async def _read_cached(self, count: int) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.settings.db_path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT payload_json FROM featured_cache ORDER BY position ASC LIMIT ?",
                (count,),
            )
            rows = await cur.fetchall()
            items = []
            for row in rows:
                try:
                    items.append(json.loads(row["payload_json"]))
                except Exception:
                    pass
            return items

    async def _refresh(self, count: int) -> List[Dict[str, Any]]:
        # fetch top rated games from random systems
        import random
        items: List[Dict[str, Any]] = []
        try:
            platforms = await self.romm.list_platforms()
            plats = [p for p in (platforms or []) if int(p.get("rom_count") or 0) > 0]
            random.shuffle(plats)
            # sample from multiple systems
            picked_systems = plats[: max(12, min(len(plats), count))]
            per_system = 3
            by_system: list[list[dict]] = []
            for p in picked_systems:
                pid = p.get("id")
                if pid is None:
                    continue
                roms = []
                try:
                    data = await self.romm.list_roms(platform_id=int(pid), limit=per_system, order_by="rating", order_dir="desc")
                    if isinstance(data, dict):
                        roms = data.get("items") or data.get("results") or data.get("roms") or []
                    elif isinstance(data, list):
                        roms = data
                except Exception:
                    roms = []
                # fallback: try without rating order
                if not roms:
                    try:
                        data = await self.romm.list_roms(platform_id=int(pid), limit=per_system)
                        if isinstance(data, dict):
                            roms = data.get("items") or data.get("results") or data.get("roms") or []
                        elif isinstance(data, list):
                            roms = data
                    except Exception:
                        roms = []
                roms = [r for r in roms if isinstance(r, dict)]
                if roms:
                    by_system.append(roms)

            # round-robin pick for diversity
            seen = set()
            uniq = []
            idx = 0
            while len(uniq) < count and by_system:
                progressed = False
                for bucket in list(by_system):
                    if idx < len(bucket):
                        r = bucket[idx]
                        rid = r.get("id")
                        if rid not in seen:
                            seen.add(rid)
                            uniq.append(r)
                        progressed = True
                        if len(uniq) >= count:
                            break
                if not progressed:
                    break
                idx += 1
            random.shuffle(uniq)
            items = uniq[:count]
        except Exception:
            items = []

        # fallback to newest if nothing found
        if not items:
            data = await self.romm.list_roms(limit=max(30, count), order_by="id", order_dir="desc")
            if isinstance(data, dict):
                items = data.get("items") or data.get("results") or data.get("roms") or []
            elif isinstance(data, list):
                items = data
            else:
                items = []
            items = list(items)

        # skip games with no cover or no useful metadata (background is optional)
        def _has_featured_images(r: dict) -> bool:
            cover = r.get("url_cover") or r.get("path_cover_large") or r.get("path_cover_small")
            if not cover:
                return False
            name = (r.get("name") or r.get("fs_name") or "").strip()
            summary = (r.get("summary") or (r.get("metadatum") or {}).get("summary") or "").strip()
            has_meta = bool(name) and bool(summary or r.get("metadatum") or r.get("platform_name"))
            return has_meta

        items = [r for r in items if isinstance(r, dict) and _has_featured_images(r)][:count]

        # clear old cache
        await self.clear()
        await self.init_db()

        cached_items: List[Dict[str, Any]] = []
        for idx, rom in enumerate(items):
            if not isinstance(rom, dict):
                continue
            image_map = await self._cache_images_for_rom(rom)
            rewritten = self._rewrite_rom_urls(rom, image_map)
            cached_items.append(rewritten)
            async with aiosqlite.connect(self.settings.db_path) as db:
                await db.execute(
                    "INSERT OR REPLACE INTO featured_cache(rom_id, position, payload_json, image_map_json, fetched_at) VALUES(?,?,?,?,?)",
                    (int(rom.get("id") or idx), idx, json.dumps(rewritten), json.dumps(image_map), time.time()),
                )
                await db.commit()

        await self._meta_set("fetched_at", str(time.time()))
        return cached_items
