from __future__ import annotations

from typing import Any, AsyncIterator, Dict, List, Optional
from urllib.parse import quote

import httpx


class RommClient:
    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        username: str = "",
        password: str = "",
        timeout: float = 30.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.username = username
        self.password = password
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    def _headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {"Accept": "application/json"}
        # RomM supports bearer-style API tokens in some setups; also basic auth.
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _auth(self) -> Optional[httpx.BasicAuth]:
        if self.username:
            return httpx.BasicAuth(self.username, self.password or self.api_key)
        return None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers=self._headers(),
                auth=self._auth(),
                timeout=self.timeout,
                follow_redirects=True,
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def _get(self, path: str, params: Optional[dict] = None) -> Any:
        client = await self._get_client()
        r = await client.get(path, params=params)
        r.raise_for_status()
        return r.json()

    async def ping(self) -> Dict[str, Any]:
        # RomM heartbeat; fall back to platforms if heartbeat not available
        client = await self._get_client()
        for path in ("/api/heartbeat", "/api/health", "/api/platforms"):
            try:
                r = await client.get(path)
                if r.status_code < 500:
                    data = r.json() if "application/json" in r.headers.get("content-type", "") else {"status": r.status_code}
                    return {"ok": r.is_success, "path": path, "data": data}
            except Exception:
                continue
        return {"ok": False, "path": None, "data": None}

    async def list_platforms(self) -> List[Dict[str, Any]]:
        data = await self._get("/api/platforms")
        if isinstance(data, list):
            return data
        # some shapes wrap in items
        if isinstance(data, dict):
            for key in ("items", "data", "platforms"):
                if isinstance(data.get(key), list):
                    return data[key]
        return []

    async def list_roms(
        self,
        platform_id: Optional[int] = None,
        search: Optional[str] = None,
        limit: int = 60,
        offset: int = 0,
        order_by: str = "name",
        order_dir: str = "asc",
    ) -> Any:
        params: Dict[str, Any] = {"limit": limit, "offset": offset}
        if platform_id is not None:
            # RomM 4+ uses platform_ids; older versions used platform_id
            params["platform_id"] = platform_id
            params["platform_ids"] = platform_id
        if search:
            # RomM has used both `search_term` and `search`
            params["search_term"] = search
            params["search"] = search
        if order_by:
            params["order_by"] = order_by
            params["order_dir"] = order_dir
        return await self._get("/api/roms", params=params)

    async def get_rom(self, rom_id: int) -> Dict[str, Any]:
        return await self._get(f"/api/roms/{rom_id}")

    async def get_platform(self, platform_id: int) -> Dict[str, Any]:
        return await self._get(f"/api/platforms/{platform_id}")

    def asset_url(self, path: Optional[str]) -> Optional[str]:
        """Turn a RomM asset path/URL into an absolute URL."""
        if not path:
            return None
        if path.startswith("http://") or path.startswith("https://"):
            return path
        # RomM often returns paths like /assets/... or assets/...
        if not path.startswith("/"):
            path = "/" + path
        return f"{self.base_url}{path}"

    def rom_download_url(self, rom_id: int, file_name: str) -> str:
        # RomM download endpoint for a ROM content file
        return f"{self.base_url}/api/roms/{rom_id}/content/{quote(file_name)}"

    async def stream_download(self, url: str) -> AsyncIterator[bytes]:
        client = await self._get_client()
        async with client.stream("GET", url) as r:
            r.raise_for_status()
            async for chunk in r.aiter_bytes(chunk_size=1024 * 256):
                if chunk:
                    yield chunk

    async def download_to_file(self, url: str, dest: Any, progress_cb=None) -> int:
        """Stream download to a file-like object. Returns bytes written."""
        client = await self._get_client()
        written = 0
        async with client.stream("GET", url) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length") or 0)
            async for chunk in r.aiter_bytes(chunk_size=1024 * 256):
                if not chunk:
                    continue
                dest.write(chunk)
                written += len(chunk)
                if progress_cb:
                    await progress_cb(written, total)
        return written
