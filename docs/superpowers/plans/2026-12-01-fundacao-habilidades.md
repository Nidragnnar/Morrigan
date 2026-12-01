# Fundação e Habilidades (E0 + E1) — Plano de Implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reorganizar a Morrigan em habilidades com roteador e camada de segurança, sem mudar como ela entende e executa os pedidos de hoje.

**Architecture:** Uma "foto" de referência fixa o resultado de `interpretar()` para ~400 frases antes de qualquer mudança. Depois, as regras de `comandos._interpretar` migram para `morrigan/habilidades/*.py` como `Regra(prioridade, funcao)` executadas em ordem pelo `roteador.py`; o `Executor` vira despachante que consulta `seguranca.avaliar()` antes de cada ação.

**Tech Stack:** Python 3.13, pytest, Windows. Sem dependências novas.

**Spec:** `docs/superpowers/specs/2026-12-01-fundacao-habilidades-design.md`

## Global Constraints

- Sem dependências novas; Windows; Python 3.13.
- Os 306 testes atuais continuam passando (podem mudar de arquivo, não de conteúdo).
- `config.toml`, `config.local.toml`, `lembretes.json` e `memoria.json` não mudam de formato.
- A foto de referência não muda em nenhum commit (salvo onde uma tarefa diz explicitamente).
- `interpretar()` no máximo 10% mais lento que a medição da Tarefa 1; abertura continua ~3,5 s.
- Comentários curtos em português, mesmo estilo do código atual; commits em português, autor Nidragnnar, sem atribuição ao Claude.
- Testes: `.venv\Scripts\python.exe -m pytest -q` (rodar em `Z:\Morrigan`). Checagem: `uvx ruff@0.9.10 check morrigan ferramentas tests --select F`.

## Review Focus

1. Saudação + comando ("bom dia, abre o Chrome") — o corte do "bom dia" acontece no meio da ordem; regras antes dele veem a frase inteira. → frases na foto (Tarefa 1) e teste no roteador (Tarefa 6).
2. Cérebro devolvendo uma ação que nenhuma habilidade conhece (ou com nome errado) → bloqueada com frase educada, sem exceção. → Tarefa 8.
3. Confirmação respondida com silêncio, ruído ou "não sei" → não executa. → Tarefa 8.
4. Habilidade que lança exceção ao executar → "Não consegui fazer isso." e a Morrigan segue viva. → Tarefa 4.
5. Rotina com "desliga o PC" ou "tchau Morrigan" → bloqueada como hoje. → Tarefa 8 (teste existente `test_rotina_e_comando_personalizado` + novo).

---

### Task 1: Foto de referência e medição inicial

**Files:**
- Create: `ferramentas/gerar_referencia.py`
- Create: `tests/dados/frases_referencia.txt`, `tests/dados/referencia_interpretar.json`
- Create: `tests/test_referencia.py`
- Create: `ferramentas/medir_interpretar.py`

**Interfaces:**
- Produces: `tests/dados/referencia_interpretar.json` = lista de `{"frase": str, "comando": dict | null}`, onde `comando` é `dataclasses.asdict(Comando)` sem o campo `origem`.

- [ ] **Step 1:** Montar `frases_referencia.txt` (uma por linha, ~400): todas as frases literais de `tests/test_comandos.py`, as 21 de `ferramentas/teste_minha_voz.py` (com e sem "Morrigan,"), os exemplos do `GUIA.md`, e variações: prefixo "bom dia, ", "por favor ", "pode ", sufixo " por favor", erros conhecidos ("presquisa", "time de", "E Morrigan", "lembrei que", "conta 17 vezes 20 e 3", "toca X YouTube").
- [ ] **Step 2:** `gerar_referencia.py` lê o txt, roda `remover_ativacao` + `interpretar` e grava o json (ordenado como o txt, `ensure_ascii=False`, indent 1).
- [ ] **Step 3:** `test_referencia.py::test_interpretar_igual_a_referencia` — para cada item, `asdict(interpretar(frase))` sem `origem` == `comando` do json, e se existir `origem` ela é `"regra"`. Mensagem de falha lista as primeiras 10 frases divergentes.
- [ ] **Step 4:** Rodar `pytest tests/test_referencia.py -q` → PASS.
- [ ] **Step 5:** `medir_interpretar.py` imprime ms médio por frase (5 rodadas sobre o txt). Rodar e anotar o número na mensagem do commit; rodar `ferramentas/medir_inicio.py` e anotar o tempo paralelo.
- [ ] **Step 6:** Commit "Foto de referência do entendimento de frases (anti-regressão)".

