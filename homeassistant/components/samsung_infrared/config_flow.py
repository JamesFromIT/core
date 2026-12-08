"""Config flow for Samsung IR integration."""

from typing import Any, override

import probatio

from homeassistant.components.infrared import InfraredConsumerConfigFlow
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import EntitySelector

from .const import (
    CONF_DEVICE_TYPE,
    CONF_INFRARED_EMITTER_ENTITY_ID,
    CONF_INFRARED_RECEIVER_ENTITY_ID,
    DOMAIN,
    SamsungDeviceType,
)


class SamsungIrConfigFlow(InfraredConsumerConfigFlow, domain=DOMAIN):
    """Handle config flow for Samsung IR."""

    VERSION = 1
    INFRARED_EMITTER_KEY = CONF_INFRARED_EMITTER_ENTITY_ID
    INFRARED_RECEIVER_KEY = CONF_INFRARED_RECEIVER_ENTITY_ID

    _device_type: SamsungDeviceType

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user pick the device type."""
        self._async_abort_if_no_infrared_emitters()
        return self.async_show_menu(
            step_id="user",
            menu_options=[device_type.value for device_type in SamsungDeviceType],
        )

    async def async_step_tv(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure a TV."""
        return await self._async_step_device(SamsungDeviceType.TV, user_input)

    async def async_step_ac(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure an air conditioner."""
        return await self._async_step_device(SamsungDeviceType.AC, user_input)

    async def _async_step_device(
        self, device_type: SamsungDeviceType, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        self._device_type = device_type
        if user_input is not None:
            data = {CONF_DEVICE_TYPE: device_type, **user_input}
            self._async_abort_infrared_entities_match(
                data, {CONF_DEVICE_TYPE: device_type}
            )
            return self.async_create_entry(
                title=await self._async_infrared_entry_title(data), data=data
            )
        return self.async_show_form(
            step_id=device_type,
            data_schema=probatio.Schema(self._async_infrared_entity_fields()),
        )

    @override
    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        self._device_type = SamsungDeviceType(
            self._get_reconfigure_entry().data[CONF_DEVICE_TYPE]
        )
        return await super().async_step_reconfigure(user_input)

    @override
    @callback
    def _async_infrared_entity_fields(self) -> dict[probatio.Marker, EntitySelector]:
        fields = super()._async_infrared_entity_fields()
        if self._device_type is SamsungDeviceType.TV:
            return fields
        return {
            marker: selector
            for marker, selector in fields.items()
            if marker.schema != CONF_INFRARED_RECEIVER_ENTITY_ID
        }

    @override
    @callback
    def _async_infrared_match_dict(self, user_input: dict[str, Any]) -> dict[str, Any]:
        """Scope duplicate checks to the device type."""
        return {CONF_DEVICE_TYPE: user_input[CONF_DEVICE_TYPE]}

    @override
    async def _async_infrared_entry_title(self, user_input: dict[str, Any]) -> str:
        """Return the title of a new entry."""
        entity_id = user_input[CONF_INFRARED_EMITTER_ENTITY_ID]
        entry = er.async_get(self.hass).async_get(entity_id)
        entity_name = (
            entry.name or entry.original_name or entity_id if entry else entity_id
        )
        device_type = SamsungDeviceType(user_input[CONF_DEVICE_TYPE])
        return f"Samsung {device_type.name} via {entity_name}"
