# Conversa contínua (interromper pela voz) — Plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Falar por cima da Morrigan cala a fala dela em < 0,5 s e o que você disse vira o próximo pedido.

**Architecture:** Uma `Vigia` (thread em `ouvido.py`) lê o microfone só enquanto `voz.falando`
está ligado, passa cada quadro pelo detector Silero do faster-whisper + volume (`Disparo`) e, ao
disparar, chama `voz.parar()` e continua gravando até o silêncio (`Cortador.continuar_fala`). O
`app.py` consome o áudio capturado (`_pegar_interrupcao`) depois de cada fala, em `_atender`,
`_perguntar` e `_dar_avisos`; ordens de parar e eco da própria voz são descartadas. O cérebro em
fluxo para de ler o Ollama quando a fala é cortada.

**Tech Stack:** Python 3.13, uv, numpy, sounddevice, faster-whisper 1.2.1 (`faster_whisper.vad.get_vad_model`), pytest.

**Spec:** `docs/superpowers/specs/2026-12-02-conversa-continua-design.md`

## Global Constraints

- Config: `[ouvido] interromper_com_voz = true` (padrão ligado); desligado = comportamento de hoje, exatamente.
- Vigia só age com `interromper_com_voz`, `modo` em ("palavra", "ambos") e modo jogo desligado.
- Disparo: probabilidade de voz ≥ 0,6 em quadros seguidos somando ≥ 0,3 s **e** volume acima de `Cortador.limiar()`; valores finais pela medição (Task 5).
- Sem dependência nova nem download (Silero já vem no faster-whisper).
- Ordem de parar dita por cima: só cala; não vai ao roteador nem ao cérebro.
- Eco (texto quase igual ao que ela falava): descartado e registrado no log como `ouvi a mim mesma`.
- Aviso cortado conta como dado; avisos seguintes falados depois.
- Atalho de teclado continua calando como hoje; voz do Windows (SAPI) e modo atalho não quebram.
- Comentários curtos em português; testes com peças falsas de `tests/falsos.py`.
- Antes de medir/rodar a Morrigan de verdade: backup de `memoria.json`, `lembretes.json`, `conversa.json`.

## Review Focus

1. Dois leitores do microfone ao mesmo tempo (vigia ainda gravando enquanto o laço principal volta a `_ouvir`/`proxima_fala` e chama `mic.limpar()`): o começo do que você disse não pode sumir — teste `test_laco_espera_vigia_terminar` (Task 3).
2. Pausa entre frases na fala em fluxo (`voz.falando` desliga e religa entre frases): a contagem do disparo não pode zerar a cada frase nem a vigia ficar lendo depois que ela terminou de vez — teste `test_vigia_sobrevive_pausa_entre_frases` (Task 2).
3. Interrupção durante `_perguntar` dentro de uma confirmação de segurança ("Quer mesmo desligar?"): o que você disse por cima vira a resposta, e "para" vira "não" (nada é executado) — teste `test_para_por_cima_de_confirmacao_cancela` (Task 3).
4. Modo jogo ligando no meio de uma fala ou config desligada: a vigia não dispara — `test_vigia_desligada_nao_le` (Task 2) e `test_vigia_respeita_modo_jogo_e_atalho` (Task 3).
5. Disparo falso com resposta curta seguida de silêncio (transcrição vazia): ela fica calada e o laço não trava esperando — `test_interrupcao_vazia_encerra` (Task 3).

---

### Task 1: Configuração `interromper_com_voz`

**Files:**
- Modify: `morrigan/config.py` (campo + `carregar`, seção `ouvido`)
- Modify: `config.toml` (seção `[ouvido]`, com o comentário do spec)
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `Config.interromper_com_voz: bool = True`

- [ ] **Step 1: teste**

