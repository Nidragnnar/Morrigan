# Morrigan 0.4.0 — Etapa E2 (personalidade)

Data: 2026-12-01 · Estado: aguardando aprovação

## Intenção

A Morrigan deve deixar de soar como ferramenta e passar a ter presença de companhia: inspirada
na Morrigan de Dragon Age, mas original — inteligente, elegante, sarcasmo sutil, leal, adaptável.
Hoje a conversa usa um prompt sem personalidade ("assistente de voz do PC") e os ~75 comandos
respondem frases neutras fixas ("Abrindo Chrome.", "Pode deixar, vou lembrar.").

## Decidido por você

- A personalidade aparece **na conversa e nos comandos**.
- Intensidade **discreta**: a maioria das respostas é curta e seca; de vez em quando, um
  comentário com ironia leve. Exemplos de referência:
  - "abre o Chrome" → quase sempre "Chrome aberto."; às vezes "Chrome. Tente não se perder em quarenta abas."
  - "que horas são?" pela 3ª vez em 10 min → "23 e 10. O tempo continua passando, eu conferi."
  - lembrete → "Amanhã às 9. A conta não vai se pagar sozinha, mas eu te lembro."
  - não entendeu → "Essa me escapou. Repete?"
- O jeito dela descrito na conversa (aprovado como está):
  - **Variedade sem bordão:** cada resposta tem algumas versões; não repete a mesma seguida
    nem o mesmo comentário no mesmo dia.
  - **Dose:** pedidos muito frequentes (hora, volume, pausar música) quase nunca levam
    comentário; pedidos raros (lembrete, pesquisa, abrir programa) levam ~1 vez em 4.
  - **Adaptação:** hora do dia (madrugada: mais breve; "Ainda acordado?" no máximo uma vez por
    noite); repetição (comenta uma vez, depois para); seu nome às vezes, não sempre.
    Humor/estado de espírito fica para depois (depende de E3/E4).
  - **Sempre direta, sem gracinha:** alarmes e lembretes na hora em que tocam, confirmações de
    risco, erros dela, pedido repetido que falhou.
  - **Conversa:** descrição curta do jeito dela + 2–3 exemplos; versão ainda menor para o modelo
    leve do modo jogo; medidos com perguntas fixas (soa como ela? ficou mais lenta?).
  - **Amigos:** `personalidade = "sobria" | "discreta" | "afiada"` no config; padrão discreta.
  - Fala de si no feminino; não finge ser humana.
- Caminho **A**: arquivo de falas separado do código + peça "persona".

## Objetivos

- Toda fala de comando passa pela persona, que escolhe a frase conforme intensidade, hora,
  repetição e histórico recente.
- As falas ficam num arquivo de texto editável (`morrigan/falas.toml`), sem mexer em código.
- A conversa pelo cérebro tem o mesmo jeito, nos dois modelos.

## Não-objetivos

- Mudar o que ela entende ou faz (regras, ações, segurança ficam iguais).
- Humor/emoção do usuário, memória de longo prazo (E3), escuta contínua (E4), painel (E5).
- Variar as **perguntas** que ela faz ("O que você quer procurar no YouTube?", confirmações de
  segurança): ficam como hoje, diretas.
- Arquivo de falas pessoal por cima do padrão (`falas.local.toml`): fica para depois.

## Anti-objetivos (fracasso mesmo "funcionando")

- Bordão: a mesma piada voltando várias vezes no mesmo dia.
- Gracinha na hora errada (alarme, erro, desligar).
- Respostas longas: comando continua curto (uma frase; com comentário, no máximo duas curtas).
- Ficar mais lenta: escolher a fala < 1 ms; abrir o arquivo de falas < 20 ms; primeira frase da
  conversa no máximo ~10% mais tarde que hoje.
- Modelo leve virando grosseiro ou quebrando o JSON por causa do prompt novo.

## Restrições

- Windows, Python 3.13, sem dependências novas (`tomllib` já é da biblioteca padrão).
- Os testes atuais continuam válidos: na intensidade **sóbria** as frases são **exatamente** as de
  hoje. A suíte roda em sóbria (fixado num `conftest.py`); a persona tem testes próprios.
- Formato de `config.toml`/`config.local.toml` só ganha uma chave; dados (`lembretes.json`,
  `memoria.json`) não mudam.

## Abordagens consideradas

| Abordagem | Prós | Contras |
|---|---|---|
| **A. Eventos + persona + `falas.toml`** (escolhida) | tom ajustável editando texto; dose e anti-repetição num lugar; sóbria = frases de hoje | converter ~75 respostas em eventos |
| B. Listas de variações dentro de cada habilidade | rápido | texto espalhado em 10 arquivos; dose/anti-repetição/intensidade duplicadas |
| C. Frase de hoje + comentário genérico sorteado no fim | barato | comentário não combina com o que aconteceu; vira bordão |

C fere o anti-objetivo principal; B torna o tom difícil de afinar. Reescrever cada resposta com o
cérebro foi descartado antes (+1–2 s por comando).

## Desenho

### Evento

As habilidades deixam de devolver texto e devolvem um `Evento`:

```
Evento(chave: str, padrao: str, dados: dict = {}, direto: bool = False)
```

- `chave`: o que aconteceu ("abrir.app", "volume.definido", "lembrete.agendado"...).
- `padrao`: **a frase de hoje, exatamente** — é a fala da intensidade sóbria e a reserva se o
  arquivo de falas não tiver a chave ou estiver quebrado.
- `dados`: valores para os moldes (`{"nome": "Chrome"}`, `{"valor": 30}`...).
- `direto`: nunca recebe comentário (erros, avisos de alarme, resultados de confirmação).
- Respostas que não são frase da Morrigan, e sim conteúdo (texto selecionado lido, resultado de
  tradução/resumo, resumo do dia, clima, notícias, conta), continuam texto: a persona só pode
  **prefixar** um comentário curto quando o evento permitir, nunca alterar o conteúdo.
