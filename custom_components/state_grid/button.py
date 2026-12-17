"""Manual refresh button for State Grid (with anti-RK001 debounce)."""

from __future__ import annotations

import time

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, VERSION
from .data_client import StateGridDataClient
from .utils.logger import LOGGER

MANUAL_REFRESH_COOLDOWN_SECONDS = 300


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the State Grid manual refresh button."""
    data_client: StateGridDataClient = hass.data[DOMAIN]
    async_add_entities([StateGridRefreshButton(data_client, entry.entry_id)])


class StateGridRefreshButton(ButtonEntity):
    """Trigger an on-demand State Grid refresh with 5-minute rate-limit guard."""

    _attr_has_entity_name = True
    _attr_translation_key = "refresh_now"
    _attr_icon = "mdi:refresh"

    def __init__(self, data_client: StateGridDataClient, entry_id: str) -> None:
        self._data_client = data_client
        self._last_pressed = 0.0
        account = str(getattr(data_client, "account", "") or "")
        suffix = account[-4:] if len(account) >= 4 else entry_id[:6]
        self._attr_unique_id = f"{entry_id}_refresh_now"
        self._attr_suggested_object_id = f"state_grid_{suffix}_refresh_now"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"account_{entry_id}")},
            name=f"国家电网账号 ({suffix})",
            manufacturer="国家电网",
            model="网上国网双通道集成",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_press(self) -> None:
        """Handle manual refresh button press."""
        now = time.time()
        elapsed = now - self._last_pressed
        if elapsed < MANUAL_REFRESH_COOLDOWN_SECONDS:
            LOGGER.info(
                "距离上次手动刷新不足 5 分钟（剩余 %ds），跳过本次请求以保护国网日额度",
                int(MANUAL_REFRESH_COOLDOWN_SECONDS - elapsed),
            )
            return
        self._last_pressed = now
        LOGGER.info("用户触发国家电网手动立即刷新")
        await self._data_client.refresh_data(force_refresh=True)
        coordinator = getattr(self._data_client, "coordinator", None)
        if coordinator is not None:
            coordinator.async_set_updated_data(self._data_client.get_door_account())
