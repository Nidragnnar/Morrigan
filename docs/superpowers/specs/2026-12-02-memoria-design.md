# Morrigan 0.4.0 — Etapa E3 (memória)

Data: 2026-12-02 · Estado: aguardando aprovação

## Intenção

Como companhia, a Morrigan precisa lembrar de você de um jeito útil: o que você prefere, seus
projetos, pessoas, rotina — e trazer isso na hora certa, sem ficar lenta nem guardar o que você
não quer. Hoje a memória é uma lista de até 40 frases que só cresce quando você manda
("lembra que..."), vai inteira para o cérebro em toda pergunta, não tem assuntos, não se corrige,
e a conversa recente (3 trocas, só na memória do programa) se perde se ela reinicia.

## Decidido por você

- **Ela pergunta antes de guardar.** Quando percebe algo que vale lembrar na conversa, pergunta
  ("Quer que eu guarde que você está fazendo um jogo em Godot?") e só guarda com o seu "sim".
  "Lembra que..." continua guardando direto, como hoje.
- O jeito de lembrar (aprovado como está):
  - **Moderação:** no máximo uma sugestão por conversa; nunca repete uma sugestão recusada; nunca
    oferece guardar coisa sensível (senha, documento, dinheiro, saúde).
  - **Assuntos:** cada lembrança tem um assunto — você, preferências, projetos, pessoas, rotina.
  - **Corrigir:** "na verdade é chá, não café" troca a lembrança, não duplica.
  - **Consultar:** "o que você sabe sobre o meu projeto?" responde só aquele assunto; "o que você
    sabe sobre mim?" resume, sem ler a lista inteira.
  - **Muitas lembranças sem ficar lenta:** limite sobe para algumas centenas; o cérebro recebe só
    as que têm a ver com a pergunta, mais o essencial (seu nome).
  - **Contexto recente:** a conversa sobrevive a um reinício; depois de ~30 min sem falar, começa
    do zero.
  - **Controle:** "esquece o que eu acabei de falar" apaga a última lembrança; "não guarda nada
    por hoje" desliga as sugestões até amanhã; tudo fica só no PC, em `memoria.json` legível.
  - **Fora desta etapa:** lembrar conversas antigas inteiras ("ontem a gente falou de...") e humor
    — decididos junto com a E4.
- **Caminho A:** busca por palavras (sem download, sem placa de vídeo); sugestão no mesmo JSON da
  resposta do cérebro; o modelo leve do modo jogo não sugere.

## Objetivos

- Lembranças com assunto, corrigíveis, consultáveis por assunto, com controle e privacidade.
- Sugestão de lembrança vinda da própria resposta do cérebro, confirmada por você.
- Só as lembranças relevantes vão para o cérebro (prompt curto mesmo com centenas guardadas).
- Contexto recente persistente com expiração.

## Não-objetivos

- Histórico de conversas antigas, resumos de dias, humor (E4).
- Busca por significado/sinônimos (caminho B; pode vir depois sem refazer nada).
- Sincronizar, exportar ou mandar a memória para qualquer lugar fora do PC.
- Mudar a personalidade, as regras existentes (salvo as frases novas listadas abaixo) ou a escuta.

## Anti-objetivos (fracasso mesmo "funcionando")

- Ela ficar perguntando "quer que eu guarde?" toda hora.
- Guardar algo sem o seu "sim" (exceto "lembra que..." dito por você).
- Oferecer guardar senha, documento, dados bancários ou saúde.
- Ficar mais lenta para responder: escolher lembranças < 5 ms com 300 guardadas; 1ª frase da
  conversa no máximo ~10% mais tarde que hoje.
- Perder lembranças que você já tem ao atualizar (o `memoria.json` atual tem que ser lido).
- "Na verdade..." em conversa normal virar correção de memória por engano.

## Restrições

- Windows, Python 3.13, sem dependências novas, nada baixado.
- `memoria.json` muda de formato, mas o antigo (lista de `{texto, quando}`) é lido e convertido na
  primeira gravação; fatos antigos ganham assunto pela regra de palavras (ver abaixo).
- Arquivos pessoais novos (`conversa.json`) entram no `.gitignore` (e por isso ficam fora do pacote
  dos amigos, que usa os arquivos do git).
