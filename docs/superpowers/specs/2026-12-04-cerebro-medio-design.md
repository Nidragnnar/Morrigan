# Cérebro médio (quando o grande não cabe na placa) — desenho curto

## Por quê
Placas de 8 GB são comuns. Com o Windows, papel de parede animado, Steam e navegador abertos, o cérebro grande
(qwen3:8b) não cabe inteiro: a Morrigan entra no modo jogo por "placa cheia" e cai no leve (qwen3:1.7b, só
conversa) ou, sem o leve instalado, roda o grande só no processador (lento). Um degrau no meio (qwen3:4b)
mantém as ações e responde rápido.

## Medido na RX 7600 (8 GB) do usuário, 04/12, com Edge, Steam, Wallpaper Engine e EA abertos
| cérebro | tamanho | carregar | respostas (3 perguntas) |
|---|---|---|---|
| qwen3:8b | 5,2 GB | 12,1 s | 8,0 s · 7,3 s · 3,4 s |
| qwen3:4b | 3,0 GB | 5,6 s | 2,3 s · 1,4 s · 0,8 s |
| qwen3:1.7b | 1,6 GB | 4,1 s | 1,4 s · 0,9 s · 0,5 s |
O 8b "coube" segundo o Ollama, mas o Windows empurrou memória para a RAM comum (dwm.exe com 2,6 GB):
ficou 3 a 6 vezes mais lento que o médio. Qualidade das respostas não foi avaliada a fundo (3 perguntas).

## Metas / não-metas / anti-metas
- Meta: placa cheia sem jogo → médio, com as ações (não só conversa). Jogo de verdade → leve, como hoje.
- Não-meta: escolher modelo pelo tamanho da placa sozinho na instalação; opção nova no painel.
- Anti-meta: baixar algo depois da instalação; ficar trocando de cérebro sem parar.

## Jeitos considerados (escolhido pelo usuário: A)
- **A) O instalador baixa o médio junto com o grande** (+2,5 GB, alguns minutos). Atualizar pela 0.4.6 baixa o
  que falta. Depois de instalada, nada é baixado.
- B) A Morrigan baixa sozinha quando precisar: quebra "internet só na instalação".
- C) Só usa o médio se já estiver instalado: quase ninguém ganharia.

## Como fica
- Config nova: `[cerebro] modelo_medio = "qwen3:4b"`. Só vale se for diferente do `modelo` e estiver instalado.
- Três situações do modo jogo:
  - **placa cheia** (sem jogo/tela cheia/pedido): usa o médio, com ações. Ícone/corvo como hoje no modo jogo.
  - **jogo de verdade** (jogo aberto, tela cheia, "vou jogar"): leve; sem leve, o médio só no processador
    (em vez do grande no processador).
  - **nada**: grande, como hoje.
- Trocas: de placa cheia para jogo → troca para o leve na hora. Jogo acabou mas a placa segue cheia → volta ao
  médio (não ao grande). Saída para o grande segue a regra de hoje (o grande cabe, com histerese).
- Sem médio instalado (ou igual ao grande): tudo como hoje.
- Instalador: quem escolhe "8 GB ou mais" baixa `qwen3:8b` e `qwen3:4b`. Por cima: se o modelo do usuário é o 8b e
  falta o 4b, baixa o 4b. Textos das opções: "mais esperto (5 GB + 2,5 GB de reserva)".
- Diagnóstico (voz e painel) diz qual cérebro está em uso e por quê.

## Deixado para o construtor
Nome exato dos estados internos; como medir se o próprio médio transborda (se transbordar, fica nele mesmo).
