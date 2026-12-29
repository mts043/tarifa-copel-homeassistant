"""Constantes da integração Tarifa Copel.

Todos os valores padrão podem ser ajustados na tela de opções da
integração (Configurações → Dispositivos e serviços → Tarifa Copel →
Configurar), inclusive as fontes da ANEEL, caso os endereços mudem.
"""

DOMAIN = "tarifa_copel"

# --- Fontes oficiais: ANEEL, portal de dados abertos (CKAN) ---
DEFAULT_API_BASE_URL = "https://dadosabertos.aneel.gov.br/api/3/action/datastore_search"
# Conjunto "Bandeiras Tarifárias" → recurso "Bandeira Tarifária - Acionamento"
DEFAULT_RESOURCE_BANDEIRA = "0591b8f6-fe54-437b-b72b-1aa2efd46e42"
# Conjunto "Tarifas de aplicação das distribuidoras" → tarifas homologadas
DEFAULT_RESOURCE_TARIFA = "fcf2906c-7c32-4b9b-a637-054e7a5234f4"

# --- Identificação da tarifa (filtros na base da ANEEL) ---
DEFAULT_SIG_AGENTE = "COPEL-DIS"  # Copel Distribuição
DEFAULT_SUBGRUPO = "B1"  # residencial baixa tensão
DEFAULT_MODALIDADE = "Convencional"

# --- Impostos calibrados pela fatura real (set/2026) ---
DEFAULT_ICMS = 19.0  # %
DEFAULT_PIS = 1.4453  # %
DEFAULT_COFINS = 6.646  # %
# Multiplicador que transforma (base + bandeira) sem impostos na tarifa
# final da fatura. Calibrado: (0,76802 + 0) × 1,3430 = R$ 1,0314/kWh
# (bandeira verde) e (0,76802 + 0,01885) × 1,3430 = R$ 1,0568/kWh
# (bandeira amarela), iguais aos valores unitários da fatura.
# 0 = automático: usa 1,3430 e reajusta proporcionalmente se as
# alíquotas acima forem alteradas (ver coordinator.calcular_multiplicador).
DEFAULT_MULTIPLICADOR = 0.0
MULTIPLICADOR_CALIBRADO = 1.3430

DEFAULT_ILUMINACAO_PUBLICA = 31.88  # R$/mês, valor fixo (fora do custo/kWh)
DEFAULT_INTERVALO_HORAS = 24
MIN_INTERVALO_HORAS = 1

# Chaves de configuração/opções
CONF_SIG_AGENTE = "sig_agente"
CONF_SUBGRUPO = "subgrupo"
CONF_MODALIDADE = "modalidade"
CONF_ICMS = "icms"
CONF_PIS = "pis"
CONF_COFINS = "cofins"
CONF_MULTIPLICADOR = "multiplicador"
CONF_ILUMINACAO_PUBLICA = "iluminacao_publica"
CONF_INTERVALO_HORAS = "intervalo_horas"
CONF_API_BASE_URL = "api_base_url"
CONF_RESOURCE_BANDEIRA = "resource_bandeira"
CONF_RESOURCE_TARIFA = "resource_tarifa"

BANDEIRAS_CONHECIDAS = (
    "Verde",
    "Amarela",
    "Vermelha - Patamar 1",
    "Vermelha - Patamar 2",
    "Vermelha P1",
    "Vermelha P2",
    "Escassez Hídrica",
)

NOTIFICATION_ID = "tarifa_copel_erro"
