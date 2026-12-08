"""Media player platform for Samsung IR integration."""

from dataclasses import dataclass
import logging
from typing import Any, override

from infrared_protocols.codes.samsung.tv import SamsungTVCode
from infrared_protocols.commands.samsung import Samsung32Command

from homeassistant.components.infrared import (
    InfraredEmitterConsumerEntity,
    InfraredReceivedSignal,
    InfraredReceiverConsumerEntity,
)
from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity

from . import SamsungIrConfigEntry
from .const import (
    CONF_DEVICE_TYPE,
    CONF_INFRARED_EMITTER_ENTITY_ID,
    CONF_INFRARED_RECEIVER_ENTITY_ID,
    DOMAIN,
    SamsungDeviceType,
)
from .entity import SamsungIrEntity

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1

SOURCE_MAP: dict[str, SamsungTVCode] = {
    "tv": SamsungTVCode.TV,
    "hdmi_1": SamsungTVCode.HDMI_1,
    "hdmi_2": SamsungTVCode.HDMI_2,
    "hdmi_3": SamsungTVCode.HDMI_3,
    "hdmi_4": SamsungTVCode.HDMI_4,
}


@dataclass
class _SamsungTvExtraData(ExtraStoredData):
    """Persisted assumed-state data for a Samsung TV."""

    power_state: MediaPlayerState | None

    @override
    def as_dict(self) -> dict[str, Any]:
        """Serialize for the restore-state store."""
        return {"power_state": self.power_state}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SamsungIrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Samsung IR media player from config entry."""
    infrared_emitter_id = entry.data[CONF_INFRARED_EMITTER_ENTITY_ID]
    device_type = entry.data[CONF_DEVICE_TYPE]
    if device_type == SamsungDeviceType.TV:
        if receiver_entity_id := entry.data.get(CONF_INFRARED_RECEIVER_ENTITY_ID):
            async_add_entities(
                [
                    SamsungIrTvMediaPlayerWithReceiver(
                        entry,
                        infrared_emitter_id,
                        receiver_entity_id,
                    )
                ]
            )
        else:
            async_add_entities([SamsungIrTvMediaPlayer(entry, infrared_emitter_id)])


class SamsungIrTvMediaPlayer(
    SamsungIrEntity, MediaPlayerEntity, InfraredEmitterConsumerEntity, RestoreEntity
):
    """Samsung IR media player entity."""

    _attr_name = None
    _attr_assumed_state = True
    _attr_device_class = MediaPlayerDeviceClass.TV
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
        | MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.SELECT_SOURCE
    )
    _attr_source_list = list(SOURCE_MAP.keys())
    _attr_source = None
    _attr_translation_key = "samsung_ir_tv"

    def __init__(
        self,
        entry: SamsungIrConfigEntry,
        infrared_emitter_entity_id: str,
    ) -> None:
        """Initialize Samsung IR media player."""
        self._infrared_emitter_entity_id = infrared_emitter_entity_id
        super().__init__(
            entry, unique_id_suffix="media_player", device_name="Samsung TV"
        )

    @property
    @override
    def extra_restore_state_data(self) -> ExtraStoredData:
        """Persist power state."""
        return _SamsungTvExtraData(power_state=self._attr_state)

    @override
    async def async_added_to_hass(self) -> None:
        """Restore last known assumed power state."""
        await super().async_added_to_hass()

        if (extra := await self.async_get_last_extra_data()) is not None:
            data = extra.as_dict()
            if (power_state := data.get("power_state")) in (
                MediaPlayerState.ON,
                MediaPlayerState.OFF,
            ):
                self._attr_state = MediaPlayerState(power_state)

    @callback
    def _async_set_power_state(self, state: MediaPlayerState) -> None:
        """Set the power state."""
        if self._attr_state is state:
            return
        self._attr_state = state
        if state is MediaPlayerState.OFF:
            self._runtime_data.start_cool_down()

        self.async_write_ha_state()

    @override
    async def async_turn_on(self) -> None:
        """Turn on the TV."""
        await self._send_samsung_command(SamsungTVCode.POWER_ON)
        self._async_set_power_state(MediaPlayerState.ON)

    @override
    async def async_turn_off(self) -> None:
        """Turn off the TV."""
        await self._send_samsung_command(SamsungTVCode.POWER_OFF)
        self._async_set_power_state(MediaPlayerState.OFF)

    @override
    async def async_volume_up(self) -> None:
        """Send volume up command."""
        await self._send_samsung_command(SamsungTVCode.VOLUME_UP)

    @override
    async def async_volume_down(self) -> None:
        """Send volume down command."""
        await self._send_samsung_command(SamsungTVCode.VOLUME_DOWN)

    @override
    async def async_mute_volume(self, mute: bool) -> None:
        """Send mute command."""
        await self._send_samsung_command(SamsungTVCode.MUTE)

    @override
    async def async_media_next_track(self) -> None:
        """Send channel up command."""
        await self._send_samsung_command(SamsungTVCode.CHANNEL_UP)

    @override
    async def async_media_previous_track(self) -> None:
        """Send channel down command."""
        await self._send_samsung_command(SamsungTVCode.CHANNEL_DOWN)

    @override
    async def async_media_play(self) -> None:
        """Send play command."""
        await self._send_samsung_command(SamsungTVCode.PLAY)

    @override
    async def async_media_pause(self) -> None:
        """Send pause command."""
        await self._send_samsung_command(SamsungTVCode.PAUSE)

    @override
    async def async_media_stop(self) -> None:
        """Send stop command."""
        await self._send_samsung_command(SamsungTVCode.STOP)

    @override
    async def async_select_source(self, source: str) -> None:
        """Select input source."""
        if (code := SOURCE_MAP.get(source)) is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_source",
                translation_placeholders={
                    "invalid_source": source,
                    "valid_sources": ", ".join(self._attr_source_list),
                },
            )
        await self._send_samsung_command(code)
        self._attr_source = source
        self.async_write_ha_state()


class SamsungIrTvMediaPlayerWithReceiver(
    SamsungIrTvMediaPlayer,
    InfraredEmitterConsumerEntity,
    InfraredReceiverConsumerEntity,
):
    """Samsung IR media player entity that follows the physical remote."""

    def __init__(
        self,
        entry: SamsungIrConfigEntry,
        infrared_emitter_entity_id: str,
        infrared_receiver_entity_id: str,
    ) -> None:
        """Initialize Samsung IR media player with a receiver."""
        self._infrared_emitter_entity_id = infrared_emitter_entity_id
        self._infrared_receiver_entity_id = infrared_receiver_entity_id
        super().__init__(entry, infrared_emitter_entity_id)

    @override
    @callback
    def _handle_signal(self, signal: InfraredReceivedSignal) -> bool:
        """Update the assumed state from a command sent by the physical remote."""
        samsung_command = Samsung32Command.from_raw_timings(signal.timings)
        if samsung_command is None or samsung_command.address != 0x7:
            return False

        try:
            code = SamsungTVCode(samsung_command.command)
        except ValueError:
            _LOGGER.debug(
                "Ignoring unknown Samsung infrared command: 0x%02X",
                samsung_command.command,
            )
            return True

        _LOGGER.debug("Received Samsung infrared command: %s", code.name)

        if self._tv_busy:
            # The TV ignores the remote too after recently being turned off.
            _LOGGER.debug("Ignoring command while the TV is not ready: %s", code.name)
            return True

        if code is SamsungTVCode.POWER_ON or (
            code is SamsungTVCode.POWER and self._attr_state is MediaPlayerState.OFF
        ):
            self._async_set_power_state(MediaPlayerState.ON)
        elif code is SamsungTVCode.POWER_OFF or (
            code is SamsungTVCode.POWER and self._attr_state is MediaPlayerState.ON
        ):
            self._async_set_power_state(MediaPlayerState.OFF)
        elif code is SamsungTVCode.POWER:
            return True

        return True
