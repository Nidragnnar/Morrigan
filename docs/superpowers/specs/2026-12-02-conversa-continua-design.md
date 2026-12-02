# Morrigan 0.4.0 — Etapa E4 (conversa contínua: interromper pela voz)

Data: 2026-12-02 · Estado: aguardando aprovação

## Intenção

Conversar com a Morrigan tem que parecer conversa, não walkie-talkie. O que mais incomoda hoje:
**não dá para interromper a fala dela**. Enquanto ela fala, o microfone fica pausado
(`Cortador.proxima_fala(pausar=voz.falando)` descarta tudo); só o atalho de teclado cala.
Numa resposta longa você espera ela terminar para corrigir, mudar de assunto ou mandar parar.

## Decidido por você

- **Usa fone.** O microfone quase não capta a voz dela, então ela "se ouvir" não é o problema
  principal no seu PC.
- **Caminho A:** ela para quando você começa a falar. Se o microfone pegar voz sua por ~0,3 s
  seguidos enquanto ela fala, ela cala na hora e o que você disse vira o próximo pedido, sem
  precisar dizer "Morrigan".
- **Desligada no modo jogo.** Jogando você conversa com amigos pelo fone; uma frase para eles
  não pode calar a Morrigan nem virar comando. Com o modo jogo ligado, só o atalho cala (como hoje).

## Objetivos

- Falar por cima dela cala a fala em menos de 0,5 s (do começo da sua voz ao silêncio dela).
- O que você disse por cima é ouvido inteiro (inclusive o começo, que já estava sendo falado
  quando ela parou) e tratado como o próximo pedido, igual à continuação de conversa de hoje
  (sem nome, sem bipe de "estou ouvindo").
- Vale em toda fala dela: resposta do cérebro (em fluxo, frase a frase), resposta de comando,
  aviso de lembrete, perguntas de confirmação.
- Se a resposta do cérebro ainda estiver sendo escrita, o resto é descartado (já existe:
  `estado["cortada"]` em `_pensar_falando`).
- O atalho de teclado continua calando como hoje.

## Não-objetivos

- Cancelar eco para quem usa caixa de som (ver "Caixa de som" abaixo).
- Reduzir o tempo do reconhecimento de voz (~1,8 s, mediana no registro) ou do silêncio de fim
  de fala (0,6 s). *Chamada minha:* fica para depois; não é o que incomoda agora e mexe em
  modelo/placa.
- Lembrar conversas antigas ("ontem a gente falou de...") e humor — a E3 tinha deixado para
  "junto com a E4". *Chamada minha:* ficam fora desta etapa, que fica só na interrupção.
- Retomar a fala depois de uma interrupção falsa (seria o caminho C).

## Anti-objetivos (fracasso mesmo "funcionando")

- Teclado, clique de mouse, tosse curta ou respiração no microfone calarem a Morrigan.
- Ela se calar sozinha com a própria voz (vazamento do fone ou caixa de som) e entrar em ciclo
  de "ouvir a si mesma".
- Primeira frase da resposta sair mais tarde que hoje (vigiar o microfone não pode pesar).
- Perder o começo do que você disse por cima.
- Quebrar o modo "atalho", a voz do Windows (SAPI) ou o modo jogo.

## Como funciona

1. **Vigia durante a fala.** Enquanto `voz.falando` estiver ligado, uma vigia lê o microfone
   (hoje ninguém lê nesse período; os quadros são jogados fora) e passa cada trecho pelo
   detector de voz Silero que já vem com o faster-whisper (`faster_whisper.vad.get_vad_model()`,
   janelas de 512 amostras a 16 kHz; sem download nem dependência nova).
2. **Decisão de interromper:** voz com probabilidade ≥ limiar (ponto de partida 0,6) em
   quadros seguidos somando ≥ 0,3 s **e** volume acima do limiar de fala do `Cortador`.
   As duas condições juntas: o detector separa voz de teclado; o volume descarta voz distante
   (TV, alguém no outro cômodo). Os valores finais saem da medição (ver Testes).
3. **Cala:** chama `voz.parar()` (já corta Piper/Kokoro e SAPI) e marca a fala como
   "interrompida pela voz" (diferente do atalho, que só cala).
4. **Continua ouvindo:** o áudio já capturado (incluindo ~300 ms antes do disparo) segue sendo
   gravado até o silêncio de fim de fala, como o `Cortador` faz hoje, e vai para o Whisper.
