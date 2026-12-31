from __future__ import annotations

import asyncio
import json
import os
import httpx
from pathlib import Path
from typing import Optional

from fastapi import Body, APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse

from ..downloads.manager import DownloadManager
from ..romm_client import RommClient
from ..systems.batocera_map import BatoceraMap
from ..featured_cache import FeaturedCache
from ..bios_manager import BiosManager
from ..saves_manager import SavesManager
from ..config import load_settings, save_settings

router = APIRouter()


def get_romm(request: Request) -> RommClient:
    return request.app.state.romm


def get_manager(request: Request) -> DownloadManager:
    return request.app.state.download_manager


def get_bmap(request: Request) -> BatoceraMap:
    return request.app.state.batocera_map


def get_settings(request: Request):
    return request.app.state.settings


def get_featured_cache(request: Request) -> FeaturedCache:
    return request.app.state.featured_cache


def get_bios_manager(request: Request) -> BiosManager:
    return request.app.state.bios_manager


def get_saves_manager(request: Request) -> SavesManager:
    return request.app.state.saves_manager


@router.get("/health")
async def health(romm: RommClient = Depends(get_romm)):
    romm_status = await romm.ping()
    return {"ok": True, "romm": romm_status}


@router.get("/users")
async def list_users(request: Request, romm: RommClient = Depends(get_romm)):
    try:
        users = await romm._get("/api/users")
        out = []
        for u in (users if isinstance(users, list) else []):
            avatar_path = u.get("avatar_path")
            user_id = u.get("id")
            avatar_url = f"/api/users/{user_id}/avatar" if user_id else None
            progression = u.get("ra_progression") or {}
            results = progression.get("results") or []
            total_awarded = sum(int(r.get("num_awarded") or 0) for r in results)
            ra_username = u.get("ra_username")
            out.append({
                "id": user_id,
                "username": u.get("username"),
                "ra_username": ra_username,
                "avatar_path": avatar_path,
                "avatar_url": avatar_url,
                "ra_avatar_url": f"https://media.retroachievements.org/UserPic/{ra_username}.png" if ra_username else None,
                "last_login": u.get("last_login"),
                "last_active": u.get("last_active"),
                "ra_total_awarded": total_awarded,
                "ra_games_tracked": progression.get("total") or 0,
                "source": "romm",
                "status": u.get("last_active") and f"Last active {str(u.get('last_active'))[:16].replace('T',' ')}" or "",
            })

        # RA friends (when RA API configured)
        ra_client = getattr(request.app.state, "ra_client", None)
        if ra_client and ra_client.enabled:
            try:
                following = await ra_client.get_users_i_follow()
                rows = []
                if isinstance(following, list):
                    rows = following
                elif isinstance(following, dict):
                    rows = following.get("Results") or following.get("results") or following.get("Users") or []
                for f in rows:
                    name = f.get("User") or f.get("user") or f.get("UserName")
                    if not name:
                        continue
                    avatar = f.get("UserPic") or f.get("AvatarUrl") or f.get("avatar")
                    avatar_url = None
                    if isinstance(avatar, str) and avatar:
                        avatar_url = avatar if avatar.startswith("http") else ("https://retroachievements.org" + avatar)
                    if not avatar_url and name:
                        avatar_url = f"https://media.retroachievements.org/UserPic/{name}.png"
                    status = f.get("RichPresenceMsg") or f.get("LastSeen") or f.get("RecentlyPlayed") or ""
                    if not status and f.get("LastActivity"):
                        status = f"Last active {f.get('LastActivity')}"
                    out.append({
                        "id": f"ra:{name}",
                        "username": name,
                        "ra_username": name,
                        "avatar_path": None,
                        "avatar_url": avatar_url,
                        "last_login": None,
                        "last_active": f.get("LastActivity"),
                        "ra_total_awarded": f.get("Points") or f.get("points"),
                        "ra_games_tracked": None,
                        "source": "retroachievements",
                        "status": status,
                    })
            except Exception:
                pass

        return {"items": out}
    except Exception as e:
        return {"items": [], "error": str(e)}


