# Cérebro médio Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Com a placa cheia (sem jogo), a Morrigan usa o cérebro médio (qwen3:4b) com ações; com jogo de verdade, o leve; o instalador baixa o médio junto com o grande.

**Architecture:** `ModoJogo` continua binário (entra/sai com histerese). O `ControladorJogo` escolhe o "regime" dentro do modo jogo pelo motivo: motivo "placa cheia…" = regime placa (médio), qualquer outro (jogo aberto, tela cheia, pedido) = regime jogo (leve). `Cerebro.modo_jogo` ganha o médio e o regime. O instalador ganha `Modelos-Para-Baixar`.

**Tech Stack:** Python 3.12, pytest, PowerShell 5.1, Inno Setup.

**Spec:** `docs/superpowers/specs/2026-12-04-cerebro-medio-design.md`

## Global Constraints

- Config nova: `[cerebro] modelo_medio = "qwen3:4b"`; só vale se for diferente do `modelo` e estiver instalado.
- Sem médio (não instalado ou igual ao grande): comportamento idêntico ao de hoje.
- Depois de instalada, a Morrigan não baixa nada.
- Instalador: "8 GB ou mais" baixa `qwen3:8b` e `qwen3:4b`; por cima, modelo 8b sem o 4b baixa o 4b. Texto: "mais esperto (5 GB + 2,5 GB de reserva)".
- Comentários curtos em português; testes nunca abrem programas nem tocam a internet.

## Review Focus

- Tela cheia que liga e desliga (vídeo): não pode trocar de cérebro a cada 15 s (volta do leve ao médio só depois de 2 checagens seguidas sem jogo).
- "Vou jogar" com a placa cheia: vai para o leve; "acabei de jogar": volta ao grande e pausa 30 min, como hoje.
- Ollama fora do ar na troca (`instalados()` vazio): cai no caminho de hoje, sem erro.
- O próprio médio transbordando para a RAM: continua no médio (não entra em laço de trocas).
- Falha ao baixar o médio no instalador: só avisa, a instalação segue.

---

### Task 1: Cérebro sabe usar o médio

**Files:**
- Modify: `morrigan/config.py` (campo `ollama_modelo_medio: str = "qwen3:4b"` perto da linha 40; carga em `[cerebro] modelo_medio` perto da linha 200)
- Modify: `config.toml` (`[cerebro]`: linha `modelo_medio = "qwen3:4b"` com comentário curto)
- Modify: `morrigan/cerebro.py` (`modo_jogo`)
- Test: `tests/test_jogo.py`

**Interfaces:**
- Produces: `Cerebro.modo_jogo(ligar: bool, modelo_leve: str = "", modelo_medio: str = "", jogo: bool = True) -> str` (devolve o modelo + " (só processador)" quando for o caso); `Cerebro.medio_disponivel(modelo_medio: str) -> bool`.

- [ ] **Step 1: Testes que falham** em `tests/test_jogo.py`:
  - `test_config_modelo_medio`: `Config().ollama_modelo_medio == "qwen3:4b"`; `carregar` de um toml em tmp_path com `[cerebro] modelo_medio = "qwen3:1.7b"` dá `"qwen3:1.7b"`.
  - `test_cerebro_placa_cheia_usa_o_medio_com_acoes`: instalados 8b/4b/1.7b; `modo_jogo(True, "qwen3:1.7b", "qwen3:4b", jogo=False) == "qwen3:4b"`; `_pedido` com `model == "qwen3:4b"`, `"num_gpu" not in options`, enum de ações tem mais que `["conversa"]`; descarregou o 8b.
  - `test_cerebro_jogo_sem_leve_usa_o_medio_no_processador`: instalados 8b/4b; `modo_jogo(True, "qwen3:1.7b", "qwen3:4b", jogo=True) == "qwen3:4b (só processador)"`, `num_gpu == 0`.
  - `test_cerebro_placa_para_jogo_descarrega_o_medio`: do médio (placa) para jogo com leve instalado → `"qwen3:1.7b"`, `tirados[-1] == "qwen3:4b"`; mesma troca repetida não descarrega de novo.
  - `test_cerebro_sem_medio_fica_como_hoje` (parametrizado): médio não instalado, médio `""` e médio igual ao grande → `jogo=False` dá o mesmo que `jogo=True` hoje (leve; ou grande só processador sem leve).
- [ ] **Step 2:** `.venv/Scripts/python -m pytest -q tests/test_jogo.py` → os novos falham (TypeError/AttributeError), os antigos passam.
- [ ] **Step 3:** Implementar. Escolha: regime placa + médio ok → médio na placa, com ações, `manter "30m"`; regime jogo → leve (só conversa) se instalado, senão médio só processador se disponível, senão grande só processador; desligar como hoje. Descarrega o modelo atual quando o novo modelo ou o lugar (placa/processador) muda; ao ligar a partir do grande, descarrega o grande como hoje. `instalados()` uma vez por troca.
- [ ] **Step 4:** mesmo comando → tudo passa.
- [ ] **Step 5:** commit "Cérebro médio: o cérebro sabe usar o médio na placa cheia".

### Task 2: Controlador escolhe o regime e o diagnóstico explica

**Files:**
- Modify: `morrigan/jogo.py` (`ControladorJogo.aplicar`, `passo`, `ligar_manual`, nova `explicar`)
- Modify: `morrigan/app.py` (`diagnostico`, linha ~224)
- Modify: `tests/falsos.py` (`modo_jogo` aceita os novos parâmetros)
- Test: `tests/test_jogo.py`

