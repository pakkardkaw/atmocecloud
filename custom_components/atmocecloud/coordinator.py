"""Data update coordinator for Atmoce Cloud."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AtmoceCloudApiError, AtmoceCloudClient
from .const import DEVICE_TYPE_GATEWAY, DEVICE_TYPE_MICRO_INVERTER, DEVICE_TYPE_STORAGE, DOMAIN

_LOGGER = logging.getLogger(__name__)


class AtmoceCloudCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls Atmoce Cloud for sites, devices, and their latest data."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: AtmoceCloudClient,
        scan_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.entry = entry
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            sites = await self.client.async_get_sites()
            site_ids = [site["siteId"] for site in sites]
            if not site_ids:
                return {"sites": {}, "devices": {}}

            sites_last_power = await self.client.async_get_sites_last_power(site_ids)
            sites_last_power_by_id = {item["siteId"]: item for item in sites_last_power}

            sites_data: dict[str, dict[str, Any]] = {}
            for site in sites:
                site_id = site["siteId"]
                sites_data[site_id] = {**site, **sites_last_power_by_id.get(site_id, {})}

            devices_data: dict[str, dict[str, Any]] = {}
            for site_id in site_ids:
                devices = await self.client.async_get_devices_by_site([site_id])
                device_info_by_sn = {device["deivceSN"]: device for device in devices}

                for device_type, fetch in (
                    (DEVICE_TYPE_MICRO_INVERTER, self.client.async_get_microinverters_last_data),
                    (DEVICE_TYPE_STORAGE, self.client.async_get_batteries_last_data),
                    (DEVICE_TYPE_GATEWAY, self.client.async_get_gateways_last_data),
                ):
                    if not any(d["deviceType"] == device_type for d in devices):
                        continue
                    try:
                        latest = await fetch(site_id)
                    except AtmoceCloudApiError as err:
                        _LOGGER.debug("Failed to fetch %s data for site %s: %s", device_type, site_id, err)
                        continue
                    for item in latest:
                        sn = item.get("SN")
                        if not sn:
                            continue
                        devices_data[sn] = {
                            **device_info_by_sn.get(sn, {}),
                            **item,
                            "siteId": site_id,
                            "deviceType": device_type,
                        }

            return {"sites": sites_data, "devices": devices_data}
        except AtmoceCloudApiError as err:
            raise UpdateFailed(str(err)) from err