@router.get("/user")
async def current_user(request: Request, romm: RommClient = Depends(get_romm)):
    try:
        me = await romm._get("/api/users/me")
        progression = me.get("ra_progression") or {}
        results = progression.get("results") or []
        total_awarded = 0
        total_awarded_hardcore = 0
        max_possible = 0
        for r in results:
            total_awarded += int(r.get("num_awarded") or 0)
            total_awarded_hardcore += int(r.get("num_awarded_hardcore") or 0)
            max_possible += int(r.get("max_possible") or 0)
        avatar_path = me.get("avatar_path")
        user_id = me.get("id")
        # RomM avatar_path is a storage path; the usable endpoint is /api/users/{id}/avatar
        avatar_url = f"/api/users/{user_id}/avatar" if user_id else None
        ra_username = me.get("ra_username")
        ra_avatar_url = f"https://media.retroachievements.org/UserPic/{ra_username}.png" if ra_username else None
        # Enrich progression results with RomM rom info (name/cover) when possible
        wanted = {int(r.get("rom_ra_id")) for r in results if r.get("rom_ra_id") is not None}
        ra_map: dict[int, dict] = {}
        try:
            roms_data = await romm._get("/api/roms", params={"limit": 500})
            rom_items = roms_data.get("items") or roms_data.get("results") or []
            for rom in rom_items:
                ra = rom.get("ra_id")
                if ra is not None and int(ra) in wanted:
                    ra_map[int(ra)] = {
                        "rom_id": rom.get("id"),
                        "game_title": rom.get("name") or rom.get("fs_name"),
                        "cover_url": rom.get("url_cover") or rom.get("path_cover_small") or rom.get("path_cover_large"),
                        "platform_name": rom.get("platform_name") or rom.get("platform_slug"),
                    }
        except Exception:
            pass

        # Fallback: use RA API for unmatched ids when configured
        missing = [rid for rid in wanted if rid not in ra_map]
        ra_client = getattr(request.app.state, "ra_client", None)
        if missing and ra_client and ra_client.enabled:
            for rid in missing[:20]:
                try:
                    g = await ra_client.get_game(rid)
                    if isinstance(g, dict) and g.get("Title"):
                        ra_map[rid] = {
                            "rom_id": None,
                            "game_title": g.get("Title"),
                            "cover_url": (("https://retroachievements.org" + g["ImageIcon"]) if g.get("ImageIcon") else (("https://retroachievements.org" + g["GameIcon"]) if g.get("GameIcon") else None)),
                            "platform_name": g.get("ConsoleName"),
                        }
                except Exception:
                    pass

        enriched_results = []
        for r in results:
            rr = dict(r)
            match = ra_map.get(int(r.get("rom_ra_id"))) if r.get("rom_ra_id") is not None else None
            if match:
                rr.update(match)
            enriched_results.append(rr)

        return {
            "id": user_id,
            "username": me.get("username"),
            "ra_username": ra_username,
            "avatar_path": avatar_path,
            "avatar_url": avatar_url,
            "ra_avatar_url": ra_avatar_url,
            "ra_progression": {
                "total": progression.get("total"),
                "results": enriched_results,
                "total_awarded": total_awarded,
                "total_awarded_hardcore": total_awarded_hardcore,
                "max_possible": max_possible,
            },
        }
    except Exception as e:
        return {"username": None, "ra_username": None, "error": str(e)}


@router.get("/platforms")
async def platforms(romm: RommClient = Depends(get_romm), bmap: BatoceraMap = Depends(get_bmap)):
    items = await romm.list_platforms()
    # enrich with batocera folder mapping
    for p in items:
        slug = p.get("slug") or p.get("fs_slug") or ""
        name = p.get("name") or ""
        fs_slug = p.get("fs_slug") or ""
        folder = bmap.resolve(platform_slug=slug, platform_name=name, fs_slug=fs_slug)
        p["batocera_folder"] = folder
        p["batocera_known"] = bmap.is_known(folder)
    return {"items": items}


@router.get("/roms")
async def roms(
    platform_id: Optional[int] = None,
    search: Optional[str] = None,
    limit: int = 60,
    offset: int = 0,
    order_by: str = "name",
    order_dir: str = "asc",
    romm: RommClient = Depends(get_romm),
):
    data = await romm.list_roms(
        platform_id=platform_id,
        search=search,
        limit=limit,
        offset=offset,
        order_by=order_by,
        order_dir=order_dir,
    )
    return data


