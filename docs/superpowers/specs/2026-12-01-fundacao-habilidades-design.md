# Morrigan 0.4.0 — Etapas E0 (fundação) e E1 (habilidades + segurança)

Data: 2026-12-01 · Estado: aguardando aprovação

## Intenção

A 0.4.0 vai dar presença à Morrigan: personalidade (E2), memória (E3), conversa contínua (E4) e
painel (E5). Tudo isso esbarra no código atual: as regras estão numa função única onde a ordem
decide tudo (`comandos._interpretar`, 68 `return`), o executor tem 41 ramos `if` com 77 frases
fixas misturadas à lógica, e o `app.py` acumula escuta, cérebro, modo jogo e bandeja.

E0 e E1 reorganizam isso **sem mudar o comportamento**, para que as etapas seguintes possam
trocar "como ela fala" e "o que ela lembra" sem mexer em regras e ações.

## Objetivos

- **E0:** acabar com as dependências circulares; separar os testes por assunto; criar uma rede
  de segurança contra regressão (a "foto" de referência) e um teste do laço principal com peças falsas.
- **E1:** cada assunto vira uma **habilidade** em seu próprio arquivo (regras + execução + risco);
  um **roteador** chama as regras na mesma ordem de hoje; uma **camada de segurança** decide,
  para toda ação, se executa direto, pede confirmação ou bloqueia — inclusive para ações que vêm
  do cérebro.

## Não-objetivos (ficam para depois)

- Mudar frases faladas, tom ou personalidade (E2).
- Mudar a memória (E3), a escuta/conversa (E4) ou criar o painel (E5).
- Novas habilidades ou comandos.

## Anti-objetivos (seria fracasso mesmo "funcionando")

- Qualquer frase entendida de forma diferente de hoje (exceto onde este documento diz).
- Ficar mais lenta para abrir (~3,5 s) ou para entender um comando.
- Uma habilidade nova exigir mexer no núcleo.

## Restrições

- Windows, Python 3.13, sem dependências novas.
- Os 306 testes atuais continuam passando (podem mudar de arquivo, não de conteúdo).
- `config.toml`/`config.local.toml` e os arquivos de dados (`lembretes.json`, `memoria.json`) não mudam de formato.
- Commits pequenos, um passo por commit, testes verdes em cada um.

## Abordagens consideradas

| Abordagem | Como | Prós | Contras |
|---|---|---|---|
| **A. Pacote `habilidades/` com registro e regras ordenadas** (escolhida) | cada habilidade declara suas regras com uma prioridade; o roteador junta todas e executa em ordem | ordem explícita e testável; adicionar habilidade = criar um arquivo | migração trabalhosa (27 blocos) |
| B. Só dividir `comandos.py` em seções/arquivos, mantendo uma função | mínimo esforço | não separa execução nem risco; a ordem continua implícita |
| C. Plugins carregados dinamicamente (entry points) | máxima extensibilidade | complexidade sem necessidade agora; atrapalha o empacotamento para amigos |

Escolhida **A**: é a única que separa regra, execução e risco — exatamente o que E2 (persona)
e a segurança precisam. B não resolve o executor; C é exagero para um projeto pessoal.

## Desenho

### E0 — Fundação

1. **Foto de referência (anti-regressão).** Um roteiro gera `tests/dados/referencia_interpretar.json`
   com o resultado de `interpretar()` para ~400 frases: todas as dos testes, as 21 do teste da voz,
   as do GUIA e variações (com/sem "Morrigan", "bom dia, ...", "por favor ...", erros de
   reconhecimento já conhecidos). Um teste compara frase a frase. Gerado **antes** de qualquer mudança.
   A comparação usa os campos do `Comando` de hoje e exige `origem == "regra"` (campo novo da E1).
   O resultado não depende de data/hora (agendar guarda hora e dia falados, não a data calculada).
2. **Dependências circulares.**
   - `morrigan/texto.py`: `normalizar`, `_trecho_original`, `_resto_original`, números por extenso.
     `comandos.py` continua exportando esses nomes (compatibilidade).
   - `morrigan/falas.py`: `hora_falada`, `data_falada`, `duracao_falada`, `DIAS`, `MESES`
     (hoje em `executor.py`, importados por `agenda.py` → ciclo). `executor`/`app` reexportam.
3. **Testes por assunto.** `tests/test_comandos.py` (942 linhas) vira vários arquivos
   (`test_regras.py`, `test_agenda.py`, `test_memoria.py`, `test_cerebro.py`, `test_jogo.py`,
   `test_voz.py`, `test_contas_conversoes.py`, `test_executor.py`) + `conftest.py` com o que é comum.
   Mesmo conteúdo, mesma contagem.
4. **Teste do laço.** `tests/test_integracao.py` monta a `Morrigan` sem carregar modelos (microfone,
   voz e cérebro falsos) e testa `processar()` de ponta a ponta: regra → executor → fala; conversa
   pelo cérebro em fluxo; pedido de confirmação; atalho interrompendo.
5. **Modo jogo sai do `app.py`.** A vigia e a troca de modelo viram `jogo.ControladorJogo`;
   `app.py` só o cria e chama. (Reduz o `app.py` antes da E4 mexer nele.)

### E1 — Habilidades e segurança

**Estrutura**