### Task 2: Fim das dependências circulares

**Files:**
- Create: `morrigan/texto.py`, `morrigan/falas.py`
- Modify: `morrigan/comandos.py`, `morrigan/executor.py`, `morrigan/agenda.py`, `morrigan/conversao.py`, `morrigan/memoria.py`, `morrigan/clima.py`, `morrigan/pc.py`, `morrigan/cerebro.py`

**Interfaces:**
- Produces: `texto.normalizar(texto: str) -> str`, `texto.trecho_original(original: str, trecho_norm: str) -> str`, `texto.resto_original(original: str, resto_norm: str) -> str`, e as tabelas/funções de números por extenso hoje em `comandos.py`/`conversao.py` (mesmos nomes); `falas.hora_falada(datetime) -> str`, `falas.data_falada(datetime) -> str`, `falas.duracao_falada(int) -> str`, `falas.DIAS`, `falas.MESES`.
- `comandos.py` reexporta `normalizar`, `_trecho_original`, `_resto_original`; `executor.py` e `app.py` reexportam `hora_falada`, `data_falada`, `duracao_falada`, `DIAS`, `MESES` (testes usam `app_mod.X`).

- [ ] **Step 1:** Teste `tests/test_dependencias.py::test_sem_import_circular`: para cada módulo de `morrigan/`, importar em processo novo (`subprocess` com `python -c "import morrigan.X"`) e checar código 0; e `test_agenda_nao_importa_executor`: `"executor" not in` imports de `agenda.py` (ler o arquivo).
- [ ] **Step 2:** Rodar → FAIL em `test_agenda_nao_importa_executor`.
- [ ] **Step 3:** Mover as funções para `texto.py`/`falas.py`; trocar os imports internos; remover os imports tardios de `conversao` dentro de `comandos` só se não reintroduzir ciclo (manter tardio se necessário).
- [ ] **Step 4:** Rodar toda a suíte + checagem ruff → PASS, foto inalterada.
- [ ] **Step 5:** Commit "Fim dos ciclos: texto.py e falas.py".

### Task 3: Testes por assunto

**Files:**
- Create: `tests/conftest.py`, `tests/test_regras.py`, `tests/test_agenda.py`, `tests/test_memoria.py`, `tests/test_cerebro.py`, `tests/test_jogo.py`, `tests/test_voz.py`, `tests/test_contas_conversoes.py`, `tests/test_executor.py`
- Delete: `tests/test_comandos.py`

- [ ] **Step 1:** Anotar a contagem atual: `pytest -q --collect-only | tail -1`.
- [ ] **Step 2:** Mover cada teste para o arquivo do assunto, sem alterar o corpo; fixtures/constantes comuns (`APPS`, `PALAVRAS`, `GB`, `_relogio`, `_alimentar_aos_pedacos`) vão para `conftest.py` ou helpers importáveis.
- [ ] **Step 3:** Rodar `--collect-only` → mesma contagem; rodar a suíte → PASS.
- [ ] **Step 4:** Commit "Testes separados por assunto".

### Task 4: Teste do laço principal

**Files:**
- Create: `tests/test_integracao.py`, `tests/falsos.py`

**Interfaces:**
- Produces: `tests/falsos.py` com `VozFalsa` (`falar(texto)`, `falas: list[str]`, `foi_interrompida()`, `pode_falar_de_outra_thread=True`, `parar()`), `CerebroFalso(respostas: list[tuple[Comando|None, str]])` com `pensar`, `pensar_em_fluxo(frase, fatos, ao_falar)` (chama `ao_falar` por frase), `disponivel()->True`, `modelo`; e `montar_morrigan(cfg, apps, voz, cerebro, respostas_usuario: list[str]) -> Morrigan` (via `Morrigan.__new__`, sem carregar modelos).

