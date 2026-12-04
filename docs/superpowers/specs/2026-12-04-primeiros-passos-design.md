# Primeiros passos (primeira abertura guiada) — desenho curto

## Por quê
O amigo instala, a Morrigan diz "Morrigan pronta" e ele não sabe o que falar. Na primeira abertura ela
conduz uma conversa curta: testa o microfone com um pedido de verdade e ensina 4 comandos.

## Metas / não-metas / anti-metas
- Meta: em menos de 1 minuto o amigo sabe que ela o ouve e conhece 4 pedidos.
- Não-meta: tutorial de todas as habilidades; tela nova no painel.
- Anti-meta: guia aparecer para quem só atualizou; virar aula comprida; prender a Morrigan se o microfone falhar.

## Jeitos considerados
1. **Ela confere no PC (escolhido pelo usuário).** Arquivo `primeiros_passos.json` + "não há dado de uso".
   Vale para instalador e zip, volta se cair no meio, quem atualiza não vê.
2. O instalador passa `--primeira-vez`: perde-se com "Abrir agora" desmarcado, zip ou fechar no meio.
3. Página do painel que abre sozinha: depende do WebView2 e ensina a clicar, não a falar.

## Quando roda
- Em `rodar()`, no lugar de "Morrigan pronta", se `precisa()`:
  `primeiros_passos.json` não existe **e** não existe nenhum de `memoria.json`, `historico.jsonl`,
  `lembretes.json`, `conversa.json`.
- Não roda quando aberta com `--reiniciado` (reinício pelo painel ou por voz).
- Já tem dados e não tem marca: grava a marca em silêncio (nunca mais pergunta).

## A conversa (modo palavra ou ambos)
1. "Oi! Eu sou a Morrigan. Vamos ver se eu te ouço. Diga: Morrigan, que horas são?" — bipe, escuta até 15 s.
2. Resultados:
   - Ouviu um pedido (com ou sem "Morrigan"): atende normalmente (diz as horas) e fala "Te ouvi direitinho."
   - Ouviu "pula", "agora não", "depois": "Tudo bem. Quando quiser, diga: Morrigan, me ensina a te usar." Marca e acaba.
   - Silêncio: tenta mais uma vez ("Não ouvi nada. Tenta de novo, um pouco mais alto."). Segundo silêncio:
     "Não estou te ouvindo. Confira se o microfone está ligado e escolhido no painel, em Configurações."
     Não grava a marca de pronto (conta a tentativa; depois de 3 aberturas sem ouvir, desiste e grava).
   - Microfone sem áudio desde o início (`mic.funcionando` falso): pula direto para a frase do microfone.
3. Ensina (só se ouviu): "Agora você pode pedir, por exemplo: Morrigan, põe um timer de 5 minutos.
   Morrigan, me lembra de beber água daqui a uma hora. Morrigan, abre o Chrome. E Morrigan, abre o painel,
   para ver tudo o que eu sei fazer." Mesmos 4 exemplos numa notificação na tela.
4. "Pronto! É só me chamar pelo nome." Grava a marca.

Modo só atalho: troca "Diga: Morrigan, ..." por "Aperte Ctrl+Alt+M (o atalho configurado), espere o bipe e diga:
que horas são?"; espera o atalho até 30 s e então escuta. Os exemplos do passo 3 saem sem "Morrigan,".

## Repetir
- Por voz: "me ensina a te usar", "como eu te uso", "primeiros passos", "o que você sabe fazer" → roda o guia
  de novo (habilidade `morrigan`, ação nova `primeiros_passos`).
- Painel > Diagnóstico: botão "Refazer os primeiros passos" (pedido novo `primeiros_passos`, sem campos).

## Onde fica (decisões do construtor, ditas aqui)
- Módulo novo `morrigan/primeiros_passos.py` (regra de quando, a conversa, a marca), testável com um núcleo falso.
- Marca: `primeiros_passos.json` (`{"feito": bool, "tentativas": int}`), gravação atômica; no `.gitignore`,
  fora do pacote e apagado na desinstalação com dados (`[UninstallDelete]` como `versao.json`).
- Textos fixos no módulo (não passam pela persona: são instruções e precisam sair iguais).
- Docs: LEIA-ME (COMO USAR), GUIA (nova parte curta e "Seus dados"), README (tabela de módulos).

## Deixado para o construtor
Tempo exato de escuta, palavras aceitas como "pula", texto da notificação dentro do limite do Windows.
