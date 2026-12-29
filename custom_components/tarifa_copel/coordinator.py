"""Busca tarifa e bandeira na ANEEL, com cache, retry e avisos de erro."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .calculo import (
    calcular_multiplicador,
    escolher_registro_tarifa,
    extrair_bandeira,
    extrair_tarifa_base,
    tarifa_final,
    validar,
)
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
    NOTIFICATION_ID,
)

_LOGGER = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=30)
TENTATIVAS = 3


class TarifaCopelCoordinator(DataUpdateCoordinator):
    """Consulta as fontes da ANEEL e calcula a tarifa final.

    Em falha, mantém o último valor bom (cache persistido em disco),
    marca status=erro e cria aviso no HA — sem spam: o aviso só é
    (re)criado quando passa de ok para erro ou quando o erro muda.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        opcoes = {**entry.data, **entry.options}
        self._opcoes = opcoes
        intervalo = max(1, int(opcoes.get(CONF_INTERVALO_HORAS, DEFAULT_INTERVALO_HORAS)))
        super().__init__(
            hass,
            _LOGGER,
            name="Tarifa Copel",
            update_interval=timedelta(hours=intervalo),
        )
        self._store = Store(hass, 1, f"{DOMAIN}_{entry.entry_id}_cache")
        self._ultimo_bom: dict | None = None
        self._status_anterior: str | None = None
        self._erro_anterior: str | None = None

    # ---------- configuração ----------
    def _cfg(self, chave, padrao):
        return self._opcoes.get(chave, padrao)

    def urls_fontes(self) -> dict:
        """URLs consultadas (vão para os atributos, para conferência)."""
        base = self._cfg(CONF_API_BASE_URL, DEFAULT_API_BASE_URL)
        return {
            "bandeira": f"{base}?resource_id={self._cfg(CONF_RESOURCE_BANDEIRA, DEFAULT_RESOURCE_BANDEIRA)}",
            "tarifa": f"{base}?resource_id={self._cfg(CONF_RESOURCE_TARIFA, DEFAULT_RESOURCE_TARIFA)}",
        }

    # ---------- busca com retry ----------
    async def _buscar_records(self, params: dict) -> list[dict]:
        sessao = async_get_clientsession(self.hass)
        ultimo_erro: Exception | None = None
        for tentativa in range(1, TENTATIVAS + 1):
            try:
                async with sessao.get(
                    self._cfg(CONF_API_BASE_URL, DEFAULT_API_BASE_URL),
                    params=params,
                    headers={"User-Agent": "HomeAssistant tarifa_copel/1.0"},
                    timeout=TIMEOUT,
                ) as resposta:
                    resposta.raise_for_status()
                    payload = await resposta.json(content_type=None)
                if not payload.get("success"):
                    raise ValueError(f"API da ANEEL retornou erro: {payload.get('error')}")
                records = payload["result"]["records"]
                if not records:
                    raise ValueError("fonte retornou zero registros (filtro ou resource_id mudou?)")
                return records
            except Exception as err:  # rede, HTTP, JSON, validação da API
                ultimo_erro = err
                if tentativa < TENTATIVAS:
                    await asyncio.sleep(2 * tentativa)  # backoff simples
        raise ultimo_erro  # type: ignore[misc]

    async def _buscar_dados(self) -> dict:
        filtros = {
            "SigAgente": self._cfg(CONF_SIG_AGENTE, DEFAULT_SIG_AGENTE),
            "DscSubGrupo": self._cfg(CONF_SUBGRUPO, DEFAULT_SUBGRUPO),
            "DscModalidadeTarifaria": self._cfg(CONF_MODALIDADE, DEFAULT_MODALIDADE),
            "DscBaseTarifaria": "Tarifa de Aplicação",
            "DscClasse": "Residencial",
            "DscSubClasse": "Residencial",
            "DscDetalhe": "Não se aplica",
        }
        records_tarifa = await self._buscar_records({
            "resource_id": self._cfg(CONF_RESOURCE_TARIFA, DEFAULT_RESOURCE_TARIFA),
            "filters": json.dumps(filtros, ensure_ascii=False),
            "sort": "DatInicioVigencia desc",
            "limit": 5,
        })
        records_bandeira = await self._buscar_records({
            "resource_id": self._cfg(CONF_RESOURCE_BANDEIRA, DEFAULT_RESOURCE_BANDEIRA),
            "sort": "DatCompetencia desc",
            "limit": 5,
        })

        registro_tarifa, vigente = escolher_registro_tarifa(records_tarifa)
        base_kwh = extrair_tarifa_base(registro_tarifa)
        registro_bandeira = records_bandeira[0]
        bandeira, adicional_kwh = extrair_bandeira(registro_bandeira)
        validar(base_kwh, adicional_kwh, bandeira)

        multiplicador = calcular_multiplicador(
            float(self._cfg(CONF_ICMS, DEFAULT_ICMS)),
            float(self._cfg(CONF_PIS, DEFAULT_PIS)),
            float(self._cfg(CONF_COFINS, DEFAULT_COFINS)),
            float(self._cfg(CONF_MULTIPLICADOR, DEFAULT_MULTIPLICADOR) or 0),
        )
        return {
            "tarifa_final": round(tarifa_final(base_kwh, adicional_kwh, multiplicador), 6),
            "tarifa_base": round(base_kwh, 6),
            "bandeira": bandeira,
            "adicional_bandeira": round(adicional_kwh, 6),
            "iluminacao_publica": float(
                self._cfg(CONF_ILUMINACAO_PUBLICA, DEFAULT_ILUMINACAO_PUBLICA)),
            "multiplicador": round(multiplicador, 6),
            "vigencia_inicio": registro_tarifa.get("DatInicioVigencia"),
            "vigencia_fim": registro_tarifa.get("DatFimVigencia"),
            "vigente_hoje": vigente,
            "resolucao_reh": registro_tarifa.get("DscREH"),
            "competencia_bandeira": registro_bandeira.get("DatCompetencia"),
            "fontes": self.urls_fontes(),
            "ultima_atualizacao": datetime.now(timezone.utc).isoformat(),
            "status": "ok",
            "ultimo_erro": None,
        }

    # ---------- avisos ----------
    async def _avisar_erro(self, erro: str) -> None:
        if self._status_anterior == "erro" and self._erro_anterior == erro:
            return  # mesmo erro: não repetir o aviso (sem spam)
        fontes = self.urls_fontes()
        await self.hass.services.async_call(
            "persistent_notification", "create",
            {
                "notification_id": NOTIFICATION_ID,
                "title": "Tarifa Copel: erro ao atualizar",
                "message": (
                    f"Não consegui buscar a tarifa/bandeira na ANEEL e mantive "
                    f"o último valor conhecido.\n\nErro: {erro}\n\n"
                    f"Fontes consultadas:\n- Bandeira: {fontes['bandeira']}\n"
                    f"- Tarifa: {fontes['tarifa']}\n\n"
                    "Se a ANEEL trocou os endereços, ajuste a URL/resource_id "
                    "em Configurações → Dispositivos e serviços → Tarifa Copel → Configurar."
                ),
            },
            blocking=False,
        )

    async def _avisar_recuperacao(self) -> None:
        if self._status_anterior == "erro":
            _LOGGER.info("Tarifa Copel: fontes da ANEEL voltaram a responder")
            await self.hass.services.async_call(
                "persistent_notification", "dismiss",
                {"notification_id": NOTIFICATION_ID}, blocking=False,
            )

    # ---------- ciclo de atualização ----------
    async def _async_update_data(self) -> dict:
        if self._ultimo_bom is None:
            self._ultimo_bom = await self._store.async_load()
        try:
            dados = await self._buscar_dados()
        except Exception as err:
            erro = f"{type(err).__name__}: {err}"
            _LOGGER.warning("Tarifa Copel: falha ao atualizar (%s); mantendo último valor", erro)
            await self._avisar_erro(erro)
            self._status_anterior, self._erro_anterior = "erro", erro
            if self._ultimo_bom:
                return {**self._ultimo_bom, "status": "erro", "ultimo_erro": erro,
                        "fontes": self.urls_fontes()}
            return {"status": "erro", "ultimo_erro": erro, "fontes": self.urls_fontes(),
                    "iluminacao_publica": float(
                        self._cfg(CONF_ILUMINACAO_PUBLICA, DEFAULT_ILUMINACAO_PUBLICA))}
        await self._avisar_recuperacao()
        self._status_anterior, self._erro_anterior = "ok", None
        self._ultimo_bom = dados
        await self._store.async_save(dados)
        return dados
