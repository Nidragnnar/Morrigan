# Primeiros passos Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Na primeira abertura a Morrigan testa o microfone com "Morrigan, que horas são?" e ensina 4 pedidos; dá para repetir por voz e pelo painel.

**Architecture:** Módulo novo `morrigan/primeiros_passos.py` com a classe `PrimeirosPassos(nucleo, pasta)`: decide se precisa (marca + dados de uso), conduz a conversa usando o núcleo (`_falar`, `_ouvir`, `processar`) e grava a marca. `Morrigan.rodar()` chama `_saudar()`, que roda o guia ou diz "Morrigan pronta". Voz (habilidade `morrigan`) e painel (pedido `primeiros_passos`) pedem o guia de novo.

**Tech Stack:** Python 3.13, pytest, painel HTML/JS existente, Inno Setup.

**Spec:** `docs/superpowers/specs/2026-12-04-primeiros-passos-design.md`

## Global Constraints

- Marca: `primeiros_passos.json` = `{"feito": bool, "tentativas": int}`, gravação atômica (`.tmp` + `replace`).
- Dados de uso que impedem o guia: `memoria.json`, `historico.jsonl`, `lembretes.json`, `conversa.json`.
- Não roda com `--reiniciado`. Escuta de teste: 15 s; atalho: espera até 30 s. Desiste depois de 3 aberturas sem ouvir.
- Textos fixos (não passam pela persona). Exemplos: timer de 5 minutos, lembrar de beber água daqui a uma hora, abrir o Chrome, abrir o painel.
- `primeiros_passos.json` no `.gitignore`, fora do pacote e em `[UninstallDelete]`.
- Testes nunca abrem programas, nunca tocam internet, nunca escrevem na pasta real (usar `tmp_path`).

## Review Focus

- Marca corrompida (JSON quebrado, tipo errado): trata como "sem marca" e não quebra a abertura → `test_marca_quebrada_conta_como_nova`.
- Guia pedido pelo painel enquanto ela está ocupada: só roda no laço principal (fila/flag), nunca na thread do painel → `test_painel_so_agenda_o_guia`.
- "Morrigan" sozinho como resposta ao teste: conta como ouvido (o microfone funciona) e não trava → `test_so_o_nome_conta_como_ouvido`.
- Gravação da marca falhando (disco/permissão): guia segue, só registra no log → `test_falha_ao_gravar_nao_quebra`.
- Guia repetido por voz depois de feito: roda inteiro e mantém `feito` → `test_repetir_mantem_feito`.

---

### Task 1: Módulo `primeiros_passos`

**Files:**
- Create: `morrigan/primeiros_passos.py`
- Test: `tests/test_primeiros_passos.py`

**Interfaces:**
- Consumes (do núcleo, já existem): `n.cfg.modo`, `n.cfg.atalho`, `n.cfg.palavras_ativacao`, `n._falar(str)`, `n._ouvir(espera: float) -> str`, `n.mic.limpar()`, `getattr(n.mic, "funcionando", True)`, `n.bipe()`, `n.processar(frase) -> bool`, `n.bandeja` (pode ser None; `.notificar(str)`), `n.acordar` (Event), `n.pedido_atalho` (bool); `remover_ativacao` de `morrigan.texto`/onde já vive; `normalizar`.
- Produces: `ARQUIVO = "primeiros_passos.json"`, `DADOS: tuple[str, ...]`, `class PrimeirosPassos(nucleo, pasta: Path)`, `.precisa() -> bool`, `.rodar() -> None`.

- [ ] **Step 1: Testes que falham** (núcleo falso = `montar_morrigan(Config(), tmp_path, respostas_usuario=[...])` com `m.voz.falas` e `PrimeirosPassos(m, tmp_path)`; `m.processar` de verdade responde "hora")
  - `test_precisa_sem_marca_e_sem_dados` → True.
  - `test_nao_precisa_com_dados_e_grava_marca` (cria `memoria.json`) → False e marca `{"feito": True, ...}`.
  - `test_nao_precisa_depois_de_feito`.
  - `test_marca_quebrada_conta_como_nova` (`"{x"`, `"[]"`, `{"feito": "sim"}`) → True.
  - `test_ouviu_atende_e_ensina`: resposta "Morrigan, que horas são" → falas contêm "Diga: Morrigan, que horas são?", a hora (`processar` foi chamado), "Te ouvi direitinho", "põe um timer de 5 minutos", "Pronto!"; marca `feito` True.
  - `test_so_o_nome_conta_como_ouvido`: resposta "Morrigan" → "Te ouvi direitinho", feito.
  - `test_pular`: "agora não" → fala "me ensina a te usar", feito True, nenhum "timer".
  - `test_silencio_duas_vezes_conta_tentativa`: respostas vazias → fala "Tenta de novo", depois "Não estou te ouvindo"; marca `{"feito": False, "tentativas": 1}`.
  - `test_terceira_tentativa_desiste`: marca com `tentativas: 2` + silêncio → feito True.
  - `test_microfone_mudo_pula_o_teste`: `m.mic.funcionando = False` → fala "Não estou te ouvindo" sem chamar `_ouvir`.
  - `test_modo_atalho_ensina_o_atalho`: `cfg.modo = "atalho"`, `m.pedido_atalho = True` → fala "Aperte CTRL+ALT+M"; exemplos sem "Morrigan,".
  - `test_notifica_os_exemplos`: bandeja falsa guarda textos → 1 notificação com "timer" e "painel", ≤ 250 caracteres.
  - `test_repetir_mantem_feito`, `test_falha_ao_gravar_nao_quebra` (monkeypatch `Path.replace` para OSError).
