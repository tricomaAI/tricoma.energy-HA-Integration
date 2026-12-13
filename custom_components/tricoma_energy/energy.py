"""Authenticated site data and explicitly authorised charging commands."""
import asyncio
from datetime import timedelta
import hashlib
import hmac
import json
import logging
import secrets
import time

import aiohttp
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator, UpdateFailed

from .bridge import origin

DOMAIN = "tricoma_energy"
_LOGGER = logging.getLogger(__name__)


GROUPS = {"heizung": "Klima und Heizung", "schalter": "Schalter und Aktoren", "wallbox": "Wallboxen"}


def signed_request(config, action, box, change=None):
    if action not in ("read", "start", "stop", "profile", "interval") or type(box) is not int or box < 0:
        raise ValueError("invalid action")
    if (action == "read") != (box == 0):
        raise ValueError("invalid target")
    ts, nonce, gw = int(time.time()), secrets.token_hex(16), config["gateway"]
    key = hashlib.sha256(config["device"].encode()).digest()
    msg = f"tricoma-energy-v1|{gw}|{ts}|{nonce}|{action}|{box}".encode()
    fields = {}
    if action in ("profile", "interval"):
        kind, value, revision = change
        if kind not in GROUPS or type(value) is not int or value < -1:
            raise ValueError("invalid profile")
        msg += f"|{kind}|{value}|{revision}".encode()
        fields = {"kind": kind, "value": value, "revision": revision}
    return {**fields, "gateway": gw, "action": action, "box": box, "time": ts, "nonce": nonce,
            "mac": hmac.new(key, msg, hashlib.sha256).hexdigest()}


class EnergyCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, session):
        super().__init__(hass, _LOGGER, name="tricoma.energy", config_entry=entry,
                         update_interval=timedelta(seconds=60))
        self.config = entry.data
        self.session = session
        self.site = entry.entry_id
        self.lock = asyncio.Lock()
        self.target = self.config.get("target")
        self.data = {"site": {}, "boxes": {}, "groups": {}}

    async def exchange(self, action="read", box=0, change=None):
        address = origin(self.target) + "/modul.php?modul=homematic&modulkat=ha_energy"
        async with self.session.post(address, json=signed_request(self.config, action, box, change),
                                     allow_redirects=False, timeout=aiohttp.ClientTimeout(total=22)) as response:
            if response.status != 200:
                raise ValueError("site not ready")
            data = bytearray()
            async for chunk in response.content.iter_chunked(16384):
                if len(data) + len(chunk) > 1024 * 1024:
                    raise ValueError("response too large")
                data.extend(chunk)
            decoded = json.loads(data)
            if not isinstance(decoded, dict):
                raise ValueError("invalid response")
            return decoded

    async def _async_update_data(self):
        if not self.target:
            raise UpdateFailed("Kopplung im eigenen tricoma erneuern.")
        try:
            result = await self.exchange()
            if result.get("v") != 1 or not isinstance(result.get("site"), dict) or not isinstance(result.get("boxes"), list):
                raise ValueError("invalid response")
            boxes = {}
            for row in result["boxes"]:
                if not isinstance(row, dict) or type(row.get("id")) is not int or row["id"] <= 0 or row["id"] in boxes:
                    raise ValueError("invalid charger")
                boxes[row["id"]] = row
            groups = {}
            for row in result.get("groups", []):
                if (not isinstance(row, dict) or row.get("kind") not in GROUPS
                        or type(row.get("id")) is not int or row["id"] <= 0
                        or not isinstance(row.get("rules"), list) or not isinstance(row.get("choices"), list)
                        or not isinstance(row.get("revision"), str)):
                    raise ValueError("invalid group")
                group = f"{row['kind']}_{row['id']}"
                if group in groups:
                    raise ValueError("duplicate group")
                groups[group] = row
            return {"site": result["site"], "boxes": boxes, "groups": groups}
        except (aiohttp.ClientError, OSError, ValueError, TypeError, TimeoutError) as err:
            raise UpdateFailed("Energiedaten nicht verfügbar. Kopplung und aktive Verbindungsart prüfen.") from err

    async def set_profile(self, group, action, value):
        if self.lock.locked() or not self.last_update_success or not self.config.get("controls"):
            raise HomeAssistantError("Steuerung nicht verfügbar.")
        async with self.lock:
            row = self.data["groups"].get(group)
            if not row or not row.get("writable") or action not in ("profile", "interval"):
                raise HomeAssistantError("Keine Freigabe für diese Gruppe.")
            values = [-1, 0, *(rule["id"] for rule in row["rules"])] if action == "profile" else row["choices"]
            if value not in values:
                raise HomeAssistantError("Auswahl nicht mehr verfügbar.")
            try:
                reply = await self.exchange(action, row["id"], (row["kind"], value, row["revision"]))
                if reply.get("accepted") is not True:
                    raise ValueError("not accepted")
            except (aiohttp.ClientError, OSError, ValueError, TypeError, TimeoutError) as err:
                raise HomeAssistantError("Änderung nicht bestätigt. Bitte aktuellen Stand in tricoma prüfen.") from err
            finally:
                await self.async_refresh()

    async def command(self, box, action):
        if self.lock.locked() or not self.last_update_success or not self.config.get("controls"):
            raise HomeAssistantError("Steuerung nicht verfügbar.")
        async with self.lock:
            if self.data["boxes"].get(box, {}).get(action) is not True:
                raise HomeAssistantError("Ladepunkt oder Ladekarte nicht freigegeben.")
            try:
                reply = await self.exchange(action, box)
                if reply.get("accepted") is not True:
                    raise ValueError("not accepted")
            except (aiohttp.ClientError, OSError, ValueError, TypeError, TimeoutError) as err:
                raise HomeAssistantError("Befehl nicht bestätigt. Ladezustand vor einer Wiederholung prüfen.") from err
            finally:
                await self.async_request_refresh()


class EnergyEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, box, key, label, icon):
        super().__init__(coordinator)
        self.box = box
        self.key = key
        self._attr_name = label
        self._attr_icon = "mdi:" + icon
        self._attr_unique_id = f"{coordinator.site}_{box}_{key}"
        site_id = (DOMAIN, coordinator.site)
        if box:
            row = self.row
            name = row.get("name") or f"Wallbox {box}"
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, f"{coordinator.site}_evse_{box}")}, via_device=site_id,
                manufacturer="tricoma", model="OCPP-Ladepunkt", name=f"{name} · Anschluss {row['connector']}",
            )
        else:
            self._attr_device_info = DeviceInfo(
                identifiers={site_id}, manufacturer="tricoma", model="Energy Gateway",
                name="tricoma.energy", configuration_url=coordinator.target,
            )

    @property
    def row(self):
        d = self.coordinator.data
        return d["boxes"].get(self.box, {}) if self.box else d["site"]

    @property
    def available(self):
        return super().available and self.row.get(self.key) is not None


def discover(entry, add_entities, factory):
    coordinator = entry.runtime_data
    added = set()

    @callback
    def add_new():
        for box in (0, *coordinator.data["boxes"]):
            if box not in added:
                entries = list(factory(coordinator, box))
                added.add(box)
                if entries:
                    add_entities(entries)

    entry.async_on_unload(coordinator.async_add_listener(add_new))
    add_new()


class ProfileEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, group, key, label, icon):
        super().__init__(coordinator)
        self.group = group
        self._attr_name = label
        self._attr_icon = "mdi:" + icon
        uid = f"{coordinator.site}_profile_{group}"
        self._attr_unique_id = f"{uid}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, uid)}, via_device=(DOMAIN, coordinator.site),
            manufacturer="tricoma", model=GROUPS[self.row["kind"]],
            name=f"{GROUPS[self.row['kind']]} · {self.row['name']}",
        )

    @property
    def row(self):
        return self.coordinator.data["groups"].get(self.group, {})

    @property
    def available(self):
        return super().available and bool(self.row)

    @property
    def rules(self):
        return {r["id"]: f"{r['name']} · #{r['id']}" for r in self.row.get("rules", [])}

    @property
    def mode(self):
        if not self.row.get("active"):
            return -1
        return self.row["selected"]


def discover_profiles(entry, add_entities, factory):
    coordinator = entry.runtime_data
    added = set()

    @callback
    def add_new():
        for group in coordinator.data["groups"]:
            if group not in added:
                entities = list(factory(coordinator, group))
                if entities:
                    added.add(group)
                    add_entities(entities)

    entry.async_on_unload(coordinator.async_add_listener(add_new))
    add_new()