- [ ] **Step 1:** Testes: `test_comando_por_regra_fala_resultado` ("que horas são" → `voz.falas[-1]` começa com "São"/"É"); `test_conversa_pelo_cerebro_em_fluxo` (cérebro devolve conversa de 2 frases → 2 falas, `ultima_fala` = texto completo); `test_desligar_pede_confirmacao_no_laco` (respostas ["não"] → "Tudo bem, cancelei."); `test_excecao_na_acao_nao_derruba` (executor com ação que lança → fala "Não consegui fazer isso."); `test_atalho_corta_resposta` (`VozFalsa` interrompida na 1ª frase → só 1 fala).
- [ ] **Step 2:** Rodar → PASS (o comportamento já existe; se algum falhar, é defeito real: corrigir no app e registrar no commit).
- [ ] **Step 3:** Commit "Teste do laço principal com peças falsas".

### Task 5: ControladorJogo fora do app.py

**Files:**
- Modify: `morrigan/jogo.py`, `morrigan/app.py`
- Test: `tests/test_jogo.py`

**Interfaces:**
- Produces: `jogo.ControladorJogo(cfg, cerebro, ao_mudar: Callable[[bool, str], None])` com `iniciar()` (thread da vigia; na 1ª volta, se não estiver em jogo, chama `cerebro.aquecer()`), `parar()`, `ligar_manual() -> None`, `desligar_manual() -> None` (pausa 30 min), `ativo: bool`, `motivo: str`.
- `app.py` usa `self.jogo = ControladorJogo(...)`; `_estado`, `_sobre_mim("modo_jogo")`, diagnóstico e `_trava_cerebro` passam a usá-lo. A trava do cérebro continua no app e é passada ao controlador (`trava: threading.Lock`).

- [ ] **Step 1:** Testes com cérebro falso e funções de leitura injetadas (`verificar`, `memoria_placa`, `memoria_total_placa` como parâmetros com padrão = as reais): entra com "placa cheia", não aquece o grande quando já começa em jogo, `desligar_manual` impede reentrar por 30 min (relógio injetado).
- [ ] **Step 2:** Rodar → FAIL (classe não existe).
- [ ] **Step 3:** Mover `_vigiar_jogo`/`_aplicar_jogo` do app para a classe.
- [ ] **Step 4:** Suíte + `test_integracao` → PASS; reiniciar a Morrigan e confirmar no `morrigan.log` "pronta" e, com jogo aberto, "modo jogo ligado".
- [ ] **Step 5:** Commit "Modo jogo em ControladorJogo".

### Task 6: Base das habilidades e roteador

**Files:**
- Create: `morrigan/habilidades/__init__.py`, `morrigan/habilidades/base.py`, `morrigan/roteador.py`
- Modify: `morrigan/comandos.py` (vira fachada), `morrigan/app.py` (usa `roteador.corrigir_comando_do_cerebro`)
- Test: `tests/test_roteador.py`

**Interfaces:**
- `base.Regra(prioridade: int, funcao: Callable[[str, str], Comando | None])` — `funcao(t_normalizado, original)`.
- `base.Etapa(prioridade: int, funcao: Callable[[str], str])` — transforma `t`.
- `base.Habilidade`: `nome: str`, `acoes: tuple[str, ...]`, `regras: tuple[Regra|Etapa, ...]`, `executar(cmd: Comando, ctx: Contexto) -> str`.
- `base.Contexto` (dataclass): `cfg, apps, agenda, memoria, perguntar, confirmar, avisar, relogio, llm, nucleo` (`nucleo` = a `Morrigan`, ou `None` em testes). Sem referência ao `Executor`: habilidade não chama o despachante (evita ciclo); o que for comum a várias vai para funções em `habilidades/base.py`.
- `base.Habilidade.acoes` é `tuple` (não `set`, como no spec) para preservar a ordem do `ACOES`.
- `habilidades.TODAS: list[Habilidade]`; `habilidades.passos_em_ordem() -> list[Regra|Etapa]` (estável por prioridade); `habilidades.por_acao() -> dict[str, Habilidade]`; `habilidades.acoes() -> tuple[str, ...]` (mesma ordem do `ACOES` atual).
- `roteador.interpretar(texto: str) -> Comando | None` (preparo + passos + reacentuação final, igual ao `comandos.interpretar` de hoje); `roteador.corrigir_comando_do_cerebro(cmd, resposta, frase)`.
- Nesta tarefa existe uma habilidade provisória `legado` com uma única `Regra(prioridade=1000, funcao=comandos._interpretar_legado)` — o `_interpretar` atual renomeado.
- `Comando` ganha `origem: str = "regra"`.