**Interfaces:**
- Consumes: `Cerebro.modo_jogo(ligar, leve, medio, jogo)` da Task 1.
- Produces: `ControladorJogo.aplicar(ligar: bool, motivo: str = "", jogo: bool = True) -> str`; `ControladorJogo.explicar() -> str`; constante `CONFIRMAR_FIM_DO_JOGO = 2`.

- [ ] **Step 1: Testes que falham** (o `_CerebroDoJogo` de teste passa a guardar `(ligar, jogo)` em `trocas`):
  - `test_controlador_placa_cheia_usa_regime_placa`: sinal "placa cheia (1.3 GB…)" → `trocas == [(True, False)]`, `not ctrl.jogando`.
  - `test_controlador_jogo_durante_placa_cheia_troca_na_hora`: placa cheia, depois "jogo aberto: javaw" → `trocas[-1] == (True, True)`, `ctrl.jogando`, `ctrl.motivo == "jogo aberto: javaw"`.
  - `test_controlador_fim_do_jogo_volta_ao_medio_depois_de_2_checagens`: jogo → sinal "" com placa sem espaço: 1ª checagem sem troca, 2ª → `(True, False)`, `ctrl.motivo.startswith("placa cheia")`, ainda `ctrl.ativo`.
  - `test_controlador_tela_cheia_piscando_nao_troca`: alternar "app em tela cheia"/"" 6 vezes a partir do regime jogo → nenhuma troca nova.
  - `test_controlador_pedido_e_regime_jogo`: com placa cheia ativa, `ligar_manual()` → `trocas[-1] == (True, True)`, motivo "pedido".
  - `test_explicar` (parametrizado com o cérebro falso em cada modelo): fora do modo jogo → contém "grande"; médio/placa → contém "médio" e "placa de vídeo está cheia"; leve/jogo → contém "leve" e o motivo.
- [ ] **Step 2:** `.venv/Scripts/python -m pytest -q tests/test_jogo.py` → os novos falham.
- [ ] **Step 3:** Implementar. No `passo`: `jogo_agora = bool(motivo) and not motivo.startswith("placa cheia")`; "entrar" → `aplicar(True, motivo, jogo_agora)`; ativo e regime placa e `jogo_agora` → `modo.motivo = motivo`, aplicar regime jogo; ativo, regime jogo (não forçado) e sem `jogo_agora` por `CONFIRMAR_FIM_DO_JOGO` checagens seguidas → `modo.motivo = "placa cheia (depois do jogo)"`, aplicar regime placa. Ao entrar no regime placa com o médio, aquece em fundo se `pode_aquecer()`. `explicar()` monta a frase pelo `cerebro.modelo` comparado aos nomes do config ("Cérebro em uso: médio (qwen3:4b), porque a placa de vídeo está cheia." / "…leve (…), porque você está jogando (motivo)." / "…grande (…) só no processador, porque…" / "Cérebro em uso: grande (…).").
- [ ] **Step 4:** Diagnóstico: trocar a frase "Modo jogo ligado (…)" de `app.diagnostico` por `self.jogo.explicar()` quando há `jogo`. Teste em `tests/test_jogo.py`: `test_diagnostico_diz_o_cerebro` com `tests/falsos` montando a Morrigan falsa, modo jogo placa → texto contém "médio".
- [ ] **Step 5:** suíte inteira `.venv/Scripts/python -m pytest -q` → tudo passa.
- [ ] **Step 6:** commit "Cérebro médio: placa cheia usa o médio, jogo usa o leve".

### Task 3: Instalador baixa o médio e documentação

**Files:**
- Modify: `ferramentas/instalar_funcoes.ps1` (nova `Modelos-Para-Baixar`)
- Modify: `ferramentas/instalar.ps1` (Passo 7 e o texto da opção 1)
- Modify: `ferramentas/morrigan.iss` (texto da opção 1 da PaginaPlaca)
- Modify: `docs/GUIA.md` (modo jogo), `README.md` (linha do modo jogo, se houver), `config.toml` comentário do `[jogo]`
- Test: `tests/test_instalador_exe.py`

**Interfaces:**
- Produces: `Modelos-Para-Baixar([string] $modelo) -> string[]` (`qwen3:8b` → `qwen3:8b`, `qwen3:4b`; qualquer outro → só ele).

- [ ] **Step 1: Testes que falham:**
  - `test_modelos_para_baixar`: `_ps` com 8b → `["qwen3:8b", "qwen3:4b"]`; 4b → `["qwen3:4b"]`; 1.7b → `["qwen3:1.7b"]`.
  - `test_passo_7_baixa_a_reserva_sem_falhar`: o texto do `instalar.ps1` usa `Modelos-Para-Baixar` e a reserva que falha só avisa (sem `Falha` para ela).
  - `test_opcao_8gb_fala_da_reserva`: `instalar.ps1` e `morrigan.iss` contêm "5 GB + 2,5 GB de reserva".
- [ ] **Step 2:** `.venv/Scripts/python -m pytest -q tests/test_instalador_exe.py` → os três falham.
- [ ] **Step 3:** Implementar: no Passo 7, para cada modelo da lista que não está no `ollama list`, `ollama pull`; o principal que falha chama `Falha` como hoje; a reserva que falha só escreve um aviso. Atualizar os textos e a documentação (GUIA: com a placa cheia ela usa o médio, que ainda faz ações; no jogo, o leve).
- [ ] **Step 4:** suíte inteira → tudo passa; ruff `--select F` limpo.
- [ ] **Step 5:** commit "Cérebro médio: instalador baixa a reserva e documentação".
