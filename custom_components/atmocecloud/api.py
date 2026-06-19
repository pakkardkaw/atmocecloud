"""API client for Atmoce Cloud."""
from __future__ import annotations

import logging
from typing import Any

from aiohttp import ClientSession

from .const import BASE_URL

_LOGGER = logging.getLogger(__name__)


class AtmoceCloudApiError(Exception):
    """Raised when an Atmoce Cloud API call fails."""


class AtmoceCloudAuthError(AtmoceCloudApiError):
    """Raised when authentication fails (HTTP 401)."""


class AtmoceCloudClient:
    """Thin async client for the Atmoce Cloud REST API."""

    def __init__(
        self,
        session: ClientSession,
        app_key: str,
        app_secret: str,
        access_token: str | None = None,
        refresh_token: str | None = None,
    ) -> None:
        self._session = session
        self._app_key = app_key
        self._app_secret = app_secret
        self.access_token = access_token
        self.refresh_token = refresh_token

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        auth: bool = True,
        retry_on_401: bool = True,
    ) -> dict[str, Any]:
        headers = {}
        if auth:
            headers["Authorization"] = self.access_token or ""

        resp = await self._session.request(
            method, f"{BASE_URL}{path}", params=params, json=json, headers=headers
        )

        if resp.status == 401 and auth and retry_on_401:
            await self.async_refresh_or_login()
            return await self._request(
                method, path, params=params, json=json, auth=auth, retry_on_401=False
            )

        if resp.status >= 400:
            text = await resp.text()
            raise AtmoceCloudApiError(f"{method} {path} failed: HTTP {resp.status}: {text}")

        data = await resp.json()
        if not data.get("success", False):
            raise AtmoceCloudApiError(
                f"{method} {path} failed: code={data.get('code')} reason={data.get('reason')} "
                f"details={data.get('details')}"
            )
        return data

    async def async_login(self) -> None:
        """Generate a new session using the app_key/app_secret."""
        data = await self._request(
            "POST",
            "/auth/auth_token",
            json={
                "app_key": self._app_key,
                "app_secret": self._app_secret,
                "grant_type": "system",
            },
            auth=False,
        )
        self.access_token = data["data"]["access_token"]
        self.refresh_token = data["data"]["refresh_token"]

    async def async_refresh_or_login(self) -> None:
        """Refresh the session token, falling back to a full login."""
        if not self.refresh_token:
            await self.async_login()
            return
        try:
            data = await self._request(
                "POST",
                "/auth/auth_token",
                json={"grant_type": "refresh", "refresh_token": self.refresh_token},
                auth=False,
            )
            self.access_token = data["data"]["access_token"]
            self.refresh_token = data["data"]["refresh_token"]
        except AtmoceCloudApiError:
            await self.async_login()

    async def async_get_sites(self) -> list[dict[str, Any]]:
        """Return the full list of authorized sites, following pagination."""
        sites: list[dict[str, Any]] = []
        page = 1
        while True:
            data = await self._request("POST", "/sites/getSites", params={"page": page})
            sites.extend(data.get("data") or [])
            if data.get("pageEnd", 1) == 1:
                break
            page += 1
        return sites

    async def async_get_devices_by_site(self, site_ids: list[str]) -> list[dict[str, Any]]:
        """Return all devices for the given sites."""
        data = await self._request(
            "GET", "/device/getDevicesBySite", params={"siteIds": ",".join(site_ids)}
        )
        return data.get("data") or []

    async def async_get_sites_last_power(self, site_ids: list[str]) -> list[dict[str, Any]]:
        """Return the latest data for the given sites."""
        data = await self._request(
            "GET", "/sites/getSitesLastPower", params={"siteIds": ",".join(site_ids)}
        )
        return data.get("data") or []

    async def async_get_microinverters_last_data(self, site_id: str) -> list[dict[str, Any]]:
        """Return the latest data for all microinverters at a site."""
        data = await self._request(
            "GET", "/microInverter/getMIsLastData", params={"siteId": site_id}
        )
        return data.get("data") or []

    async def async_get_batteries_last_data(self, site_id: str) -> list[dict[str, Any]]:
        """Return the latest data for all batteries at a site."""
        data = await self._request(
            "GET", "/battery/getBatterysLastData", params={"siteId": site_id}
        )
        return data.get("data") or []

    async def async_get_gateways_last_data(self, site_id: str) -> list[dict[str, Any]]:
        """Return the latest data for all gateways at a site."""
        data = await self._request(
            "GET", "/gateway/getGatewaysLastData", params={"siteId": site_id}
        )
        return data.get("data") or []