```python
def test_interromper_com_voz(tmp_path):
    assert Config().interromper_com_voz is True
    arq = tmp_path / "config.toml"
    arq.write_text("[ouvido]\ninterromper_com_voz = false\n", encoding="utf-8")
    assert carregar(arq).interromper_com_voz is False

def test_config_toml_tem_interromper():
    assert carregar(RAIZ / "config.toml").interromper_com_voz is True
```

- [ ] **Step 2:** `uv run pytest tests/test_config.py -q` → FAIL (atributo não existe).
- [ ] **Step 3:** campo + leitura `bool(o.get("interromper_com_voz", ...))` + linha no `config.toml`:
  `# Falar por cima da Morrigan faz ela parar e ouvir. Com caixa de som (sem fone), desligue:` /
  `# ela pode se ouvir e parar sozinha.` / `interromper_com_voz = true`.
- [ ] **Step 4:** testes passam.
- [ ] **Step 5:** commit `Configuração para interromper a Morrigan pela voz`.

### Task 2: Detector, disparo e vigia (`ouvido.py`)

**Files:**
- Modify: `morrigan/ouvido.py`
- Create: `tests/test_vigia.py`

**Interfaces:**
- Produces:
  - `Cortador.continuar_fala(fonte, inicio: list[np.ndarray]) -> np.ndarray | None` — grava a partir
    dos quadros `inicio` até `silencio_fim` (mesma regra de fim/máximo de `proxima_fala`, que passa a
    usá-la). Devolve float32 como `proxima_fala`.
  - `class DetectorVoz` com `prob(quadro: np.ndarray) -> float` (quadro int16 de 30 ms; guarda as
    últimas 512 amostras e chama `get_vad_model()` nelas; modelo carregado na 1ª chamada).
  - `class Disparo(limiar_volume: Callable[[], float])` com `alimentar(quadro: np.ndarray, prob: float) -> bool`
    e `zerar()`; constantes `PROB = 0.6`, `QUADROS = 10` (0,3 s). Guarda os últimos 10 quadros
    anteriores ao disparo (pré-áudio) em `antes: list[np.ndarray]`.
  - `class Vigia(fonte, cortador: Cortador, falando: threading.Event, ligada: Callable[[], bool],
    ao_disparar: Callable[[], None], prob_voz: Callable[[np.ndarray], float] | None = None)`
    com `iniciar()`, `encerrar()`, `disparou: bool` (property), `pegar(timeout: float = 20.0) -> np.ndarray | None`
    (None se não houve disparo; senão espera a gravação terminar, devolve o áudio e zera `disparou`)
    e `vigiar_uma_vez() -> bool` (um ciclo síncrono enquanto `falando` estiver ligado; usado pela
    thread e pelos testes).
- Regras da vigia: só lê a fonte com `falando` ligado e `ligada()` verdadeiro; a contagem do
  `Disparo` sobrevive a uma pausa entre frases de até 0,5 s; fora da fala não lê nada (quem lê é o laço).

- [ ] **Step 1: testes** (`tests/test_vigia.py`, fonte = `FonteArquivo`/lista de quadros; `prob_voz` falso)