- Resposta vazia (ações silenciosas: mudo, teclas, mídia) continua vazia.

O executor passa o `Evento` à persona, que devolve a frase. `Executor.executar` continua
devolvendo `str` (app e testes não mudam de contrato).

### Persona (`morrigan/persona.py`)

`Persona(cfg, relogio, aleatorio)` com `falar(evento) -> str`:

1. Sóbria, ou chave ausente no arquivo → `padrao` formatado.
2. Discreta/afiada: escolhe entre as **bases** da chave (respostas curtas) e, conforme a dose,
   às vezes um **comentário** (variante com ironia).
3. Regras, nesta ordem:
   - `direto` → só base, sem comentário.
   - Madrugada (0h–5h): sem comentários; uma vez por noite pode usar a variante `madrugada`
     se a chave tiver.
   - Repetição: mesma chave ≥ 3 vezes em 10 min → uma vez a variante `repetida` (se houver);
     depois só base, até a sequência parar.
   - Dose da chave: `nunca` (0), `rara` (~1 em 10), `normal` (~1 em 4). Afiada dobra a chance.
   - Não repetir: nunca a mesma frase final duas vezes seguidas; um comentário não volta no mesmo
     dia (histórico na memória do processo; reiniciar zera — aceitável).
   - Nome (`{nome_usuario}`, da memória): só em variantes que o usam, no máximo 1 a cada 5 falas.
4. `aleatorio` injetável (`random.Random`) para testes determinísticos.

### Arquivo `morrigan/falas.toml`

Versionado e incluído no pacote dos amigos. Formato:

```toml
[abrir.app]
dose = "normal"
base = ["Abrindo {nome}.", "{nome} aberto."]
comentario = ["{nome}. Tente não se perder em quarenta abas."]   # discreta
afiada = ["{nome} de novo? Suas abas já pedem socorro."]          # só na afiada
repetida = ["{nome} outra vez. Já está ficando íntimo."]
```

- Molde com dado ausente → aquela variante é descartada (não fala "{nome}" em voz alta).
- Arquivo inválido → log de aviso e todas as falas viram `padrao` (ela nunca fica muda).
- Um teste confere que todo molde do arquivo usa só dados que o evento daquela chave fornece.

### Falas fora das habilidades

Passam pela persona também: "Morrigan pronta" / "Oi, {nome}", "Não entendi, e o Ollama não está
rodando", e os avisos da agenda ("Lembrete: ...", "O timer ... terminou", "Alarme!") — estes
últimos como `direto`.

### Conversa (cérebro)

- `SISTEMA` ganha um parágrafo de personalidade (por intensidade) com 2–3 exemplos curtos; continua
  curto (o modelo relê tudo a cada pergunta). Sóbria = prompt de hoje.
- `SISTEMA_SO_CONVERSA` (modelo leve) ganha 1–2 linhas, sem exemplos longos.
- `ferramentas/teste_cerebro.py` ganha um modo "personalidade": ~12 perguntas fixas (conversa
  fiada, pergunta factual, pedido de ajuda, pergunta sobre ela, provocação), mede tempo até a 1ª
  frase e total, e grava as respostas num relatório para você ouvir/ler. Roda nos dois modelos,
  antes e depois.

### Testes

- `conftest.py` fixa `personalidade = "sobria"` para a suíte existente (frases exatas de hoje).
- `tests/test_persona.py`: sóbria = padrão; dose (com aleatório fixo, ~N comentários em 1000);
  direto nunca comenta; madrugada; repetição; sem repetir seguida; comentário não volta no dia;
  molde com dado faltando; arquivo quebrado; nome no máximo 1 em 5.
- `tests/test_falas_arquivo.py`: toda chave usada pelas habilidades existe no arquivo (ou é
  marcada como só-padrão); moldes só usam dados existentes; nenhuma fala passa de ~120 caracteres.

## Medição antes/depois

- Conversa: tempo até a 1ª frase e total, nos dois modelos (`teste_cerebro.py`).
- Comandos: `medir_interpretar.py` não muda; tempo de `falar()` medido num micro-teste.
- Abertura: `medir_inicio.py`.

## Decisões minhas (pode corrigir)

- Nome do arquivo e formato (`morrigan/falas.toml`, seções por chave).
- Valores da dose (nunca / ~1 em 10 / ~1 em 4; afiada dobra) e janela de repetição (3 em 10 min).
- Histórico só na memória do processo.
- Perguntas e confirmações ficam como hoje.
- Habilidades devolvem `Evento`; o executor converte em texto. Onde um teste chama a habilidade
  direto e compara com texto, o teste passa a comparar `.padrao` (ou o executor em sóbria).
- O `conftest.py` força `sobria` no próprio `Config` (os testes criam `Config()` direto).
- O histórico da persona só conta o que é de fato falado (passos de rotina não contam).
- Avisos da agenda passam pela persona no app (`_dar_avisos`), não dentro da `Agenda`
  (os testes da agenda seguem com as frases exatas; sem disputa com a thread da agenda).
- "Essa me escapou. Repete?" entra como exemplo no prompt do cérebro (é ele quem pede para
  repetir hoje); a fala fixa "o Ollama não está rodando" mantém a informação.
- "Ainda acordado?" no máximo uma vez por noite no total; na afiada, `comentario` e `afiada`
  se somam; dose `nunca` continua 0 em qualquer intensidade.

## Deixado para quem implementa

- A lista exata de chaves de evento e o texto das falas (escritas no tom discreto descrito acima;
  você revisa ouvindo).
- Quais conteúdos aceitam comentário prefixado.
