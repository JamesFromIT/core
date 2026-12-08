"""Samsung IR Remote integration for Home Assistant."""

from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import CONF_DEVICE_TYPE, SamsungDeviceType

PLATFORMS = [Platform.BUTTON, Platform.CLIMATE, Platform.MEDIA_PLAYER]

type SamsungIrConfigEntry = ConfigEntry[SamsungIrRuntimeData]


async def async_setup_entry(hass: HomeAssistant, entry: SamsungIrConfigEntry) -> None:
    """Set up Samsung IR from a config entry."""
    if entry.data[CONF_DEVICE_TYPE] == SamsungDeviceType.TV:
        entry.runtime_data = SamsungIrRuntimeData(cool_down_time=timedelta(seconds=2))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(hass: HomeAssistant, entry: SamsungIrConfigEntry) -> None:
    """Unload a Samsung IR config entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)


class SamsungIrRuntimeData:
    """Runtime data for a Samsung device."""

    def __init__(self, *, cool_down_time: timedelta) -> None:
        """Initialize the runtime data."""
        self._cool_down_time = cool_down_time
        self._busy_until: datetime | None = None

    def start_cool_down(self) -> None:
        """Start the cool-down after the device is turned off."""
        self._busy_until = dt_util.utcnow() + self._cool_down_time

    def busy_remaining(self) -> timedelta | None:
        """Return how long the device ignores commands, if it does."""
        if self._busy_until is None:
            return None
        if (remaining := self._busy_until - dt_util.utcnow()) > timedelta(0):
            return remaining
        self._busy_until = None
        return None
