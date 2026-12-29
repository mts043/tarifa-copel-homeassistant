"""Integração Tarifa Copel: tarifa real (ANEEL) + bandeira, com avisos."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import TarifaCopelCoordinator

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = TarifaCopelCoordinator(hass, entry)
    # Primeira busca já na instalação; em falha, o sensor de status
    # mostra o erro e o aviso é criado (não trava a instalação).
    await coordinator.async_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_recarregar))
    return True


async def _recarregar(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Opções alteradas → recarrega para aplicar fontes/impostos novos."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    descarregou = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if descarregou:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return descarregou