@router.get("/roms/{rom_id}")
async def rom_detail(rom_id: int, romm: RommClient = Depends(get_romm), bmap: BatoceraMap = Depends(get_bmap)):
    rom = await romm.get_rom(rom_id)
    slug = rom.get("platform_slug") or rom.get("platform_fs_slug") or ""
    name = rom.get("platform_name") or rom.get("platform_custom_name") or ""
    fs_slug = rom.get("platform_fs_slug") or ""
    rom["batocera_folder"] = bmap.resolve(platform_slug=slug, platform_name=name, fs_slug=fs_slug)
    return rom


@router.get("/roms/{rom_id}/ra")
async def rom_ra(rom_id: int, romm: RommClient = Depends(get_romm)):
    rom = await romm.get_rom(rom_id)
    ra_meta = rom.get("merged_ra_metadata") or rom.get("ra_metadata") or {}
    achievements = ra_meta.get("achievements") or []
    # try to get current user RA progression
    ra_username = None
    earned_map = {}
    try:
        me = await romm._get("/api/users/me")
        ra_username = me.get("ra_username")
        progression = me.get("ra_progression") or {}
        results = progression.get("results") or []
        # match by rom ra id
        rom_ra_id = rom.get("ra_id") or ra_meta.get("ra_id")
        # progression entries keyed by rom_ra_id
        for entry in results:
            # if we know the rom_ra_id, filter; else collect all (we'll match by achievement ra_id anyway)
            if rom_ra_id and entry.get("rom_ra_id") != rom_ra_id:
                continue
            for ea in (entry.get("earned_achievements") or []):
                era_id = ea.get("ra_id")
                if era_id is not None:
                    earned_map[str(era_id)] = ea
        # if no rom_ra_id match found, still try matching by achievement ids globally
        if not earned_map and not rom_ra_id:
            for entry in results:
                for ea in (entry.get("earned_achievements") or []):
                    era_id = ea.get("ra_id")
                    if era_id is not None:
                        earned_map[str(era_id)] = ea
        # fallback: if rom_ra_id didn't match but achievements exist, match globally
        if not earned_map and achievements:
            all_earned = {}
            for entry in results:
                for ea in (entry.get("earned_achievements") or []):
                    era_id = ea.get("ra_id")
                    if era_id is not None:
                        all_earned[str(era_id)] = ea
            for a in achievements:
                aid = str(a.get("ra_id"))
                if aid in all_earned:
                    earned_map[aid] = all_earned[aid]
    except Exception:
        pass

    unlocked = 0
    items = []
    for a in achievements:
        aid = str(a.get("ra_id"))
        earned = earned_map.get(aid)
        is_unlocked = earned is not None
        if is_unlocked:
            unlocked += 1
        items.append({
            **a,
            "unlocked": is_unlocked,
            "unlocked_hardcore": False,  # not always provided
            "unlock_date": (earned or {}).get("date"),
        })

    return {
        "ra_username": ra_username,
        "rom_ra_id": rom.get("ra_id"),
        "total": len(items),
        "unlocked": unlocked,
        "achievements": items,
    }


@router.get("/systems")
async def systems(bmap: BatoceraMap = Depends(get_bmap)):
    return {"items": bmap.all_folders()}


@router.get("/bios/items")
async def bios_items(bios: BiosManager = Depends(get_bios_manager)):
    return bios.list_items()