- [ ] **Step 1:** Testes: `test_ordem_por_prioridade` (habilidades falsas com regras 20/10 → 10 decide primeiro), `test_etapa_transforma_para_as_seguintes` (etapa em 65 corta prefixo; regra em 60 vê o original, regra em 70 vê o cortado), `test_acoes_mesma_ordem` (`habilidades.acoes() == ACOES_DE_HOJE`, lista copiada do `comandos.ACOES` atual).
- [ ] **Step 2:** Rodar → FAIL.
- [ ] **Step 3:** Implementar base, registro, roteador; `comandos.interpretar` passa a delegar ao roteador.
- [ ] **Step 4:** Suíte + foto → PASS; `medir_interpretar.py` dentro do limite de 10%.
- [ ] **Step 5:** Commit "Base das habilidades e roteador (regras antigas como habilidade legado)".

### Task 7: Migrar as regras para as habilidades (um commit por linha da tabela)

**Files:** `morrigan/habilidades/<arquivo>.py` (criar), `morrigan/comandos.py` (remover o bloco migrado do `_interpretar_legado`), `morrigan/executor.py` (mover os ramos `if a == ...` das ações da habilidade para `Habilidade.executar`, frases idênticas). Teste: `tests/test_regras.py` (já existente) + foto.

Prioridades (seguem a ordem atual de `_interpretar`; o legado fica em 1000 até esvaziar):

| Prioridade | Bloco atual (comandos.py) | Habilidade / arquivo | Ações |
|---|---|---|---|
| 0, 1, 2 | `presquis`, cortesias, `por favor` final (etapas) | roteador (preparo) | — |
| 10 | encerrar a Morrigan | `sistema.py` | encerrar |
| 20, 30 | contas, conversões | `contas.py` | calcular, converter |
| 40 | pomodoro | `tempo.py` | pomodoro |
| 50, 60 | cotações/notícias, resumo do dia | `informacoes.py` | cotacao, noticias, resumo |
| 65 | corte do "bom dia" (etapa) | `informacoes.py` | — |
| 70 | memória | `memoria.py` | memorizar, memoria_listar, memoria_esquecer |
| 80–120 | cancelar/restante/listar/relativo, soneca, agendar, timer, datas | `tempo.py` | lembrete, timer, soneca, agendar, datas, timer_cancelar, timer_restante, lembretes_listar |
| 130 | não me perturbe | `morrigan.py` | nao_perturbe |
| 140 | ditado | `escrita.py` | digitar |
| 150, 151 | print; clima | `sistema.py`; `informacoes.py` | print; clima |
| 160, 170 | seleção; teclas | `escrita.py` | ler_selecao, traduzir, resumir, tecla |
| 180 | repetir, voz, modo jogo, versão, diagnóstico, reiniciar | `morrigan.py` | repetir, voz_ajuste, modo_jogo, versao, diagnostico, reiniciar_morrigan |
| 190 | desligar/reiniciar/bloquear/cancelar | `sistema.py` | desligar, reiniciar, bloquear, cancelar_desligar |
| 200, 210 | volume/som; mídia | `midia.py` | volume_*, mudo, som, midia_* |
| 220 | hora/data | `tempo.py` | hora, data |
| 230 | área de trabalho | `sistema.py` | area_de_trabalho |
| 240 | janelas | `janelas.py` | janela, alternar_janela, focar |
| 250 | tocando, Spotify | `midia.py` | tocando, spotify |
| 260, 270 | YouTube/pesquisa; abrir/pasta/fechar | `navegacao.py` | youtube, pesquisar, abrir, pasta, fechar |

Ficam fora das habilidades: `conversa` (resposta do cérebro, tratada no `app.py` como hoje) e as rotinas/comandos personalizados (no executor). `habilidades.acoes()` + `"conversa"` deve igualar o `ACOES` de hoje — o `test_acoes_mesma_ordem` da Tarefa 6 confere isso a cada commit desta tarefa.

