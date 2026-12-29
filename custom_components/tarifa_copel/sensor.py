"""Sensores da integração Tarifa Copel."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TarifaCopelCoordinator


@dataclass(frozen=True, kw_only=True)
class DescricaoTarifa(SensorEntityDescription):
    chave: str  # chave no dicionário do coordinator


SENSORES = (
    DescricaoTarifa(
        key="tarifa_copel", chave="tarifa_final", name="Tarifa Copel",
        native_unit_of_measurement="R$/kWh", icon="mdi:cash",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=4,
    ),
    DescricaoTarifa(
        key="bandeira_tarifaria", chave="bandeira", name="Bandeira Tarifária",
        icon="mdi:flag",
    ),
    DescricaoTarifa(
        key="tarifa_base_copel", chave="tarifa_base", name="Tarifa Base Copel",
        native_unit_of_measurement="R$/kWh", icon="mdi:flash",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=5,
    ),
    DescricaoTarifa(
        key="adicional_bandeira", chave="adicional_bandeira",
        name="Adicional da Bandeira", native_unit_of_measurement="R$/kWh",
        icon="mdi:flag-plus", state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=5,
    ),
    DescricaoTarifa(
        key="iluminacao_publica", chave="iluminacao_publica",
        name="Iluminação Pública", native_unit_of_measurement="R$",
        device_class=SensorDeviceClass.MONETARY, icon="mdi:lightbulb-outline",
        suggested_display_precision=2,
    ),
    DescricaoTarifa(
        key="tarifa_copel_status", chave="status", name="Tarifa Copel Status",
        icon="mdi:check-circle-outline",
    ),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    coordinator: TarifaCopelCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        SensorTarifaCopel(coordinator, entry, descricao) for descricao in SENSORES
    )


class SensorTarifaCopel(CoordinatorEntity[TarifaCopelCoordinator], SensorEntity):
    """Um sensor por descrição; atributos trazem fontes e vigência."""

    entity_description: DescricaoTarifa
    _attr_has_entity_name = False

    def __init__(self, coordinator, entry, descricao: DescricaoTarifa) -> None:
        super().__init__(coordinator)
        self.entity_description = descricao
        self._attr_unique_id = f"{entry.entry_id}_{descricao.key}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "Tarifa Copel",
            "manufacturer": "ANEEL (dados abertos)",
            "model": "Tarifa residencial + bandeira",
        }

    @property
    def native_value(self):
        dados = self.coordinator.data or {}
        return dados.get(self.entity_description.chave)

    @property
    def extra_state_attributes(self):
        dados = self.coordinator.data or {}
        atributos = {
            "status": dados.get("status"),
            "ultima_atualizacao": dados.get("ultima_atualizacao"),
            "ultimo_erro": dados.get("ultimo_erro"),
            "fontes": dados.get("fontes"),
            "vigencia_inicio": dados.get("vigencia_inicio"),
            "vigencia_fim": dados.get("vigencia_fim"),
            "vigente_hoje": dados.get("vigente_hoje"),
            "resolucao_reh": dados.get("resolucao_reh"),
            "competencia_bandeira": dados.get("competencia_bandeira"),
            "bandeira": dados.get("bandeira"),
            "multiplicador_impostos": dados.get("multiplicador"),
        }
        return {k: v for k, v in atributos.items() if v is not None}