@router.get("/bios/romm")
async def bios_romm(romm: RommClient = Depends(get_romm)):
    # Show BIOS-related ROMs from RomM (e.g. platform slug/name contains bios)
    try:
        platforms = await romm.list_platforms()
        bios_platforms = [p for p in (platforms or []) if 'bios' in str(p.get('slug','')).lower() or 'bios' in str(p.get('name','')).lower() or str(p.get('fs_slug','')).lower() == 'bios']
        items = []
        for p in bios_platforms:
            data = await romm.list_roms(platform_id=p.get('id'), limit=500)
            roms = data.get('items') or data.get('results') or []
            for r in roms:
                items.append({
                    'id': r.get('id'),
                    'name': r.get('name') or r.get('fs_name'),
                    'platform_name': p.get('name') or p.get('slug'),
                    'platform_id': p.get('id'),
                    'fs_size_bytes': r.get('fs_size_bytes'),
                    'files': r.get('files') or [],
                    'kind': 'rom',
                })
        # Also include RomM firmware (often where BIOS files live)
        firmware = []
        try:
            fw = await romm._get('/api/firmware')
            fw_items = fw if isinstance(fw, list) else (fw.get('items') or fw.get('firmware') or [])
            for f in fw_items:
                firmware.append({
                    'id': f.get('id'),
                    'name': f.get('file_name') or f.get('name'),
                    'platform_name': f.get('platform_slug') or str(f.get('platform_id') or 'firmware'),
                    'platform_id': f.get('platform_id'),
                    'fs_size_bytes': f.get('file_size_bytes') or f.get('size'),
                    'kind': 'firmware',
                })
        except Exception:
            pass
        return {'items': items, 'firmware': firmware, 'platforms': [{'id':p.get('id'),'name':p.get('name'),'slug':p.get('slug')} for p in bios_platforms]}
    except Exception as e:
        return {'items': [], 'firmware': [], 'platforms': [], 'error': str(e)}


@router.get("/bios/config")
async def bios_config(request: Request):
    s = request.app.state.settings
    return {
        "main_dir": s.bios.main_dir,
        "manifest_path": s.bios.manifest_path,
        "source_dir": s.bios.source_dir,
        "targets": {
            "emudeck": {"enabled": s.bios.emudeck.enabled, "root": s.bios.emudeck.root, "path": s.bios.emudeck.path},
            "retrodeck": {"enabled": s.bios.retrodeck.enabled, "root": s.bios.retrodeck.root, "path": s.bios.retrodeck.path},
            "retroarch": {"enabled": s.bios.retroarch.enabled, "root": s.bios.retroarch.root, "path": s.bios.retroarch.path},
            "launchbox_linux": {"enabled": s.bios.launchbox_linux.enabled, "root": s.bios.launchbox_linux.root, "path": s.bios.launchbox_linux.path},
            "custom": {"enabled": s.bios.custom.enabled, "root": s.bios.custom.root, "path": s.bios.custom.path},
        },
    }


@router.post("/bios/install")
async def bios_install(payload: dict, bios: BiosManager = Depends(get_bios_manager)):
    item_id = payload.get("item_id")
    if not item_id:
        raise HTTPException(status_code=400, detail="item_id is required")
    try:
        return bios.install_item(str(item_id))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/roms/{rom_id}/saves")
async def rom_saves(rom_id: int, saves: SavesManager = Depends(get_saves_manager)):
    try:
        return {"items": await saves.list_rom_saves(rom_id)}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/roms/{rom_id}/saves/download")
async def rom_save_download(rom_id: int, payload: dict = {}, saves: SavesManager = Depends(get_saves_manager)):
    try:
        target = (payload or {}).get("target")
        return await saves.download_latest_for_rom(rom_id, target=target)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/saves/sync/pull")
async def saves_sync_pull(payload: dict = {}, saves: SavesManager = Depends(get_saves_manager)):
    try:
        return await saves.sync_pull(target=(payload or {}).get("target"))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/saves/sync/push")
async def saves_sync_push(payload: dict = {}, saves: SavesManager = Depends(get_saves_manager)):
    try:
        return await saves.sync_push(target=(payload or {}).get("target"))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


PS2_GAMEIDS_URL = "https://raw.githubusercontent.com/L10N37/PS2-ISO-Batch-Renamer-/main/gameid.txt"


def _ps2_local_path(request: Request) -> Path:
    s = request.app.state.settings
    p = Path(s.library.ps2_gameids_path).expanduser()
    if not p.is_absolute():
        p = Path.cwd() / p
    return p


