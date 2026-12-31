from __future__ import annotations

from typing import Any, Dict, Optional

import httpx


class RetroAchievementsClient:
    def __init__(self, username: str = "", api_key: str = "", base_url: str = "https://retroachievements.org/API"):
        self.username = username
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    @property
    def enabled(self) -> bool:
        return bool(self.username and self.api_key)

    async def _get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Any:
        if not self.enabled:
            raise RuntimeError("RetroAchievements API not configured")
        q = {"z": self.username, "y": self.api_key}
        if params:
            q.update(params)
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            r = await client.get(f"{self.base_url}/{endpoint.lstrip('/')}", params=q)
            r.raise_for_status()
            return r.json()

    async def get_game(self, game_id: int) -> Dict[str, Any]:
        return await self._get("API_GetGame.php", {"i": game_id})

    async def get_game_extended(self, game_id: int) -> Dict[str, Any]:
        return await self._get("API_GetGameExtended.php", {"i": game_id})

    async def get_user_summary(self, username: str, games: int = 5) -> Dict[str, Any]:
        return await self._get("API_GetUserSummary.php", {"u": username, "g": games})

    async def get_users_i_follow(self) -> Any:
        return await self._get("API_GetUsersIFollow.php")

    async def get_users_following_me(self) -> Any:
        return await self._get("API_GetUsersFollowingMe.php")
