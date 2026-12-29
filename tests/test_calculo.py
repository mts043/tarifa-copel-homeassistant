"""Testes locais (sem Home Assistant): cálculo, parse e fontes ao vivo.

Uso: python3 tests/test_calculo.py
A parte ao vivo depende de rede; se falhar, é reportada como FALHOU
(sem mascarar), mas os testes de cálculo continuam valendo.
"""

import json
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components"))
# calculo.py usa import relativo; carrega o pacote sem executar __init__ do HA
import importlib.util
import types

pacote = types.ModuleType("tarifa_copel")
pacote.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components" / "tarifa_copel")]
sys.modules["tarifa_copel"] = pacote
for nome in ("const", "calculo"):
    spec = importlib.util.spec_from_file_location(
        f"tarifa_copel.{nome}", pacote.__path__[0] + f"/{nome}.py")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[f"tarifa_copel.{nome}"] = modulo
    spec.loader.exec_module(modulo)
calculo = sys.modules["tarifa_copel.calculo"]
const = sys.modules["tarifa_copel.const"]

falhas = []


def conferir(nome, obtido, esperado, tolerancia=0.0005):
    ok = abs(obtido - esperado) <= tolerancia
    print(f"{'OK  ' if ok else 'ERRO'} {nome}: obtido={obtido:.6f} esperado≈{esperado}")
    if not ok:
        falhas.append(nome)


# --- parse pt-BR ---
conferir("parse '310,85'", calculo.parse_numero_ptbr("310,85"), 310.85, 1e-9)
conferir("parse ',00' (verde)", calculo.parse_numero_ptbr(",00"), 0.0, 1e-9)
conferir("parse '18,85' (amarela R$/MWh)", calculo.parse_numero_ptbr("18,85"), 18.85, 1e-9)
conferir("parse '1.234,56'", calculo.parse_numero_ptbr("1.234,56"), 1234.56, 1e-9)

# --- fatura real set/2026: base 0,76802; verde 1,0314; amarela 1,0568 ---
mult = calculo.calcular_multiplicador(19.0, 1.4453, 6.646, 0)
conferir("multiplicador automático", mult, 1.3430, 1e-9)
conferir("tarifa verde (fatura)", calculo.tarifa_final(0.76802, 0.0, mult), 1.0314)
conferir("tarifa amarela (fatura)", calculo.tarifa_final(0.76802, 0.01885, mult), 1.0568)
conferir("multiplicador manual manda",
         calculo.calcular_multiplicador(19, 1.4453, 6.646, 1.40), 1.40, 1e-9)

# --- escolha de vigência ---
registros = [
    {"DatInicioVigencia": "2025-06-24", "DatFimVigencia": "2026-06-23", "VlrTE": "1", "VlrTUSD": "1"},
    {"DatInicioVigencia": "2026-06-24", "DatFimVigencia": "2027-06-23",
     "VlrTE": "310,85", "VlrTUSD": "457,17"},
]
registro, vigente = calculo.escolher_registro_tarifa(registros, date(2026, 12, 28))
print(f"{'OK  ' if vigente else 'ERRO'} vigência 2026-12-28 escolhe registro 2026/2027")
if not vigente:
    falhas.append("vigencia")
conferir("base (TE+TUSD)/1000", calculo.extrair_tarifa_base(registro), 0.76802, 1e-9)

nome, adicional = calculo.extrair_bandeira(
    {"NomBandeiraAcionada": "Amarela", "VlrAdicionalBandeira": "18,85"})
conferir("adicional amarela R$/kWh", adicional, 0.01885, 1e-9)
calculo.validar(0.76802, adicional, nome)
print("OK   validação de sanidade aceita valores reais")
try:
    calculo.validar(9.99, 0.0, "Verde")
    print("ERRO validação deveria rejeitar base 9,99")
    falhas.append("validacao")
except ValueError:
    print("OK   validação rejeita tarifa base absurda")

# --- fontes ao vivo (ANEEL) ---
def buscar(params):
    url = const.DEFAULT_API_BASE_URL + "?" + urllib.parse.urlencode(params)
    import time
    ultimo = None
    for tentativa in range(3):  # ANEEL às vezes derruba a conexão; retry com pausa
        try:
            pedido = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0 tarifa-copel-test/1.0"})
            with urllib.request.urlopen(pedido, timeout=40) as resp:
                return json.load(resp)["result"]["records"]
        except Exception as err:
            ultimo = err
            time.sleep(5 * (tentativa + 1))
    raise ultimo


try:
    bandeiras = buscar({"resource_id": const.DEFAULT_RESOURCE_BANDEIRA,
                        "sort": "DatCompetencia desc", "limit": 5})
    nome, adicional = calculo.extrair_bandeira(bandeiras[0])
    print(f"AO VIVO bandeira mais recente: {bandeiras[0].get('DatCompetencia')} "
          f"{nome} adicional={adicional} R$/kWh")
    filtros = {"SigAgente": "COPEL-DIS", "DscSubGrupo": "B1",
               "DscModalidadeTarifaria": "Convencional",
               "DscBaseTarifaria": "Tarifa de Aplicação", "DscClasse": "Residencial",
               "DscSubClasse": "Residencial", "DscDetalhe": "Não se aplica"}
    tarifas = buscar({"resource_id": const.DEFAULT_RESOURCE_TARIFA,
                      "filters": json.dumps(filtros, ensure_ascii=False),
                      "sort": "DatInicioVigencia desc", "limit": 5})
    registro, vigente = calculo.escolher_registro_tarifa(tarifas)
    base = calculo.extrair_tarifa_base(registro)
    print(f"AO VIVO tarifa base={base:.5f} R$/kWh vigência "
          f"{registro.get('DatInicioVigencia')} a {registro.get('DatFimVigencia')} "
          f"vigente_hoje={vigente} REH={registro.get('DscREH')}")
    conferir("base ao vivo ≈ 0,76802", base, 0.76802, 0.001)
except Exception as err:
    print(f"FALHOU consulta ao vivo às fontes ANEEL: {type(err).__name__}: {err}")
    falhas.append("ao_vivo")

print("\nRESULTADO:", "TODOS OK" if not falhas else f"FALHAS: {falhas}")
sys.exit(1 if falhas else 0)