@router.get("/ps2/gameids/status")
async def ps2_gameids_status(request: Request):
    local = _ps2_local_path(request)
    local_exists = local.exists()
    local_size = local.stat().st_size if local_exists else 0
    local_mtime = local.stat().st_mtime if local_exists else None
    local_sha1 = None
    if local_exists:
        import hashlib
        local_sha1 = hashlib.sha1(local.read_bytes()).hexdigest()
    remote_sha1 = None
    remote_size = None
    error = None
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            r = await client.get(PS2_GAMEIDS_URL)
            r.raise_for_status()
            data = r.content
            import hashlib
            remote_sha1 = hashlib.sha1(data).hexdigest()
            remote_size = len(data)
    except Exception as e:
        error = str(e)
    update_available = bool(remote_sha1 and local_sha1 and remote_sha1 != local_sha1) or (bool(remote_sha1) and not local_exists)
    return {
        "local_exists": local_exists,
        "local_path": str(local),
        "local_size": local_size,
        "local_mtime": local_mtime,
        "local_sha1": local_sha1,
        "remote_sha1": remote_sha1,
        "remote_size": remote_size,
        "update_available": update_available,
        "up_to_date": bool(local_exists and remote_sha1 and local_sha1 == remote_sha1),
        "source_url": PS2_GAMEIDS_URL,
        "error": error,
    }


@router.post("/ps2/gameids/update")
async def ps2_gameids_update(request: Request):
    local = _ps2_local_path(request)
    local.parent.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        r = await client.get(PS2_GAMEIDS_URL)
        r.raise_for_status()
        data = r.content
    local.write_bytes(data)
    import hashlib
    return {"ok": True, "path": str(local), "size": len(data), "sha1": hashlib.sha1(data).hexdigest(), "source_url": PS2_GAMEIDS_URL}


@router.post("/bios/firmware/download")
async def bios_firmware_download(payload: dict, request: Request, romm: RommClient = Depends(get_romm)):
    firmware_id = (payload or {}).get('firmware_id')
    file_name = (payload or {}).get('file_name')
    if not firmware_id or not file_name:
        raise HTTPException(status_code=400, detail='firmware_id and file_name are required')
    settings = request.app.state.settings
    dest_dir = Path(settings.bios.main_dir or settings.library.root).expanduser() / 'firmware'
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / str(file_name).replace('/', '_').replace('\\', '_')
    url = f"{romm.base_url}/api/firmware/{firmware_id}/content/{file_name}"
    client = await romm._get_client()
    with open(dest, 'wb') as f:
        async with client.stream('GET', url) as r:
            r.raise_for_status()
            async for chunk in r.aiter_bytes(chunk_size=1024*256):
                if chunk:
                    f.write(chunk)
    return {'ok': True, 'path': str(dest), 'file_name': file_name}


@router.post("/bios/firmware/sync")
async def bios_firmware_sync(payload: dict, request: Request, romm: RommClient = Depends(get_romm), manager: DownloadManager = Depends(get_manager)):
    target = (payload or {}).get('target')
    settings = request.app.state.settings
    b = settings.bios
    targets = {
        'emudeck': b.emudeck, 'retrodeck': b.retrodeck, 'retroarch': b.retroarch,
        'launchbox_linux': b.launchbox_linux, 'custom': b.custom,
    }
    # If no target specified, sync all enabled
    selected = []
    if target:
        t = targets.get(target)
        if not t or not t.enabled:
            raise HTTPException(status_code=400, detail='Target not found or not enabled')
        selected = [(target, t)]
    else:
        selected = [(k,v) for k,v in targets.items() if v.enabled]
    if not selected:
        raise HTTPException(status_code=400, detail='No enabled BIOS targets configured')

    fw = await romm._get('/api/firmware')
    fw_items = fw if isinstance(fw, list) else (fw.get('items') or fw.get('firmware') or [])
    queued = 0
    skipped = 0
    jobs = []
    for key, t in selected:
        main = Path(b.main_dir).expanduser() if b.main_dir else None
        root = Path(t.root).expanduser() if t.root else main
        raw = (t.path or '').strip()
        if not raw:
            continue
        p = Path(raw).expanduser()
        if not p.is_absolute() and root:
            p = root / p
        p.mkdir(parents=True, exist_ok=True)
        items = []
        for f in fw_items:
            fid = f.get('id')
            fname = f.get('file_name') or f.get('name')
            if not fid or not fname:
                continue
            dest = p / fname
            if dest.exists() and dest.stat().st_size > 0:
                skipped += 1
                continue
            items.append({
                'file_name': fname,
                'name': f"{key}: {fname}",
                'target_path': str(dest),
                'url': f"{romm.base_url}/api/firmware/{fid}/content/{fname}",
                'system_folder': 'firmware',
            })
        if items:
            new_jobs = await manager.enqueue_firmware(items)
            jobs.extend(new_jobs)
            queued += len(new_jobs)
    return {'ok': True, 'queued': queued, 'skipped': skipped, 'jobs': len(jobs)}


