# Morrigan — Aviso de versão nova (desenho curto)

Data: 2026-12-04 · Estado: aguardando aprovação

## Por quê

Os amigos instalam pelo `Morrigan-Setup` e não ficam sabendo das versões novas: hoje cada uma depende de
alguém mandar o link. O `.exe` já atualiza sem perguntar nada; falta a Morrigan dizer que saiu.

## Decidido com você

- **Só na tela, nada de voz** (opção A): notificação do Windows, item no menu do ícone e linha no painel.
- **Pergunta ao GitHub pela "última Release"** (endereço oficial `api.github.com/repos/Nidragnnar/Morrigan/releases/latest`):
  só conta o que foi publicado como Release.

## Abordagens consideradas

1. **API "última Release" do GitHub (escolhida):** caminho documentado; responde só o que já foi publicado.
   Limite de 60 perguntas por hora sem conta; a Morrigan faz uma por dia.
2. Ler o redirecionamento da página "latest": sem limite, mas é detalhe do site e pode mudar. Descartada.
3. Ler a versão do código no GitHub: avisaria antes de existir o `.exe` publicado. Descartada.

## Como funciona

- **Quando:** 2 minutos depois de abrir (não disputa com o carregamento) e depois a cada 24 h enquanto ela
  fica aberta; nunca mais de uma pergunta por dia, contando também as aberturas anteriores.
- **O que vai para a internet:** só o pedido ao GitHub, com o nome genérico "Morrigan" no `User-Agent`;
  nenhum dado pessoal. Falha (sem internet, GitHub fora, resposta estranha) é silenciosa: só vai para o registro.
- **Comparação:** a tag (`v0.4.4`) vira números e só conta se for maior que a versão instalada; tag fora do
  formato é ignorada. O link da página só é usado se começar com
  `https://github.com/Nidragnnar/Morrigan/releases/`; senão vai o link fixo das Releases.
- **Aviso:** uma vez por versão, notificação do Windows: "Saiu a Morrigan 0.4.4. Para baixar, clique no ícone
  da Morrigan perto do relógio." (a notificação não aceita clique). No modo jogo, espera ele acabar.
- **Menu do ícone:** enquanto houver versão nova, aparece "Baixar a Morrigan 0.4.4", que abre a página da Release.
- **Painel, página Geral:** uma faixa "Saiu a versão 0.4.4" com o botão "Baixar", que abre a mesma página.
- **Ligar e desligar:** opção "Avisar de versão nova" nas Configurações do painel (`[atualizacao] procurar`,
  padrão ligado, vale na hora). Desligada, a Morrigan não pergunta nada ao GitHub.
- **Memória entre aberturas:** um arquivo `versao.json` na pasta da Morrigan guarda quando conferiu, a
  última versão vista e a última avisada (não é dado pessoal; a desinstalação apaga).
- **Nunca baixa nem instala sozinha:** o `.exe` não tem assinatura, então quem roda é a pessoa.

## Fora

Fala pela voz; baixar ou instalar sozinha; aviso de versões de teste; ver novidades dentro do painel
(a página da Release já mostra as notas).

## Testes

Sem internet de verdade nos testes (resposta do GitHub simulada): versão maior, igual, menor e malformada;
uma por dia; um aviso por versão; desligado não pergunta; link estranho trocado pelo fixo; modo jogo adia.
Documentos: README (o que vai para a internet) e GUIA.
