"""Control authorisation and charging activity."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from .energy import EnergyEntity, discover


class ChargingSensor(EnergyEntity, BinarySensorEntity):
    @property
    def is_on(self):
        return self.row.get(self.key)

    @property
    def available(self):
        return super().available and (self.key != "charging" or self.row.get("status") not in ("Unknown", "Offline"))


def entities(coordinator, box):
    if box:
        sensor = ChargingSensor(coordinator, box, "charging", "Fahrzeug lädt", "car-electric")
        sensor._attr_device_class = BinarySensorDeviceClass.BATTERY_CHARGING
        yield sensor
        yield ChargingSensor(coordinator, box, "enabled", "Ladesteuerung freigegeben", "card-account-details")


async def async_setup_entry(hass, entry, async_add_entities):
    discover(entry, async_add_entities, entities)
