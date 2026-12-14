"""Minimal client for the Cloudflare Realtime SFU HTTPS API.

Only the calls the connector needs: sessions, tracks, renegotiate, and WebSocket adapters.
Docs: https://developers.cloudflare.com/realtime/sfu/get-started/connection-patterns/
      https://developers.cloudflare.com/realtime/sfu/media-transport-adapters/websocket-adapter/
"""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

logger = logging.getLogger("livekit_any_sfu.cloudflare")

API_BASE = "https://rtc.live.cloudflare.com/v1"


class CloudflareError(RuntimeError):
    pass


class RealtimeSFU:
    def __init__(self, app_id: str, app_secret: str, http: aiohttp.ClientSession) -> None:
        self._base = f"{API_BASE}/apps/{app_id}"
        self._headers = {"Authorization": f"Bearer {app_secret}"}
        self._http = http

    async def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict:
        async with self._http.request(
            method, f"{self._base}{path}", json=body, headers=self._headers
        ) as resp:
            data = await resp.json(content_type=None)
            if resp.status >= 400 or (isinstance(data, dict) and data.get("errorCode")):
                # never log the request body: it can hold endpoint tokens
                raise CloudflareError(f"{method} {path} -> {resp.status}: {data}")
            return data

    @staticmethod
    def _check_items(data: dict, key: str) -> list[dict]:
        items = data.get(key) or []
        failed = [i for i in items if i.get("errorCode")]
        if failed:
            raise CloudflareError(f"{key} failed: {failed}")
        return items

    # -- sessions and tracks -------------------------------------------------------------

    async def new_session(self) -> str:
        data = await self._call("POST", "/sessions/new")
        return data["sessionId"]

    async def publish_tracks(self, session_id: str, offer_sdp: str, tracks: list[dict]) -> dict:
        """tracks: [{"location": "local", "mid": ..., "trackName": ...}]; returns the answer."""
        data = await self._call(
            "POST",
            f"/sessions/{session_id}/tracks/new",
            {"sessionDescription": {"type": "offer", "sdp": offer_sdp}, "tracks": tracks},
        )
        self._check_items(data, "tracks")
        return data["sessionDescription"]

    async def pull_tracks(self, session_id: str, tracks: list[dict]) -> dict:
        """tracks: [{"location": "remote", "sessionId": ..., "trackName": ...}].

        Returns the full response; ``sessionDescription`` is an SFU offer the browser answers.
        """
        data = await self._call("POST", f"/sessions/{session_id}/tracks/new", {"tracks": tracks})
        self._check_items(data, "tracks")
        return data

    async def renegotiate(self, session_id: str, answer_sdp: str) -> None:
        await self._call(
            "PUT",
            f"/sessions/{session_id}/renegotiate",
            {"sessionDescription": {"type": "answer", "sdp": answer_sdp}},
        )

    # -- WebSocket adapters --------------------------------------------------------------

    async def adapter_egress(self, session_id: str, track_name: str, endpoint: str) -> str:
        """Stream an existing Opus publication to ``endpoint`` as 48 kHz stereo PCM."""
        data = await self._call(
            "POST",
            "/adapters/websocket/new",
            {
                "tracks": [
                    {
                        "location": "remote",
                        "sessionId": session_id,
                        "trackName": track_name,
                        "endpoint": endpoint,
                        "outputCodec": "pcm",
                    }
                ]
            },
        )
        return self._check_items(data, "tracks")[0]["adapterId"]

    async def adapter_ingest(self, track_name: str, endpoint: str) -> tuple[str, str]:
        """Publish PCM read from ``endpoint`` as a new track. Returns (adapterId, sessionId)."""
        data = await self._call(
            "POST",
            "/adapters/websocket/new",
            {
                "tracks": [
                    {
                        "location": "local",
                        "trackName": track_name,
                        "endpoint": endpoint,
                        "inputCodec": "pcm",
                    }
                ]
            },
        )
        item = self._check_items(data, "tracks")[0]
        return item["adapterId"], item["sessionId"]

    async def close_adapters(self, adapter_ids: list[str]) -> None:
        if not adapter_ids:
            return
        try:
            await self._call(
                "POST",
                "/adapters/websocket/close",
                {"tracks": [{"adapterId": a} for a in adapter_ids]},
            )
        except CloudflareError:
            logger.exception("closing adapters failed")