```python
def test_disparo_precisa_de_03s_seguidos():
    d = Disparo(lambda: 350.0)
    alto = np.full(480, 2000, np.int16)
    assert not any(d.alimentar(alto, 0.9) for _ in range(9))
    assert d.alimentar(alto, 0.9)

def test_disparo_ignora_baixo_ou_nao_voz():
    d = Disparo(lambda: 350.0)
    alto, baixo = np.full(480, 2000, np.int16), np.full(480, 100, np.int16)
    assert not any(d.alimentar(alto, 0.2) for _ in range(30))   # teclado: alto, mas não é voz
    assert not any(d.alimentar(baixo, 0.9) for _ in range(30))  # voz longe: baixo
    seq = [d.alimentar(alto, 0.9) for _ in range(5)] + [d.alimentar(alto, 0.1)] + [d.alimentar(alto, 0.9) for _ in range(5)]
    assert not any(seq)                                           # tosse curta / quebra zera

def test_continuar_fala_inclui_inicio(): ...
    # inicio = 10 quadros de valor 1000; fonte = 20 quadros de voz + silêncio; o áudio devolvido
    # começa pelos quadros de inicio e tem (10 + 20 + fim_silencio) quadros.

def test_vigia_dispara_cala_e_entrega_audio(): ...
    # falando ligado; fonte com 15 quadros "voz" + silêncio; prob_voz = 0.9 se rms>1000 senão 0;
    # vigiar_uma_vez() -> True; ao_disparar chamado 1 vez; pegar() devolve áudio com >= 15 quadros;
    # segundo pegar() -> None.

def test_vigia_desligada_nao_le(): ...
    # ligada=lambda: False -> vigiar_uma_vez() False e a fonte não foi consumida (quadros intactos).

def test_vigia_sobrevive_pausa_entre_frases(): ...
    # 6 quadros de voz com falando ligado, falando desliga por 0,2 s, religa, mais 4 quadros -> dispara.

def test_detector_real_silencio_e_ruido():
    det = DetectorVoz()
    assert det.prob(np.zeros(480, np.int16)) < 0.3
    rng = np.random.default_rng(1)
    assert max(det.prob((rng.standard_normal(480) * 3000).astype(np.int16)) for _ in range(20)) < 0.6
```

- [ ] **Step 2:** `uv run pytest tests/test_vigia.py -q` → FAIL (nomes não existem).
- [ ] **Step 3:** implementar em `ouvido.py` (refatorar `proxima_fala` para usar `continuar_fala` sem mudar comportamento).
- [ ] **Step 4:** `uv run pytest tests/test_vigia.py tests -q` → tudo passa (suíte inteira, `proxima_fala` intacta).
- [ ] **Step 5:** commit `Vigia: detecta sua voz enquanto a Morrigan fala`.

### Task 3: Interrupção no laço (`app.py`, `texto.py`, `voz.py`)

**Files:**
- Modify: `morrigan/texto.py`, `morrigan/voz.py` (guarda `ultimo_texto` em `falar`), `morrigan/app.py`, `tests/falsos.py`
- Test: `tests/test_interromper.py` (novo), `tests/test_integracao.py` (sem mudanças esperadas)

**Interfaces:**
- Consumes: `Vigia` (Task 2), `Config.interromper_com_voz` (Task 1).
- Produces:
  - `texto.ordem_de_parar(frase: str) -> bool` — frase normalizada (sem ativação) em:
    para, pare, para de falar, pode parar, chega, ja chega, chega de falar, cala, cala a boca,
    calada, quieta, fica quieta, silencio, ta bom, ok, beleza, entendi, obrigado, obrigada.
  - `texto.parece_eco(ouvido: str, falado: str) -> bool` — ≥ 2 palavras de conteúdo e ≥ 80% delas
    (normalizadas) presentes no `falado`.
  - `Voz.ultimo_texto: str` (texto da última `falar`).
  - `Morrigan.vigia: Vigia | None` (criada em `__init__` com `ligada=self._vigia_ligada`,
    `ao_disparar=self.voz.parar`, `falando=self.voz.falando`, `fonte=self.mic`; `iniciar()`).
  - `Morrigan._vigia_ligada() -> bool` — `cfg.interromper_com_voz and cfg.modo in ("palavra", "ambos") and not jogo.ativo`.
  - `Morrigan._pegar_interrupcao() -> str | None` — None se a vigia não disparou; senão transcreve,
    tira a ativação, loga `interrompida por voz: %r`; devolve "" para ordem de parar, eco
    (`ouvi a mim mesma: %r`) ou vazio; senão o texto.
