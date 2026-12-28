"""Validate the local address and manage the explicit outlet allowlist."""

from __future__ import annotations

from typing import Any

try:
    import probatio as vol
except ImportError:  # Older Home Assistant Core releases
    import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .client import (
    DompowerClient,
    DompowerConnectionError,
    DompowerProtocolError,
    validate_host,
)
from .const import CONF_WRITABLE, DOMAIN, NAME, PORTS, allowed_ports


class DompowerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create one entry per address. The protocol advertises no stable ID."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._address_step("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._address_step("reconfigure", user_input)

    async def _address_step(
        self, step: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        current = self._get_reconfigure_entry() if step == "reconfigure" else None
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                host = validate_host(user_input[CONF_HOST].strip())
                client = DompowerClient(async_get_clientsession(self.hass), host)
                await client.async_read()
            except ValueError:
                errors[CONF_HOST] = "invalid_host"
            except DompowerConnectionError:
                errors["base"] = "cannot_connect"
            except DompowerProtocolError:
                errors["base"] = "invalid_response"
            else:
                if any(
                    entry is not current and entry.data.get(CONF_HOST) == host
                    for entry in self._async_current_entries()
                ):
                    return self.async_abort(reason="already_configured")
                title = f"{NAME} ({host})"
                if current is not None:
                    # An address change may identify an entirely different strip.
                    return self.async_update_reload_and_abort(
                        current,
                        title=title,
                        data_updates={CONF_HOST: host},
                        options={CONF_WRITABLE: []},
                    )
                return self.async_create_entry(
                    title=title, data={CONF_HOST: host}, options={CONF_WRITABLE: []}
                )
        schema = vol.Schema({vol.Required(CONF_HOST): str})
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(
                schema, user_input or (dict(current.data) if current else {})
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> DompowerOptionsFlow:
        return DompowerOptionsFlow()


class DompowerOptionsFlow(OptionsFlowWithReload):
    """A missing or empty selection means monitoring only."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            values = user_input.get(CONF_WRITABLE, [])
            if values and not allowed_ports(values):
                errors[CONF_WRITABLE] = "invalid_selection"
            else:
                return self.async_create_entry(
                    title="", data={CONF_WRITABLE: sorted(set(values or []))}
                )
        schema = vol.Schema(
            {
                vol.Optional(CONF_WRITABLE): SelectSelector(
                    SelectSelectorConfig(
                        options=[str(port) for port in PORTS],
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                schema, dict(self.config_entry.options)
            ),
            errors=errors,
        )
