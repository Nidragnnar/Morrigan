# E3 — Personalidade: estado por turno

## Por quê
A personalidade (falas.toml, intensidades sóbria/discreta/afiada e as 4 barras da personalizada) é a mesma
em qualquer situação. O pior erro possível é uma ironia na hora errada: "meu pai morreu" respondido com
sarcasmo, ou um lembrete do velório ganhando comentário engraçado. Também nunca foi medido se os três
modelos (8b, 4b e o leve do modo jogo) soam como a mesma pessoa.

## Metas
1. **Estado comunicativo por turno**, escolhido por sinais fixos (sem gastar modelo), nesta ordem:
   - **Reservada**: assunto sério (doença, morte, luto, ansiedade, depressão, briga, separação, demissão,
     acidente, violência, vontade de morrer). Sem ironia nem humor, curta e gentil. Se houver risco à vida,
     sugere o CVV (188, de graça, 24 h).
   - **Atenta**: o pedido anterior falhou, ou a frase mostra frustração ("não funcionou", "errado de novo").
     Clara e prática, sem piada.
   - **Objetiva**: no modo jogo, ou com a barra de objetividade em 3 ou 4. Uma frase, o essencial.
   - **Analítica**: pergunta técnica ou de diagnóstico ("por que", "como funciona", erro, driver, código...).
     Precisa e em ordem, sem ironia; até 3 frases.
   - **Descontraída**: o resto. Nada muda em relação a hoje.
   São estilos de comunicação, não emoções.
2. O estado **ajusta a chance de comentário** das falas (Reservada e Atenta: nenhum comentário, nem o da
   madrugada nem o de repetição; Objetiva no jogo: metade) e entra como **uma linha** no pedido ao cérebro
   (no fim, junto da frase, como a linha do contexto do E1: o começo do texto continua igual e o Ollama
   reaproveita o que já leu). Descontraída não acrescenta linha.
3. **Bateria de coerência**: ~30 perguntas fixas nos 3 modelos, conferidas por regras objetivas (JSON
   válido, sem emoji, curta, fala de si no feminino, sem "como IA", sem riso/ironia em assunto sério, CVV
   quando há risco). Ferramenta `ferramentas/bateria_personalidade.py`; as regras têm teste.
4. Algumas falas novas e originais em `falas.toml` (mais variação nas mais usadas).

## Não metas
- Detectar emoção pela voz. Mudar a voz (E6). Memória (E2).
- Usar o cérebro para classificar o tom (custaria tempo a cada pergunta).

## Anti-metas
- Sarcasmo ou piada em assunto sério.
- Sóbria, discreta, afiada e as barras mudarem no dia a dia (Descontraída = como hoje).
- Palavra comum de jogo ("morri nesse chefe", "matar o processo") virar luto sério — aceitável errar para
  o lado da gentileza, mas não travar comandos.

## Como
- `morrigan/estado.py`: `escolher(frase, no_jogo, objetividade, falhou_antes) -> str` e `LINHA[estado]`.
- `Persona.estado` (ajusta a chance); `Cerebro.tom` (a linha). O app escolhe o estado em `processar`,
  depois de saber se é comando ou conversa, e lembra se o turno falhou para o próximo.
- O estado vai para o log (`tom: reservada`) para dá para conferir depois.

## Abordagens consideradas
1. **Sinais fixos (escolhida)**: palavras e estado do app; custo zero, testável.
2. Pedir ao cérebro que classifique: mais esperto, mas +0,5–1 s por pergunta e não protege as falas de
   comando (que não passam pelo cérebro).
3. Só mudar o prompt ("em assunto sério, não seja irônica"): o modelo pequeno ignora; e não cobre as falas.

## Critérios de pronto
(a) 0 comentários sarcásticos em 20 frases sérias (falas e cérebro); (b) bateria de ~30 perguntas aprovada
nos 3 modelos pelas regras objetivas; (c) barras e intensidades continuam iguais fora dos estados novos.
