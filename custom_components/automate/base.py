"""Base class for Automate Roller Blinds."""

import logging

import aiopulse2

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.helpers import entity
from homeassistant.helpers.device_registry import DeviceInfo, async_get as get_dev_reg
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_registry import async_get as get_ent_reg

from .const import (
    AUTOMATE_ENTITY_REMOVE,
    CONF_IGNORE_HUB_STATUS,
    DEFAULT_IGNORE_HUB_STATUS,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class AutomateBase(entity.Entity):
    """Base representation of an Automate roller.

    State is held in the `_attr_*` attributes, recalculated by `_update_attrs`
    whenever the roller (or, via propagated callbacks, the hub) reports a change.
    """

    _attr_should_poll = False

    # Appended to the roller's ID and name by entities other than the cover
    _unique_id_suffix = ""
    _name_suffix = ""

    def __init__(
        self,
        roller: aiopulse2.Roller,
        config_entry: ConfigEntry,
        hub_device_id: str | None,
    ) -> None:
        """Initialize the roller."""
        self.roller = roller
        self._config_entry_id = config_entry.entry_id
        self._ignore_hub_status: bool = config_entry.options.get(
            CONF_IGNORE_HUB_STATUS, DEFAULT_IGNORE_HUB_STATUS
        )
        self._attr_unique_id = f"{roller.id}{self._unique_id_suffix}"
        # Every platform registers the blind's device with the same details, so
        # the result doesn't depend on which platform's entity is added first.
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, roller.id)},
            manufacturer="Automate",
            model=roller.devicetype,
            sw_version=roller.version,
            name=roller.name,
        )
        if hub_device_id is not None:
            self._attr_device_info["via_device_id"] = hub_device_id
        self._update_attrs()

    @property
    def title(self) -> str:
        """Return the title of the device shown in the integrations list."""
        return f"{self.roller.name} ({self.roller.devicetype})"

    @callback
    def _update_attrs(self) -> None:
        """Recalculate entity attributes from the roller. Extended by subclasses."""
        roller_name = self.roller.name
        self._attr_name = (
            None if roller_name is None else f"{roller_name}{self._name_suffix}"
        )
        self._attr_available = self._calculate_available()

    def _calculate_available(self) -> bool:
        """Return True if roller and hub is available.

        If the "Ignore Hub Status" option is set, the roller's reported online
        status is ignored so commands are always sent while the hub is connected.
        """
        if not self.roller.hub.connected:
            return False
        if self._ignore_hub_status:
            return True
        return bool(self.roller.online)

    def include_entity(self) -> bool:
        """Return True (default) if entity should be included.

        Overridden by subclasses.
        """
        return True

    async def async_remove_and_unregister(self) -> None:
        """Unregister from entity and device registry and call entity remove function."""
        _LOGGER.info("Removing %s %s", self.__class__.__name__, self.unique_id)

        ent_registry = get_ent_reg(self.hass)
        if self.entity_id in ent_registry.entities:
            ent_registry.async_remove(self.entity_id)

        dev_registry = get_dev_reg(self.hass)
        device = dev_registry.async_get_device_by_identifier(
            (DOMAIN, self.roller.id), self._config_entry_id
        )
        if device is not None:
            dev_registry.async_remove_device(device.id)

        await self.async_remove()

    async def async_added_to_hass(self) -> None:
        """Entity has been added to hass."""
        self.roller.callback_subscribe(self.notify_update)

        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                AUTOMATE_ENTITY_REMOVE.format(self.roller.id),
                self.async_remove_and_unregister,
            )
        )

    async def async_will_remove_from_hass(self) -> None:
        """Entity being removed from hass."""
        self.roller.callback_unsubscribe(self.notify_update)

    async def notify_update(self, roller: aiopulse2.Roller) -> None:
        """Write updated device state information.

        This must be a coroutine: aiopulse2 runs coroutine callbacks in the
        event loop, but plain functions in an executor thread.
        """
        _LOGGER.debug(
            "Device update notification received: %s (%r)", roller.id, roller.name
        )
        self._update_attrs()
        self.async_write_ha_state()