- A foto de referência muda só pelas frases novas desta etapa; cada diferença é listada no commit.
- Suíte existente continua passando.

## Abordagens consideradas

| Abordagem | Prós | Contras |
|---|---|---|
| **A. Busca por palavras + sugestão no JSON da resposta** (escolhida) | sem download, sem placa, < 1 ms, sem chamada extra | não pega sinônimos ("bebida" ≠ "café") |
| B. Busca por significado (modelo de embeddings do Ollama, ~270 MB) | pega sinônimos | download também para amigos, +~50 ms, outro modelo disputando a placa com o jogo |
| C. Segunda chamada ao cérebro após cada conversa para extrair lembranças | extração mais cuidadosa | +~1 s de placa por conversa; ruim no modelo leve |

## Desenho

### Formato do `memoria.json`

```json
{
  "versao": 2,
  "fatos": [{"texto": "Eu gosto de café", "assunto": "preferencias", "quando": "2026-12-02T10:00:00"}],
  "recusados": ["eu estou fazendo um jogo em godot"],
  "sugestoes_pausadas_ate": "2026-12-03"
}
```

- Assuntos: `voce`, `preferencias`, `projetos`, `pessoas`, `rotina`.
- Lista antiga (versão 1) é lida; cada fato ganha assunto pela regra de palavras.
- Limite: 300 fatos. Ao passar, sai o mais antigo (fora "meu nome é") e a resposta avisa
  ("Minha memória encheu; esqueci a mais antiga: ...").
- `recusados`: textos normalizados das sugestões que você recusou (até 200).

### Assunto por palavras (para "lembra que..." e fatos antigos)

