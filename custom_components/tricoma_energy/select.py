"""Select an existing site rule or change the evaluation interval."""
from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError

from .energy import ProfileEntity, discover_profiles


class GroupSelect(ProfileEntity, SelectEntity):
    def __init__(self, coordinator, group, key, label, icon):
        super().__init__(coordinator, group, key, label, icon)
        self.action = key

    @property
    def available(self):
        return super().available and self.row.get("writable") is True

    @property
    def choices(self):
        if self.action == "interval":
            return {n: (f"{n} Minuten" if n else "Jeder Durchlauf") for n in self.row.get("choices", [])}
        return {-1: "Pausiert", 0: "Automatik", **self.rules}

    @property
    def options(self):
        return list(self.choices.values())

    @property
    def current_option(self):
        value = self.mode if self.action == "profile" else self.row.get("interval")
        return self.choices.get(value)

    async def async_select_option(self, option):
        if not self.available or option not in self.options:
            raise HomeAssistantError("Diese Auswahl ist nicht verfügbar.")
        if option != self.current_option:
            value = next(v for v, label in self.choices.items() if label == option)
            await self.coordinator.set_profile(self.group, self.action, value)


async def async_setup_entry(hass, entry, async_add_entities):
    if not entry.data.get("controls"):
        return

    def selectors(coordinator, group):
        if coordinator.data["groups"][group].get("writable") is True:
            yield GroupSelect(coordinator, group, "profile", "Profil und Regel", "format-list-checks")
            yield GroupSelect(coordinator, group, "interval", "Prüfintervall", "timer-outline")

    discover_profiles(entry, async_add_entities, selectors)
