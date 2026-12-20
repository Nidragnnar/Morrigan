# "O que tem na minha tela?" — desenho

## Por quê
O OpenUltron tem "what's on my screen" com um modelo de visão local. Na Morrigan, isso resolve o que hoje
pede ler em voz alta ou copiar: "o que diz esse erro?", "que jogo é esse?", "lê o que está escrito aí".
A regra de sempre vale: a imagem nunca sai do PC.

## Metas
- Frases fixas, sem o cérebro escolher: "o que tem na (minha) tela", "o que você está vendo", "olha a minha
  tela", "o que diz esse erro", "que erro é esse", "explica esse erro", "lê o que está na tela".
- Print só do monitor onde está a janela em foco, reduzido a 1280 de largura, **só na memória**: nunca é
  gravado em disco nem no registro.
- Resposta curta para ler em voz alta (até 3 frases), dizendo quando não dá para ler.
- Modelo de visão no Ollama (`[visao] modelo`), escolhido pela medição abaixo.

## Não metas
- Não clica nem digita nada a partir do que viu (isso é o "Pilot" do Ultron: fica de fora).
- Não olha a tela sozinha, nem em rotina, nem por escolha do cérebro: só pela frase.
- No modo jogo ela não olha (pesaria o jogo e a placa): diz isso.

## Decisões
- **Sem o modelo:** ela pergunta se pode baixar (3,3 GB) e baixa em segundo plano, avisando quando terminar.
  O instalador não baixa (ninguém precisa de mais 3 GB sem pedir).
- **Placa de vídeo:** antes de olhar, o cérebro sai da placa (keep_alive 0); a visão fica carregada só
  1 minuto. O cérebro volta sozinho no próximo pedido.
- **Segurança:** a ação `ver_tela` é livre pela regra e bloqueada para o cérebro e para rotinas.
- **Histórico:** guarda a pergunta e a resposta, como qualquer conversa (no PC).
- **Desligar:** `[visao] ligado = false` ou a habilidade no painel.

## Abordagens consideradas
1. **Modelo de visão no Ollama (escolhida):** roda no PC, o Ollama já está instalado, troca de modelo é simples.
2. OCR do Windows (Windows.Media.Ocr) + cérebro: só lê texto, não entende a imagem; precisaria de pacote novo.
3. Visão na nuvem: fora da regra de privacidade.
