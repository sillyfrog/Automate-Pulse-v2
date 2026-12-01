"""Config flow for Automate Pulse Hub v2 integration."""

import logging

import aiopulse2
import probatio as vol
from homeassistant import config_entries
from homeassistant.core import callback

from .const import CONF_IGNORE_HUB_STATUS, DEFAULT_IGNORE_HUB_STATUS, DOMAIN

_LOGGER = logging.getLogger(__name__)

DATA_SCHEMA = vol.Schema({vol.Required("host"): str})


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg]
    """Handle a config flow for Automate Pulse Hub v2."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Get the options flow for this handler."""
        return OptionsFlowHandler()

    async def async_step_user(self, user_input=None):
        """Handle the initial step once we have info from the user."""
        errors = {}
        if user_input is not None:
            try:
                hub = aiopulse2.Hub(user_input["host"])
                await hub.test()
                info = {"title": hub.name}

                return self.async_create_entry(title=info["title"], data=user_input)
            except Exception:  # pylint: disable=broad-except
                errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="user", data_schema=DATA_SCHEMA, errors=errors
        )


class OptionsFlowHandler(config_entries.OptionsFlowWithReload):
    """Handle options for Automate Pulse Hub v2.

    The config entry is automatically reloaded when the options change.
    """

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_IGNORE_HUB_STATUS,
                        default=self.config_entry.options.get(
                            CONF_IGNORE_HUB_STATUS, DEFAULT_IGNORE_HUB_STATUS
                        ),
                    ): bool,
                }
            ),
        )
