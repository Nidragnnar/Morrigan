# E2b — Busca por significado na memória (desenho)

**Por quê:** a busca por palavras não acha "Eu tenho um gato chamado Thor" quando você pergunta "o que eu dou
de comer pro meu bichinho?". Um modelo de *embeddings* transforma cada frase num vetor de sentido; frases
parecidas no significado ficam perto, mesmo com palavras diferentes. Pedido do usuário depois da explicação
(auditoria 0.5.0, E2: "busca por significado, opcional, com custo medido").

**Modelo:** `qwen3-embedding:0.6b` pelo Ollama (~640 MB, multilíngue, mesma família do cérebro). Roda no
processador (`num_gpu: 0`), para não disputar a placa de vídeo com o `qwen3:8b`.

## Como funciona
- `morrigan/vetores.py`: pede os vetores ao Ollama (`/api/embed`), guarda os das lembranças em
  `memoria.json.vetores` (só no seu PC; refeito se o modelo mudar) e devolve as lembranças mais parecidas
  com a pergunta (cosseno), acima de um limiar mínimo.
- `Memoria.relevantes` continua igual (nome, projeto citado, palavras, recentes) e **acrescenta** as mais
  parecidas por significado (até 4). Sem o modelo, com o Ollama parado ou acima do tempo-limite: só
  palavras, como antes (nunca trava a resposta).
- Vetores das lembranças: calculados em segundo plano ao abrir e a cada lembrança nova.
- Config: `[memoria] embeddings = "qwen3-embedding:0.6b"` (vazio desliga). Quem não baixou o modelo
  continua com a busca por palavras, sem aviso de erro (uma linha no log).

## Critérios
(a) no conjunto de 20 perguntas ditas com outras palavras, acha mais lembranças certas que a busca por
palavras; (b) tempo por pergunta medido e aceitável (meta: até ~150 ms no processador); (c) sem o modelo,
nada muda; (d) a placa de vídeo não é usada pelos embeddings.