@router.get("/featured")
async def featured(request: Request, cache: FeaturedCache = Depends(get_featured_cache)):
    settings = request.app.state.settings
    count = max(10, min(30, int(settings.ui.featured_count)))
    try:
        return await cache.get_featured(count)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to load featured: {e}")


@router.get("/cache/featured/{filename}")
async def featured_cache_file(filename: str, cache: FeaturedCache = Depends(get_featured_cache)):
    # prevent path traversal
    safe = Path(filename).name
    path = (cache.cache_dir / safe).resolve()
    if not str(path).startswith(str(cache.cache_dir.resolve())) or not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(str(path))


def _config_payload(s):
    featured = max(10, min(30, int(s.ui.featured_count)))
    return {
        "romm": {"base_url": s.romm.base_url, "username": s.romm.username, "password": s.romm.password, "api_key": s.romm.api_key, "has_api_key": bool(s.romm.api_key)},
        "library": {
            "root": s.library.root,
            "roms_root": str(s.roms_root),
            "overwrite": s.library.overwrite,
            "ps2_rename_opl": s.library.ps2_rename_opl,
            "ps2_gameids_path": s.library.ps2_gameids_path,
        },
        "downloads": {
            "max_concurrent": s.downloads.max_concurrent,
            "conversion_enabled": s.downloads.conversion_enabled,
            "default_format": s.downloads.default_format,
            "auto_select_default_format": s.downloads.auto_select_default_format,
            "system_formats": {k: {"enabled": v.enabled, "default_format": v.default_format, "auto_select": v.auto_select} for k, v in (s.downloads.system_formats or {}).items()},
        },
        "server": {"host": s.server.host, "port": s.server.port, "plugin_api_key": s.server.plugin_api_key},
        "ui": {"featured_count": featured},
        "retroachievements": {"enabled": bool(s.retroachievements.api_key and s.retroachievements.username), "username": s.retroachievements.username, "api_key": s.retroachievements.api_key},
        "bios": {
            "main_dir": s.bios.main_dir,
            "manifest_path": s.bios.manifest_path,
            "source_dir": s.bios.source_dir,
            "targets": {
                "emudeck": {"enabled": s.bios.emudeck.enabled, "root": s.bios.emudeck.root, "path": s.bios.emudeck.path},
                "retrodeck": {"enabled": s.bios.retrodeck.enabled, "root": s.bios.retrodeck.root, "path": s.bios.retrodeck.path},
                "retroarch": {"enabled": s.bios.retroarch.enabled, "root": s.bios.retroarch.root, "path": s.bios.retroarch.path},
                "launchbox_linux": {"enabled": s.bios.launchbox_linux.enabled, "root": s.bios.launchbox_linux.root, "path": s.bios.launchbox_linux.path},
                "custom": {"enabled": s.bios.custom.enabled, "root": s.bios.custom.root, "path": s.bios.custom.path},
            },
        },
        "saves": {
            "main_dir": s.saves.main_dir,
            "default_target": s.saves.default_target,
            "targets": {
                "emudeck": {"enabled": s.saves.emudeck.enabled, "root": s.saves.emudeck.root, "path": s.saves.emudeck.path},
                "retrodeck": {"enabled": s.saves.retrodeck.enabled, "root": s.saves.retrodeck.root, "path": s.saves.retrodeck.path},
                "retroarch": {"enabled": s.saves.retroarch.enabled, "root": s.saves.retroarch.root, "path": s.saves.retroarch.path},
                "launchbox_linux": {"enabled": s.saves.launchbox_linux.enabled, "root": s.saves.launchbox_linux.root, "path": s.saves.launchbox_linux.path},
                "custom": {"enabled": s.saves.custom.enabled, "root": s.saves.custom.root, "path": s.saves.custom.path},
            },
        },
    }


