# E7 — Vitral (painel) e corvo

Data: 2026-12-10. Fonte: `docs/auditoria-0.5.0.md`, seção E7 e linha 7 da tabela 8.2.

## Critérios

- (a) O painel abre e troca de seção sem piorar o tempo medido em `teste_painel.py`.
- (b) Corvo pousado continua perto de 0,5% de um núcleo.
- (c) Dois monitores testados em tela real (seu).

## O que entra

1. **Memórias com origem, tipo e projeto.** Cada lembrança mostra: "até dd/mm" quando é temporária;
   de onde veio ("pela voz", "por sugestão", "pelo painel", "por correção", "de antes") e quando;
   os projetos e pessoas (entidades) como etiquetas. Filtro por projeto/pessoa além do assunto.
2. **Histórico com filtro por ação.** Lista das ações que aparecem nos 30 dias ("Abri um programa",
   "Mudei o volume"...) num seletor; `Historico.buscar(..., acao=)` filtra.
3. **Seção Computador.** Retrato do E5 (`maquina.retratar`): processador, memória, placa de vídeo,
   discos, onde está o cérebro e "o que está pesando" (as mesmas causas que ela fala). Atualiza a cada
   2 s **só com a seção aberta e a janela visível**; nada roda com ela fechada.
4. **Editor de rotinas** (em "Lembretes e rotinas"): criar, editar e apagar. Cada passo é uma frase
   que as regras entendem, um comando seu (`[comandos]`) ou o nome de outra rotina — nada de comando
   livre. Passo que a segurança bloqueia (ex.: esquecer memórias) é recusado; passo sensível (desligar)
   é aceito com o aviso "pede confirmação por voz". Até 15 passos, nome até 60 caracteres.
   Grava em `config.local.toml [rotinas]` por uma função própria (`config.salvar_rotina`): acha a
   chave com ou sem aspas, troca só ela, e confere que o arquivo continua válido (tomllib) antes de
   gravar; apagar uma rotina do `config.toml` grava `[]` (vazia = não existe). Vale na hora (voz e painel).
5. **Corvo olha para o cursor.** Pousado (sem voar, sem estar sendo arrastado), se o cursor chega
   a menos de ~3 larguras dele, ele vira para o lado do cursor. Lê o cursor no mesmo tique (2 por
   segundo pousado): sem laço novo. `[corvo] olhar_cursor = true` (desligável).
6. **Volta depois de mudar a resolução:** teste automático de que, se o monitor encolher, o corvo
   volta para dentro da área.

## Fora do escopo

Variações ociosas novas (dependem de arte nova, que é sua); cancelamento de eco.