```
morrigan/
  habilidades/
    __init__.py      # registro: junta as habilidades na ordem
    base.py          # Habilidade, Regra, Contexto
    sistema.py       # encerrar, desligar/reiniciar/bloquear, área de trabalho
    contas.py        # calcular, converter
    tempo.py         # timer, lembrete, agendar, soneca, pomodoro, datas, hora, data
    informacoes.py   # clima, cotação, notícias, resumo do dia
    memoria.py       # memorizar, listar, esquecer
    escrita.py       # ditado, teclas, ler/traduzir/resumir seleção
    morrigan.py      # repetir, voz, diagnóstico, reiniciar, versão, não perturbe, modo jogo
    midia.py         # volume, mudo, música, tocando, Spotify
    janelas.py       # focar, maximizar/minimizar/fechar janela, alternar
    navegacao.py     # pesquisar, YouTube, abrir/fechar programa, pastas, sites
  roteador.py        # preparo da frase + regras em ordem → Comando
  seguranca.py       # política de risco
```

**Peças**

- `Comando` continua igual (mesmos campos), ganhando `origem: str = "regra"` (`"regra"`,
  `"cerebro"` ou `"rotina"`). O valor padrão mantém a igualdade nos testes atuais.
- `Regra(prioridade, funcao)`: `funcao(t, original) -> Comando | None`. Uma habilidade pode ter
  várias regras em pontos diferentes da ordem (ex.: "tempo" tem regras antes e depois da soneca).
- `Etapa` de preparo: passos que **transformam** o texto em vez de decidir — hoje: correção
  "presquisa", cortesias ("por favor", "pode"), e o corte do "bom dia" que acontece **no meio** da
  ordem (prioridade entre "resumo" e "memória"). O roteador executa regras e etapas intercaladas
  pela prioridade, reproduzindo exatamente a sequência atual.
- `Habilidade`: `nome`, `acoes: set[str]`, `regras: list[Regra]`, `executar(cmd, ctx) -> str`.
  Em E1 `executar` ainda devolve a frase pronta (as mesmas 77 frases, só movidas); em E2 passa a
  devolver um evento para a persona.
- `Contexto`: o que as habilidades usam (cfg, apps, agenda, memória, perguntar/confirmar, avisar,
  relógio, llm, e um `nucleo` com o que só o app tem: voz, modo jogo, reiniciar, diagnóstico).
  Substitui o `_sobre_mim` do `app.py` — essas ações viram a habilidade `morrigan`.
- `ACOES` (lista que o cérebro pode escolher) passa a ser montada pelo registro, na mesma ordem de hoje.
- `corrigir_comando_do_cerebro` (hoje em `app.py`) vai para o `roteador.py`: é onde todo
  comando vindo do cérebro passa, marcado com `origem="cerebro"`.
- `executor.Executor` vira um despachante fino: `acao → habilidade.executar`, sempre passando
  antes pela `seguranca`. Rotinas e comandos personalizados continuam no executor.

**Segurança (`seguranca.py`)**

Cada ação tem um nível: `LIVRE`, `CONFIRMAR` ou `BLOQUEADO`, que pode depender da origem.

| Ação | Regra fixa | Vinda do cérebro | Dentro de rotina |
|---|---|---|---|
| desligar, reiniciar | confirmar (como hoje) | confirmar | **bloqueado** (como hoje) |
| fechar programa, fechar janela | livre (como hoje) | **confirmar** *(novo)* | livre |
| digitar, teclas | livre | **confirmar** *(novo)* | livre |
| esquecer tudo, cancelar todos os lembretes | confirmar | confirmar | bloqueado |
| encerrar a Morrigan | livre | **bloqueado** *(novo)* | bloqueado (como hoje) |
| demais | livre | livre | livre |

Ação fora da lista conhecida: bloqueada. O cérebro continua sem qualquer acesso a terminal ou
comando livre — a segurança só controla ações já existentes.

**As três mudanças de comportamento intencionais** (todas só para ações escolhidas pelo
*cérebro*, nunca pelas regras): fechar, digitar e teclas passam a pedir confirmação; o cérebro
não pode mais encerrar a Morrigan. A foto de referência não muda (ela cobre as regras).

### Medição antes/depois

`ferramentas/medir_inicio.py` (abertura) e um novo micro-teste de tempo de `interpretar()` para
as ~400 frases, rodados antes de E0 e depois de E1; aceitável: no máximo 10% mais lento.

### Ordem dos commits

1. Foto de referência + teste. 2. `texto.py`/`falas.py` (fim dos ciclos). 3. Testes por assunto.
4. Teste do laço. 5. `ControladorJogo`. 6. `habilidades/base.py` + `roteador.py` chamando o
`comandos` antigo. 7–17. Uma habilidade por commit, removendo o bloco equivalente do código antigo.
18. `seguranca.py` + testes. 19. Documentação (README: tabela de módulos e "como criar uma habilidade").

## Decidido por você

- Ordem das etapas: E0 → E1 → E2 personalidade → E3 memória → E4 conversa → E5 painel → E6.
- Preservar a arquitetura, não reescrever, commits pequenos, testes a cada etapa.

## Decisões minhas (pode corrigir)

- Abordagem A, nomes e divisão dos arquivos de habilidades acima.
- Tabela de segurança, incluindo as três mudanças para ações vindas do cérebro.
- Limite de 10% de lentidão aceitável no entendimento.

- Nomes `habilidades/informacoes.py` e `habilidades/escrita.py` (evitam confusão com
  `morrigan/info.py` e `morrigan/texto.py`).
- `corrigir_comando_do_cerebro` mora no roteador.

## Deixado para quem implementa

- A divisão exata dos 27 blocos de regras entre as habilidades (guiada pela foto de referência).
- O texto das frases de confirmação novas (provisório; E2 refaz com a persona).
