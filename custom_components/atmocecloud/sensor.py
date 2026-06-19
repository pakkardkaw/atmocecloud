"""Sensor platform for Atmoce Cloud."""
from __future__ import annotations

import re
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfElectricPotential,
    UnitOfReactivePower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AtmoceCloudCoordinator

# Fields that identify the record or aren't useful as a sensor value.
IGNORED_FIELDS = {
    "siteId",
    "SN",
    "deivceSN",
    "deviceType",
    "deviceMode",
    "name",
    "buildState",
    "buildStateName",
    "countryGec",
    "countryGEC",
    "countryStanag",
    "countrySTANAG",
    "address",
    "zipCode",
    "ownerName",
    "ownerMail",
    "gridTiedTime",
    "pvData",
}

# Status/mode fields that have no numeric unit but are still useful as sensors.
ALLOWED_PLAIN_FIELDS = {"status", "batteryStatus", "batteryMode"}

# Heuristics to assign a unit/device_class/state_class based on a field name.
_POWER_RE = re.compile(r"power$", re.IGNORECASE)
_VAR_POWER_RE = re.compile(r"reactivepower", re.IGNORECASE)
_ENERGY_RE = re.compile(r"(generation|charging|discharge|export|import|consumption)$", re.IGNORECASE)
_VOLTAGE_RE = re.compile(r"voltage", re.IGNORECASE)
_SOC_RE = re.compile(r"soc$", re.IGNORECASE)
_TIMESTAMP_RE = re.compile(r"reportedtime$", re.IGNORECASE)


def _describe_field(key: str) -> dict[str, Any]:
    """Infer unit/device_class/state_class for a raw Atmoce field name."""
    if _TIMESTAMP_RE.search(key):
        return {}
    if _SOC_RE.search(key):
        return {
            "native_unit_of_measurement": PERCENTAGE,
            "device_class": SensorDeviceClass.BATTERY,
            "state_class": SensorStateClass.MEASUREMENT,
        }
    if _VAR_POWER_RE.search(key):
        return {
            "native_unit_of_measurement": UnitOfReactivePower.VOLT_AMPERE_REACTIVE,
            "state_class": SensorStateClass.MEASUREMENT,
        }
    if _VOLTAGE_RE.search(key):
        return {
            "native_unit_of_measurement": UnitOfElectricPotential.VOLT,
            "device_class": SensorDeviceClass.VOLTAGE,
            "state_class": SensorStateClass.MEASUREMENT,
        }
    if _POWER_RE.search(key):
        return {
            "native_unit_of_measurement": UnitOfPower.WATT,
            "device_class": SensorDeviceClass.POWER,
            "state_class": SensorStateClass.MEASUREMENT,
        }
    if _ENERGY_RE.search(key):
        state_class = (
            SensorStateClass.TOTAL_INCREASING
            if key.lower().startswith("lifetime")
            else SensorStateClass.TOTAL
        )
        return {
            "native_unit_of_measurement": UnitOfEnergy.KILO_WATT_HOUR,
            "device_class": SensorDeviceClass.ENERGY,
            "state_class": state_class,
        }
    return {}


def _friendly_name(key: str) -> str:
    """Turn a camelCase API field name into a human-readable label."""
    spaced = re.sub(r"(?<!^)(?=[A-Z])", " ", key)
    return spaced.replace("_", " ").strip().title()


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up Atmoce Cloud sensors from a config entry."""
    coordinator: AtmoceCloudCoordinator = hass.data[DOMAIN][entry.entry_id]

    known_entities: set[tuple[str, str]] = set()

    def _sync_entities() -> None:
        new_entities: list[AtmoceCloudSensor] = []
        data = coordinator.data or {}

        for site_id, site_data in data.get("sites", {}).items():
            for field in site_data:
                if field in IGNORED_FIELDS or not _describe_field(field) and field not in ALLOWED_PLAIN_FIELDS:
                    continue
                unique_id = (site_id, field)
                if unique_id in known_entities:
                    continue
                known_entities.add(unique_id)
                new_entities.append(
                    AtmoceCloudSensor(coordinator, "sites", site_id, field, site_data.get("name", site_id))
                )

        for sn, device_data in data.get("devices", {}).items():
            for field in device_data:
                if field in IGNORED_FIELDS or not _describe_field(field) and field not in ALLOWED_PLAIN_FIELDS:
                    continue
                unique_id = (sn, field)
                if unique_id in known_entities:
                    continue
                known_entities.add(unique_id)
                new_entities.append(
                    AtmoceCloudSensor(coordinator, "devices", sn, field, sn)
                )

        if new_entities:
            async_add_entities(new_entities)


    _sync_entities()
    entry.async_on_unload(coordinator.async_add_listener(_sync_entities))


class AtmoceCloudSensor(CoordinatorEntity[AtmoceCloudCoordinator], SensorEntity):
    """A single field of an Atmoce Cloud site or device."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: AtmoceCloudCoordinator,
        category: str,
        record_id: str,
        field: str,
        device_name: str,
    ) -> None:
        super().__init__(coordinator)
        self._category = category
        self._record_id = record_id
        self._field = field

        self._attr_unique_id = f"{record_id}_{field}"
        self._attr_translation_key = None
        self._attr_name = _friendly_name(field)
        self._attr_entity_category = (
            EntityCategory.DIAGNOSTIC if field in ("status", "batteryStatus", "batteryMode") else None
        )

        for attr, value in _describe_field(field).items():
            setattr(self, f"_attr_{attr}", value)

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, record_id)},
            name=device_name,
            manufacturer="Atmoce",
        )

    @property
    def native_value(self) -> Any:
        record = (self.coordinator.data or {}).get(self._category, {}).get(self._record_id)
        if record is None:
            return None
        return record.get(self._field)

    @property
    def available(self) -> bool:
        return super().available and self._record_id in (self.coordinator.data or {}).get(
            self._category, {}
        )
