"""Cálculo e leitura dos dados da ANEEL (sem dependência do Home Assistant).

Separado de propósito: dá para testar e ajustar a conta fora do HA
(ver tests/test_calculo.py).
"""

from __future__ import annotations

from datetime import date, datetime

from .const import (
    BANDEIRAS_CONHECIDAS,
    DEFAULT_COFINS,
    DEFAULT_ICMS,
    DEFAULT_PIS,
    MULTIPLICADOR_CALIBRADO,
)


def parse_numero_ptbr(valor) -> float:
    """Converte número da ANEEL (string pt-BR) para float.

    Exemplos: "310,85" → 310.85; ",00" → 0.0; "1.234,56" → 1234.56.
    Aceita também int/float já numéricos.
    """
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = str(valor).strip().replace(" ", "")
    if not texto:
        raise ValueError("valor vazio")
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    return float(texto)


def calcular_multiplicador(icms: float, pis: float, cofins: float,
                           multiplicador_manual: float = 0.0) -> float:
    """Multiplicador de impostos sobre (tarifa base + bandeira).

    Se o usuário informar um multiplicador manual (> 0), ele manda.
    Senão usa o fator calibrado pela fatura real (1,3430 com ICMS 19%,
    PIS 1,4453% e COFINS 6,646%), reajustado proporcionalmente quando
    as alíquotas são alteradas: impostos "por dentro" significam que
    tarifa_final = tarifa_sem_imposto / (1 - soma_das_alíquotas), e o
    fator calibrado absorve a diferença entre a alíquota nominal e a
    base de cálculo efetiva da fatura.
    """
    if multiplicador_manual and multiplicador_manual > 0:
        return float(multiplicador_manual)
    soma_atual = (icms + pis + cofins) / 100.0
    soma_padrao = (DEFAULT_ICMS + DEFAULT_PIS + DEFAULT_COFINS) / 100.0
    if soma_atual >= 1:
        raise ValueError("soma das alíquotas deve ser menor que 100%")
    return MULTIPLICADOR_CALIBRADO * (1 - soma_padrao) / (1 - soma_atual)


def tarifa_final(base_kwh: float, adicional_kwh: float,
                 multiplicador: float) -> float:
    """Tarifa final em R$/kWh, com impostos, como na fatura."""
    return (base_kwh + adicional_kwh) * multiplicador


def _parse_data(valor) -> date | None:
    if not valor:
        return None
    texto = str(valor).strip()[:10]
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    return None


def escolher_registro_tarifa(records: list[dict], hoje: date | None = None):
    """Escolhe o registro cuja vigência contém hoje.

    Retorna (registro, vigente_hoje). Se nenhum contém hoje, devolve o
    de início de vigência mais recente e vigente_hoje=False, para o
    sensor sinalizar isso nos atributos em vez de esconder o problema.
    """
    if not records:
        raise ValueError("nenhum registro de tarifa retornado pela fonte")
    hoje = hoje or date.today()
    ordenados = sorted(
        records,
        key=lambda r: _parse_data(r.get("DatInicioVigencia")) or date.min,
        reverse=True,
    )
    for registro in ordenados:
        inicio = _parse_data(registro.get("DatInicioVigencia"))
        fim = _parse_data(registro.get("DatFimVigencia"))
        if inicio and inicio <= hoje and (fim is None or hoje <= fim):
            return registro, True
    return ordenados[0], False


def extrair_tarifa_base(registro: dict) -> float:
    """Tarifa base R$/kWh = (TE + TUSD) / 1000 (ANEEL publica R$/MWh)."""
    te = parse_numero_ptbr(registro["VlrTE"])
    tusd = parse_numero_ptbr(registro["VlrTUSD"])
    return (te + tusd) / 1000.0


def extrair_bandeira(registro: dict) -> tuple[str, float]:
    """(nome, adicional R$/kWh) do registro de acionamento mais recente."""
    nome = str(registro.get("NomBandeiraAcionada", "")).strip()
    adicional = parse_numero_ptbr(registro["VlrAdicionalBandeira"]) / 1000.0
    return nome, adicional


def validar(base_kwh: float, adicional_kwh: float, bandeira: str) -> None:
    """Validações de sanidade; fora da faixa = erro (mantém último bom)."""
    if not 0.2 <= base_kwh <= 3.0:
        raise ValueError(f"tarifa base fora da faixa esperada: {base_kwh} R$/kWh")
    if not 0 <= adicional_kwh <= 0.2:
        raise ValueError(f"adicional de bandeira fora da faixa: {adicional_kwh} R$/kWh")
    if bandeira and not any(b.lower() in bandeira.lower() or bandeira.lower() in b.lower()
                            for b in BANDEIRAS_CONHECIDAS):
        raise ValueError(f"bandeira desconhecida retornada pela fonte: {bandeira!r}")
