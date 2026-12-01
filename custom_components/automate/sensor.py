"""Support for Automate Roller Blind Batteries."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import ATTR_VOLTAGE, PERCENTAGE, SIGNAL_STRENGTH_DECIBELS
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .base import AutomateBase
from .const import AUTOMATE_HUB_UPDATE, DOMAIN
from .helpers import async_add_automate_entities


async def async_setup_entry(hass, config_entry, async_add_entities):
    """Set up the Automate Rollers from a config entry."""
    hub = hass.data[DOMAIN][config_entry.entry_id]

    current_battery = set()
    current_signal = set()

    @callback
    def async_add_automate_sensors():
        async_add_automate_entities(
            hass, AutomateBattery, config_entry, current_battery, async_add_entities
        )
        async_add_automate_entities(
            hass, AutomateSignal, config_entry, current_signal, async_add_entities
        )

    hub.cleanup_callbacks.append(
        async_dispatcher_connect(
            hass,
            AUTOMATE_HUB_UPDATE.format(config_entry.entry_id),
            async_add_automate_sensors,
        )
    )


class AutomateBattery(AutomateBase, SensorEntity):
    """Representation of a Automate cover battery sensor."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _unique_id_suffix = "_battery"
    _name_suffix = " Battery"

    @callback
    def _update_attrs(self) -> None:
        """Recalculate the battery level and voltage from the roller."""
        super()._update_attrs()
        self._attr_native_value = self.roller.battery_percent
        self._attr_extra_state_attributes = {ATTR_VOLTAGE: self.roller.battery}

    def include_entity(self) -> bool:
        """Return True if roller has a battery."""
        return bool(self.roller.has_battery)


class AutomateSignal(AutomateBase, SensorEntity):
    """Representation of a Automate cover WiFi signal sensor."""

    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS
    _attr_entity_registry_enabled_default = False
    _unique_id_suffix = "_signal"
    _name_suffix = " Signal"

    @callback
    def _update_attrs(self) -> None:
        """Recalculate the signal strength from the roller."""
        super()._update_attrs()
        self._attr_native_value = self.roller.signal