@router.get("/config")
async def config(request: Request):
    return _config_payload(request.app.state.settings)


@router.put("/config")
async def update_config(request: Request, payload: dict):
    # merge shallowly by sections
    current = load_settings()
    data = current.model_dump()
    for key, value in (payload or {}).items():
        if isinstance(value, dict) and isinstance(data.get(key), dict):
            # deep merge one level for nested target maps
            for k2, v2 in value.items():
                if isinstance(v2, dict) and isinstance(data[key].get(k2), dict):
                    data[key][k2].update(v2)
                else:
                    data[key][k2] = v2
        else:
            data[key] = value
    save_settings(data)
    new_settings = load_settings()
    request.app.state.settings = new_settings
    # refresh dependent components
    request.app.state.bios_manager.settings = new_settings
    request.app.state.download_manager.settings = new_settings
    request.app.state.featured_cache.settings = new_settings
    return _config_payload(new_settings)


@router.get("/library/status/{rom_id}")
async def library_status(rom_id: int, romm: RommClient = Depends(get_romm), manager: DownloadManager = Depends(get_manager)):
    rom = await romm.get_rom(rom_id)
    status = await manager.local_status_for_rom(rom)
    return status


@router.get("/overrides")
async def list_overrides(manager: DownloadManager = Depends(get_manager)):
    return {"items": await manager.list_overrides()}


@router.put("/overrides/{platform_key}")
async def set_override(platform_key: str, payload: dict, manager: DownloadManager = Depends(get_manager)):
    folder = (payload.get("batocera_folder") or "").strip()
    if not folder:
        raise HTTPException(status_code=400, detail="batocera_folder is required")
    await manager.set_override(platform_key, folder)
    return {"ok": True, "platform_key": platform_key.strip().lower(), "batocera_folder": folder}


@router.delete("/overrides/{platform_key}")
async def delete_override(platform_key: str, manager: DownloadManager = Depends(get_manager)):
    await manager.delete_override(platform_key)
    return {"ok": True}


@router.post("/downloads")
async def enqueue_download(
    payload: dict,
    manager: DownloadManager = Depends(get_manager),
):
    rom_id = payload.get("rom_id")
    if not rom_id:
        raise HTTPException(status_code=400, detail="rom_id is required")
    file_name = payload.get("file_name")
    fmt = payload.get("format") or payload.get("convert_to")
    try:
        jobs = await manager.enqueue(int(rom_id), file_name=file_name, convert_to=fmt)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to enqueue download: {e}")
    return {"jobs": jobs}


@router.get("/downloads")
async def list_downloads(status: Optional[str] = None, limit: int = 100, manager: DownloadManager = Depends(get_manager)):
    jobs = await manager.list_jobs(status=status, limit=limit)
    return {"items": jobs}


@router.delete("/downloads")
async def clear_downloads(manager: DownloadManager = Depends(get_manager)):
    cleared = await manager.clear_jobs()
    return {"ok": True, "cleared": cleared}


@router.get("/downloads/{job_id}")
async def get_download(job_id: int, manager: DownloadManager = Depends(get_manager)):
    job = await manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.delete("/downloads/{job_id}")
async def cancel_download(job_id: int, manager: DownloadManager = Depends(get_manager)):
    job = await manager.cancel_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/downloads/{job_id}/retry")
async def retry_download(job_id: int, manager: DownloadManager = Depends(get_manager)):
    job = await manager.retry_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("/events")
