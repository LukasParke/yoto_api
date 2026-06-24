"""Config flow for the Yoto integration."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Mapping

from yoto_api import (
    AuthenticationError,
    YotoClient,
    YotoError,
    get_account_id,
)
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_CLIENT_ID
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    DOMAIN,
    CONF_ENABLE_MQTT,
    DEFAULT_ENABLE_MQTT,
    REST_SCAN_INTERVAL,
    MQTT_STATUS_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema({
    vol.Required(CONF_CLIENT_ID): str,
})


class YotoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Yoto."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._client: YotoClient | None = None
        self._auth_result: dict | None = None
        self._client_id: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._client_id = user_input[CONF_CLIENT_ID]
            session = async_get_clientsession(self.hass)

            try:
                self._client = YotoClient(
                    client_id=self._client_id,
                    session=session,
                )
                self._auth_result = await self._client.device_code_flow_start()
            except YotoError as err:
                errors["base"] = "cannot_connect"
                _LOGGER.exception("Failed to start device code flow: %s", err)
            except Exception:
                errors["base"] = "unknown"
                _LOGGER.exception("Unexpected exception")
            else:
                return await self.async_step_device_code()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_device_code(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle device-code authorization polling."""
        assert self._client is not None
        assert self._auth_result is not None

        try:
            token = await self._client.device_code_flow_complete(self._auth_result)
        except AuthenticationError:
            return self.async_show_progress_done(next_step_id="device_code_failed")
        except asyncio.TimeoutError:
            return self.async_show_progress_done(next_step_id="device_code_timeout")
        except YotoError:
            # Still pending or transient error; continue polling
            return self.async_show_progress(
                step_id="device_code",
                progress_action="device_code",
                description_placeholders={
                    "user_code": self._auth_result.get("user_code", ""),
                    "verification_uri": self._auth_result.get(
                        "verification_uri", ""
                    ),
                    "verification_uri_complete": self._auth_result.get(
                        "verification_uri_complete", ""
                    ),
                },
            )

        # Success
        await self._client.check_and_refresh_token()
        account_id = get_account_id(token.access_token)

        await self.async_set_unique_id(account_id)
        self._abort_if_unique_id_configured()

        return self.async_create_entry(
            title=f"Yoto ({account_id})",
            data={
                CONF_CLIENT_ID: self._client_id,
                "refresh_token": token.refresh_token,
            },
        )

    async def async_step_device_code_failed(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle device code auth failure."""
        return self.async_abort(reason="auth_failed")

    async def async_step_device_code_timeout(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle device code timeout."""
        return self.async_abort(reason="device_code_timeout")

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauthorization."""
        self._client_id = entry_data[CONF_CLIENT_ID]
        session = async_get_clientsession(self.hass)

        try:
            self._client = YotoClient(
                client_id=self._client_id,
                session=session,
            )
            self._auth_result = await self._client.device_code_flow_start()
        except YotoError as err:
            _LOGGER.exception("Failed to start reauth device code flow: %s", err)
            return self.async_abort(reason="cannot_connect")

        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reauth device-code polling."""
        assert self._client is not None
        assert self._auth_result is not None

        try:
            token = await self._client.device_code_flow_complete(self._auth_result)
        except AuthenticationError:
            return self.async_show_progress_done(next_step_id="device_code_failed")
        except asyncio.TimeoutError:
            return self.async_show_progress_done(next_step_id="device_code_timeout")
        except YotoError:
            return self.async_show_progress(
                step_id="reauth_confirm",
                progress_action="device_code",
                description_placeholders={
                    "user_code": self._auth_result.get("user_code", ""),
                    "verification_uri": self._auth_result.get(
                        "verification_uri", ""
                    ),
                    "verification_uri_complete": self._auth_result.get(
                        "verification_uri_complete", ""
                    ),
                },
            )

        # Success - update existing entry
        existing_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        if existing_entry:
            self.hass.config_entries.async_update_entry(
                existing_entry,
                data={
                    **existing_entry.data,
                    "refresh_token": token.refresh_token,
                },
            )
            await self.hass.config_entries.async_reload(existing_entry.entry_id)

        return self.async_abort(reason="reauth_successful")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Get the options flow for this handler."""
        return YotoOptionsFlow(config_entry)


class YotoOptionsFlow(OptionsFlow):
    """Handle options flow for Yoto."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(
                    CONF_ENABLE_MQTT,
                    default=self.config_entry.options.get(
                        CONF_ENABLE_MQTT, DEFAULT_ENABLE_MQTT
                    ),
                ): bool,
            }),
        )
