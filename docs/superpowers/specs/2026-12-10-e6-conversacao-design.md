# E6 — Conversação por voz: fim da fala pelo Silero, menos ativação falsa, estudo do eco

Data: 2026-12-10. Fonte: `docs/auditoria-0.5.0.md`, seção E6 e linha 6 da tabela 8.2.

## Por quê

Hoje a escuta é só por volume: começa quando o som passa do limiar e termina depois de 0,6 s abaixo dele.
Com ventilador, música ou ar-condicionado acima do limiar, a fala não "termina" (grava até 15 s) e
qualquer barulho vira um reconhecimento do Whisper (~1,5 s de processador, e às vezes uma frase inventada).

## Critérios (da auditoria)

- (a) Na sua voz (`testar_minha_voz`): acerto igual ou melhor e tempo igual ou menor.
- (b) Processador em espera: sem aumento acima de 1 ponto percentual.
- (c) Teste com caixa de som: feito por você.

## Abordagens consideradas

1. **Silero como "voto" a mais no fim da fala (escolhida).** Um quadro conta como silêncio se o volume
   é baixo (como antes) **ou** se o Silero diz que não é voz. Só pode terminar mais cedo, nunca mais
   tarde; em sala silenciosa fica igual. O Silero só roda depois que o volume já disse "começou"
   (nada em espera).
2. Silero no lugar do volume, o tempo todo. Mais preciso no começo, mas roda a cada 30 ms em espera
   (~1,6% de um núcleo) e muda o comportamento em sala silenciosa: arrisca o critério (a) e o (b).
3. Encurtar o fim (0,6 → 0,4 s) quando o Silero tem certeza. Ganha ~0,2 s, mas corta quem pensa no
   meio da frase; fica para depois de medir na sua voz.

## Desenho

- `Cortador(cfg, ..., detector=None)`: `detector` é uma fábrica que devolve uma função
  `prob(quadro) -> float` nova a cada fala (buffer próprio; o modelo do Silero é o mesmo, em cache).
  Sem fábrica, comportamento idêntico ao de hoje (todos os testes antigos valem).
- Em `continuar_fala`, com detector:
  - os quadros de `inicio` só aquecem o contexto do Silero;
  - silêncio = volume baixo **ou** prob < `SILENCIO_SILERO` (0,15);
  - quadros com prob ≥ 0,5 contam como voz de verdade; se a "fala" inteira tiver menos de
    `VOZ_MINIMA` (0,25 s) de voz pelo Silero, devolve `None` (ruído: o Whisper nem roda).
- Config `[escuta] fim_pela_voz = true` (desligável). O app liga com `DetectorVoz`.
- **Ativação falsa:** o nome já precisa estar no começo. A mais: o Transcritor guarda a confiança do
  Whisper (média de `avg_logprob` dos trechos); quando o nome veio só pela tolerância (parecido, não
  igual a "morrigan") e a confiança é baixa (< −1,0), ela não acorda. O nome escrito certo sempre
  vale. Os valores vão para o log para ajustar com uso real.
- **Teste na sua voz:** `teste_minha_voz` grava o microfone cru e corta a mesma gravação dos dois
  jeitos (só volume e com Silero), mostrando acerto e tempo de cada um.
- **Medição sintética:** `ferramentas/teste_fim_da_fala.py` (voz do Piper + ruídos gerados).

## Eco com caixa de som (estudo, sem mudança)

- Hoje: a Vigia exige voz (Silero) + volume por ~0,2 s, baixa o som do PC enquanto ouve e descarta
  texto parecido com o que ela acabou de dizer (`parece_eco`).
- Cancelamento de eco de verdade precisa saber o que sai na caixa e tirar do microfone:
  - speexdsp ou WebRTC APM: dependência nova (binária) no instalador, precisa do seu ok;
  - o processamento de voz do próprio Windows (modo "comunicações" do microfone) já faz isso em
    muitos PCs, sem nada novo: vale testar primeiro.
- Decisão sua no relatório final; nada instalado nesta etapa.

## Fora do escopo

Encurtar o fim da fala; trocar o Whisper; mexer na Vigia.
