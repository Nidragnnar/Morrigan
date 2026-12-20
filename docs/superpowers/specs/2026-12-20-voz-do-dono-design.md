# Voz do dono — desenho

**Pedido:** a Morrigan aprende a voz de quem usa e ignora as outras (TV, vídeo, visita, o próprio eco),
como o "Voice ID" do OpenUltron (Apache 2.0), adaptado às regras da Morrigan.

## Por quê

No E6 a TV acordando a Morrigan só foi reduzida (nome parecido + confiança do Whisper). Com a voz do
dono, uma fala que não é de quem ela conhece não vira pedido, nem a dela mesma pela caixa de som.

## Metas

- "Morrigan, aprende a minha voz": ela fala 3 frases, você repete cada uma depois do bipe, e ela guarda
  uma impressão da voz (256 números) em `voz_dono.json`. Nada sai do PC.
- Depois disso, só atende quem ela conhece: o pedido de uma voz de fora é ignorado (fica no registro).
- Mais de uma pessoa: "aprende mais uma voz" (pergunta o nome). A nota é a da voz mais parecida.
- "Esquece as vozes" / "esquece a minha voz" desliga (volta a ouvir todo mundo). Painel: lista, Apagar,
  "Aprender uma voz", chave liga/desliga e as últimas conferências (hora, nota, aceita ou não).
- "Você reconhece a minha voz?" diz a nota da própria pergunta (para calibrar).

## Não metas / anti-metas

- **Não é senha.** É conforto contra a TV, não proteção: os comandos de aprender e esquecer valem para
  qualquer voz (senão quem foi recusado por engano fica preso).
- **Nunca deixa você surdo por falha:** sem modelo, sem vozes, modelo quebrado ou erro → ouve todo mundo.
- Sem mudança no caminho de cada fala de fundo: só julga quando a fala já vai ser usada.
- Sem dependência nova: o onnxruntime já vem com as vozes e o Silero.

## Como

- **Modelo:** WeSpeaker ResNet34 (VoxCeleb, CC BY 4.0), `vozes/voxceleb_resnet34_LM.onnx`, 26,5 MB,
  SHA-256 fixo, roda no processador com 2 threads. O instalador baixa (falha só avisa); se faltar, ela
  baixa na hora de aprender (com a mesma conferência).
- **Impressão de uma fala:** só os trechos que o Silero diz que são voz (ruído e silêncio fora), até 4 s.
  Menos de 1 s de voz não dá para julgar → passa ("sim", "para", "Morrigan" sozinho).
- **Onde julga:** na fala que acordou (depois do Whisper, só se chamou o nome), na fala depois do bipe
  (`_ouvir`: pedidos, respostas, continuações) e no que interrompeu a fala dela. O julgamento começa junto
  com o reconhecimento (em paralelo), para não somar o tempo.
- **Recusada:** a fala vira silêncio (numa pergunta, silêncio = não). Exceção: os comandos da voz do dono.
  Duas recusas com o nome em 60 s → ela avisa uma vez (a cada 10 min): "Ouvi meu nome, mas não reconheci
  a voz. Se for você, diga: Morrigan, aprende a minha voz."
- **Limite:** 0,30 (o medido pelo OpenUltron com pessoas de verdade: dono 0,36–0,54, outras ~0,1).
  `[voz_dono] limite` muda. Vozes sintéticas (medição desta etapa): a mesma voz 0,65–0,91, outras
  mediana 0,15 — sintéticas são mais "limpas" que microfone, então não servem para calibrar.
- **Aprender:** cada gravação precisa de ≥ 1,5 s de voz e de texto reconhecido (2 tentativas por frase).
  Coerência = menor nota de cada gravação contra a média das outras; abaixo de 0,40 não grava e pede para
  repetir num lugar mais quieto.

## Decisões minhas (sem perguntar, como combinado)

- Desligado até aprender a primeira voz; `[voz_dono] ligado = true` só vale com uma voz aprendida.
- O guia da primeira vez não muda (não alonga a primeira abertura); o GUIA e o painel explicam.
- `voz_dono.json` é dado pessoal: fora do git e do pacote, apagado junto com os dados ao desinstalar.
- Créditos: o cálculo das características (fbank) vem do OpenUltron (Apache 2.0); o modelo, do WeSpeaker.
