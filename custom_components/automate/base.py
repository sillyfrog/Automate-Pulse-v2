"""Base class for Automate Roller Blinds."""

import logging

import aiopulse2

from homeassistant.core import callback
from homeassistant.helpers import entity
from homeassistant.helpers.device_registry import async_get as get_dev_reg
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
    """Base representation of an Automate roller."""

    def __init__(self, roller: aiopulse2.Roller):
        """Initialize the roller."""
        self.roller = roller

    @property
    def title(self):
        """Return the title of the device shown in the integrations list."""
        return f"{self.roller.name} ({self.roller.devicetype})"

    @property
    def available(self) -> bool:
        """Return True if roller and hub is available.

        If the "Ignore Hub Status" option is set, the roller's reported online
        status is ignored so commands are always sent while the hub is connected.
        """
        if not self.roller.hub.connected:
            return False
        if self._ignore_hub_status:
            return True
        return self.roller.online

    @property
    def _ignore_hub_status(self) -> bool:
        """Return True if the user has opted to ignore the reported roller status."""
        entry = self.platform.config_entry if self.platform else None
        if entry is None:
            return DEFAULT_IGNORE_HUB_STATUS
        return entry.options.get(CONF_IGNORE_HUB_STATUS, DEFAULT_IGNORE_HUB_STATUS)

    # pylint: disable=no-self-use
    def include_entity(self) -> bool:
        """Return True (default) if entity should be included.

        Overridden by superclasses.
        """
        return True

    async def async_remove_and_unregister(self):
        """Unregister from entity and device registry and call entity remove function."""
        _LOGGER.info("Removing %s %s", self.__class__.__name__, self.unique_id)

        # Read before removing from the entity registry, which clears registry_entry
        config_entry_id = self.platform.config_entry.entry_id

        ent_registry = get_ent_reg(self.hass)
        if self.entity_id in ent_registry.entities:
            ent_registry.async_remove(self.entity_id)

        dev_registry = get_dev_reg(self.hass)
        device = dev_registry.async_get_device_by_identifier(
            (DOMAIN, self.unique_id), config_entry_id
        )
        if device is not None:
            dev_registry.async_remove_device(device.id)

        await self.async_remove()

    async def async_added_to_hass(self):
        """Entity has been added to hass."""
        self.roller.callback_subscribe(self.notify_update)

        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                AUTOMATE_ENTITY_REMOVE.format(self.roller.id),
                self.async_remove_and_unregister,
            )
        )

    async def async_will_remove_from_hass(self):
        """Entity being removed from hass."""
        self.roller.callback_unsubscribe(self.notify_update)

    @callback
    def notify_update(self, roller: aiopulse2.Roller):
        """Write updated device state information."""
        _LOGGER.debug(
            "Device update notification received: %s (%r)", roller.id, roller.name
        )
        self.schedule_update_ha_state()

    @property
    def should_poll(self):
        """Report that Automate entities do not need polling."""
        return False

    @property
    def unique_id(self):
        """Return the unique ID of this roller."""
        return self.roller.id

    @property
    def name(self):
        """Return the name of roller."""
        return self.roller.name

    @property
    def device_info(self):
        """Return the device info.

        Shared by all platforms so the blind's device is registered with the same
        details whichever platform's entity is added first.
        """
        attrs = {
            "identifiers": {(DOMAIN, self.roller.id)},
            "manufacturer": "Automate",
            "model": self.roller.devicetype,
            "sw_version": self.roller.version,
            "name": self.roller.name,
        }
        hub_device = get_dev_reg(self.hass).async_get_device_by_identifier(
            (DOMAIN, self.roller.hub.id), self.platform.config_entry.entry_id
        )
        if hub_device is not None:
            attrs["via_device_id"] = hub_device.id
        return attrs