5. **Vira pedido:** o texto (sem a palavra de ativação, se você disser) é atendido como a
   continuação de uma conversa — `_atender` — inclusive quando quem estava falando era uma
   resposta de comando ou um aviso.
   - Transcrição vazia ou só ruído: nada acontece (ela já parou; não retoma).
   - **Proteção contra se ouvir:** se o texto transcrito for quase igual ao que ela estava
     falando, é descartado e registrado no log (`ouvi a mim mesma`).
   - **Ordem de parar** ("para", "chega", "cala a boca", "silêncio", "Morrigan, para"...): ela só
     cala; não vira pedido. *Chamada minha:* hoje "para" sozinho pausaria a música, e não é o que
     alguém quer ao mandá-la calar. Lista própria, conferida antes do roteador, com testes.
   - **Aviso de lembrete cortado:** conta como dado (a notificação na tela fica). Os avisos
     seguintes da fila são falados depois de ela atender o que você disse. *Chamada minha.*
6. **Perguntas de confirmação** (`_perguntar`, ex. "Quer que eu guarde...?", "Troco X por Y?"):
   falar por cima responde a pergunta (o que você disse vira a resposta, sem esperar o bipe).

## Configuração

`config.toml`, seção `[ouvido]`:

```toml
# Falar por cima da Morrigan faz ela parar e ouvir. Com caixa de som (sem fone), desligue:
# ela pode se ouvir e parar sozinha.
interromper_com_voz = true
```

- *Chamada minha:* padrão **ligado** (você usa fone). O GUIA explica para os amigos: com caixa
  de som, desligar. A proteção do passo 5 evita o pior caso (ciclo), mas não impede que ela
  pare sozinha.
- Desligado: comportamento de hoje, exatamente.
- A vigia só liga com `interromper_com_voz = true`, `modo` "palavra" ou "ambos" (*chamada minha:*
  no modo só atalho o microfone não dispara nada, como hoje) e modo jogo desligado.
- Limiar do detector e duração mínima ficam como constantes no código (não no config) até a
  medição mostrar que alguém precisa ajustar.

## Restrições

- Python 3.13 / uv; só CPU para o detector (Silero ONNX do faster-whisper, já instalado 1.2.1).
- O detector roda numa thread própria e não pode atrasar a fala (custo esperado < 1 ms por
  janela de 32 ms — a confirmar na medição).
- `Microfone` tem uma única fila: só um leitor por vez (vigia durante a fala, `Cortador` fora dela).
- Voz do Windows (SAPI) só fala na thread que a criou; `voz.parar()` já funciona de qualquer
  thread.
- Estilo do projeto: comentários curtos em português; frases faladas novas (se houver) vão para
  `falas.toml`.

## Testes

- Automáticos com `FonteArquivo` e áudio gerado:
  - voz (frase sintetizada pela Piper, usada como "você") durante a fala → interrompe e o texto
    inteiro chega ao pedido (começo incluso);
  - cliques secos de teclado, ruído branco baixo, tosse curta (rajada < 0,3 s) → não interrompe;
  - `interromper_com_voz = false`, modo jogo ligado ou `modo = "atalho"` → nunca interrompe;
  - "para"/"chega"/"cala a boca" por cima → só cala (não pausa música, não chama o cérebro);
  - texto igual ao que ela falava → descartado;
  - interrupção durante `_pensar_falando` descarta o resto da resposta;
  - interrupção durante `_perguntar` vira a resposta da pergunta.
- Medição (roteiro em `ferramentas/`): tempo do começo da voz até `voz.parar()`, custo do
  detector por janela, taxa de disparo com ruídos gravados.
- Teste real com a sua voz (tabela no relatório): interromper resposta longa, corrigir no meio,
  digitar enquanto ela fala, tossir, falar "para".
- Suíte inteira + foto de referência das frases inalteradas.

## Abordagens consideradas

- **A. Para quando você fala (escolhida):** mais natural, para em < 0,5 s; risco de barulho
  calar, reduzido pelo detector de voz + volume.
- **B. Só para com "Morrigan"/"para":** imune a barulho, mas ~2 s de atraso (Whisper) — parece
  que ela ignorou você.
- **C. Pausa e confere:** pausa rápida e retoma se não era voz; mais complexo e às vezes repete
  meia frase.

## Fica para o construtor

- Onde mora a vigia (classe em `ouvido.py` ou na `Voz`) e como ela entrega o áudio ao `Cortador`.
- Como `_falar`, `_pensar_falando` e `_perguntar` recebem "fui interrompida, aqui está o pedido".
- Valores finais de limiar/duração, a partir da medição.
- Como o histórico do cérebro registra uma resposta cortada (inteira ou até onde foi falada).
- Se cancela a geração do Ollama ainda em andamento (ela segura `_trava_cerebro` e atrasaria a
  resposta ao novo pedido), o critério de "quase igual" e o tamanho do pré-áudio.
