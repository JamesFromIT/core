"""Common entity for Samsung IR integration."""

# from homeassistant.helpers.entity import Entity
from infrared_protocols.codes.samsung.tv import SamsungTVCode

from homeassistant.components.infrared import InfraredEmitterConsumerEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo

from . import SamsungIrConfigEntry
from .const import (
    CONF_DEVICE_TYPE,
    CONF_INFRARED_EMITTER_ENTITY_ID,
    DOMAIN,
    SamsungDeviceType,
)


class SamsungIrEntity(InfraredEmitterConsumerEntity):
    """Samsung IR base entity."""

    _attr_has_entity_name = True

    def __init__(
        self,
        entry: SamsungIrConfigEntry,
        unique_id_suffix: str,
        device_name: str = "Samsung Device",
    ) -> None:
        """Initialize Samsung IR entity."""
        self._infrared_emitter_entity_id = entry.data[CONF_INFRARED_EMITTER_ENTITY_ID]
        if entry.data[CONF_DEVICE_TYPE] == SamsungDeviceType.TV:
            self._runtime_data = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_{unique_id_suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=device_name,
            manufacturer="Samsung",
        )

    @property
    def _tv_busy(self) -> bool:
        """Return whether the TV is cooling down."""
        return self._runtime_data.busy_remaining() is not None

    async def _send_samsung_command(self, code: SamsungTVCode) -> None:
        """Send an IR command to the Samsung TV.

        Raises HomeAssistantError while the TV cools down, as it would ignore it.
        """
        if self._runtime_data.busy_remaining() is not None:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="reason_cool_down"
            )
        await self._send_command(code.to_command())
