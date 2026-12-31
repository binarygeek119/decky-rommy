from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiosqlite

from ..config import Settings
from ..romm_client import RommClient
from ..systems.batocera_map import BatoceraMap
from ..systems.ps2_gameids import load_gameid_map, rename_ps2_opl_filename

STATUS_QUEUED = "queued"
STATUS_DOWNLOADING = "downloading"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"
STATUS_CANCELLED = "cancelled"
STATUS_VERIFYING = "verifying"


def _compute_hashes(path: Path) -> dict[str, str]:
    md5 = hashlib.md5()
    sha1 = hashlib.sha1()
    crc = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            md5.update(chunk)
            sha1.update(chunk)
            crc = zlib.crc32(chunk, crc)
    return {
        "md5": md5.hexdigest(),
        "sha1": sha1.hexdigest(),
        "crc": f"{crc & 0xFFFFFFFF:08x}",
    }


def _hash_mismatch(expected_md5: str | None, expected_sha1: str | None, expected_crc: str | None, actual: dict[str, str]) -> str | None:
    # Prefer strongest available hash
    if expected_sha1:
        if actual["sha1"].lower() != expected_sha1.lower():
            return f"SHA1 mismatch (expected {expected_sha1}, got {actual['sha1']})"
        return None
    if expected_md5:
        if actual["md5"].lower() != expected_md5.lower():
            return f"MD5 mismatch (expected {expected_md5}, got {actual['md5']})"
        return None
    if expected_crc:
        if actual["crc"].lower() != expected_crc.lower():
            return f"CRC mismatch (expected {expected_crc}, got {actual['crc']})"
        return None
    return None


