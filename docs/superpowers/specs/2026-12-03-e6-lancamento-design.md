# Morrigan 0.4.0 — Etapa E6 (lançamento)

Data: 2026-12-03 · Estado: aprovado (desenho curto, sem revisão do construtor)

## Intenção

Fechar a 0.4.0 para você mandar aos amigos que não programam. Eles recebem um link de Release no
GitHub com o `Morrigan.zip` e um guia simples. A instalação tem que funcionar num Windows limpo,
inclusive no painel.

## Decidido por você

- Entrega por **Release no GitHub**: tag `v0.4.0`, página com as novidades e o `Morrigan.zip`
  anexado. Preparo tudo como **rascunho** e só publico com o seu ok.
- O desenho abaixo foi aprovado como está.

## Objetivos

1. **Versão 0.4.0.** `__version__ = "0.4.0"` e `DATA_VERSAO` com o dia do lançamento. README com
   "Versão atual: 0.4.0" e uma seção "Novidades da 0.4.0" em linguagem simples (corvo, painel,
   personalidade, memória, conversa contínua, histórico, habilidades desligáveis, volume). O
   LEIA-ME ganha um resumo de três ou quatro linhas.
2. **WebView2 no instalador.** Um passo novo confere o WebView2 Runtime (chave de registro
   `pv` do cliente `{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}`, por máquina ou por usuário). Se ele
   faltar:
   - baixa o bootstrapper oficial (`https://go.microsoft.com/fwlink/p/?LinkId=2124703`) e roda
     com `/silent /install`;
   - se não der, só avisa que o painel não vai abrir e a instalação segue.

   O parâmetro `-SemWebView2` força o caminho "faltando", para o teste.
3. **Problemas menores que um amigo veria** (adiados da E5b e da E5c), cada um com teste:
   - **"Copiar relatório"** passa a copiar pelo Python (`Api.copiar`, área de transferência do
     Windows), em vez do recurso da página, que a CSP pode bloquear.
   - **Reiniciar pelo painel** chama `reiniciar(abrir_painel=True)` direto. Sai o
     `except TypeError`, que podia reiniciar duas vezes.
   - **Memórias longas:** o painel edita e esquece memórias de até 1500 letras (antes eram 500).
   - **Painel que não abre:** se o processo do painel morrer em menos de 10 s sem ter respondido
     nada, a Morrigan avisa pelo ícone: "O painel não abriu. Veja o GUIA (WebView2)."
   - **Histórico:** uma linha com fuso horário é lida sem fuso, para o "esquece" não falhar.
4. **Documentação revisada de ponta a ponta** (README, GUIA, LEIA-ME):
   - as frases de exemplo do GUIA conferidas contra o `interpretar()` por um teste: cada frase
     entre aspas da tabela de exemplos tem que virar um comando;
   - nenhum "próxima versão" sobrando;
   - nada de a sua cidade.
5. **Teste do instalador no Windows Sandbox** com o pacote novo (`ferramentas/sandbox`), mais uma
   rodada com `-SemWebView2`, para ver o aviso e a instalação terminando.
6. **Release como rascunho:**
   - `gh release create v0.4.0 --draft` com as notas (as Novidades) e o `dist/Morrigan.zip`;
   - a tag só é criada ao publicar;
   - mostro o rascunho e só publico com o seu "sim".

## Fora do escopo

- Instalador `.exe` (Inno Setup e afins). Continua o `instalar.bat`.
- Problemas menores que só aparecem por dentro: threads ociosas, "última resposta" contando a
  fala, corrida rara do "esquecer tudo" com a voz, o atendente rechecando `PEDIDOS`.
- Trocar o GIF do corvo. Depende da sua resposta sobre a origem e a licença.

## Restrições

- As mesmas de sempre: pt-BR, comentários curtos, `ruff --select F`, `pytest`, autor Nidragnnar
  sem atribuição ao Claude.
- Backup dos seus dados antes de qualquer teste que grave neles.
- Nada é publicado (Release, push da tag) sem o seu ok.

## Risco aberto

- **GIF do corvo:** a origem e a licença ainda não foram confirmadas. Ele já está no repositório
  desde a E5a; a Release o espalha mais. Fica registrado na lista do que falta antes de publicar.