- Laço:
  - `_atender`: depois de cada `processar`, primeiro `_pegar_interrupcao()`; texto → `processar(texto)`
    (mesmo se o turno foi comando); "" → encerra sem ouvir os 5 s e sem oferecer lembrança;
    None → comportamento de hoje.
  - `_perguntar`: depois de falar a pergunta, se houve interrupção devolve o texto ("" vira silêncio/não),
    sem bipe nem `_ouvir`.
  - `_dar_avisos`: depois de cada aviso, se houve interrupção com texto → `_atender(texto)`; segue a fila.
  - `rodar`: depois da fala "pronta", trata interrupção como `_atender`.
- Falsos: `VozFalsa(interromper_apos=None, dito=None)` — quando `dito` não é None a interrupção é
  "pela voz"; `VigiaFalsa(voz)` com `disparou`/`pegar()` devolvendo `voz.dito` uma vez depois do corte;
  `montar_morrigan(..., vigia=...)` (padrão `None`) e `m.ouvido` falso cuja `transcrever(x)` devolve `x`.

- [ ] **Step 1: testes** (`tests/test_interromper.py`)

```python
def test_ordem_de_parar():
    assert ordem_de_parar("para") and ordem_de_parar("Cala a boca!") and ordem_de_parar("tá bom")
    assert not ordem_de_parar("para a música") and not ordem_de_parar("que horas são")

def test_parece_eco():
    falado = "Buracos negros são regiões tão densas que nem a luz escapa."
    assert parece_eco("nem a luz escapa", falado)
    assert not parece_eco("e as estrelas de nêutrons?", falado)
    assert not parece_eco("luz", falado)

def test_falar_por_cima_vira_pedido(tmp_path):
    # cérebro: resposta longa; voz corta na 1ª frase com dito="que horas são"
    # -> falas[0] é a 1ª frase, a 2ª frase não é falada, e a última fala é a hora (regra).

def test_por_cima_de_comando_tambem_vira_pedido(tmp_path):
    # "que horas são" falado, cortado com dito="e a data?" -> data falada.

def test_ordem_de_parar_so_cala(tmp_path):
    # dito="para" -> nenhuma fala depois do corte, cérebro chamado 1 vez, música não pausada (pc mockado).

def test_eco_descartado(tmp_path, caplog):
    # dito = trecho da própria resposta -> nada processado; "ouvi a mim mesma" no log.

def test_interrupcao_vazia_encerra(tmp_path):
    # dito="" -> processar chamado 1 vez; _ouvir (5 s) não é chamado.

def test_para_por_cima_de_confirmacao_cancela(tmp_path, monkeypatch):
    # "desliga o computador", corte na pergunta com dito="para" -> pc.desligar não chamado,
    # última fala "Tudo bem, cancelei."

def test_resposta_por_cima_da_pergunta(tmp_path, monkeypatch):
    # corte na pergunta com dito="sim" -> desligar chamado (respostas_usuario vazio: _ouvir nunca chamado).

def test_aviso_cortado_atende_e_segue_fila(tmp_path):
    # dois avisos; 1º cortado com dito="que horas são" -> hora falada, depois o 2º aviso.

def test_vigia_respeita_modo_jogo_e_atalho(tmp_path):
    # _vigia_ligada(): True padrão; False com interromper_com_voz=False, modo="atalho", jogo ligado.

def test_laco_espera_vigia_terminar(tmp_path):
    # VigiaFalsa com pegar() demorando 0,2 s: _atender só chama _ouvir/mic.limpar depois de pegar() voltar.

def test_atalho_continua_igual(tmp_path):
    # VozFalsa(interromper_apos=1) sem dito: comportamento de test_atalho_corta_resposta (escuta 5 s depois).
```

- [ ] **Step 2:** `uv run pytest tests/test_interromper.py -q` → FAIL.
- [ ] **Step 3:** implementar (`texto.py`, `voz.py`, `app.py`, `falsos.py`).
- [ ] **Step 4:** `uv run pytest -q` → suíte inteira passa (inclui `test_referencia.py` inalterado).
- [ ] **Step 5:** commit `Falar por cima da Morrigan faz ela parar e ouvir`.

