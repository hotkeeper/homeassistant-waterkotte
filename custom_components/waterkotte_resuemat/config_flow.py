"""Configure the TCP endpoint from Home Assistant."""

import asyncio
from ipaddress import ip_address
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT

from .const import DOMAIN
from .protocol import ProtocolError, ResuematClient, UnsupportedFirmware

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_PORT): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
    }
)


class ResuematConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add or reconfigure a RESÜMAT endpoint."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up a controller."""
        return await self._async_endpoint_step("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the endpoint while keeping the existing entities."""
        return await self._async_endpoint_step("reconfigure", user_input)

    async def _async_endpoint_step(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry() if step_id == "reconfigure" else None
        errors = {}
        if user_input is not None:
            try:
                host = ip_address(user_input[CONF_HOST].strip())
            except ValueError:
                errors[CONF_HOST] = "invalid_ip"
            else:
                port = user_input[CONF_PORT]
                data = {CONF_HOST: str(host), CONF_PORT: port}
                if any(
                    other.data == data and other is not entry
                    for other in self._async_current_entries()
                ):
                    return self.async_abort(reason="already_configured")

                try:
                    await ResuematClient(str(host), port).read_snapshot()
                except UnsupportedFirmware:
                    errors["base"] = "unsupported_firmware"
                except OSError, asyncio.IncompleteReadError, ProtocolError:
                    errors["base"] = "cannot_connect"
                else:
                    address = f"[{host}]" if host.version == 6 else str(host)
                    title = f"{address}:{port}"
                    if entry is not None:
                        return self.async_update_reload_and_abort(
                            entry, title=title, data=data
                        )
                    return self.async_create_entry(title=title, data=data)

        suggestions = user_input
        if suggestions is None and entry is not None:
            suggestions = dict(entry.data)
        # Home Assistant still accepts Voluptuous schemas at runtime, including
        # releases whose config-flow helpers are now annotated with Probatio.
        schema = self.add_suggested_values_to_schema(
            SCHEMA,  # type: ignore[arg-type]
            suggestions or {},
        )
        return self.async_show_form(
            step_id=step_id,
            data_schema=schema,
            errors=errors,
        )
