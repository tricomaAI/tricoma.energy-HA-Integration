"""Commands are never retried. The server verifies the key and live session again."""
from homeassistant.components.button import ButtonEntity
from .energy import EnergyEntity, discover


class ChargeButton(EnergyEntity, ButtonEntity):
    @property
    def available(self):
        return super().available and self.row.get(self.key) is True

    async def async_press(self):
        await self.coordinator.command(self.box, self.key)


def entities(coordinator, box):
    if box and coordinator.config.get("controls"):
        yield ChargeButton(coordinator, box, "start", "Laden starten", "play-circle")
        yield ChargeButton(coordinator, box, "stop", "Laden stoppen", "stop-circle")


async def async_setup_entry(hass, entry, async_add_entities):
    discover(entry, async_add_entities, entities)