As ações de `_sobre_mim` (`app.py`) vão para `morrigan.py`, usando `ctx.nucleo` (voz, `ultima_fala`, `jogo`, `diagnostico()`, `reiniciar()`, `silencio_ate`).

Para cada linha (na ordem da tabela, de cima para baixo):
- [ ] **Step 1:** Criar/estender o arquivo da habilidade com as `Regra`s (mesmas expressões, mesmos retornos) e o `executar` com os ramos movidos.
- [ ] **Step 2:** Remover o bloco correspondente do legado e os ramos do executor.
- [ ] **Step 3:** Suíte + foto + `test_integracao` → PASS.
- [ ] **Step 4:** Commit "Habilidade <nome>: <ações>".

Ao fim: `_interpretar_legado` vazio é removido junto com a habilidade `legado`; `Executor.executar` = `seguranca` + `por_acao()[cmd.acao].executar(cmd, ctx)` (+ rotinas/comandos personalizados como hoje). Rodar `medir_interpretar.py` e `medir_inicio.py` (limites globais).

### Task 8: Camada de segurança

**Files:**
- Create: `morrigan/seguranca.py`
- Modify: `morrigan/executor.py`, `morrigan/habilidades/sistema.py` (tira a confirmação própria do desligar, agora vem da segurança), `morrigan/roteador.py` (marca `origem="cerebro"`), `morrigan/executor.py::personalizado` (marca `origem="rotina"`)
- Test: `tests/test_seguranca.py`

**Interfaces:**
- `seguranca.Risco` (Enum): `LIVRE`, `CONFIRMAR`, `BLOQUEADO`.
- `seguranca.avaliar(cmd: Comando, conhecidas: set[str]) -> Risco` — tabela do spec (seção Segurança), com `BLOQUEADO` para ação fora de `conhecidas`.
- `seguranca.pergunta(cmd: Comando) -> str` — desligar/reiniciar: exatamente "Quer mesmo desligar o computador?" / "Quer mesmo reiniciar o computador?"; demais: provisório ("Quer mesmo que eu feche {alvo}?", "Quer que eu digite isso?", "Quer que eu aperte {alvo}?", "Quer que eu esqueça tudo o que sei sobre você?", "Quer cancelar todos os lembretes?").
- Respostas: recusa de confirmação → mesmas frases de hoje onde já existem ("Tudo bem, cancelei.", "Tudo bem, não apaguei nada."); bloqueado → "Isso eu não faço por aqui."

- [ ] **Step 1:** Testes: uma linha de `test_tabela_de_risco` por célula da tabela do spec (ação × origem → Risco); `test_acao_desconhecida_bloqueada` (`Comando("formatar_disco", origem="cerebro")`); `test_confirmacao_vazia_nao_executa` (perguntar → "" → ação não chamada); `test_rotina_nao_desliga` e `test_rotina_nao_encerra`; `test_cerebro_fecha_pede_confirmacao` (origem cerebro + "não" → programa não fechado); `test_regra_fecha_direto` (origem regra → fecha sem perguntar, como hoje).
- [ ] **Step 2:** Rodar → FAIL.
- [ ] **Step 3:** Implementar e ligar no `Executor.executar`; os testes antigos de desligar/esquecer tudo continuam passando sem mudança.
- [ ] **Step 4:** Suíte + foto + integração → PASS.
- [ ] **Step 5:** Commit "Segurança: risco por ação e origem; cérebro confirma ações sensíveis".

### Task 9: Documentação e medição final

**Files:** `README.md` (tabela de módulos: `roteador.py`, `seguranca.py`, `habilidades/`; seção "Como criar uma habilidade" com um exemplo de ~15 linhas), `GUIA.md` (uma linha: ações vindas da conversa que fecham/digitam pedem confirmação).

- [ ] **Step 1:** Atualizar os dois arquivos.
- [ ] **Step 2:** Rodar `medir_interpretar.py` e `medir_inicio.py`; suíte completa; checagem ruff; reiniciar a Morrigan e conferir "pronta" no log.
- [ ] **Step 3:** Commit "Documentação da arquitetura de habilidades" com os números antes/depois na mensagem.
