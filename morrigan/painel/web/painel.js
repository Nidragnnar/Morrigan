// Painel da Morrigan: cada seção pede os dados à Morrigan (pywebview.api.pedir) e mostra.
// Tudo que vem dela entra como texto (textContent), nunca como HTML.
'use strict';
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  // cria um elemento: el('li', {class: 'x'}, 'texto', outroElemento)
  function el(tag, props, ...filhos) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') e.className = v;
      else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? '' : v);
    }
    for (const f of filhos) if (f !== null && f !== undefined) e.append(f);
    return e;
  }
  const texto = (sel, t) => { $(sel).textContent = t; };
  const num = (v, casas = 0) => Number(v).toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas });
  const semAcento = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const atalhoBonito = a => (a || '').split('+').map(p => p.length === 1 ? p.toUpperCase() : p[0].toUpperCase() + p.slice(1)).join('+');

  // ----- ponte com a Morrigan -----

  let liberar;
  const pronta = new Promise(r => { liberar = r; });
  if (window.pywebview && window.pywebview.api) liberar();
  window.addEventListener('pywebviewready', () => liberar());

  // erro de script vai para o painel.log (o roteiro de teste confere)
  const avisarErro = t => pronta.then(() => window.pywebview.api.registrar_erro(String(t).slice(0, 300))).catch(() => {});
  window.addEventListener('error', e => avisarErro(`${e.message} (${e.filename}:${e.lineno})`));
  window.addEventListener('unhandledrejection', e => avisarErro(e.reason));

  async function pedir(nome, campos) {
    await pronta;
    try {
      const r = await window.pywebview.api.pedir(nome, campos || {});
      return r && typeof r === 'object' ? r : { ok: false, erro: 'A Morrigan não respondeu.' };
    } catch (e) {
      return { ok: false, erro: 'A Morrigan não respondeu.' };
    }
  }

  function erro(secao, t) {
    const p = $(`#${secao} .erro`);
    if (!p) return;
    p.textContent = t || '';
    p.hidden = !t;
  }

  // ----- navegação -----

  const carregar = {
    geral: carregarGeral, memorias: carregarMemorias, conversas: carregarConversas,
    personalidade: carregarPersonalidade, voz: carregarVoz, habilidades: carregarHabilidades,
    lembretes: carregarLembretes, computador: carregarComputador, config: carregarConfig, diag: carregarDiag,
  };
  let atual = 'geral';

  function abrir(secao) {
    if (!carregar[secao]) return;
    atual = secao;
    $$('nav button').forEach(b => b.dataset.p === secao ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current'));
    $$('.pagina').forEach(p => p.classList.toggle('ativa', p.id === secao));
    $('main').scrollTop = 0;
    carregar[secao]();
  }
  $$('nav button').forEach(b => b.addEventListener('click', () => abrir(b.dataset.p)));

  // ----- estado (vitral, rodapé do menu) -----

  let cfg = {};
  const ESTADOS = {
    esperando: 'Esperando', ouvindo: 'Ouvindo', pensando: 'Pensando', falando: 'Falando', jogo: 'Modo jogo',
  };
  let estado = 'esperando';

  function dicaEsperando() {
    const atalho = atalhoBonito(cfg['escuta.atalho'] || 'ctrl+alt+m');
    if (cfg['escuta.modo'] === 'palavra') return 'Diga "Morrigan".';
    if (cfg['escuta.modo'] === 'atalho') return `Aperte ${atalho}.`;
    return `Diga "Morrigan" ou aperte ${atalho}.`;
  }

  function mostrarEstado(e) {
    if (!ESTADOS[e]) return;
    estado = e;
    document.body.dataset.estado = e;
    texto('#estado-mini', ESTADOS[e].toLowerCase());
    texto('#estado-titulo', ESTADOS[e]);
    texto('#estado-dica', {
      esperando: dicaEsperando(), ouvindo: 'Pode falar.', pensando: 'Um instante.', falando: '',
      jogo: 'A placa de vídeo está livre para o seu jogo.',
    }[e]);
  }

  // eventos ao vivo: estado na hora; o resto recarrega a seção aberta (sem atropelar uma edição)
  let recarga = null;
  let eventosDeEstado = 0; // um resumo pedido antes de um evento não volta o estado para trás
  function evento(e) {
    if (!e || typeof e !== 'object') return;
    if (e.evento === 'assistant.state_changed') { eventosDeEstado++; mostrarEstado(e.estado); return; }
    if (['assistant.command_finished', 'assistant.game_mode_changed', 'assistant.error',
      'assistant.not_understood'].includes(e.evento)) {
      if (!['geral', 'memorias', 'conversas', 'lembretes', 'diag'].includes(atual)) return;
      clearTimeout(recarga);
      recarga = setTimeout(() => {
        if (atual === 'memorias' && $('#m-lista .editando')) return;
        carregar[atual]();
      }, 400);
    }
  }

  // ----- Visão geral -----

  let pedindoResumo = false;
  async function carregarGeral() {
    if (pedindoResumo) return;
    pedindoResumo = true;
    const antes = eventosDeEstado;
    const r = await pedir('resumo');
    pedindoResumo = false;
    if (!r.ok) { erro('geral', r.erro); return; }
    erro('geral', '');
    const d = r.dados;
    texto('#g-modelo', d.modelo || '—');
    const ol = $('#g-ollama');
    ol.textContent = d.ollama ? 'rodando' : 'não responde';
    ol.className = d.ollama ? 'on' : 'mal';
    texto('#g-voz', d.voz || '—');
    texto('#g-jogo', d.jogo ? 'ligado' : 'desligado');
    texto('#g-microfone', d.microfone || '—');
    texto('#g-saida', d.saida || '—');
    texto('#g-corvo', d.corvo || '—');
    texto('#g-acordou', d.acordou || '—');
    $$('.fileira b').forEach(b => { b.title = b.textContent; });
    preencher('#g-lembretes', d.lembretes, l => el('li', {}, el('span', {}, l.texto), el('time', {}, l.quando)),
      'Nenhum lembrete.');
    preencher('#g-feito', d.feito, f => el('li', {}, el('span', { class: f.ok ? null : 'mal' }, f.texto),
      el('time', {}, f.hora)), 'Nada ainda.');
    texto('#g-cpu', `${num(d.processador, 1)}%`);
    texto('#g-mem', `${num(d.memoria_mb)} MB`);
    texto('#g-resposta', d.ultima_resposta === null || d.ultima_resposta === undefined ? '—' : `${num(d.ultima_resposta, 1)} s`);
    const faixa = $('#g-versao');
    faixa.hidden = !d.versao_nova;
    if (d.versao_nova) texto('#g-versao span', `Saiu a versão ${d.versao_nova.versao}`);
    if (eventosDeEstado === antes) mostrarEstado(d.estado);
  }
  // Abre a página da Release que a Morrigan achou; quem baixa e instala é você
  $('#g-versao button').addEventListener('click', async () => {
    const r = await pedir('baixar_versao');
    if (!r.ok) erro('geral', r.erro);
  });

  function preencher(sel, itens, fazer, vazio) {
    const ul = $(sel);
    ul.replaceChildren(...((itens && itens.length) ? itens.map(fazer) : [el('li', { class: 'vazio' }, vazio)]));
  }

  // a cada 5 s, só com a Visão geral aberta e a janela à vista
  setInterval(() => { if (atual === 'geral' && !document.hidden) carregarGeral(); }, 5000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden && atual === 'geral') carregarGeral(); });

  // ----- Memórias -----

  const ASSUNTO = { voce: 'Você', preferencias: 'Preferências', projetos: 'Projetos', pessoas: 'Pessoas', rotina: 'Rotina' };
  let mem = { itens: [], contagem: {}, limite: 300, assuntos: Object.keys(ASSUNTO) };
  let filtro = '';
  let filtroEntidade = '';
  let editando = null;
  const VIA = { voz: 'pela voz', sugestao: 'por sugestão', painel: 'pelo painel', correcao: 'por correção', antes: 'de antes' };
  const dataCurta = iso => { const [a, m, d] = String(iso || '').split('-'); return d && m ? `${d}/${m}` : ''; };

  function quandoCurto(iso) {
    const d = new Date(iso);
    if (!iso || isNaN(d)) return '';
    const hora = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
    const hoje = new Date();
    const ontem = new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate() - 1);
    if (d.toDateString() === hoje.toDateString()) return `hoje, ${hora}`;
    if (d.toDateString() === ontem.toDateString()) return `ontem, ${hora}`;
    return d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
  }

  async function carregarMemorias() {
    const r = await pedir('memorias');
    if (!r.ok) { erro('memorias', r.erro); return; }
    erro('memorias', '');
    mem = r.dados;
    desenharMemorias();
  }

  function desenharMemorias() {
    const total = mem.itens.length;
    texto('#m-conta', `${total} de ${mem.limite} guardadas`);
    $('#m-tudo').disabled = total === 0;
    const chips = [el('button', { 'aria-pressed': String(filtro === ''), onclick: () => { filtro = ''; desenharMemorias(); } }, `Todas (${total})`)];
    for (const a of mem.assuntos) {
      chips.push(el('button', { 'aria-pressed': String(filtro === a), onclick: () => { filtro = a; desenharMemorias(); } },
        `${ASSUNTO[a] || a} (${mem.contagem[a] || 0})`));
    }
    $('#m-filtro').replaceChildren(...chips);
    const ents = mem.entidades || [];
    if (filtroEntidade && !ents.some(e => e.nome === filtroEntidade)) filtroEntidade = '';
    const caixaEnt = $('#m-entidades');
    caixaEnt.hidden = !ents.length;
    caixaEnt.replaceChildren(...ents.map(e => el('button', {
      'aria-pressed': String(filtroEntidade === e.nome),
      onclick: () => { filtroEntidade = filtroEntidade === e.nome ? '' : e.nome; desenharMemorias(); },
    }, `${e.nome} (${e.n})`)));
    const busca = semAcento($('#m-busca').value.trim());
    const itens = mem.itens.filter(m => (!filtro || m.assunto === filtro)
      && (!filtroEntidade || (m.entidades || []).includes(filtroEntidade))
      && (!busca || semAcento(m.texto).includes(busca))).reverse();
    const ul = $('#m-lista');
    if (!total) { ul.replaceChildren(el('li', { class: 'vazio' }, "Nenhuma memória ainda. Diga 'Morrigan, lembra que...'.")); return; }
    if (!itens.length) { ul.replaceChildren(el('li', { class: 'vazio' }, 'Nada encontrado.')); return; }
    ul.replaceChildren(...itens.map(m => m.texto === editando ? linhaEditando(m) : el('li', {},
      el('span', {}, m.texto, detalhesMemoria(m)),
      el('span', { class: 'etiqueta' }, ASSUNTO[m.assunto] || m.assunto || ''),
      el('time', { class: 'fraco' }, quandoCurto(m.quando)),
      el('span', { class: 'acoes' },
        el('button', { onclick: () => { editando = m.texto; desenharMemorias(); $('#m-lista .editando input').focus(); } }, 'Editar'),
        el('button', { onclick: () => esquecer(m.texto) }, 'Esquecer')))));
  }

  // de onde veio, até quando vale e de que projeto/pessoa fala
  function detalhesMemoria(m) {
    const partes = [];
    const via = m.origem && VIA[m.origem.via];
    if (via) partes.push(via);
    if (m.tipo === 'temporaria' && m.validade) partes.push(`até ${dataCurta(m.validade)}`);
    const ents = (m.entidades || []).map(e => el('span', { class: 'etiqueta' }, e));
    if (!partes.length && !ents.length) return null;
    const frase = m.origem && m.origem.frase ? `Você disse: "${m.origem.frase}"` : null;
    return el('small', { class: 'mem-det', title: frase }, partes.join(' · '), ...ents);
  }

  function linhaEditando(m) {
    const campo = el('input', { type: 'text', 'aria-label': 'Editar memória', maxlength: '500' });
    campo.value = m.texto;
    const salvar = async () => {
      const novo = campo.value.trim();
      if (novo === m.texto) { editando = null; desenharMemorias(); return; }
      const r = await pedir('memoria_editar', { antigo: m.texto, novo });
      if (!r.ok) { erro('memorias', r.erro); return; }
      editando = null;
      carregarMemorias();
    };
    const cancelar = () => { editando = null; erro('memorias', ''); desenharMemorias(); };
    campo.addEventListener('keydown', e => { if (e.key === 'Enter') salvar(); if (e.key === 'Escape') cancelar(); });
    return el('li', { class: 'editando' }, campo, el('span', { class: 'acoes' },
      el('button', { class: 'botao', onclick: salvar }, 'Salvar'),
      el('button', { class: 'botao leve', onclick: cancelar }, 'Cancelar')));
  }

  async function esquecer(t) {
    const r = await pedir('memoria_esquecer', { texto: t });
    if (!r.ok) erro('memorias', r.erro);
    carregarMemorias();
  }

  $('#m-busca').addEventListener('input', desenharMemorias);
  $('#m-tudo').addEventListener('click', () => {
    const n = mem.itens.length;
    texto('#m-confirmar-texto', `Esquecer ${n === 1 ? 'a única memória' : `as ${n} memórias`}? Não tem volta.`);
    $('#m-confirmar').hidden = false;
    $('#m-tudo-nao').focus();
  });
  $('#m-tudo-nao').addEventListener('click', () => { $('#m-confirmar').hidden = true; });
  $('#m-tudo-sim').addEventListener('click', async () => {
    $('#m-confirmar').hidden = true;
    const r = await pedir('memoria_esquecer_tudo');
    if (!r.ok) erro('memorias', r.erro);
    carregarMemorias();
  });

  // ----- Conversas -----

  // histórico de 30 dias, de 7 em 7 dias com conversa ("Mais antigos" busca o resto)
  let tipoConversa = 'todos';
  let acaoConversa = '';
  let maisAntigo = '';
  let esperaBusca = null;
  let pedidoConversa = 0;

  function desenharTroca(t) {
    return [
      el('div', { class: 'fala voce' }, el('small', {}, `Você, ${t.hora}`), t.voce),
      el('div', { class: 'fala ela' }, el('small', {}, 'Morrigan'), t.ela || '(sem resposta falada)',
        t.acao ? el('br') : null,
        t.acao ? el('span', { class: 'cmd' }, t.acao === 'personalizado' ? 'comando seu' : `comando: ${t.acao.split('_').join(' ')}`) : null),
    ];
  }

  async function carregarConversas(continuar) {
    if (!continuar) await lerConfig();
    $$('#c-tipo button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.t === tipoConversa)));
    const busca = $('#c-busca').value.trim();
    const meu = ++pedidoConversa;  // resposta velha (busca digitada depois) é ignorada
    const r = await pedir('historico', { busca, tipo: tipoConversa, antes: continuar ? maisAntigo : '', acao: acaoConversa });
    if (meu !== pedidoConversa) return;
    if (!r.ok) { erro('conversas', r.erro); return; }
    erro('conversas', '');
    const d = r.dados;
    const sel = $('#c-acao');
    const acoes = d.acoes || [];
    if (acaoConversa && !acoes.some(a => a.acao === acaoConversa)) acoes.unshift({ acao: acaoConversa, nome: acaoConversa, n: 0 });
    sel.replaceChildren(el('option', { value: '' }, 'Todas as ações'),
      ...acoes.map(a => el('option', { value: a.acao }, `${a.nome} (${a.n})`)));
    sel.value = acaoConversa;
    sel.hidden = !acoes.length;
    const caixa = $('#c-lista');
    const partes = d.dias.flatMap(dia => [
      el('h2', { class: 'dia' }, dia.titulo),
      ...dia.trocas.flatMap(desenharTroca),
      dia.cortado ? el('p', { class: 'fraco' }, 'Dia com muitas conversas: mostrando as mais recentes.') : null,
    ].filter(Boolean));
    if (continuar) caixa.append(...partes);
    else caixa.replaceChildren(...partes);
    if (d.dias.length) maisAntigo = d.dias[d.dias.length - 1].dia;
    $('#c-mais').hidden = !d.mais;
    if (!caixa.children.length) {
      caixa.replaceChildren(el('p', { class: 'vazio-texto' },
        busca || tipoConversa !== 'todos' || acaoConversa ? 'Nada encontrado.' : d.gravando ? 'Nenhuma conversa guardada ainda.' : 'Nenhuma conversa guardada: a gravação está desligada.'));
    }
    texto('#c-conta', d.gravando ? 'Últimos 30 dias' : 'Gravação desligada');
  }

  $('#c-busca').addEventListener('input', () => {
    clearTimeout(esperaBusca);
    esperaBusca = setTimeout(() => carregarConversas(), 300);
  });
  $$('#c-tipo button').forEach(b => b.addEventListener('click', () => { tipoConversa = b.dataset.t; carregarConversas(); }));
  $('#c-mais').addEventListener('click', () => carregarConversas(true));
  $('#c-acao').addEventListener('change', e => { acaoConversa = e.target.value; carregarConversas(); });
  $('#c-apagar').addEventListener('click', () => { $('#c-confirmar').hidden = false; $('#c-apagar-nao').focus(); });
  $('#c-apagar-nao').addEventListener('click', () => { $('#c-confirmar').hidden = true; });
  $('#c-apagar-sim').addEventListener('click', async () => {
    $('#c-confirmar').hidden = true;
    const r = await pedir('historico_apagar');
    if (!r.ok) erro('conversas', r.erro);
    carregarConversas();
  });

  // ----- configurações (valores, chips e chaves) -----

  async function lerConfig() {
    const r = await pedir('config');
    if (!r.ok) return r;
    cfg = r.dados;
    marcar();
    if (estado === 'esperando') mostrarEstado('esperando');
    return r;
  }

  function marcar() {
    $$('.opcoes[data-chave]').forEach(g => $$('button', g).forEach(b =>
      b.setAttribute('aria-pressed', String(String(cfg[g.dataset.chave]) === b.dataset.v))));
    $$('.chave[data-chave]').forEach(s => s.setAttribute('aria-checked', String(!!cfg[s.dataset.chave])));
    $('#c-inicio').setAttribute('aria-checked', String(!!cfg.inicio_windows));
    $$('.jeito').forEach(j => j.setAttribute('aria-checked', String(cfg['personalidade.intensidade'] === j.dataset.jeito)));
  }

  let precisaReiniciar = false;
  function mostrarReiniciar() {
    precisaReiniciar = true;
    $$('.reiniciar').forEach(f => { f.hidden = false; });
  }
  $$('.reiniciar button').forEach(b => b.addEventListener('click', async () => {
    $$('.reiniciar button').forEach(x => { x.disabled = true; });
    const r = await pedir('reiniciar');
    if (!r.ok) { erro(atual, r.erro); $$('.reiniciar button').forEach(x => { x.disabled = false; }); return; }
    $$('.reiniciar span').forEach(s => { s.textContent = 'Reiniciando... o painel volta sozinho.'; });
  }));

  async function mudar(chave, valor) {
    const r = await pedir('config_mudar', { chave, valor });
    if (!r.ok) { erro(atual, r.erro); marcar(); return false; }
    erro(atual, '');
    cfg[chave] = valor;
    marcar();
    if (r.dados && r.dados.reiniciar) mostrarReiniciar();
    if (chave === 'voz.motor') desenharVoz();
    return true;
  }

  document.addEventListener('click', ev => {
    const b = ev.target.closest('.opcoes[data-chave] button');
    if (b) {
      const grupo = b.parentElement;
      const v = 'numero' in grupo.dataset ? Number(b.dataset.v) : b.dataset.v;
      if (String(cfg[grupo.dataset.chave]) !== b.dataset.v) mudar(grupo.dataset.chave, v);
      return;
    }
    const s = ev.target.closest('.chave[data-chave]');
    if (s) mudar(s.dataset.chave, s.getAttribute('aria-checked') !== 'true');
  });

  // ----- Personalidade -----

  // (sarcasmo, formalidade, humor, objetividade) de cada atalho, iguais ao config.py
  const EIXOS = ['sarcasmo', 'formalidade', 'humor', 'objetividade'];
  const ATALHOS = { sobria: [0, 2, 0, 4], discreta: [1, 2, 2, 2], afiada: [3, 2, 2, 2] };
  const NIVEIS = {
    sarcasmo: ['Nenhum', 'Leve', 'Moderado', 'Frequente', 'Afiado'],
    formalidade: ['Bem solta', 'Informal', 'Neutra', 'Educada', 'Formal'],
    humor: ['Séria', 'Pouco', 'Moderado', 'Bem-humorada', 'Engraçada'],
    objetividade: ['Comenta à vontade', 'Comenta', 'Equilibrada', 'Direta', 'Só o essencial'],
  };

  function eixosNaTela() {
    const jeito = cfg['personalidade.intensidade'] || 'discreta';
    return ATALHOS[jeito] || EIXOS.map(e => cfg[`personalidade.${e}`] ?? 2);
  }

  function desenharPersonalidade() {
    const valores = eixosNaTela();
    EIXOS.forEach((e, i) => {
      $(`#p-${e}`).value = String(valores[i]);
      texto(`#p-${e}-nivel`, NIVEIS[e][valores[i]]);
    });
    $('#p-personalizada').hidden = cfg['personalidade.intensidade'] !== 'personalizada';
    const caixa = $('#p-instrucoes');
    if (document.activeElement !== caixa) caixa.value = cfg['personalidade.instrucoes'] || '';
    texto('#p-instrucoes-conta', `${caixa.value.length} de 300 letras`);
  }

  async function carregarPersonalidade() {
    const r = await lerConfig();
    erro('personalidade', r.ok ? '' : r.erro);
    desenharPersonalidade();
  }
  $$('.jeito').forEach(j => j.addEventListener('click', async () => {
    if (cfg['personalidade.intensidade'] !== j.dataset.jeito) await mudar('personalidade.intensidade', j.dataset.jeito);
    desenharPersonalidade();
  }));
  $$('[data-eixo]').forEach(barra => {
    barra.addEventListener('input', () => texto(`#p-${barra.dataset.eixo}-nivel`, NIVEIS[barra.dataset.eixo][Number(barra.value)]));
    barra.addEventListener('change', async () => {
      // mexeu numa barra: grava as quatro e vira "personalizada"
      const valores = EIXOS.map(e => Number($(`#p-${e}`).value));
      for (const [i, e] of EIXOS.entries()) {
        if (cfg[`personalidade.${e}`] !== valores[i] && !(await mudar(`personalidade.${e}`, valores[i]))) { desenharPersonalidade(); return; }
      }
      if (cfg['personalidade.intensidade'] !== 'personalizada') await mudar('personalidade.intensidade', 'personalizada');
      desenharPersonalidade();
    });
  });
  $('#p-instrucoes').addEventListener('keydown', e => { if (e.key === 'Enter') e.preventDefault(); });
  $('#p-instrucoes').addEventListener('input', e => texto('#p-instrucoes-conta', `${e.target.value.length} de 300 letras`));
  $('#p-instrucoes').addEventListener('change', async e => {
    const t = e.target.value.split(/\s+/).join(' ').trim().slice(0, 300);  // sem quebra de linha
    if (t !== (cfg['personalidade.instrucoes'] || '')) await mudar('personalidade.instrucoes', t);
    desenharPersonalidade();
  });
  $('#p-ouvir').addEventListener('click', async () => {
    const jeito = cfg['personalidade.intensidade'] || 'discreta';
    const r = await pedir('personalidade_exemplo', { jeito });
    if (!r.ok) { erro('personalidade', r.erro); return; }
    erro('personalidade', '');
    texto('#p-frase', `“${r.dados.frase}”`);
  });

  // ----- Voz e áudio -----

  const KOKORO = { pf_dora: 'Dora (feminina)', pm_alex: 'Alex (masculina)', pm_santa: 'Santa (masculina)' };
  let vozes = { piper: [], kokoro: [], windows: [] };
  let dispositivos = { microfones: [] };

  async function carregarVoz() {
    const [c, v, d] = await Promise.all([lerConfig(), pedir('vozes'), pedir('dispositivos')]);
    const falha = [c, v, d].find(r => !r.ok);
    erro('voz', falha ? falha.erro : '');
    if (v.ok) vozes = v.dados;
    if (d.ok) dispositivos = d.dados;
    if (precisaReiniciar) mostrarReiniciar();
    desenharVoz();
    carregarDono();
  }

  // ----- voz do dono: quem ela atende e a nota das últimas falas -----
  const ONDE = { nome: 'chamou o nome', pedido: 'pedido', interrupcao: 'falou por cima' };
  let pedindoDono = false;

  function limiteTexto(v) {
    return `mínimo ${num(v, 2)}; abaixe se ela te ignorar, suba se a TV passar`;
  }

  async function carregarDono() {
    // não desfaz o "Esquecer mesmo?" nem mexe no rigor enquanto a pessoa arrasta
    if (pedindoDono || $('#vd-lista [data-certeza="sim"]') || document.activeElement === $('#v-limite')) return;
    pedindoDono = true;
    try {
      const r = await pedir('voz_dono');
      if (!r.ok) { erro('voz', r.erro); return; }
      const d = r.dados;
      $('#v-limite').value = String(d.limite);
      texto('#v-limite-texto', limiteTexto(d.limite));
      let estado;
      if (!d.vozes.length) estado = 'Nenhuma voz aprendida: ela atende todo mundo. Clique em "Aprender uma voz" ou diga "Morrigan, aprende a minha voz".';
      else if (!d.ligado) estado = 'Desligado: ela atende todo mundo.';
      else if (!d.modelo) estado = 'Falta o arquivo do modelo (26 MB): ela atende todo mundo até aprender uma voz de novo.';
      else estado = 'Ligado: só atende as vozes abaixo. Falas curtas ("sim", "para") passam sem conferir.';
      texto('#vd-estado', estado);
      preencher('#vd-lista', d.vozes, v => {
        const esquecer = el('button', { class: 'botao leve' }, 'Esquecer');
        esquecer.addEventListener('click', () => esquecerVoz(v.nome, esquecer));
        return el('li', {}, el('span', {}, el('b', {}, v.nome), el('br'),
          el('span', { class: 'fraco' }, `aprendida em ${dataCurta(String(v.criada).slice(0, 10))}`)), el('span', { class: 'direita' }, esquecer));
      }, 'Nenhuma voz.');
      preencher('#vd-ultimas', d.ultimas.slice().reverse(), u => el('li', {},
        el('span', {}, `${u.aceita ? (u.nome || 'Conhecida') : 'Voz de fora (ignorada)'} · ${ONDE[u.onde] || u.onde}`),
        el('span', { class: 'direita' }, el('b', { class: u.aceita ? '' : 'mal' }, num(u.nota, 2)), ' ', el('time', {}, u.hora))),
        'Nenhuma fala conferida ainda.');
    } finally {
      pedindoDono = false;
    }
  }

  async function esquecerVoz(nome, botao) {
    if (botao.dataset.certeza !== 'sim') {  // pede um segundo clique (sem janela de confirmação)
      botao.dataset.certeza = 'sim';
      botao.textContent = 'Esquecer mesmo?';
      setTimeout(() => { botao.dataset.certeza = ''; botao.textContent = 'Esquecer'; }, 4000);
      return;
    }
    const r = await pedir('voz_dono_esquecer', { nome });
    if (!r.ok) erro('voz', r.erro);
    carregarDono();
  }

  $('#vd-aprender').addEventListener('click', async () => {
    const r = await pedir('voz_dono_aprender');
    if (!r.ok) { erro('voz', r.erro); return; }
    texto('#vd-estado', 'Ela vai perguntar o nome e falar 3 frases: repita cada uma depois do bipe, com a voz de sempre.');
  });
  $('#v-limite').addEventListener('input', e => texto('#v-limite-texto', limiteTexto(Number(e.target.value))));
  $('#v-limite').addEventListener('change', e => mudar('voz_dono.limite', Math.round(Number(e.target.value) * 100) / 100));
  setInterval(() => { if (atual === 'voz' && !document.hidden) carregarDono(); }, 3000);

  function opcao(valor, rotulo, atual) {
    const o = el('option', { value: valor }, rotulo);
    o.selected = valor === atual;
    return o;
  }

  function desenharVoz() {
    const motor = cfg['voz.motor'] || 'piper';
    const sel = $('#v-voz');
    const vel = $('#v-vel');
    if (motor === 'piper') {
      const atualV = cfg['voz.piper_modelo'];
      const lista = vozes.piper.includes(atualV) || !atualV ? vozes.piper : [atualV, ...vozes.piper];
      sel.replaceChildren(...lista.map(p => opcao(p, (p.split('/').pop().split('-')[1] || p), atualV)));
      vel.value = String(1 / (cfg['voz.piper_lentidao'] || 1));
    } else if (motor === 'kokoro') {
      sel.replaceChildren(...vozes.kokoro.map(k => opcao(k, KOKORO[k] || k, cfg['voz.kokoro_voz'])));
      vel.value = String(cfg['voz.kokoro_velocidade'] || 1);
    } else {
      sel.replaceChildren(...(vozes.windows.length ? vozes.windows : ['padrão']).map(w => opcao(w, w, w)));
      vel.value = '1';
    }
    sel.disabled = motor === 'windows';
    vel.disabled = motor === 'windows';
    texto('#v-vel-texto', motor === 'windows' ? 'A do Windows' : `${num(vel.value, 2)}×`);
    const volume = cfg['voz.volume'] || 1;
    $('#v-volume').value = String(volume);
    texto('#v-volume-texto', `${num(volume * 100)}%; só a voz dela, não o Windows`);
    const mic = cfg['ouvido.microfone'] || '';
    const mics = dispositivos.microfones.includes(mic) || !mic ? dispositivos.microfones : [mic, ...dispositivos.microfones];
    $('#v-mic').replaceChildren(opcao('', 'Padrão do Windows', mic), ...mics.map(m => opcao(m, m, mic)));
    const limiar = cfg['escuta.limiar_fala'] || 0;
    $('#v-sens').value = limiar ? 'manual' : 'auto';
    $('#v-limiar').hidden = !limiar;
    $('#v-limiar').value = String(limiar || 300);
    const pausa = cfg['escuta.silencio_fim'] || 0.6;
    $('#v-pausa').value = String(pausa);
    texto('#v-pausa-texto', `${num(pausa, 1)} s; menor responde mais rápido`);
  }

  const lentidao = v => Math.min(2, Math.max(0.5, Math.round(100 / v) / 100));

  $('#v-voz').addEventListener('change', e => {
    const motor = cfg['voz.motor'];
    if (motor === 'piper') mudar('voz.piper_modelo', e.target.value);
    else if (motor === 'kokoro') mudar('voz.kokoro_voz', e.target.value);
  });
  $('#v-vel').addEventListener('input', e => texto('#v-vel-texto', `${num(e.target.value, 2)}×`));
  $('#v-vel').addEventListener('change', e => {
    const v = Number(e.target.value);
    if (cfg['voz.motor'] === 'piper') mudar('voz.piper_lentidao', lentidao(v));
    else if (cfg['voz.motor'] === 'kokoro') mudar('voz.kokoro_velocidade', Math.round(v * 100) / 100);
  });
  $('#v-ouvir').addEventListener('click', async () => {
    const motor = cfg['voz.motor'] || 'piper';
    const v = Number($('#v-vel').value);
    const velocidade = motor === 'piper' ? lentidao(v) : motor === 'kokoro' ? Math.round(v * 100) / 100 : 1;
    texto('#v-ouvir-texto', '');
    const r = await pedir('voz_testar', { motor, voz: $('#v-voz').value || '', velocidade });
    if (!r.ok) { erro('voz', r.erro); return; }
    erro('voz', '');
    if (r.dados && r.dados.carregando) {
      texto('#v-ouvir-texto', 'Carregando a voz...');
      setTimeout(() => texto('#v-ouvir-texto', ''), 8000);
    }
  });
  $('#v-volume').addEventListener('input', e => texto('#v-volume-texto', `${num(Number(e.target.value) * 100)}%; só a voz dela, não o Windows`));
  $('#v-volume').addEventListener('change', e => mudar('voz.volume', Math.round(Number(e.target.value) * 100) / 100));
  $('#v-mic').addEventListener('change', e => mudar('ouvido.microfone', e.target.value));
  $('#v-sens').addEventListener('change', e => {
    const manual = e.target.value === 'manual';
    $('#v-limiar').hidden = !manual;
    if (manual) mudar('escuta.limiar_fala', Math.round(Number($('#v-limiar').value) || 300));
    else mudar('escuta.limiar_fala', 0);
  });
  $('#v-limiar').addEventListener('change', e => {
    const v = Math.round(Number(e.target.value));
    if (v >= 1 && v <= 5000) mudar('escuta.limiar_fala', v);
    else { erro('voz', 'Use um número de 1 a 5000.'); desenharVoz(); }
  });
  $('#v-pausa').addEventListener('input', e => texto('#v-pausa-texto', `${num(e.target.value, 1)} s; menor responde mais rápido`));
  $('#v-pausa').addEventListener('change', e => mudar('escuta.silencio_fim', Math.round(Number(e.target.value) * 10) / 10));

  // ----- Habilidades -----

  // um cartão por módulo: chave liga/desliga e as opções que o módulo já tem
  function campoTexto(rotulo, dica, valor, max, gravar) {
    const id = `h-${rotulo.split(' ').join('-').toLowerCase()}`;
    const i = el('input', { id, type: 'text', maxlength: String(max), spellcheck: 'false' });
    i.value = valor;
    i.addEventListener('change', () => gravar(i));
    return el('div', { class: 'campo' }, el('label', { for: id }, rotulo, el('small', {}, dica)), i);
  }

  function chaveHab(rotulo, ligada, desabilitada, clicar) {
    const b = el('button', { class: 'chave', role: 'switch', 'aria-label': rotulo, 'aria-checked': String(ligada),
      disabled: desabilitada, title: desabilitada ? 'A Morrigan não pode ser desligada' : null });
    b.addEventListener('click', clicar);
    return b;
  }

  function opcoesDoModulo(h) {
    if (h.modulo === 'informacoes') {
      return [campoTexto('Cidade do clima', 'Ex.: Toledo', cfg['clima.cidade'] || '', 60, async i => {
        if (!(await mudar('clima.cidade', i.value.trim()))) i.value = cfg['clima.cidade'] || '';
      })];
    }
    if (h.modulo === 'memoria') {
      return [el('div', { class: 'campo' }, el('span', {}, 'Sugestões pausadas até amanhã', el('small', {}, 'Ela não oferece guardar nada hoje')),
        chaveHab('Sugestões pausadas até amanhã', !!h.pausada, false, async () => {
          const r = await pedir('memoria_pausar', { ligar: !h.pausada });
          if (!r.ok) erro('habilidades', r.erro);
          carregarHabilidades();
        }))];
    }
    if (h.modulo === 'morrigan') {
      return [
        el('div', { class: 'campo' }, el('span', {}, 'Modo jogo automático', el('small', {}, 'Libera a placa quando você joga')),
          el('button', { class: 'chave', role: 'switch', 'data-chave': 'jogo.automatico', 'aria-label': 'Modo jogo automático',
            'aria-checked': String(!!cfg['jogo.automatico']) })),
        campoTexto('Cérebro leve', 'Usado no modo jogo', cfg['jogo.modelo_leve'] || '', 60, async i => {
          if (!(await mudar('jogo.modelo_leve', i.value.trim()))) i.value = cfg['jogo.modelo_leve'] || '';
        }),
        campoTexto('Jogos', 'Programas .exe, separados por vírgula', (cfg['jogo.processos'] || []).join(', '), 600, async i => {
          const lista = i.value.split(',').map(p => p.trim()).filter(Boolean);
          if (!(await mudar('jogo.processos', lista))) i.value = (cfg['jogo.processos'] || []).join(', ');
        }),
      ];
    }
    return [];
  }

  async function carregarHabilidades() {
    const [c, r] = await Promise.all([lerConfig(), pedir('habilidades')]);
    if (!r.ok || !c.ok) { erro('habilidades', (r.ok ? c : r).erro); return; }
    erro('habilidades', '');
    if (precisaReiniciar) mostrarReiniciar();
    const ligadas = r.dados.filter(h => h.ligada).length;
    texto('#h-conta', `${ligadas} de ${r.dados.length} ligadas`);
    $('#h-lista').replaceChildren(...r.dados.map(h => el('li', { class: h.ligada ? '' : 'desligada' },
      el('div', { class: 'hab-cabeca' },
        el('b', {}, h.nome),
        chaveHab(`${h.nome} ligada`, h.ligada, !h.desligavel, async () => {
          const atuais = cfg['habilidades.desligadas'] || [];
          const novas = h.ligada ? [...atuais, h.modulo] : atuais.filter(m => m !== h.modulo);
          await mudar('habilidades.desligadas', novas);
          carregarHabilidades();
        })),
      el('span', {}, h.faz), el('q', {}, h.exemplo),
      ...opcoesDoModulo(h))));
  }

  // ----- Computador (E7) -----

  const tamanho = b => {
    if (b === null || b === undefined) return '—';
    const gb = b / 2 ** 30;
    return gb >= 1 ? `${num(gb, gb >= 10 ? 0 : 1)} GB` : `${num(b / 2 ** 20)} MB`;
  };
  const pct = v => (v === null || v === undefined ? '—' : `${num(v, v < 10 ? 1 : 0)}%`);
  let pedindoPC = false;

  async function carregarComputador() {
    if (pedindoPC) return;
    pedindoPC = true;
    const r = await pedir('computador');
    pedindoPC = false;
    if (atual !== 'computador') return;
    if (!r.ok) { erro('computador', r.erro); return; }
    erro('computador', '');
    const d = r.dados;
    texto('#pc-cpu', pct(d.processador));
    texto('#pc-ram', pct(d.ram_pct));
    texto('#pc-ram-det', d.ram_total ? `memória (${tamanho(d.ram_usada)} de ${tamanho(d.ram_total)})` : 'memória');
    const p = d.placa || {};
    texto('#pc-placa', p.total && p.usada !== null && p.usada !== undefined ? pct(100 * p.usada / p.total) : '—');
    texto('#pc-placa-det', p.total && p.usada !== null && p.usada !== undefined
      ? `placa de vídeo (${tamanho(p.usada)} de ${tamanho(p.total)})` : 'placa de vídeo');
    preencher('#pc-pesando', d.pesando, c => el('li', {}, el('span', { class: 'mal' }, c[0].toUpperCase() + c.slice(1))), 'Nada pesando agora.');
    preencher('#pc-top-cpu', d.processador_top, ([n, v]) => el('li', {}, el('span', {}, n), el('b', {}, pct(v))), 'Juntando dados...');
    preencher('#pc-top-ram', d.memoria_top, ([n, b]) => el('li', {}, el('span', {}, n), el('b', {}, tamanho(b))), '—');
    preencher('#pc-discos', d.discos, x => el('li', {},
      el('span', {}, x.letra + (x.sistema ? ' (Windows)' : '')),
      el('span', { class: x.total && x.livre < 0.1 * x.total ? 'mal' : null }, `${tamanho(x.livre)} livres de ${tamanho(x.total)}`)), '—');
    const linhas = [];
    if (d.ollama === false) linhas.push(el('li', {}, el('span', { class: 'mal' }, 'O Ollama não responde.')));
    else if (d.cerebro) {
      const naPlaca = d.cerebro.tamanho ? Math.round(100 * d.cerebro.na_placa / d.cerebro.tamanho) : 0;
      linhas.push(el('li', {}, el('span', {}, d.cerebro.modelo), el('span', {}, tamanho(d.cerebro.tamanho))));
      linhas.push(el('li', {}, el('span', {}, 'Na placa de vídeo'), el('span', {}, `${num(Math.min(100, naPlaca))}%`)));
    } else if (d.ollama === true) linhas.push(el('li', { class: 'vazio' }, 'Fora da memória agora (carrega na próxima pergunta).'));
    else linhas.push(el('li', { class: 'vazio' }, 'Não consegui perguntar ao Ollama agora.'));
    if (d.mudo) linhas.push(el('li', {}, el('span', { class: 'mal' }, 'O som está no mudo.')));
    $('#pc-cerebro').replaceChildren(...linhas);
  }

  // a cada 2 s, só com a seção Computador aberta e a janela à vista (fechada, nada roda)
  setInterval(() => { if (atual === 'computador' && !document.hidden) carregarComputador(); }, 2000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden && atual === 'computador') carregarComputador(); });

  // ----- Lembretes e rotinas -----

  const TIPO = { timer: 'Timer', alarme: 'Alarme', lembrete: 'Lembrete' };

  async function carregarLembretes() {
    const [l, r] = await Promise.all([pedir('lembretes'), pedir('rotinas')]);
    const falha = [l, r].find(x => !x.ok);
    erro('lembretes', falha ? falha.erro : '');
    if (l.ok) {
      preencher('#l-lista', l.dados, i => el('li', {}, el('span', {}, i.texto || TIPO[i.tipo] || 'Lembrete'),
        el('span', { class: 'direita' }, el('time', {}, i.quando),
          el('button', { class: 'botao perigo', onclick: () => cancelar(i.item) }, 'Cancelar'))),
      "Nenhum lembrete. Diga 'Morrigan, me lembra...' ou crie aqui.");
    }
    if (r.ok) {
      preencher('#r-lista', r.dados, ro => {
        const botao = el('button', { class: 'botao leve' }, 'Rodar');
        botao.addEventListener('click', () => rodar(ro.nome, botao));
        const apagar = el('button', { class: 'botao leve' }, 'Apagar');
        apagar.addEventListener('click', () => apagarRotina(ro.nome, apagar));
        return el('li', {}, el('span', {}, el('b', {}, ro.nome), el('br'), el('span', { class: 'fraco' }, ro.passos.join(', '))),
          el('span', { class: 'direita' }, botao,
            el('button', { class: 'botao leve', onclick: () => editarRotina(ro) }, 'Editar'), apagar));
      }, 'Nenhuma rotina. Crie uma em "Nova rotina".');
    }
  }

  async function cancelar(item) {
    const r = await pedir('lembrete_cancelar', { item });
    if (!r.ok) erro('lembretes', r.erro);
    carregarLembretes();
  }

  // ----- editor de rotinas (E7): só passos que as regras entendem -----

  let rotinaAntiga = '';
  let esperaValidar = null;

  function linhaPasso(valor) {
    const campo = el('input', { type: 'text', maxlength: '120', 'aria-label': 'Passo', placeholder: 'abre o Chrome' });
    campo.value = valor || '';
    campo.addEventListener('input', validarDepois);
    const li = el('li', {}, el('span', { class: 'passo' }, campo,
      el('button', { type: 'button', title: 'Subir', 'aria-label': 'Subir passo', onclick: () => {
        if (li.previousElementSibling) { li.parentNode.insertBefore(li, li.previousElementSibling); validarDepois(); }
      } }, '↑'),
      el('button', { type: 'button', title: 'Tirar', 'aria-label': 'Tirar passo', onclick: () => { li.remove(); validarDepois(); } }, '×')),
    el('span', { class: 'nota' }));
    return li;
  }

  function abrirEditor(nome, passos) {
    rotinaAntiga = nome;
    $('#r-nome').value = nome;
    $('#r-passos').replaceChildren(...(passos.length ? passos : ['']).map(linhaPasso));
    $('#r-editor').hidden = false;
    erro('lembretes', '');
    validar();
    $('#r-nome').focus();
  }
  const editarRotina = ro => abrirEditor(ro.nome, ro.passos);
  const passosDoEditor = () => $$('#r-passos input').map(i => i.value);

  function validarDepois() { clearTimeout(esperaValidar); esperaValidar = setTimeout(validar, 350); }

  async function validar() {
    const passos = passosDoEditor();
    const r = await pedir('rotina_validar', { passos, nome: rotinaAntiga });
    if (!r.ok) return;
    const agora = passosDoEditor();
    if (agora.length !== passos.length || agora.some((p, i) => p !== passos[i])) return; // mudou no meio
    $$('#r-passos .nota').forEach((n, i) => {
      const p = r.dados.passos[i];
      const vazio = !passos[i].trim();
      n.textContent = p && !vazio ? p.nota : '';
      n.classList.toggle('mal', Boolean(p && !p.ok && !vazio));
    });
  }

  $('#r-nova').addEventListener('click', () => abrirEditor('', []));
  $('#r-mais-passo').addEventListener('click', () => {
    if ($$('#r-passos li').length >= 15) { erro('lembretes', 'No máximo 15 passos.'); return; }
    const li = linhaPasso('');
    $('#r-passos').append(li);
    $('input', li).focus();
  });
  $('#r-cancelar').addEventListener('click', () => { $('#r-editor').hidden = true; erro('lembretes', ''); });
  $('#r-salvar').addEventListener('click', async () => {
    const nome = $('#r-nome').value.trim();
    const passos = passosDoEditor().map(p => p.trim()).filter(Boolean);
    if (!nome) { erro('lembretes', 'Dê um nome à rotina.'); $('#r-nome').focus(); return; }
    if (!passos.length) { erro('lembretes', 'A rotina precisa de pelo menos um passo.'); return; }
    const botao = $('#r-salvar');
    if (botao.disabled) return;
    botao.disabled = true; // um clique duplo não grava duas vezes
    const r = await pedir('rotina_salvar', { nome, passos, antigo: rotinaAntiga });
    botao.disabled = false;
    if (!r.ok) { erro('lembretes', r.erro); validar(); return; }
    $('#r-editor').hidden = true;
    carregarLembretes();
  });

  // apagar pede um segundo clique (sem janela de confirmação)
  async function apagarRotina(nome, botao) {
    if (botao.dataset.certeza !== 'sim') {
      botao.dataset.certeza = 'sim';
      botao.textContent = 'Apagar mesmo?';
      setTimeout(() => { botao.dataset.certeza = ''; botao.textContent = 'Apagar'; }, 4000);
      return;
    }
    const r = await pedir('rotina_apagar', { nome });
    if (!r.ok) erro('lembretes', r.erro);
    if (rotinaAntiga === nome) $('#r-editor').hidden = true;
    carregarLembretes();
  }

  async function rodar(nome, botao) {
    botao.disabled = true;
    botao.textContent = 'Rodando...';
    const r = await pedir('rotina_rodar', { nome });
    if (!r.ok) erro('lembretes', r.erro);
    setTimeout(() => { botao.disabled = false; botao.textContent = 'Rodar'; }, 3000);
  }

  $('#l-novo').addEventListener('submit', async e => {
    e.preventDefault();
    const t = $('#l-texto').value.trim();
    const quando = $('#l-quando').value.trim();
    if (!t) { erro('lembretes', 'Escreva o que lembrar.'); $('#l-texto').focus(); return; }
    if (!quando) { erro('lembretes', 'Escreva quando.'); $('#l-quando').focus(); return; }
    const r = await pedir('lembrete_criar', { texto: t, quando });
    if (!r.ok) { erro('lembretes', r.erro); return; }
    $('#l-texto').value = '';
    $('#l-quando').value = '';
    carregarLembretes();
  });

  // ----- Configurações -----

  async function carregarConfig() {
    const r = await lerConfig();
    erro('config', r.ok ? '' : r.erro);
    if (precisaReiniciar) mostrarReiniciar();
    $('#c-atalho').value = cfg['escuta.atalho'] || '';
    const modelo = cfg['cerebro.modelo'] || '';
    const modelos = (cfg.modelos || []).includes(modelo) || !modelo ? (cfg.modelos || []) : [modelo, ...cfg.modelos];
    $('#c-cerebro').replaceChildren(...modelos.map(m => opcao(m, m, modelo)));
  }

  $('#c-atalho').addEventListener('change', async e => {
    const v = e.target.value.toLowerCase().replace(/\s+/g, '');
    if (!(await mudar('escuta.atalho', v))) e.target.value = cfg['escuta.atalho'] || '';
    else e.target.value = v;
  });
  $('#c-cerebro').addEventListener('change', e => mudar('cerebro.modelo', e.target.value));
  $('#c-inicio').addEventListener('click', async () => {
    const ligar = $('#c-inicio').getAttribute('aria-checked') !== 'true';
    const r = await pedir('inicio_windows', { ligar });
    if (!r.ok) { erro('config', r.erro); return; }
    erro('config', '');
    cfg.inicio_windows = ligar;
    marcar();
  });

  // ----- Diagnóstico -----

  const SERVICO = {
    ollama: 'Ollama', microfone: 'Microfone', saida: 'Saída de áudio', corvo: 'Corvo', morrigan: 'Morrigan',
    reconhecimento: 'Reconhecimento',
  };
  let diag = null;

  async function carregarDiag() {
    const r = await pedir('diagnostico');
    if (!r.ok) { erro('diag', r.erro); return; }
    erro('diag', '');
    diag = r.dados;
    $('#d-servicos').replaceChildren(...Object.entries(SERVICO).map(([k, nome]) => {
      const s = diag.servicos[k] || { ok: false, texto: '—' };
      return el('div', {}, el('span', {}, nome), el('b', { class: s.ok ? 'on' : 'mal' }, s.texto));
    }));
    preencher('#d-erros', diag.erros, e => el('li', {}, el('span', { class: 'mal' }, e.texto), el('time', {}, e.hora)),
      'Nenhum erro recente.');
    const n = diag.nao_entendi;
    texto('#d-nao-entendi', n ? `${n} ${n === 1 ? 'vez' : 'vezes'} hoje. Ouvi o nome, mas o pedido veio vazio ou sem sentido.`
      : 'Nenhuma vez hoje.');
    preencher('#d-comandos', diag.comandos, c => el('li', {}, el('span', {}, c.acao.replace(/_/g, ' ')),
      el('span', { class: 'direita' }, el('span', { class: c.ok ? 'on' : 'mal' }, c.ok ? 'ok' : 'falhou'), el('time', {}, c.hora))),
    'Nenhum comando ainda.');
  }

  function relatorio() {
    const linhas = [`Relatório da Morrigan, ${new Date().toLocaleString('pt-BR')}`, '', 'Serviços:'];
    for (const [k, nome] of Object.entries(SERVICO)) {
      const s = diag.servicos[k];
      if (s) linhas.push(`- ${nome}: ${s.texto}${s.ok ? '' : ' (problema)'}`);
    }
    linhas.push('', 'Erros recentes:', ...(diag.erros.length ? diag.erros.map(e => `- ${e.hora} ${e.texto}`) : ['- nenhum']));
    linhas.push('', `Não entendi hoje: ${diag.nao_entendi}`, '', 'Últimos comandos:',
      ...(diag.comandos.length ? diag.comandos.map(c => `- ${c.hora} ${c.acao} ${c.ok ? 'ok' : 'falhou'}`) : ['- nenhum']));
    return linhas.join('\n');
  }

  $('#d-copiar').addEventListener('click', async () => {
    if (!diag) await carregarDiag();
    if (!diag) return;
    const t = relatorio();
    let foi = false;
    try { foi = await window.pywebview.api.copiar(t); } catch (e) { foi = false; }  // copia pelo Python (a CSP barra a página)
    texto('#d-copiado', foi ? 'Copiado.' : 'Não consegui copiar.');
    setTimeout(() => texto('#d-copiado', ''), 4000);
  });

  $('#d-guia').addEventListener('click', async () => {
    const r = await pedir('primeiros_passos');
    texto('#d-copiado', r.ok ? 'Ela vai começar a falar.' : r.erro);
    setTimeout(() => texto('#d-copiado', ''), 4000);
  });

  // ----- início -----

  window.morrigan = { evento, abrir };
  mostrarEstado('esperando');
  lerConfig();
  carregarGeral();
})();
