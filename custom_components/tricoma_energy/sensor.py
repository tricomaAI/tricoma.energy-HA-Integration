"""Energy, electricity prices and charging statistics."""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from .energy import EnergyEntity, ProfileEntity, discover, discover_profiles

POWER = SensorDeviceClass.POWER
BATTERY = SensorDeviceClass.BATTERY
ENERGY = SensorDeviceClass.ENERGY
MEASURE = SensorStateClass.MEASUREMENT
TOTAL = SensorStateClass.TOTAL_INCREASING

SITE = {
    "grid": ("Netzleistung", "transmission-tower", "W", POWER, MEASURE),
    "import": ("Netzbezug", "transmission-tower-import", "W", POWER, MEASURE),
    "export": ("Einspeisung", "transmission-tower-export", "W", POWER, MEASURE),
    "pv": ("PV-Leistung", "solar-power", "W", POWER, MEASURE),
    "battery": ("Speicherstand", "home-battery", "%", BATTERY, MEASURE),
    "price": ("Strompreis", "currency-eur", "€/kWh", None, MEASURE),
    "next_price": ("Nächster Strompreis", "clock-outline", "€/kWh", None, MEASURE),
    "min_price": ("Tiefstpreis heute", "arrow-down-bold", "€/kWh", None, MEASURE),
    "max_price": ("Höchstpreis heute", "arrow-up-bold", "€/kWh", None, MEASURE),
}
BOX = {
    "status": ("Ladestatus", "ev-station", None, None, None),
    "power": ("Ladeleistung", "flash", "W", POWER, MEASURE),
    "soc": ("Fahrzeug-Akkustand", "car-battery", "%", BATTERY, MEASURE),
    "session_kwh": ("Aktueller Ladevorgang", "ev-plug-type2", "kWh", ENERGY, None),
    "today": ("Heute geladen", "calendar-today", "kWh", ENERGY, None),
    "month": ("Diesen Monat geladen", "calendar-month", "kWh", ENERGY, None),
    "total": ("Ladeenergie gesamt", "counter", "kWh", ENERGY, TOTAL),
    "last_kwh": ("Letzter Ladevorgang", "history", "kWh", ENERGY, None),
    "last_price": ("Letzter Ladepreis", "currency-eur", "€/kWh", None, None),
    "sessions": ("Abgeschlossene Ladevorgänge", "counter", None, None, None),
}
STATUS = {"Available": "Bereit", "Charging": "Lädt", "Preparing": "Fahrzeug verbunden",
          "Finishing": "Ladevorgang beendet", "SuspendedEV": "Pause durch Fahrzeug",
          "SuspendedEVSE": "Pause durch Wallbox", "Faulted": "Störung", "Reserved": "Reserviert",
          "Unavailable": "Nicht verfügbar", "Offline": "Offline", "Unknown": "Unbekannt"}


class EnergySensor(EnergyEntity, SensorEntity):
    def __init__(self, coordinator, box, key, spec):
        label, icon, unit, kind, state = spec
        super().__init__(coordinator, box, key, label, icon)
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = kind
        self._attr_state_class = state
        if key == "battery":
            self._attr_suggested_display_precision = 1

    @property
    def native_value(self):
        value = self.row.get(self.key)
        return STATUS.get(value, value) if self.key == "status" else value

    @property
    def extra_state_attributes(self):
        if self.key in ("grid", "pv", "battery"):
            return {"aktive_quellen": self.row.get(self.key + "_sources"),
                    "zugeordnete_quellen": self.row.get(self.key + "_configured")}
        if self.key == "status":
            return {"ocpp_status": self.row.get("status"), "anschluss": self.row.get("connector")}
        return None


class AppliedRule(ProfileEntity, SensorEntity):
    @property
    def native_value(self):
        current = self.row.get("current", 0)
        return self.rules.get(current, f"Regel #{current}" if current else "Keine Regel")

    @property
    def extra_state_attributes(self):
        return {"gruppe": self.row.get("name"), "aktiv": self.row.get("active"),
                "vorgabe": {-1: "Pausiert", 0: "Automatik", **self.rules}.get(self.mode),
                "pruefintervall_minuten": self.row.get("interval"),
                "letzte_pruefung": self.row.get("last_run"), "regeln": self.row.get("rules", [])}


async def async_setup_entry(hass, entry, async_add_entities):
    discover(entry, async_add_entities,
             lambda c, box: (EnergySensor(c, box, k, v) for k, v in (BOX if box else SITE).items()))
    discover_profiles(entry, async_add_entities,
                      lambda c, g: [AppliedRule(c, g, "current", "Zuletzt angewandte Regel", "history")])
