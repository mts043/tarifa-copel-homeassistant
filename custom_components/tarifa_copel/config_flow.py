"""Configuração pela interface (config flow + options flow).

Tudo que pode precisar de ajuste fica aqui: identificação da tarifa,
impostos, iluminação pública, intervalo e as FONTES da ANEEL
(URL da API e resource_id), para corrigir sem mexer em código se a
ANEEL trocar os endereços.
"""

from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_API_BASE_URL,
    CONF_COFINS,
    CONF_ICMS,
    CONF_ILUMINACAO_PUBLICA,
    CONF_INTERVALO_HORAS,
    CONF_MODALIDADE,
    CONF_MULTIPLICADOR,
    CONF_PIS,
    CONF_RESOURCE_BANDEIRA,
    CONF_RESOURCE_TARIFA,
    CONF_SIG_AGENTE,
    CONF_SUBGRUPO,
    DEFAULT_API_BASE_URL,
    DEFAULT_COFINS,
    DEFAULT_ICMS,
    DEFAULT_ILUMINACAO_PUBLICA,
    DEFAULT_INTERVALO_HORAS,
    DEFAULT_MODALIDADE,
    DEFAULT_MULTIPLICADOR,
    DEFAULT_PIS,
    DEFAULT_RESOURCE_BANDEIRA,
    DEFAULT_RESOURCE_TARIFA,
    DEFAULT_SIG_AGENTE,
    DEFAULT_SUBGRUPO,
    DOMAIN,
    MIN_INTERVALO_HORAS,
)


def _numero(minimo=0, maximo=None, passo=0.0001):
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimo, max=maximo, step=passo,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def esquema(valores: dict) -> vol.Schema:
    """Formulário único usado na instalação e nas opções."""
    def padrao(chave, valor):
        return valores.get(chave, valor)

    return vol.Schema({
        vol.Required(CONF_SIG_AGENTE, default=padrao(CONF_SIG_AGENTE, DEFAULT_SIG_AGENTE)): str,
        vol.Required(CONF_SUBGRUPO, default=padrao(CONF_SUBGRUPO, DEFAULT_SUBGRUPO)): str,
        vol.Required(CONF_MODALIDADE, default=padrao(CONF_MODALIDADE, DEFAULT_MODALIDADE)): str,
        vol.Required(CONF_ICMS, default=padrao(CONF_ICMS, DEFAULT_ICMS)): _numero(0, 60, 0.01),
        vol.Required(CONF_PIS, default=padrao(CONF_PIS, DEFAULT_PIS)): _numero(0, 20, 0.0001),
        vol.Required(CONF_COFINS, default=padrao(CONF_COFINS, DEFAULT_COFINS)): _numero(0, 20, 0.0001),
        # 0 = automático (calibrado pela fatura; ver calculo.py)
        vol.Required(CONF_MULTIPLICADOR, default=padrao(CONF_MULTIPLICADOR, DEFAULT_MULTIPLICADOR)): _numero(0, 3, 0.0001),
        vol.Required(CONF_ILUMINACAO_PUBLICA, default=padrao(CONF_ILUMINACAO_PUBLICA, DEFAULT_ILUMINACAO_PUBLICA)): _numero(0, 500, 0.01),
        vol.Required(CONF_INTERVALO_HORAS, default=padrao(CONF_INTERVALO_HORAS, DEFAULT_INTERVALO_HORAS)): _numero(MIN_INTERVALO_HORAS, 168, 1),
        vol.Required(CONF_API_BASE_URL, default=padrao(CONF_API_BASE_URL, DEFAULT_API_BASE_URL)): str,
        vol.Required(CONF_RESOURCE_BANDEIRA, default=padrao(CONF_RESOURCE_BANDEIRA, DEFAULT_RESOURCE_BANDEIRA)): str,
        vol.Required(CONF_RESOURCE_TARIFA, default=padrao(CONF_RESOURCE_TARIFA, DEFAULT_RESOURCE_TARIFA)): str,
    })


class TarifaCopelConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Instalação: um formulário, já preenchido com os padrões."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="Tarifa Copel", data=user_input)
        return self.async_show_form(step_id="user", data_schema=esquema({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return TarifaCopelOptionsFlow(config_entry)


class TarifaCopelOptionsFlow(config_entries.OptionsFlow):
    """Ajustes posteriores (fontes, impostos, intervalo...)."""

    def __init__(self, config_entry) -> None:
        self._entry = config_entry

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        valores = {**self._entry.data, **self._entry.options}
        return self.async_show_form(step_id="init", data_schema=esquema(valores))