### Task 4: Cérebro para de escrever quando a fala é cortada

**Files:**
- Modify: `morrigan/cerebro.py` (`pensar_em_fluxo`), `morrigan/app.py` (`_pensar_falando`), `tests/falsos.py`
- Test: `tests/test_cerebro.py`, `tests/test_interromper.py`

**Interfaces:**
- Produces: `Cerebro.pensar_em_fluxo(frase, fatos=None, ao_falar=..., cancelar: threading.Event | None = None)`
  — com `cancelar` ligado, para de ler o fluxo do Ollama (fecha a conexão) e devolve `(None, texto falado até ali)`;
  o histórico guarda a pergunta e esse texto parcial.
- `_pensar_falando` cria o `Event`, liga quando `estado["cortada"]` vira True e passa ao cérebro.

- [ ] **Step 1: testes**

```python
def test_fluxo_cancelado_para_de_ler(...):
    # transporte falso (httpx.MockTransport) com 5 pedaços de frase; ao_falar liga cancelar na 1ª frase
    # -> devolve (None, "Primeira frase.") e só 1 frase chega a ao_falar; historico[-1]["content"] contém só ela.

def test_corte_cancela_cerebro(tmp_path):
    # CerebroFalso registra o cancelar recebido; VozFalsa corta na 1ª frase -> cancelar.is_set() True.
```

- [ ] **Step 2:** FAIL. **Step 3:** implementar. **Step 4:** `uv run pytest -q` passa.
- [ ] **Step 5:** commit `Cérebro para de escrever quando você interrompe`.

### Task 5: Medição e ajuste com áudio real

**Files:**
- Create: `ferramentas/teste_interromper.py`
- Possibly modify: constantes `Disparo.PROB` / `Disparo.QUADROS` em `ouvido.py`

- [ ] **Step 1:** roteiro que, sem microfone: sintetiza 6 frases com a Piper (voz do "usuário", 16 kHz,
  com ganho de microfone), gera ruídos (cliques de teclado: pulsos de 5 ms a cada 80–150 ms por 3 s;
  ruído branco baixo; rajada de 0,2 s simulando tosse; trecho da própria voz da Morrigan atenuada
  –30 dB simulando vazamento do fone) e passa tudo por `DetectorVoz` + `Disparo` quadro a quadro.
  Imprime: atraso do começo da voz até o disparo (mediana e máximo), disparos falsos por ruído,
  custo médio do detector por quadro, e se `continuar_fala` + Whisper transcrevem a frase inteira.
- [ ] **Step 2:** rodar `uv run python ferramentas/teste_interromper.py`.
  Expected: atraso ≤ 0,5 s em 6/6, 0 disparos com teclado/ruído/vazamento, detector < 1 ms/quadro,
  transcrição com o começo da frase. Se não bater, ajustar `PROB`/`QUADROS` (ledger: Ruling) e repetir.
- [ ] **Step 3:** `uv run pytest -q` passa; commit `Medição da interrupção pela voz`.

### Task 6: Documentação e teste real

**Files:**
- Modify: `README.md`, `GUIA.md` (falar por cima; "para" só cala; com caixa de som desligar
  `interromper_com_voz`; no modo jogo só o atalho cala)

- [ ] **Step 1:** escrever as seções (curtas, no tom atual dos arquivos).
- [ ] **Step 2:** backup de `memoria.json`, `lembretes.json`, `conversa.json` em `.cache/backup/`;
  reiniciar a Morrigan; conferir no `morrigan.log` "pronta" e nenhum erro da vigia.
- [ ] **Step 3:** `uv run pytest -q` + ruff (`uvx ruff@0.9.10 check morrigan ferramentas tests --select F`) limpos;
  commit `Documentação: interromper a Morrigan pela voz`.
