"""Public play.upland.me reads that do not need a login."""

from __future__ import annotations

from earnings.http_client import get_json

GAME_API = "https://api.upland.me"


class GameApi:
    def __init__(self, getter=get_json):
        self._get = getter

    def collections(self) -> list[dict]:
        data = self._get(f"{GAME_API}/collections")
        if not isinstance(data, list):
            raise RuntimeError("collection catalog was not a list")
        return data

    def property_card(self, property_id: int) -> dict:
        data = self._get(f"{GAME_API}/properties/{int(property_id)}")
        if not isinstance(data, dict):
            raise RuntimeError(f"property {property_id} was not an object")
        return data

    def matches(self, property_id: int) -> list[dict]:
        data = self._get(f"{GAME_API}/properties/match/{int(property_id)}")
        if not isinstance(data, list):
            raise RuntimeError(f"matches for {property_id} were not a list")
        return data