- [ ] **Step 2:** `.venv/Scripts/python -m pytest tests/test_primeiros_passos.py -q` → FAIL (módulo não existe).
- [ ] **Step 3: Implementar.** Pular: `re.fullmatch(r"(?:pula\w*|agora nao|depois|mais tarde|nao quero|nao precisa|deixa pra (?:la|depois))(?: .*)?", normalizar(t))`. Modo atalho: `n.acordar.clear()`; espera `n.acordar.wait(30)` em até 30 s até `n.pedido_atalho`; zera a flag e escuta. Atalho falado com `cfg.atalho.upper()`.
- [ ] **Step 4:** mesmo comando → PASS.
- [ ] **Step 5: Commit** `Primeiros passos: conversa de boas-vindas que testa o microfone e ensina 4 pedidos`.

### Task 2: Ligações (abertura, voz, painel)

**Files:**
- Modify: `morrigan/app.py` (`__init__`: `self.primeiros = PrimeirosPassos(self, RAIZ)`; `rodar()`: troca a fala "pronta" por `self._saudar()`; laço checa `self.guia_pendente`; `main`: `m.reiniciado = "--reiniciado" in sys.argv`; método `pedir_primeiros_passos()` = flag + `acordar.set()`).
- Modify: `tests/falsos.py` (`m.primeiros = PrimeirosPassos(m, pasta)`, `m.reiniciado = False`, `m.guia_pendente = False`).
- Modify: `morrigan/habilidades/morrigan.py` (regra + ação `primeiros_passos`), `morrigan/comandos.py` (lista de ações), `morrigan/seguranca.py` (`"primeiros_passos": (L, B, B)`).
- Modify: `morrigan/painel/mensagens.py` (`"primeiros_passos": {}`), `morrigan/painel_atendente.py` (`_primeiros_passos` → `self.n.pedir_primeiros_passos()`), `morrigan/painel/web/index.html` (botão `id="d-guia"` "Refazer os primeiros passos" ao lado de "Copiar relatório"), `painel.js` (clique → `pedir('primeiros_passos')`, texto "Ela vai começar a falar." em `#d-copiado`).
- Test: `tests/test_primeiros_passos_ligacoes.py`

**Interfaces:**
- Consumes: `PrimeirosPassos.precisa()`, `.rodar()` (Task 1).
- Produces: `Morrigan._saudar() -> None`, `Morrigan.pedir_primeiros_passos() -> None`, atributos `reiniciado`, `guia_pendente`.

- [ ] **Step 1: Testes que falham**
  - `test_saudar_primeira_vez_roda_o_guia` (pasta vazia) / `test_saudar_com_dados_diz_pronta` / `test_saudar_reiniciado_diz_pronta`.
  - `test_frases_pedem_o_guia`: `interpretar(x).acao == "primeiros_passos"` para "me ensina a te usar", "como eu te uso", "primeiros passos", "o que você sabe fazer"; e "abre o painel" continua `painel`.
  - `test_cerebro_nao_alcanca_o_guia`: risco por origem cérebro = BLOQUEADO.
  - `test_painel_so_agenda_o_guia`: `Atendente(m)` atende `primeiros_passos` → `m.guia_pendente` True, `m.voz.falas` vazio.
  - `test_pedido_primeiros_passos_valido` em mensagens; `test_botao_no_painel` (index.html tem `id="d-guia"`, painel.js tem `pedir('primeiros_passos')`).
- [ ] **Step 2:** `pytest tests/test_primeiros_passos_ligacoes.py -q` → FAIL.
- [ ] **Step 3: Implementar** conforme Files.
- [ ] **Step 4:** PASS + suíte inteira `.venv/Scripts/python -m pytest -q` verde.
- [ ] **Step 5: Commit** `Primeiros passos: na primeira abertura, por voz e pelo painel`.

### Task 3: Arquivo pessoal e documentos

**Files:**
- Modify: `.gitignore` (`primeiros_passos.json`), `ferramentas/morrigan.iss` (`Type: files; Name: "{app}\primeiros_passos.json"` junto do `versao.json`), `LEIA-ME.txt` (COMO USAR: "Na primeira vez ela te guia..."), `GUIA.md` (parte "## Primeiros passos" e item em "Seus dados"), `README.md` (linha do módulo na tabela).
- Test: acrescentar em `tests/test_primeiros_passos_ligacoes.py`.

- [ ] **Step 1: Testes que falham:** `test_marca_e_arquivo_pessoal` (`.gitignore` e `.iss` citam `primeiros_passos.json`); `test_documentos_falam_do_guia` (GUIA tem "## Primeiros passos" e "me ensina a te usar"; LEIA-ME cita "primeira vez"; README cita `primeiros_passos.py`). Adicionar `primeiros_passos.json` à regex de proibidos do `conferir_pacote.py` do scratchpad.
- [ ] **Step 2:** FAIL. **Step 3:** editar. **Step 4:** PASS + suíte + ruff F.
- [ ] **Step 5: Commit** `Primeiros passos: arquivo pessoal e documentação`.