Tabela simples de palavras → assunto (ex.: "gosto, prefiro, odeio, favorit" → preferências;
"projeto, trabalho, jogo que eu faço, estudando, curso" → projetos; "minha mãe, meu irmão, amigo,
namorad" → pessoas; "todo dia, acordo, durmo, academia, segunda" → rotina; "meu nome, eu sou,
moro, tenho X anos" → você). Sem palavra conhecida → `voce`. A sugestão do cérebro já traz o assunto.

### Recuperação (o que vai para o cérebro)

Para cada pergunta, nota de cada fato = palavras de conteúdo em comum (normalizadas, sem
"de/o/que/eu/meu..."; comparação por prefixo de 5 letras para pegar "projeto/projetos") + bônus
se a pergunta cita o assunto ("meu projeto" → projetos). Vão: o nome (sempre), as 8 de maior nota
(> 0) e as 2 mais recentes. Formato no prompt igual ao de hoje ("O que o usuário te contou: ...").

### Sugestão de lembrança

- O esquema JSON do cérebro principal ganha o campo opcional `lembrar`: `{"texto": "...",
  "assunto": "..."}`, preenchido só quando o usuário contou algo pessoal e duradouro sobre si.
  O prompt ganha uma linha dizendo isso (curta).
- O app guarda a sugestão e **pergunta no fim da conversa** (quando a janela de continuação fecha),
  para não interromper o assunto: "Quer que eu guarde que {texto}?".
- Filtros antes de perguntar: não é sensível (lista de palavras: senha, cpf, rg, cartão, conta,
  pix, banco, salário, dívida, doença, remédio, diagnóstico, exame...), não está em `recusados`,
  não está pausado, não existe igual ou quase igual, e ainda não houve sugestão nesta conversa.
- "Sim" → guarda; qualquer outra coisa → vai para `recusados`, sem comentário.
- Modelo leve (modo jogo): esquema só-conversa, sem `lembrar`.

### Frases novas (regras da habilidade `memoria`)

| Fala | Ação |
|---|---|
| "corrige: eu prefiro chá" / "corrija que ..." / "atualiza que ..." | `memoria_corrigir` (troca o fato mais parecido; se nenhum parecido, guarda como novo e diz isso) |
| "o que você sabe sobre meu projeto / minhas preferências / minha rotina / as pessoas" | `memoria_listar` com alvo = assunto |
| "o que você sabe sobre X" (X não é assunto) | `memoria_listar` com alvo = busca por palavras |
| "esquece o que eu acabei de falar" / "esquece isso" | `memoria_esquecer` com alvo `ultima` |
| "não guarda nada por hoje" / "para de sugerir" | `memoria_pausar` |
| "pode voltar a sugerir" | `memoria_pausar` com valor 0 |

"Na verdade..." solto **não** é regra (seria ambíguo na conversa); o cérebro pode escolher a ação
`memoria_corrigir` quando o contexto deixar claro. `memoria_corrigir` vindo do cérebro pede
confirmação (segurança), como fechar/digitar.

"O que você sabe sobre mim" passa a resumir: "Sei 23 coisas: 4 sobre você, 9 preferências,
6 de projetos, 4 de rotina. Quer ouvir algum assunto?" — com ≤ 8 fatos, lê todos, como hoje.
(A pergunta final é só fala; a resposta seguinte é um pedido normal.)

### Contexto recente

- `Cerebro.historico` passa a ser gravado em `conversa.json` (últimas 6 mensagens + horário da
  última) a cada troca; lido ao iniciar se a última fala tiver < 30 min.
- Se a última troca tiver ≥ 30 min, o histórico zera antes da próxima pergunta.

### Persona e segurança

- Falas novas passam pela persona (eventos `memoria.corrigiu`, `memoria.assunto`, `memoria.resumo`,
  `memoria.pausada`, `memoria.cheia`...), com falas no tom discreto; a pergunta de sugestão é fixa.
- Tabela de segurança: `memoria_corrigir` (L, C, B); `memorizar` (L, C, B); `memoria_esquecer`
  com alvo `ultima` (L, C, B); `memoria_pausar` (L, L, L).

## Medição

- Micro-teste: escolher lembranças com 300 fatos < 5 ms.
- Teste de qualidade da busca: ~30 fatos de exemplo + ~20 perguntas com a resposta esperada no topo.
- `teste_personalidade.py`/cérebro: 1ª frase antes/depois com 300 fatos guardados (o prompt fica
  menor que hoje com 40, então deve melhorar).

## Decisões minhas (pode corrigir)

- Assuntos (5) e a tabela de palavras; limite 300; 8 relevantes + 2 recentes + nome.
- Pergunta da sugestão no fim da conversa, não no meio.
- Lista de palavras sensíveis.
- "Na verdade..." não vira regra; só "corrige/corrija/atualiza que".
- 30 min para o contexto recente expirar.

### Respostas ao revisor (decisões minhas, pode corrigir)

- **Qual lembrança a correção troca:** a de mais palavras em comum; sem nenhuma em comum, a mais
  recente do mesmo assunto (assunto do texto novo pela regra de palavras). Ela sempre diz o que
  vai trocar e pergunta: "Troco 'Eu gosto de café' por 'Eu prefiro chá'?". Sem candidata → guarda
  como nova e diz isso. Assim café e chá nunca convivem sem você saber.
- **`memorizar` escolhido pelo cérebro:** passa a pedir confirmação ("Quer que eu guarde que ...?")
  — tabela de segurança (L, C, B). Nada é guardado sem "lembra que" ou um "sim".
- **Resposta à pergunta de sugestão:** "sim" → guarda; "não" (ou parecido: "não precisa", "deixa")
  → vai para `recusados`; silêncio → não guarda e não registra recusa; um pedido novo ("abre o
  Chrome") → não guarda, não registra recusa e é processado como pedido normal.
- **"Esquece isso" / "esquece o que eu acabei de falar":** apaga a última lembrança se ela foi
  guardada nos últimos 10 minutos (senão diz que não guardou nada agora há pouco) e, em qualquer
  caso, limpa a conversa recente (`historico` e `conversa.json`). Vindo do cérebro, pede confirmação.
- **"Uma conversa" para o limite:** a sessão de contexto (até 30 min sem falar). No máximo
  1 sugestão por sessão e 3 por dia. Só vale `lembrar` vindo em turno de conversa (não em ação).
  A pergunta sai quando a janela de continuação fecha, se a última fala foi conversa.

## Deixado para quem implementa

- Lista exata de palavras vazias e de palavras por assunto (guiada pelo teste de qualidade).
- Texto das falas novas (tom discreto) e do resumo.
