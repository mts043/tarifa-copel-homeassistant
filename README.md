# Tarifa Copel — integração para Home Assistant

Busca a **tarifa real** da Copel (B1 Residencial) e a **bandeira tarifária do mês**
nas fontes oficiais da **ANEEL (dados abertos)**, calcula a tarifa final com os
impostos da sua fatura e cria as entidades automaticamente. Simples e objetiva,
mas tudo ajustável pela tela de opções — inclusive as fontes.

## Instalação

1. Baixe `tarifa-copel.zip` e extraia: dentro dele está a pasta
   `custom_components/tarifa_copel`.
2. Copie a pasta `tarifa_copel` para dentro de `config/custom_components/`
   do seu Home Assistant (pelo File editor, Samba ou SSH).
   Resultado: `config/custom_components/tarifa_copel/manifest.json` etc.
3. **Reinicie o Home Assistant.**
4. Vá em **Configurações → Dispositivos e serviços → Adicionar integração**
   e procure **Tarifa Copel**.
5. Confira o formulário (já vem preenchido: Copel B1 Convencional,
   ICMS 19%, PIS 1,4453%, COFINS 6,646%, iluminação pública R$ 31,88,
   atualização a cada 24 h) e confirme.

## Entidades criadas

| Entidade | O que é |
|---|---|
| `sensor.tarifa_copel` | **Tarifa final com impostos, R$/kWh** — a que entra no custo |
| `sensor.bandeira_tarifaria` | Bandeira do mês (Verde, Amarela, Vermelha…) |
| `sensor.tarifa_base_copel` | Tarifa base sem impostos (TE + TUSD), R$/kWh |
| `sensor.adicional_bandeira` | Adicional da bandeira, R$/kWh sem impostos |
| `sensor.iluminacao_publica` | Valor fixo mensal da iluminação pública, R$ |
| `sensor.tarifa_copel_status` | `ok` ou `erro`, com última atualização e último erro |

Nos atributos de cada sensor vão as **fontes consultadas (URLs)**, vigência da
tarifa, resolução homologatória (REH), competência da bandeira, multiplicador
de impostos, última atualização e último erro — para conferir de onde veio
cada número.

## Como a conta é feita

```
tarifa_final = (tarifa_base + adicional_da_bandeira) × multiplicador
```

- **Tarifa base**: TE + TUSD da ANEEL (publicados em R$/MWh), vigência que
  contém o dia de hoje. Ex.: 310,85 + 457,17 = 768,02 R$/MWh = **R$ 0,76802/kWh**
  (vigente 24/06/2026 a 23/06/2027).
- **Bandeira**: acionamento mais recente da ANEEL. Verde = 0;
  amarela = R$ 0,01885/kWh (sem impostos) etc.
- **Multiplicador**: impostos “por dentro”, calibrado pela fatura real:
  **1,3430** com ICMS 19%, PIS 1,4453% e COFINS 6,646%.
  Resultado: verde **R$ 1,0314/kWh** e amarela **R$ 1,0568/kWh**, iguais aos
  valores unitários da fatura. Se você mudar as alíquotas nas opções, o
  multiplicador é reajustado proporcionalmente; se preencher um multiplicador
  manual (> 0), ele manda e as alíquotas viram só referência.
- **Iluminação pública** é valor fixo mensal e fica **fora** do custo/kWh
  (sensor separado), para não inflar o custo de cada aparelho.

## Ligar no Powercalc

Aponte o preço de energia do Powercalc para o sensor (na configuração global
dele, pela interface ou YAML):

```yaml
powercalc:
  energy_price_sensor: sensor.tarifa_copel
  create_cost_sensors: true
```

Assim os sensores de custo acompanham tarifa e bandeira automaticamente,
inclusive virada de bandeira no meio do mês.

## Avisos de erro

- Se a busca na ANEEL falhar (rede, HTTP, formato mudou, valor fora da faixa
  esperada), a integração **mantém o último valor bom** (cache salvo em disco,
  sobrevive a reinício), marca `sensor.tarifa_copel_status` como `erro` e cria
  uma **notificação persistente** no HA com o erro resumido e as fontes
  consultadas.
- Sem spam: o aviso só reaparece se o erro mudar. Quando a fonte volta, a
  notificação é dispensada automaticamente e o status volta a `ok`.
- Validações de sanidade: tarifa base entre R$ 0,20 e R$ 3,00/kWh, adicional
  entre 0 e R$ 0,20/kWh e bandeira conhecida. Fora disso = erro, valor antigo
  preservado.
- Tentativas: 3 por consulta, com pausa crescente e timeout de 30 s.
  A ANEEL às vezes derruba a conexão; o retry resolve a maioria dos casos.

## Ajustar fontes e parâmetros

**Configurações → Dispositivos e serviços → Tarifa Copel → Configurar**:

- Distribuidora (`SigAgente`, padrão `COPEL-DIS`), subgrupo (`B1`) e
  modalidade (`Convencional`) — filtros na base da ANEEL.
- ICMS, PIS, COFINS, multiplicador (0 = automático), iluminação pública.
- Intervalo de atualização em horas (padrão 24, mínimo 1).
- **URL base da API e os dois `resource_id`** das fontes — se a ANEEL trocar
  os endereços, corrija aqui sem mexer em código. Fontes atuais:
  - Bandeira: conjunto “Bandeiras Tarifárias”, recurso
    `0591b8f6-fe54-437b-b72b-1aa2efd46e42`
  - Tarifa: conjunto “Tarifas de aplicação das distribuidoras”, recurso
    `fcf2906c-7c32-4b9b-a637-054e7a5234f4`
  - API: `https://dadosabertos.aneel.gov.br/api/3/action/datastore_search`

Salvar as opções recarrega a integração e busca de novo na hora.

## Limitações honestas

- PIS/COFINS variam levemente mês a mês na fatura; aqui ficam as alíquotas
  configuradas (efeito de fração de centavo por kWh). Atualize nas opções
  quando quiser recalibrar por uma fatura nova.
- A bandeira é nacional e mensal; a fatura pode ratear dois meses de bandeira
  conforme o período de leitura — o sensor mostra a bandeira vigente.
- Custo de disponibilidade (consumo mínimo da ligação) não entra no custo/kWh.
- Depende da disponibilidade do portal de dados abertos da ANEEL; em falha,
  vale o último valor bom e o aviso explica o motivo.

## Testes

`tests/test_calculo.py` valida parse pt-BR, a conta contra a fatura
(verde/amarela) e consulta as duas fontes ao vivo:

```bash
python3 tests/test_calculo.py
```