async def events(request: Request, manager: DownloadManager = Depends(get_manager)):
    """SSE stream for download/job updates."""
    q = manager.subscribe()

    async def gen():
        try:
            # initial hello
            yield f"data: {json.dumps({'type': 'hello'})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            manager.unsubscribe(q)

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.get("/assets/proxy")
async def proxy_asset(url: str = Query(...), romm: RommClient = Depends(get_romm)):
    """Proxy an asset from RomM (so the browser doesn't need RomM creds). Only allows the configured RomM host."""
    if not url.startswith(romm.base_url):
        # allow relative-ish paths by resolving against base
        if url.startswith("/"):
            url = romm.base_url + url
        else:
            raise HTTPException(status_code=400, detail="Asset URL not allowed")
    client = await romm._get_client()

    async def stream():
        async with client.stream("GET", url) as r:
            r.raise_for_status()
            async for chunk in r.aiter_bytes(chunk_size=65536):
                yield chunk

    # We need to peek headers; do a small streamed response
    # Simpler: fetch with stream context inside generator and forward content-type
    try:
        # Use a one-off request to get headers first
        async with client.stream("GET", url) as r:
            if r.status_code >= 400:
                raise HTTPException(status_code=r.status_code, detail="Asset fetch failed")
            content_type = r.headers.get("content-type", "application/octet-stream")
            body = await r.aread()
        headers = {}
        # allow inline PDF viewing in browser
        if "pdf" in content_type.lower() or url.lower().endswith(".pdf"):
            headers["Content-Disposition"] = "inline"
            if "pdf" not in content_type.lower():
                content_type = "application/pdf"
        return StreamingResponse(iter([body]), media_type=content_type, headers=headers)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


# --- Device pairing (RomM device auth flow) ---

@router.post("/pair/start")
async def pair_start(request: Request):
    s = request.app.state.settings
    base = (s.romm.base_url or "").rstrip("/")
    if not base:
        raise HTTPException(status_code=400, detail="Set RomM Base URL first")
    payload = {
        "client_device_identifier": "decky-rommy",
        "name": "Decky Rommy",
        "client": "decky-rommy",
        "platform": "steamdeck",
        "client_version": "1.0",
        "scopes": ["roms.read", "platforms.read", "assets.read"],
    }
    import httpx as _httpx
    async with _httpx.AsyncClient(timeout=20, verify=False) as client:
        r = await client.post(f"{base}/api/auth/device/init", json=payload)
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        return r.json()


@router.post("/pair/poll")
async def pair_poll(request: Request, payload: dict = Body(...)):
    s = request.app.state.settings
    base = (s.romm.base_url or "").rstrip("/")
    device_code = (payload or {}).get("device_code", "")
    if not base or not device_code:
        raise HTTPException(status_code=400, detail="Missing base_url or device_code")
    import httpx as _httpx
    async with _httpx.AsyncClient(timeout=20, verify=False) as client:
        r = await client.post(f"{base}/api/auth/device/token", json={"device_code": device_code})
        if r.status_code == 400:
            try:
                return r.json()
            except Exception:
                return {"status": "pending", "detail": r.text}
        if r.status_code >= 400:
            raise HTTPException(status_code=r.status_code, detail=r.text)
        data = r.json()
        token = data.get("access_token") or data.get("token") or data.get("raw_token")
        if token:
            # persist token into config
            from ..config import load_settings, save_settings, config_path
            import yaml, os
            p = config_path()
            cfg = {}
            if p.exists():
                try:
                    cfg = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
                except Exception:
                    cfg = {}
            if not isinstance(cfg.get("romm"), dict):
                cfg["romm"] = {}
            cfg["romm"]["api_key"] = token
            save_settings(cfg)
            # reload settings + romm client
            ns = load_settings()
            old = getattr(request.app.state, "romm", None)
            request.app.state.settings = ns
            from ..romm_client import RommClient
            request.app.state.romm = RommClient(
                base_url=ns.romm.base_url,
                api_key=ns.romm.api_key,
                username=ns.romm.username,
                password=ns.romm.password,
                timeout=ns.romm.timeout_seconds,
            )
            if old:
                try:
                    await old.close()
                except Exception:
                    pass
            data["saved"] = True
        return data


@router.delete("/roms/{rom_id}/local")
async def delete_local_rom(rom_id: int, manager: DownloadManager = Depends(get_manager)):
    """Delete downloaded local files for a ROM (from completed download jobs)."""
    jobs = await manager.list_jobs(limit=1000)
    deleted = []
    for j in jobs:
        if int(j.get("rom_id") or 0) != int(rom_id):
            continue
        if j.get("status") != "completed":
            continue
        p = j.get("target_path")
        if p and os.path.exists(p):
            try:
                os.remove(p)
                deleted.append(p)
            except Exception:
                pass
    return {"ok": True, "deleted": deleted, "count": len(deleted)}