class DownloadManager:
    def __init__(self, settings: Settings, romm: RommClient, bmap: BatoceraMap):
        self.settings = settings
        self.romm = romm
        self.bmap = bmap
        self._queue: asyncio.Queue[int] = asyncio.Queue()
        self._workers: List[asyncio.Task] = []
        self._running = False
        self._subscribers: List[asyncio.Queue] = []
        self._ps2_gameids: Optional[Dict[str, str]] = None
        self._cancelled: set[int] = set()

    async def init_db(self) -> None:
        async with aiosqlite.connect(self.settings.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS download_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rom_id INTEGER NOT NULL,
                    rom_name TEXT,
                    platform_slug TEXT,
                    platform_name TEXT,
                    system_folder TEXT,
                    file_name TEXT,
                    target_path TEXT,
                    status TEXT NOT NULL,
                    bytes_downloaded INTEGER DEFAULT 0,
                    bytes_total INTEGER DEFAULT 0,
                    error TEXT,
                    created_at REAL,
                    updated_at REAL,
                    expected_md5 TEXT,
                    expected_sha1 TEXT,
                    expected_crc TEXT
                )
                """
            )
            # migrations for existing DBs
            for col in ("expected_md5 TEXT", "expected_sha1 TEXT", "expected_crc TEXT", "message TEXT", "convert_to TEXT", "download_url TEXT"):
                try:
                    await db.execute(f"ALTER TABLE download_jobs ADD COLUMN {col}")
                except Exception:
                    pass
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS system_overrides (
                    platform_key TEXT PRIMARY KEY,
                    batocera_folder TEXT NOT NULL
                )
                """
            )
            await db.commit()

    async def start(self) -> None:
        if self._running:
            return
        await self.init_db()
        self._running = True
        # re-queue interrupted jobs
        async with aiosqlite.connect(self.settings.db_path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT id FROM download_jobs WHERE status IN (?, ?) ORDER BY id",
                (STATUS_QUEUED, STATUS_DOWNLOADING),
            )
            rows = await cur.fetchall()
            for row in rows:
                await db.execute(
                    "UPDATE download_jobs SET status=?, updated_at=? WHERE id=?",
                    (STATUS_QUEUED, time.time(), row["id"]),
                )
                await self._queue.put(row["id"])
            await db.commit()
        count = max(1, int(self.settings.downloads.max_concurrent))
        for _ in range(count):
            self._workers.append(asyncio.create_task(self._worker()))

    async def stop(self) -> None:
        self._running = False
        for t in self._workers:
            t.cancel()
        for t in self._workers:
            try:
                await t
            except asyncio.CancelledError:
                pass
        self._workers.clear()

    def _get_ps2_gameids(self) -> Dict[str, str]:
        if self._ps2_gameids is None:
            path = Path(self.settings.library.ps2_gameids_path).expanduser()
            if not path.is_absolute():
                # resolve relative to project root (cwd)
                path = Path.cwd() / path
            self._ps2_gameids = load_gameid_map(path)
        return self._ps2_gameids

    def _resolve_target_name(self, system_folder: str, file_name: str) -> str:
        if system_folder == "ps2" and self.settings.library.ps2_rename_opl:
            return rename_ps2_opl_filename(file_name, self._get_ps2_gameids())
        return file_name

    def _target_path(self, system_folder: str, file_name: str) -> Path:
        name = self._resolve_target_name(system_folder, file_name)
        # final safety: no path separators
        name = name.replace("/", "_").replace("\\", "_")
        return self.settings.roms_root / system_folder / name

    async def _emit(self, event: Dict[str, Any]) -> None:
        dead = []
        for q in self._subscribers:
            try:
                q.put_nowait(event)
            except Exception:
                dead.append(q)
        for q in dead:
            try:
                self._subscribers.remove(q)
            except ValueError:
                pass

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        try:
            self._subscribers.remove(q)
        except ValueError:
            pass

    async def enqueue_firmware(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        jobs = []
        async with aiosqlite.connect(self.settings.db_path) as db:
            for it in items:
                fname = it.get('file_name')
                target = it.get('target_path')
                url = it.get('url')
                now = time.time()
                cur = await db.execute(
                    """
                    INSERT INTO download_jobs
                    (rom_id, rom_name, platform_slug, platform_name, system_folder, file_name, target_path, status, bytes_downloaded, bytes_total, error, created_at, updated_at, expected_md5, expected_sha1, expected_crc, convert_to, download_url)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0, NULL, ?, ?, NULL, NULL, NULL, NULL, ?)
                    """,
                    (0, it.get('name') or fname, 'bios', 'Firmware', it.get('system_folder') or 'firmware', fname, str(target), STATUS_QUEUED, now, now, url),
                )
                await db.commit()
                job_id = cur.lastrowid
                job = await self.get_job(job_id)
                if job:
                    jobs.append(job)
                    await self._queue.put(job_id)
        return jobs

    async def enqueue(self, rom_id: int, file_name: Optional[str] = None, convert_to: Optional[str] = None) -> List[Dict[str, Any]]:
        """Enqueue download job(s) for a ROM. If file_name is None, enqueue all ROM files."""
        rom = await self.romm.get_rom(rom_id)
        platform_slug = rom.get("platform_slug") or rom.get("platform_fs_slug") or ""
        platform_name = rom.get("platform_name") or rom.get("platform_custom_name") or ""
        fs_slug = rom.get("platform_fs_slug") or ""
        system_folder = await self.resolve_system_folder(platform_slug=platform_slug, platform_name=platform_name, fs_slug=fs_slug)
        rom_name = rom.get("name") or rom.get("fs_name") or str(rom_id)
        convert_to = (str(convert_to).strip().lower() or None) if convert_to else None

        files = rom.get("files") or []
        if not files:
            # fallback: single-file ROMs sometimes expose fs_name / file_name
            fname = rom.get("file_name") or rom.get("fs_name")
            if fname:
                files = [{"file_name": fname}]
        if file_name:
            files = [f for f in files if f.get("file_name") == file_name or f.get("filename") == file_name]
        if not files:
            raise ValueError("No downloadable files found for this ROM")

        jobs = []
        async with aiosqlite.connect(self.settings.db_path) as db:
            for f in files:
                fname = f.get("file_name") or f.get("filename")
                if not fname:
                    continue
                out_name = fname
                if convert_to:
                    # best-effort rename extension for converted download
                    base = fname.rsplit('.', 1)[0] if '.' in fname else fname
                    out_name = f"{base}.{convert_to}"
                target = self._target_path(system_folder, out_name)
                expected_md5 = (f.get("md5_hash") or rom.get("md5_hash") or None)
                expected_sha1 = (f.get("sha1_hash") or rom.get("sha1_hash") or None)
                expected_crc = (f.get("crc_hash") or rom.get("crc_hash") or None)
                # hashes won't match if converted
                if convert_to:
                    expected_md5 = expected_sha1 = expected_crc = None
                now = time.time()
                cur = await db.execute(
                    """
                    INSERT INTO download_jobs
                    (rom_id, rom_name, platform_slug, platform_name, system_folder, file_name, target_path, status, bytes_downloaded, bytes_total, error, created_at, updated_at, expected_md5, expected_sha1, expected_crc, convert_to)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0, NULL, ?, ?, ?, ?, ?, ?)
                    """,
                    (rom_id, rom_name, platform_slug, platform_name, system_folder, fname, str(target), STATUS_QUEUED, now, now, expected_md5, expected_sha1, expected_crc, convert_to),
                )
                await db.commit()
                job_id = cur.lastrowid
                job = await self.get_job(job_id)
                if job:
                    jobs.append(job)
                    await self._queue.put(job_id)
        await self._emit({"type": "jobs_enqueued", "count": len(jobs)})
        return jobs

    async def get_job(self, job_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.settings.db_path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM download_jobs WHERE id=?", (job_id,))
            row = await cur.fetchone()
            return dict(row) if row else None

    async def list_jobs(self, status: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.settings.db_path) as db:
            db.row_factory = aiosqlite.Row
            if status:
                cur = await db.execute(
                    "SELECT * FROM download_jobs WHERE status=? ORDER BY id DESC LIMIT ?",
                    (status, limit),
                )
            else:
                cur = await db.execute("SELECT * FROM download_jobs ORDER BY id DESC LIMIT ?", (limit,))
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    # --- system overrides ---
    async def list_overrides(self) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.settings.db_path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT platform_key, batocera_folder FROM system_overrides ORDER BY platform_key")
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    async def set_override(self, platform_key: str, batocera_folder: str) -> None:
        async with aiosqlite.connect(self.settings.db_path) as db:
            await db.execute(
                "INSERT INTO system_overrides(platform_key, batocera_folder) VALUES(?, ?) "
                "ON CONFLICT(platform_key) DO UPDATE SET batocera_folder=excluded.batocera_folder",
                (platform_key.strip().lower(), batocera_folder.strip()),
            )
            await db.commit()

    async def delete_override(self, platform_key: str) -> None:
        async with aiosqlite.connect(self.settings.db_path) as db:
            await db.execute("DELETE FROM system_overrides WHERE platform_key=?", (platform_key.strip().lower(),))
            await db.commit()

    async def resolve_system_folder(self, platform_slug: str = "", platform_name: str = "", fs_slug: str = "") -> str:
        # overrides take precedence
        async with aiosqlite.connect(self.settings.db_path) as db:
            db.row_factory = aiosqlite.Row
            for candidate in (platform_slug, fs_slug, platform_name):
                if not candidate:
                    continue
                key = candidate.strip().lower()
                cur = await db.execute("SELECT batocera_folder FROM system_overrides WHERE platform_key=?", (key,))
                row = await cur.fetchone()
                if row:
                    return row["batocera_folder"]
        return self.bmap.resolve(platform_slug=platform_slug, platform_name=platform_name, fs_slug=fs_slug)

    async def local_status_for_rom(self, rom: Dict[str, Any]) -> Dict[str, Any]:
        """Check which files for a ROM already exist locally."""
        platform_slug = rom.get("platform_slug") or rom.get("platform_fs_slug") or ""
        platform_name = rom.get("platform_name") or rom.get("platform_custom_name") or ""
        fs_slug = rom.get("platform_fs_slug") or ""
        system_folder = await self.resolve_system_folder(platform_slug=platform_slug, platform_name=platform_name, fs_slug=fs_slug)
        files = rom.get("files") or []
        if not files:
            fname = rom.get("file_name") or rom.get("fs_name")
            if fname:
                files = [{"file_name": fname}]
        results = []
        any_exists = False
        for f in files:
            fname = f.get("file_name") or f.get("filename")
            if not fname:
                continue
            target = self._target_path(system_folder, fname)
            exists = target.exists() and target.stat().st_size > 0
            any_exists = any_exists or exists
            results.append({"file_name": fname, "target_path": str(target), "exists": exists})
        return {"system_folder": system_folder, "any_exists": any_exists, "files": results}

    async def cancel_job(self, job_id: int) -> Optional[Dict[str, Any]]:
        self._cancelled.add(job_id)
        await self._update_job(job_id, status=STATUS_CANCELLED, error="Cancelled by user")
        return await self.get_job(job_id)

    async def clear_jobs(self) -> int:
        """Clear finished jobs (completed/failed/cancelled)."""
        async with aiosqlite.connect(self.settings.db_path) as db:
            cur = await db.execute(
                "DELETE FROM download_jobs WHERE status IN (?, ?, ?)",
                (STATUS_COMPLETED, STATUS_FAILED, STATUS_CANCELLED),
            )
            await db.commit()
            return cur.rowcount or 0

    async def retry_job(self, job_id: int) -> Optional[Dict[str, Any]]:
        job = await self.get_job(job_id)
        if not job:
            return None
        if job["status"] not in (STATUS_FAILED, STATUS_CANCELLED):
            return job
        self._cancelled.discard(job_id)
        # preserve partial download for resume
        part = Path(job["target_path"] + ".part")
        existing = part.stat().st_size if part.exists() else 0
        await self._update_job(job_id, status=STATUS_QUEUED, error=None, bytes_downloaded=existing)
        await self._queue.put(job_id)
        return await self.get_job(job_id)

    async def _update_job(self, job_id: int, **fields: Any) -> None:
        if not fields:
            return
        fields["updated_at"] = time.time()
        sets = ", ".join(f"{k}=?" for k in fields.keys())
        vals = list(fields.values()) + [job_id]
        async with aiosqlite.connect(self.settings.db_path) as db:
            await db.execute(f"UPDATE download_jobs SET {sets} WHERE id=?", vals)
            await db.commit()
        job = await self.get_job(job_id)
        if job:
            await self._emit({"type": "job_update", "job": job})

    async def _worker(self) -> None:
        while self._running:
            try:
                job_id = await self._queue.get()
            except asyncio.CancelledError:
                break
            try:
                if job_id in self._cancelled:
                    self._cancelled.discard(job_id)
                    continue
                job = await self.get_job(job_id)
                if not job or job["status"] in (STATUS_CANCELLED, STATUS_COMPLETED):
                    continue
                await self._run_job(job)
            except asyncio.CancelledError:
                break
            except Exception:
                # worker must survive
                continue
            finally:
                try:
                    self._queue.task_done()
                except Exception:
                    pass

    async def _run_job(self, job: Dict[str, Any]) -> None:
        job_id = job["id"]
        target = Path(job["target_path"])
        if target.exists() and not self.settings.library.overwrite:
            # If already exists and non-empty, verify hash before skipping
            if target.stat().st_size > 0:
                actual = await asyncio.to_thread(_compute_hashes, target)
                mismatch = _hash_mismatch(job.get("expected_md5"), job.get("expected_sha1"), job.get("expected_crc"), actual)
                if mismatch:
                    # bad existing file -> redownload
                    try:
                        target.unlink()
                    except Exception:
                        pass
                    await self._update_job(job_id, status=STATUS_DOWNLOADING, error=f"Existing file hash mismatch, redownloading... ({mismatch})", bytes_downloaded=0, bytes_total=0)
                else:
                    await self._update_job(job_id, status=STATUS_COMPLETED, bytes_downloaded=target.stat().st_size, error=None)
                    return

        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(target.suffix + ".part")
        url = job.get("download_url") or self.romm.rom_download_url(job["rom_id"], job["file_name"])
        convert_to = job.get("convert_to")
        if convert_to and not job.get("download_url"):
            url = url + ("&" if "?" in url else "?") + f"format={convert_to}"
        await self._update_job(job_id, status=STATUS_DOWNLOADING, error=None)

        async def progress(written: int, total: int) -> None:
            if job_id in self._cancelled:
                raise asyncio.CancelledError()
            # throttle DB writes a bit by updating only every ~512KB
            if written == total or written % (512 * 1024) < 256 * 1024:
                await self._update_job(job_id, bytes_downloaded=written, bytes_total=total)

        try:
            existing = part.stat().st_size if part.exists() else 0
            headers = {}
            mode = "wb"
            if existing > 0 and not convert_to:
                headers["Range"] = f"bytes={existing}-"
                mode = "ab"

            client = await self.romm._get_client()
            written = existing if mode == "ab" else 0
            # Retry loop for RomM conversion 202
            max_waits = 120
            waits = 0
            while True:
                async with client.stream("GET", url, headers=headers) as r:
                    if r.status_code == 202:
                        waits += 1
                        if waits > max_waits:
                            raise RuntimeError("Conversion timed out waiting for RomM")
                        retry_after = int(r.headers.get("retry-after") or 5)
                        await self._update_job(job_id, status=STATUS_DOWNLOADING, error=f"Converting on RomM... retry in {retry_after}s")
                        await asyncio.sleep(max(1, min(retry_after, 30)))
                        continue
                    # If server doesn't support range, restart from scratch
                    if existing > 0 and r.status_code == 200 and mode == "ab":
                        existing = 0
                        written = 0
                        mode = "wb"
                    elif r.status_code == 416 and existing > 0:
                        # Range not satisfiable (often means partial is invalid/full) -> restart
                        try:
                            if part.exists():
                                part.unlink()
                        except Exception:
                            pass
                        existing = 0
                        written = 0
                        mode = "wb"
                        headers.pop("Range", None)
                        continue
                    elif r.status_code not in (200, 206):
                        r.raise_for_status()

                    total = 0
                    if r.status_code == 206:
                        cr = r.headers.get("content-range", "")
                        if "/" in cr:
                            try:
                                total = int(cr.rsplit("/", 1)[1])
                            except Exception:
                                total = 0
                        if not total:
                            cl = int(r.headers.get("content-length") or 0)
                            total = existing + cl if cl else 0
                    else:
                        total = int(r.headers.get("content-length") or 0)

                    with open(part, mode) as f:
                        async for chunk in r.aiter_bytes(chunk_size=1024 * 256):
                            if job_id in self._cancelled:
                                raise asyncio.CancelledError()
                            if not chunk:
                                continue
                            f.write(chunk)
                            written += len(chunk)
                            await progress(written, total)
                    break

            # Hash verification (compare with RomM version)
            await self._update_job(job_id, status=STATUS_VERIFYING, error=None, message="Verifying integrity...")
            actual = await asyncio.to_thread(_compute_hashes, part)
            mismatch = _hash_mismatch(job.get("expected_md5"), job.get("expected_sha1"), job.get("expected_crc"), actual)
            if mismatch:
                # Keep file but warn (hash metadata may differ from actual content hash)
                os.replace(part, target)
                await self._update_job(job_id, status=STATUS_COMPLETED, bytes_downloaded=written, error=None, message=f"Downloaded (hash mismatch: {mismatch})")
                return

            os.replace(part, target)
            verified_msg = "Integrity verified" if (job.get("expected_sha1") or job.get("expected_md5") or job.get("expected_crc")) else "Completed (no hash available)"
            await self._update_job(job_id, status=STATUS_COMPLETED, bytes_downloaded=written, error=None, message=verified_msg)
        except asyncio.CancelledError:
            # keep .part for resume (user can retry) - but if explicitly cancelled, keep it too
            await self._update_job(job_id, status=STATUS_CANCELLED, error="Cancelled (partial kept for resume)")
        except Exception as e:
            # keep .part for resume on failure
            await self._update_job(job_id, status=STATUS_FAILED, error=str(e))
