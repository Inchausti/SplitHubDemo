/* @pacote — o estado das flags é reescrito por tools/avaliacao.py promover */
window.shFeature && shFeature.registrar({"id": "AV-SG", "nome": "Subgrupos econômicos", "branch": "feat/subgrupos-economicos", "entrada": "#/organizacao/subgrupos", "flags": {"subgrupos": "avaliacao", "subgrupos_atendimento": "avaliacao", "subgrupos_rad": "avaliacao"}, "rotulos": {"subgrupos": "Cadastro dos subgrupos, filtro do cabeçalho, coluna e filtro nas listagens e campo nas automações", "subgrupos_atendimento": "Subgrupo como critério do roteamento, filtro da fila e indicadores por subgrupo", "subgrupos_rad": "Subgrupo como condição da política de Execução RAD e cobertura por subgrupo"}});
/* @fim-pacote */

/* ══ Subgrupos econômicos ═══════════════════════════════════════════════════
   Implementa a proposta v1.4 (R-596, R-615), aprovada em 23/12/2026, e os PRDs
   de Organização 2.9 (F-13 a F-15, RN-ORG-22 a 31), Inconsistências 1.12
   (F-41, F-42) e Execução RAD 2.4 (F-22).
     · subgrupo é um conjunto nomeado de CNPJs do mesmo grupo: por CNPJ ou por
       empresa inteira (a raiz, que traz sozinha os CNPJs que entrarem depois);
     · é recorte de visão e de operação, nunca de cálculo (RN-SG-01): apuração
       e ressarcimento continuam da empresa inteira;
     · a composição é lida no dia em que cada uso roda (RN-SG-05);
     · em uso não se exclui, arquiva-se (RN-SG-08).
   Este arquivo tem o cadastro, o filtro do cabeçalho, a coluna e o filtro das
   listagens (pendurados no ShColMgr) e o campo das automações. O roteamento
   fica em js/atendimento.js e a política em js/exec-rad.js; os dois perguntam
   a window.shSubgrupos. O estado vive em memória, como no resto do protótipo.
   ═══════════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  var SEM = '__sem__';
  function on(k) {
    if (!window.shFeature) return true;
    return shFeature.ligada('subgrupos') && (!k || shFeature.ligada(k));
  }

  /* ── Utilitários ─────────────────────────────────────────────────────────── */
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function el(id) { return document.getElementById(id); }
  function fechar(id) { var e = el(id); if (e) e.remove(); }
  function pad(n) { return n < 10 ? '0' + n : '' + n; }
  function plural(n, s, p) { return n + ' ' + (n === 1 ? s : p); }
  function lista(a) { return a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' e ' + a[a.length - 1]; }
  function fDH(d) { return pad(d.getDate()) + '/' + pad(d.getMonth() + 1) + '/' + d.getFullYear() + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes()); }
  function moeda(v) { return 'R$ ' + (v || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function semAcento(s) { return String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }
  function unicos(a) { return a.filter(function (x, i) { return x && a.indexOf(x) === i; }); }
  function toast(msg, erro) {
    fechar('sg-toast');
    var t = document.createElement('div');
    t.id = 'sg-toast'; t.className = 'sg-toast' + (erro ? ' erro' : ''); t.setAttribute('role', 'status'); t.textContent = msg;
    document.body.appendChild(t);
    setTimeout(function () { if (t.parentNode) t.remove(); }, 4500);
  }

  /* ── CNPJs da organização e quem está usando ─────────────────────────────── */
  var GRUPO = 'g-induspar';
  function orgs() { return window._orgCnpjs || []; }
  function org(cnpj) { return orgs().filter(function (c) { return c.cnpj === cnpj; })[0] || null; }
  function raiz(cnpj) { return String(cnpj || '').slice(0, 10); }
  function apelido(c) { return c ? c.razao.split(' ')[0] + ' ' + c.uf : '—'; }
  function empresas() {
    var m = {}, out = [];
    orgs().forEach(function (c) {
      var r = raiz(c.cnpj);
      if (!m[r]) { m[r] = { raiz: r, nome: c.razao, cnpjs: [] }; out.push(m[r]); }
      m[r].cnpjs.push(c);
    });
    return out;
  }
  function usuario() { var s = window._usuState; return (s && s.usuarios && s.usuarios[0]) || null; }
  function autor() { var u = usuario(); return u ? u.nome : 'José da Silva'; }
  function podeAlterar() { var u = usuario(); return !u || u.perfil === 'administrador'; }
  function noEscopo(cnpj) { var u = usuario(); return !u || u.perfil === 'administrador' || !u.escopo || u.escopo.indexOf(cnpj) >= 0; }

  /* ── Estado e sementes ───────────────────────────────────────────────────── */
  var ST = window._sgState = {
    lista: [], seq: 0, auditoria: [], aba: 'cnpjs', arquivados: false,
    global: null, abertos: {}, buscaG: '', filtros: {}, ed: null
  };
  var VER = 0, cache = {}, SIM = null;
  function mudou() { VER++; cache = {}; }

  function novo(nome, desc, raizes, cnpjs, situacao) {
    var g = { id: 'SG-' + pad(++ST.seq), nome: nome, desc: desc, grupoId: GRUPO, raizes: raizes, cnpjs: cnpjs, situacao: situacao || 'ativo' };
    ST.lista.push(g);
    return g;
  }
  novo('Indústria Sul', 'Estabelecimentos do Paraná, de Santa Catarina e do Rio Grande do Sul', [],
    ['54.891.237/0001-48', '54.891.237/0004-81', '54.891.237/0006-43', '67.432.109/0002-54']);
  novo('Operação SP', 'Estabelecimentos do estado de São Paulo', [], ['54.891.237/0002-29', '67.432.109/0001-73']);
  novo('Minas e Rio', 'Filiais de Minas Gerais e do Rio de Janeiro', [], ['54.891.237/0003-00', '54.891.237/0005-62']);
  novo('Serviços digitais', 'Systec inteira, inclusive os CNPJs que entrarem depois', ['67.432.109'], []);
  novo('Piloto Bahia', 'Recorte usado na implantação', [], ['54.891.237/0007-24'], 'arquivado');
  ST.lista.forEach(function (g) {
    ST.auditoria.push({ em: new Date(2026, 11, 18, 9, 30), quem: 'José da Silva', sg: g.id, nome: g.nome, acao: 'Criado', det: 'CNPJs: ' + resumoCnpjs(compos(g)) });
  });
  ST.auditoria.unshift({ em: new Date(2026, 11, 22, 16, 0), quem: 'José da Silva', sg: 'SG-05', nome: 'Piloto Bahia', acao: 'Arquivado', det: 'Situação: Ativo → Arquivado' });

  function sg(id) { return ST.lista.filter(function (g) { return g.id === id; })[0] || null; }
  function ativo(g) { return !!g && g.situacao === 'ativo'; }
  function ativos() { return ST.lista.filter(ativo); }
  function nome(id) { var g = sg(id); return id === SEM ? 'Sem subgrupo' : g ? g.nome : id; }

  /* A composição do dia (RN-SG-05). SIM troca a de um subgrupo durante uma
     conta, para mostrar o efeito de uma mudança antes de salvar. */
  function compos(ref) {
    var g = typeof ref === 'string' ? sg(ref) : ref;
    if (!g) return [];
    if (SIM && SIM.id === g.id) g = SIM;
    return orgs().filter(function (c) {
      if ((c.grupoId || GRUPO) !== g.grupoId) return false;
      return g.raizes.indexOf(raiz(c.cnpj)) >= 0 || g.cnpjs.indexOf(c.cnpj) >= 0;
    }).map(function (c) { return c.cnpj; });
  }
  function comComposicao(g, fn) {
    SIM = g; cache = {};
    try { return fn(); } finally { SIM = null; cache = {}; }
  }
  // os subgrupos de um CNPJ: só os ativos, que são os que se mostram
  function doCnpj(cnpj) {
    var k = VER + '|' + orgs().length + '|' + cnpj;
    if (!cache[k]) cache[k] = ativos().filter(function (g) { return compos(g).indexOf(cnpj) >= 0; });
    return cache[k];
  }
  function dosCnpjs(cnpjs) {
    var out = [];
    cnpjs.forEach(function (c) { doCnpj(c).forEach(function (g) { if (out.indexOf(g) < 0) out.push(g); }); });
    return out;
  }
  function contem(id, cnpj) { return compos(id).indexOf(cnpj) >= 0; }
  // RN-SG-10: entra se o CNPJ estiver em qualquer um dos escolhidos, uma vez só
  function casa(cnpjs, ids) {
    if (!ids || !ids.length) return true;
    if (ids.indexOf(SEM) >= 0 && !dosCnpjs(cnpjs).length) return true;
    return ids.some(function (id) { return id !== SEM && cnpjs.some(function (c) { return contem(id, c); }); });
  }
  function sobrepostos() { return orgs().filter(function (c) { return doCnpj(c.cnpj).length > 1; }); }
  function resumoCnpjs(cnpjs) { return cnpjs.map(function (c) { return apelido(org(c)); }).join(' · ') || 'nenhum'; }

  function etiqueta(g) {
    return '<span class="sg-tag' + (ativo(g) ? '' : ' arq') + '" title="' + esc(g.id + ' · ' + resumoCnpjs(compos(g))) + '">' + esc(g.nome)
      + (ativo(g) ? '' : ' <em>Arquivado</em>') + '</span>';
  }
  function etiquetas(cnpjs) {
    var gs = dosCnpjs(cnpjs);
    return gs.length ? '<span class="sg-tags">' + gs.map(etiqueta).join('') + '</span>' : '<span class="sg-sub">—</span>';
  }
  function etiquetasIds(ids) {
    return '<span class="sg-tags">' + (ids || []).map(function (id) {
      var g = sg(id);
      return g ? etiqueta(g) : '<span class="sg-tag">' + esc(nome(id)) + '</span>';
    }).join('') + '</span>';
  }
  function texto(cnpjs) { return dosCnpjs(cnpjs).map(function (g) { return g.nome; }).join('; '); }

  /* ── Onde o subgrupo é usado (RN-SG-08) ──────────────────────────────────── */
  function usos(id) {
    var out = [];
    function tem(a) { return (a || []).indexOf(id) >= 0; }
    var at = window._atState;
    if (on('subgrupos_atendimento') && at) at.regras.forEach(function (r) {
      if (tem(r.subs)) out.push({ tipo: 'regra', rot: 'Regra de roteamento ' + r.id, ir: 'regra', ref: r.id });
    });
    if (on('subgrupos_rad')) (window._radPoliticas || []).forEach(function (p) {
      if (tem(p.subEm) || tem(p.subFora) || tem(p.subAprova)) out.push({ tipo: 'politica', rot: 'Política RAD ' + p.id + ' · ' + (p.nome || ''), ir: 'politica', ref: p.id, ativa: p.ativo });
    });
    var au = window._automState;
    if (au) {
      (au.relatorios || []).forEach(function (r) { if (tem(r.subgrupos)) out.push({ tipo: 'relatorio', rot: 'Relatório ' + r.id + ' · ' + r.nome, ir: 'relatorios', ref: r.id }); });
      (au.cobranca || []).forEach(function (r) { if (tem(r.subgrupos)) out.push({ tipo: 'regua', rot: 'Régua ' + r.id + ' · ' + r.nome, ir: 'cobranca', ref: r.id }); });
      ((au.itsm || {}).eventos || []).forEach(function (r) { if (tem(r.subgrupos)) out.push({ tipo: 'gatilho', rot: 'Gatilho do ITSM · ' + r.label, ir: 'itsm', ref: r.id }); });
    }
    return out;
  }
  var TIPOS = { regra: ['regra de roteamento', 'regras de roteamento'], politica: ['política RAD', 'políticas RAD'], relatorio: ['relatório', 'relatórios'], regua: ['régua', 'réguas'], gatilho: ['gatilho do ITSM', 'gatilhos do ITSM'] };
  function resumoUsos(us) {
    var n = {};
    us.forEach(function (u) { n[u.tipo] = (n[u.tipo] || 0) + 1; });
    return Object.keys(TIPOS).filter(function (t) { return n[t]; }).map(function (t) { return plural(n[t], TIPOS[t][0], TIPOS[t][1]); });
  }
  function irUso(ir, ref) {
    fechar('sg-modal');
    if (ir === 'regra') {
      if (window._atState) window._atState.aba = 'regras';
      location.hash = '#/atendimento';
      setTimeout(function () { if (window.shAt) { shAt.render(); shAt.editarRegra(ref); } }, 350);
    } else if (ir === 'politica') {
      location.hash = '#/execucao-rad';
      setTimeout(function () { if (window.radAbrirEditor) radAbrirEditor(ref); }, 350);
    } else {
      if (window._automState) window._automState.abaAtiva = ir;
      location.hash = '#/automacoes';
      setTimeout(function () { if (window.automInit) window.automInit(); if (ir === 'cobranca' && window._automSetCobAba) window._automSetCobAba('reguas'); }, 350);
    }
  }
  function linksUso(us) {
    return us.map(function (u) { return '<li><button type="button" class="sg-link" onclick="shSubgrupos.irUso(\'' + u.ir + '\',\'' + esc(u.ref) + '\')">' + esc(u.rot) + '</button></li>'; }).join('');
  }

  /* ── Aba Subgrupos em Configurações › Organização ────────────────────────── */
  function montarAba() {
    var v = el('admin-organizacao');
    if (!v || el('sg-abas')) return;
    var corpo = document.createElement('div');
    corpo.id = 'sg-corpo-cnpjs';
    while (v.firstChild) corpo.appendChild(v.firstChild);
    v.innerHTML = '<div class="analytics-tabs" id="sg-abas" role="tablist">'
      + '<button type="button" role="tab" class="atab active" data-aba="cnpjs" onclick="shSubgrupos.aba(\'cnpjs\')">CNPJs</button>'
      + '<button type="button" role="tab" class="atab" data-aba="subgrupos" onclick="shSubgrupos.aba(\'subgrupos\')">Subgrupos</button></div>';
    v.appendChild(corpo);
    v.insertAdjacentHTML('beforeend', '<div id="sg-root" hidden></div>');
  }
  function aba(a) {
    montarAba();
    ST.aba = a;
    document.querySelectorAll('#sg-abas .atab').forEach(function (b) {
      var s = b.getAttribute('data-aba') === a;
      b.classList.toggle('active', s); b.setAttribute('aria-selected', s);
    });
    // blocos que outros módulos puserem direto na view (enquadramento do ressarcimento) são da aba CNPJs
    [].slice.call(el('admin-organizacao').children).forEach(function (x) { if (['sg-abas', 'sg-corpo-cnpjs', 'sg-root'].indexOf(x.id) < 0) el('sg-corpo-cnpjs').insertBefore(x, el('sg-corpo-cnpjs').firstChild); });
    if (el('sg-corpo-cnpjs')) el('sg-corpo-cnpjs').hidden = a !== 'cnpjs';
    if (el('sg-root')) el('sg-root').hidden = a !== 'subgrupos';
    if (a === 'subgrupos') render(); else if (window.orgRenderTabela) window.orgRenderTabela();
  }
  function kpi(l, v, s) { return '<div class="kcard"><div class="klbl">' + l + '</div><div class="kval">' + v + '</div><div class="ksub">' + s + '</div></div>'; }
  function render() {
    var root = el('sg-root');
    if (!root) return;
    var pode = podeAlterar(), arq = ST.lista.length - ativos().length;
    var vis = ST.lista.filter(function (g) { return ST.arquivados || ativo(g); });
    var soltos = orgs().filter(function (c) { return !doCnpj(c.cnpj).length; });
    var linhas = vis.map(function (g) {
      var cs = compos(g), us = usos(g.id), rs = unicos(cs.map(raiz));
      var acoes = '<button type="button" class="btn sg-btn" onclick="shSubgrupos.historico(\'' + g.id + '\')">Histórico</button>';
      if (pode) acoes = '<button type="button" class="btn sg-btn" onclick="shSubgrupos.editar(\'' + g.id + '\')">Editar</button>'
        + (ativo(g) ? '<button type="button" class="btn sg-btn" onclick="shSubgrupos.arquivar(\'' + g.id + '\')">Arquivar</button>'
          : '<button type="button" class="btn sg-btn" onclick="shSubgrupos.reativar(\'' + g.id + '\')">Reativar</button>')
        + '<button type="button" class="btn sg-btn sg-red"' + (us.length ? ' disabled title="Em uso: arquive em vez de excluir"' : '') + ' onclick="shSubgrupos.excluir(\'' + g.id + '\')">Excluir</button>' + acoes;
      return '<tr><td><b>' + esc(g.nome) + '</b> <span class="sg-sub sg-mono">' + g.id + '</span><div class="sg-sub">' + esc(g.desc || '') + '</div></td>'
        + '<td><b>' + cs.length + '</b> · ' + esc(resumoCnpjs(cs)) + '</td>'
        + '<td>' + rs.length + (g.raizes.length ? '<div class="sg-sub">empresa inteira: ' + esc(g.raizes.join(', ')) + '</div>' : '') + '</td>'
        + '<td>' + (us.length ? '<button type="button" class="sg-link" onclick="shSubgrupos.verUsos(\'' + g.id + '\')">' + resumoUsos(us).join('<br>') + '</button>' : '<span class="sg-sub">sem uso</span>') + '</td>'
        + '<td>' + (ativo(g) ? '<span class="sg-sit ok">Ativo</span>' : '<span class="sg-sit">Arquivado</span>') + '</td>'
        + '<td><div class="sg-acoes">' + acoes + '</div></td></tr>';
    }).join('') || '<tr><td colspan="6" class="sg-vazio">Nenhum subgrupo.</td></tr>';
    root.innerHTML = '<div class="kgrid k4">'
      + kpi('Subgrupos ativos', ativos().length, plural(arq, 'arquivado', 'arquivados'))
      + kpi('CNPJs do grupo', orgs().length, plural(empresas().length, 'empresa', 'empresas'))
      + kpi('Em mais de um subgrupo', sobrepostos().length, 'os totais por subgrupo não se somam')
      + kpi('Sem subgrupo', soltos.length, esc(soltos.map(apelido).join(' · ') || 'todos têm subgrupo'))
      + '</div><div class="tcrd"><div class="tcrd-hdr sg-hdr"><div class="sechdr sg-min0"><h2>Subgrupos econômicos</h2>'
      + '<p>Recortes do grupo para filtrar as telas, distribuir o atendimento e definir o alcance das automações e das políticas RAD. Não mudam a apuração, que é da empresa inteira.</p></div>'
      + '<div class="sg-hdr-a"><label class="sg-ck"><input type="checkbox"' + (ST.arquivados ? ' checked' : '') + ' onchange="shSubgrupos.verArquivados(this.checked)"> Mostrar arquivados</label>'
      + (pode ? '<button type="button" class="btn btn-t" onclick="shSubgrupos.editar(\'\')">+ Novo subgrupo</button>' : '<span class="sg-sub">Só o Administrador altera.</span>') + '</div></div>'
      + '<div class="twrap"><table><thead><tr><th>Subgrupo</th><th>CNPJs</th><th>Empresas (raiz)</th><th>Usado em</th><th>Situação</th><th>Ações</th></tr></thead><tbody>' + linhas + '</tbody></table></div></div>'
      + '<div class="tcrd sg-mt"><div class="tcrd-hdr"><div class="sechdr sg-min0"><h2>Auditoria</h2><p>Quem mudou, quando, com o antes e o depois.</p></div></div>'
      + '<div class="twrap">' + tabelaAuditoria(ST.auditoria.slice(0, 20)) + '</div></div>';
  }
  function tabelaAuditoria(evs) {
    return '<table><thead><tr><th>Data</th><th>Quem</th><th>Subgrupo</th><th>Ação</th><th>Antes e depois</th></tr></thead><tbody>'
      + (evs.map(function (e) {
        return '<tr><td class="sg-nw">' + fDH(e.em) + '</td><td>' + esc(e.quem) + '</td><td>' + esc(e.nome) + ' <span class="sg-sub sg-mono">' + e.sg + '</span></td><td>' + esc(e.acao) + '</td><td>' + esc(e.det) + '</td></tr>';
      }).join('') || '<tr><td colspan="5" class="sg-vazio">Nada registrado.</td></tr>') + '</tbody></table>';
  }
  function auditar(g, acao, det) { ST.auditoria.unshift({ em: new Date(), quem: autor(), sg: g.id, nome: g.nome, acao: acao, det: det }); }

  /* ── Janelas ─────────────────────────────────────────────────────────────── */
  function modal(titulo, sub, corpo, ok, larg) {
    fechar('sg-modal');
    document.body.insertAdjacentHTML('beforeend', '<div id="sg-modal" class="moverlay"><div class="mbox sg-mbox' + (larg ? ' ' + larg : '') + '" role="dialog" aria-modal="true" aria-labelledby="sg-m-t">'
      + '<div class="mbox-hdr"><div class="sg-min0"><div class="mbox-title" id="sg-m-t">' + titulo + '</div><div class="mbox-sub">' + sub + '</div></div>'
      + '<button type="button" class="mbox-close" aria-label="Fechar" onclick="shSubgrupos.fechar()">✕</button></div>'
      + '<div class="sg-m-corpo">' + corpo + '</div><div class="sg-m-pe"><span id="sg-falta" class="sg-falta" role="status"></span>'
      + '<button type="button" class="btn" onclick="shSubgrupos.fechar()">' + (ok ? 'Cancelar' : 'Fechar') + '</button>'
      + (ok ? '<button type="button" class="btn btn-t" id="sg-ok">' + ok + '</button>' : '') + '</div></div></div>');
  }
  function historico(id) {
    var g = sg(id);
    modal('Histórico · ' + esc(g.nome), g.id, '<div class="twrap">' + tabelaAuditoria(ST.auditoria.filter(function (e) { return e.sg === id; })) + '</div>', '', 'larga');
  }
  function verUsos(id) {
    var g = sg(id);
    modal('Usado em · ' + esc(g.nome), 'Clique para abrir', '<ul class="sg-ul">' + linksUso(usos(id)) + '</ul>', '');
  }

  function editar(id) {
    if (!podeAlterar()) return toast('Só o Administrador altera subgrupos.', true);
    var g = sg(id);
    ST.ed = g ? { id: g.id, nome: g.nome, desc: g.desc, raizes: g.raizes.slice(), cnpjs: g.cnpjs.slice(), grupoId: g.grupoId, situacao: g.situacao }
      : { id: '', nome: '', desc: '', raizes: [], cnpjs: [], grupoId: GRUPO, situacao: 'ativo' };
    var d = ST.ed;
    var arv = empresas().map(function (e) {
      var toda = d.raizes.indexOf(e.raiz) >= 0;
      return '<div class="sg-emp" data-t="' + esc(semAcento(e.nome + ' ' + e.raiz)) + '"><label class="sg-ck"><input type="checkbox" data-raiz="' + e.raiz + '"' + (toda ? ' checked' : '') + ' onchange="shSubgrupos.mudar(this)"> <b>' + esc(e.nome) + '</b> <span class="sg-sub">empresa inteira · ' + e.raiz + '</span></label>'
        + '<div class="shg sg-emp-c" style="--shg-min:200px">' + e.cnpjs.map(function (c) {
          return '<label class="sg-ck" data-t="' + esc(semAcento(c.razao + ' ' + c.cnpj + ' ' + c.uf + ' ' + c.tipo)) + '"><input type="checkbox" data-cnpj="' + c.cnpj + '" data-de="' + e.raiz + '"'
            + (toda || d.cnpjs.indexOf(c.cnpj) >= 0 ? ' checked' : '') + (toda ? ' disabled' : '') + ' onchange="shSubgrupos.mudar(this)"> <span>' + esc(c.tipo + ' ' + c.uf) + (c.status === 'inativo' ? ' <span class="sg-sub">inativo</span>' : '')
            + '<small class="sg-mono">' + c.cnpj + '</small></span></label>';
        }).join('') + '</div></div>';
    }).join('');
    modal(g ? 'Editar subgrupo' : 'Novo subgrupo', g ? g.id : 'Grupo Induspar',
      '<div class="sg-campo"><label for="sg-nome">Nome</label><input id="sg-nome" class="sg-in" maxlength="60" value="' + esc(d.nome) + '" oninput="shSubgrupos.validar()"></div>'
      + '<div class="sg-campo"><label for="sg-desc">Descrição (opcional)</label><input id="sg-desc" class="sg-in" maxlength="160" value="' + esc(d.desc) + '"></div>'
      + '<div class="sg-campo"><label for="sg-busca">Empresas e CNPJs</label><input id="sg-busca" class="sg-in" type="search" placeholder="Buscar por nome, UF ou CNPJ" oninput="shSubgrupos.buscar(this.value)">'
      + '<div class="sg-arv">' + arv + '</div><p class="sg-nota">Marcar a empresa inteira inclui sozinho os CNPJs que entrarem depois nessa raiz.</p></div>'
      + '<div id="sg-efeito" aria-live="polite"></div>', g ? 'Salvar' : 'Criar subgrupo', 'larga');
    el('sg-ok').onclick = salvar;
    validar();
  }
  function mudar(cb) {
    var r = cb.getAttribute('data-raiz');
    if (r) document.querySelectorAll('#sg-modal input[data-de="' + r + '"]').forEach(function (x) { x.disabled = cb.checked; x.checked = cb.checked; });
    validar();
  }
  function buscar(v) {
    var q = semAcento(v);
    document.querySelectorAll('#sg-modal .sg-emp').forEach(function (e) {
      var daEmp = e.getAttribute('data-t').indexOf(q) >= 0, algum = false;
      e.querySelectorAll('.sg-emp-c > label').forEach(function (l) { var s = daEmp || l.getAttribute('data-t').indexOf(q) >= 0; l.hidden = !s; algum = algum || s; });
      e.hidden = !algum;
    });
  }
  function ler() {
    var d = ST.ed, q = function (s) { return [].slice.call(document.querySelectorAll('#sg-modal ' + s)); };
    d.nome = el('sg-nome').value.trim(); d.desc = el('sg-desc').value.trim();
    d.raizes = q('input[data-raiz]:checked').map(function (x) { return x.getAttribute('data-raiz'); });
    d.cnpjs = q('input[data-cnpj]:checked:not(:disabled)').map(function (x) { return x.getAttribute('data-cnpj'); });
    return d;
  }
  // antes e depois da composição, e o efeito nas políticas ativas (RN-SG-17)
  function diferenca(d) {
    var g = sg(d.id), a = g ? compos(g) : [], b = compos(d);
    return { a: a, b: b, entram: b.filter(function (c) { return a.indexOf(c) < 0; }), saem: a.filter(function (c) { return b.indexOf(c) < 0; }) };
  }
  function impactoRad(d, df) {
    if (!d.id || !on('subgrupos_rad') || !window.radImpactoSubgrupo || !(df.entram.length || df.saem.length)) return [];
    if (!usos(d.id).some(function (u) { return u.tipo === 'politica' && u.ativa; })) return [];
    return window.radImpactoSubgrupo(d.id, d);
  }
  function validar() {
    var d = ler(), f = [], df = diferenca(d), h = '';
    if (!d.nome) f.push('nome');
    else if (ST.lista.some(function (g) { return g.id !== d.id && semAcento(g.nome) === semAcento(d.nome); })) f.push('um nome que nenhum outro subgrupo use');
    if (!df.b.length) f.push('ao menos um CNPJ');
    var chave = JSON.stringify(df.b), marcado = !!(el('sg-conf') || {}).checked && ST.chaveConf === chave;
    ST.chaveConf = chave;
    if (d.id && (df.entram.length || df.saem.length)) {
      var us = usos(d.id), imp = impactoRad(d, df);
      h = '<div class="sg-caixa"><b>Efeito desta mudança</b><div>' + (df.entram.length ? 'Entram: ' + esc(resumoCnpjs(df.entram)) + '. ' : '') + (df.saem.length ? 'Saem: ' + esc(resumoCnpjs(df.saem)) + '. ' : '')
        + (us.length ? 'Mudam de alcance: ' + lista(resumoUsos(us)) + '.' : 'Nada usa este subgrupo ainda.') + '</div>';
      if (imp.length) {
        h += '<div class="twrap sg-mt"><table><thead><tr><th>Política ativa</th><th></th><th class="r">Guias</th><th class="r">CBS · Receita Federal</th><th class="r">IBS · Comitê Gestor</th></tr></thead><tbody>'
          + imp.map(function (p) {
            return [['Entram', p.entram], ['Saem', p.saem]].map(function (x, i) {
              return '<tr><td>' + (i ? '' : esc(p.id + ' · ' + p.nome)) + '</td><td>' + x[0] + '</td><td class="r">' + x[1].n + '</td><td class="r">' + moeda(x[1].cbs) + '</td><td class="r">' + moeda(x[1].ibs) + '</td></tr>';
            }).join('');
          }).join('') + '</tbody></table></div><p class="sg-nota">Vale da próxima execução em diante. O lote já montado não muda.</p>'
          + '<label class="sg-ck"><input type="checkbox" id="sg-conf"' + (marcado ? ' checked' : '') + ' onchange="shSubgrupos.validar()"> Confirmo a mudança nas guias acima</label>';
        if (!marcado) f.push('confirmar as guias que entram e saem');
      }
      h += '</div>';
    }
    if (el('sg-efeito').innerHTML !== h) el('sg-efeito').innerHTML = h;
    el('sg-falta').textContent = f.length ? 'Falta: ' + lista(f) + '.' : 'Pode salvar.';
    el('sg-falta').classList.toggle('ok', !f.length);
    el('sg-ok').disabled = f.length > 0;
    return !f.length;
  }
  function salvar() {
    if (!validar()) return;
    var d = ST.ed, df = diferenca(d), imp = impactoRad(d, df), g = sg(d.id);
    if (!g) {
      g = novo(d.nome, d.desc, d.raizes, d.cnpjs);
      auditar(g, 'Criado', 'CNPJs: ' + resumoCnpjs(compos(g)));
    } else {
      var det = [];
      if (g.nome !== d.nome) det.push('Nome: ' + g.nome + ' → ' + d.nome);
      if (g.desc !== d.desc) det.push('Descrição: ' + (g.desc || '—') + ' → ' + (d.desc || '—'));
      if (g.raizes.slice().sort().join() !== d.raizes.slice().sort().join()) det.push('Empresa inteira: ' + (g.raizes.join(', ') || 'nenhuma') + ' → ' + (d.raizes.join(', ') || 'nenhuma'));
      if (df.entram.length || df.saem.length) det.push('CNPJs: ' + resumoCnpjs(df.a) + ' → ' + resumoCnpjs(df.b));
      imp.forEach(function (p) { det.push('Confirmado em ' + p.id + ': entram ' + p.entram.n + ' guias (CBS ' + moeda(p.entram.cbs) + ', IBS ' + moeda(p.entram.ibs) + ') e saem ' + p.saem.n + ' (CBS ' + moeda(p.saem.cbs) + ', IBS ' + moeda(p.saem.ibs) + ')'); });
      g.nome = d.nome; g.desc = d.desc; g.raizes = d.raizes; g.cnpjs = d.cnpjs;
      if (det.length) auditar(g, 'Editado', det.join(' · '));
    }
    fechar('sg-modal');
    ST.ed = null;
    aplicarMudanca();
    toast('Subgrupo ' + g.nome + ' salvo.');
    if (df.entram.length || df.saem.length) oferecerRoteamento();
  }
  // RN-SG-16: só as abertas sem responsável podem ser roteadas de novo
  function oferecerRoteamento() {
    if (!on('subgrupos_atendimento') || !window.shAt || !shAt.simularRerotear) return;
    var s = shAt.simularRerotear();
    if (!s.length) return;
    modal('Rotear de novo?', 'A nova composição já vale para as próximas ocorrências',
      '<p class="sg-p">' + plural(s.length, 'ocorrência aberta sem responsável iria', 'ocorrências abertas sem responsável iriam') + ' para outro grupo de atendimento. As que já têm responsável ficam onde estão.</p>'
      + '<div class="twrap"><table><thead><tr><th>Ocorrência</th><th>Hoje</th><th>Passa para</th></tr></thead><tbody>'
      + s.map(function (x) { return '<tr><td class="sg-mono">' + esc(x.id) + '</td><td>' + esc(x.de) + '</td><td>' + esc(x.para) + '</td></tr>'; }).join('') + '</tbody></table></div>', 'Rotear ' + s.length + ' de novo', 'larga');
    el('sg-ok').onclick = function () { fechar('sg-modal'); toast(plural(shAt.rerotear(), 'ocorrência roteada', 'ocorrências roteadas') + ' de novo.'); };
  }
  function aplicarMudanca() {
    mudou();
    if (window.radInvalidarIndicePolitica) window.radInvalidarIndicePolitica();
    if (ST.global) { var g = sg(ST.global); if (ativo(g)) escolher(ST.global); else window.sbSelecionarTodos(); }
    else reaplicarTela();
    render();
    if (window.radPoliticasRenderTabela) try { window.radPoliticasRenderTabela(); window.radPoliticasRenderKPIs(); window.radExecRender(); } catch (e) {}
    if (window.shAt) try { shAt.render(); window.renderizarKanbanInconsistencias(); } catch (e) {}
    if (window.automInit) try { window.automInit(); } catch (e) {}
  }
  function arquivar(id) {
    var g = sg(id), us = usos(id);
    modal('Arquivar ' + esc(g.nome) + '?', g.id, '<p class="sg-p">O subgrupo some das escolhas novas: filtros, automações, regras de roteamento e políticas RAD. Onde já é usado, continua valendo, com o selo “Arquivado”. Pode ser reativado.</p>'
      + (us.length ? '<div class="sg-lbl">Continua valendo em</div><ul class="sg-ul">' + linksUso(us) + '</ul>' : '<p class="sg-p">Hoje ele não tem uso.</p>'), 'Arquivar');
    el('sg-ok').onclick = function () { g.situacao = 'arquivado'; auditar(g, 'Arquivado', 'Situação: Ativo → Arquivado'); limparFiltros(id); fechar('sg-modal'); aplicarMudanca(); toast('Subgrupo ' + g.nome + ' arquivado.'); };
  }
  function reativar(id) {
    var g = sg(id);
    g.situacao = 'ativo'; auditar(g, 'Reativado', 'Situação: Arquivado → Ativo'); aplicarMudanca(); toast('Subgrupo ' + g.nome + ' reativado.');
  }
  function excluir(id) {
    var g = sg(id);
    if (usos(id).length) return toast('Subgrupo em uso não se exclui: arquive.', true);
    modal('Excluir ' + esc(g.nome) + '?', g.id, '<p class="sg-p">O subgrupo não tem uso. A exclusão fica na auditoria e não pode ser desfeita. Os CNPJs e os documentos não mudam.</p>', 'Excluir');
    el('sg-ok').onclick = function () {
      auditar(g, 'Excluído', 'CNPJs: ' + resumoCnpjs(compos(g)) + ' → nenhum');
      ST.lista.splice(ST.lista.indexOf(g), 1); limparFiltros(id); fechar('sg-modal'); aplicarMudanca(); toast('Subgrupo ' + g.nome + ' excluído.');
    };
  }
  function limparFiltros(id) {
    Object.keys(ST.filtros).forEach(function (k) { ST.filtros[k] = ST.filtros[k].filter(function (x) { return x !== id; }); });
    if (window._atState && window._atState.fSubs) window._atState.fSubs = window._atState.fSubs.filter(function (x) { return x !== id; });
  }

  /* ── Filtro do cabeçalho: grupo ▸ subgrupo ▸ CNPJ (RN-SG-07 e 09) ────────── */
  function listaGlobal() {
    var ids = window._empresasAtivas || [], todos = !ids.length;
    function linha(o) {
      return '<div class="cnpj-filter-item sg-g' + (o.sel ? ' sel' : '') + (o.cls || '') + '" role="button" tabindex="0" data-t="' + esc(semAcento(o.t)) + '"' + (o.pai ? ' data-pai="' + o.pai + '"' : '') + (o.hid ? ' hidden' : '')
        + ' onclick="event.stopPropagation();' + o.fn + '" onkeydown="if(event.key===\'Enter\'){event.stopPropagation();' + o.fn + '}">'
        + '<span class="sg-g-c">' + (o.sel ? '✓' : '') + '</span><div class="sg-g-b"><div>' + o.rot + '</div><span class="cfi-cnpj">' + o.sub + '</span></div>' + (o.fim || '') + '</div>';
    }
    var h = '<div class="sg-g-busca"><input type="search" class="sg-in" placeholder="Buscar subgrupo ou CNPJ" aria-label="Buscar subgrupo ou CNPJ" value="' + esc(ST.buscaG) + '" onclick="event.stopPropagation()" oninput="shSubgrupos.buscaGlobal(this)"></div>'
      + linha({ sel: todos && !ST.global, t: 'todo o grupo', rot: 'Todo o grupo', sub: plural(orgs().length, 'CNPJ', 'CNPJs'), fn: 'window.sbSelecionarTodos()' });
    var gs = ativos().filter(function (g) { return compos(g).some(noEscopo); });
    if (gs.length) h += '<div class="sg-g-t">Subgrupos</div>';
    gs.forEach(function (g) {
      var cs = compos(g).filter(noEscopo), ab = !!ST.abertos[g.id];
      h += linha({ sel: ST.global === g.id, t: g.nome + ' ' + cs.map(function (c) { return apelido(org(c)) + ' ' + c; }).join(' '), rot: esc(g.nome), sub: plural(cs.length, 'CNPJ', 'CNPJs') + ' · ' + esc(resumoCnpjs(cs)), fn: 'shSubgrupos.escolher(\'' + g.id + '\')',
        fim: '<button type="button" class="sg-g-ab" aria-expanded="' + ab + '" aria-label="CNPJs de ' + esc(g.nome) + '" onclick="event.stopPropagation();shSubgrupos.abrirGlobal(\'' + g.id + '\')">' + (ab ? '▾' : '▸') + '</button>' });
      cs.forEach(function (c) {
        var o = org(c);
        h += linha({ cls: ' filho', pai: g.id, hid: !ab, sel: !ST.global && ids.length === 1 && ids[0] === o.id, t: apelido(o) + ' ' + c, rot: esc(apelido(o)) + ' <span class="sg-sub">' + esc(o.tipo) + '</span>', sub: c, fn: 'shSubgrupos.soCnpj(' + o.id + ')' });
      });
    });
    h += '<div class="sg-g-t">CNPJs</div>';
    orgs().filter(function (c) { return noEscopo(c.cnpj); }).forEach(function (c) {
      h += linha({ sel: !ST.global && ids.indexOf(c.id) >= 0, t: c.razao + ' ' + c.uf + ' ' + c.cnpj, cls: c.status === 'inativo' ? ' inat' : '', rot: esc(c.razao) + ' <span class="sg-sub">' + esc(c.uf + ' · ' + c.tipo) + '</span>', sub: c.cnpj + (c.status === 'inativo' ? ' · Inativo' : ''), fn: 'window.sbToggleEmpresaItem(' + c.id + ')' });
    });
    return h;
  }
  function filtrarGlobal() {
    var q = semAcento(ST.buscaG);
    ['ah-ge-list', 'cnpj-filter-list'].forEach(function (id) {
      var l = el(id);
      if (l) l.querySelectorAll('.sg-g').forEach(function (x) {
        var pai = x.getAttribute('data-pai');
        x.hidden = q ? x.getAttribute('data-t').indexOf(q) < 0 : !!pai && !ST.abertos[pai];
      });
    });
  }
  function escolher(id) {
    var ids = compos(id).filter(noEscopo).map(function (c) { return org(c).id; });
    if (!ids.length) return toast('Nenhum CNPJ deste subgrupo está no seu escopo.', true);
    ST.global = id;
    window._empresasAtivas = ids;
    var p = el('ah-ge-panel'); if (p) p.classList.remove('open');
    window._sbAtualizarLabel();
    window._aplicarFiltroCnpjEmpresa();
    depoisDoGlobal();
  }
  function soCnpj(oid) {
    ST.global = null;
    window._empresasAtivas = [oid];
    window._sbAtualizarLabel();
    window._aplicarFiltroCnpjEmpresa();
  }
  function depoisDoGlobal() { avisoRaiz(); analytics(); reaplicarTela(); }

  // Telas por empresa: o valor é da empresa inteira (RN-SG-01)
  function empresasDoFiltro() { return ST.global ? empresas().filter(function (e) { return compos(ST.global).some(function (c) { return raiz(c) === e.raiz; }); }) : []; }
  function avisoRaiz() {
    var v = document.querySelector('#main .view.active'), a = el('sg-aviso');
    var vale = on() && ST.global && v && /apuracao|ressarcimento|pcont/.test(v.id);
    if (!vale) { if (a) a.remove(); return; }
    if (!a) { a = document.createElement('div'); a.id = 'sg-aviso'; a.className = 'sg-aviso'; }
    if (a.nextElementSibling !== v) v.parentNode.insertBefore(a, v);
    var h = '<b>' + esc(nome(ST.global)) + '</b> é só um atalho aqui: a apuração, o saldo credor e o ressarcimento são da empresa inteira. Empresas com CNPJ neste subgrupo: '
      + empresasDoFiltro().map(function (e) { return esc(e.nome) + ' (' + e.raiz + ')'; }).join(' e ') + '.';
    if (a.innerHTML !== h) a.innerHTML = h;
  }

  /* ── Seletor de subgrupos, usado em toda tela ────────────────────────────── */
  var SEL = null;
  function rotuloFiltro(ids) {
    return !ids || !ids.length ? 'Subgrupo ▾' : ids.length === 1 ? 'Subgrupo: ' + nome(ids[0]) + ' ▾' : 'Subgrupo · ' + ids.length + ' ▾';
  }
  function abrirSeletor(btn, ids, mudou1, op) {
    op = op || {};
    if (SEL && SEL.btn === btn) return fecharSeletor();
    fecharSeletor();
    var gs = ST.lista.filter(function (g) { return ativo(g) || ids.indexOf(g.id) >= 0; }).filter(function (g) { return compos(g).some(noEscopo); });
    var p = document.createElement('div');
    p.id = 'sg-sel'; p.className = 'sg-sel'; p.setAttribute('role', 'dialog'); p.setAttribute('aria-label', 'Subgrupo econômico');
    p.innerHTML = '<input type="search" class="sg-in" placeholder="Buscar subgrupo" aria-label="Buscar subgrupo"><div class="sg-sel-l">'
      + gs.map(function (g) { return { id: g.id, r: etiqueta(g), t: g.nome, s: plural(compos(g).length, 'CNPJ', 'CNPJs') }; })
        .concat(op.semSem ? [] : [{ id: SEM, r: '<i>Sem subgrupo</i>', t: 'sem subgrupo', s: '' }])
        .map(function (o) { return '<label class="sg-ck" data-t="' + esc(semAcento(o.t)) + '"><input type="checkbox" value="' + o.id + '"' + (ids.indexOf(o.id) >= 0 ? ' checked' : '') + '> ' + o.r + ' <span class="sg-sub">' + o.s + '</span></label>'; }).join('')
      + '</div><div class="sg-sel-p"><button type="button" class="btn sg-btn">Limpar</button></div>';
    document.body.appendChild(p);
    var r = btn.getBoundingClientRect(), w = p.offsetWidth, h = p.offsetHeight;
    p.style.left = Math.max(8, Math.min(r.left, document.documentElement.clientWidth - w - 8)) + 'px';
    p.style.top = Math.max(8, r.bottom + 4 + h > window.innerHeight ? r.top - h - 4 : r.bottom + 4) + 'px';
    function valor() { return [].slice.call(p.querySelectorAll('input[type=checkbox]:checked')).map(function (x) { return x.value; }); }
    p.querySelector('.sg-sel-l').addEventListener('change', function () { mudou1(valor()); });
    p.querySelector('.sg-sel-p button').onclick = function () { p.querySelectorAll('input[type=checkbox]').forEach(function (x) { x.checked = false; }); mudou1([]); };
    var b = p.querySelector('input[type=search]');
    b.oninput = function () { var q = semAcento(b.value); p.querySelectorAll('.sg-sel-l label').forEach(function (l) { l.hidden = l.getAttribute('data-t').indexOf(q) < 0; }); };
    SEL = { p: p, btn: btn };
    b.focus({ preventScroll: true });
  }
  function fecharSeletor() { if (SEL) { SEL.p.remove(); SEL = null; } }
  document.addEventListener('mousedown', function (e) { if (SEL && !SEL.p.contains(e.target) && !SEL.btn.contains(e.target)) fecharSeletor(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') fecharSeletor(); });

  // marcadores de subgrupo dentro de um formulário: ativos, e o arquivado que já estava
  function marcadores(ids, attr, onchange) {
    return '<div class="sg-marc">' + ST.lista.filter(function (g) { return ativo(g) || (ids || []).indexOf(g.id) >= 0; }).map(function (g) {
      return '<label class="sg-ck"><input type="checkbox" ' + attr + '="' + g.id + '"' + ((ids || []).indexOf(g.id) >= 0 ? ' checked' : '') + (onchange ? ' onchange="' + onchange + '"' : '') + '> ' + etiqueta(g) + '</label>';
    }).join('') + '</div>';
  }
  // "Marcar subgrupo": marca os CNPJs de hoje num conjunto de caixas e não acompanha depois
  function atalho(nomeCampo) {
    return '<label class="sg-atalho">Marcar subgrupo <select class="sg-in" onchange="shSubgrupos.marcar(this,\'' + nomeCampo + '\')"><option value="">Escolha…</option>'
      + ativos().map(function (g) { return '<option value="' + g.id + '">' + esc(g.nome) + ' · ' + plural(compos(g).length, 'CNPJ', 'CNPJs') + '</option>'; }).join('') + '</select></label>';
  }
  function marcar(sel, nomeCampo) {
    var cs = compos(sel.value), ult = null;
    document.querySelectorAll('input[name="' + nomeCampo + '"]').forEach(function (x) { if (cs.indexOf(x.value) >= 0 && !x.disabled) { x.checked = true; ult = x; } });
    if (ult) ult.dispatchEvent(new Event('change', { bubbles: true }));
    sel.value = '';
  }

  /* ── Coluna e filtro nas listagens (RN-SG-10), pelo ShColMgr ─────────────── */
  var idx = { ref: null, n: -1 };
  function indice() {
    var L = (window._nfListaCompleta && window._nfListaCompleta.length) ? window._nfListaCompleta : (window.nfListaFiltradaGlobal || []);
    if (idx.ref === L && idx.n === L.length) return idx;
    idx = { ref: L, n: L.length, nf: {}, rf: {}, ct: {} };
    L.forEach(function (nf) {
      if (!nf.cnpjComprador) return;
      var n = String(nf.numero);
      idx.nf[nf.tipo + '|' + n] = nf.cnpjComprador;
      if (!idx.nf[n]) idx.nf[n] = nf.cnpjComprador;
      (nf.registrosFiscais || []).forEach(function (rf) {
        idx.rf[rf.id] = nf.cnpjComprador;
        var ct = rf.contratoId || nf.contratoId;
        if (ct) { idx.ct[ct] = idx.ct[ct] || {}; idx.ct[ct][nf.cnpjComprador] = 1; }
      });
    });
    return idx;
  }
  function doNumero(n, tipo) {
    var s = String(n == null ? '' : n).split(/\s+/).pop().replace(/^NF-/i, ''), I = indice();
    var c = tipo && I.nf[tipo + '|' + s] || I.nf[s];
    return c ? [c] : [];
  }
  function doRF(id) { var c = indice().rf[id]; return c ? [c] : []; }
  function doContrato(id) { return Object.keys(indice().ct[id] || {}); }

  /* cnpjs: a linha da listagem → os CNPJs da organização; recuo: colunas de ação
     no fim, que ficam por último, ou que outro módulo acrescenta depois; refazer: quando o renderizador guarda a lista
     já recortada, volta um passo antes; conta: o texto escrito antes do recorte */
  var LISTAS = {
    'admin-org': { cnpjs: function (r) { return [r.cnpj]; }, recuo: 1, daLinha: function (tr) { var t = tr.cells[0] ? tr.cells[0].textContent.trim() : ''; return org(t) ? { cnpj: t } : null; } },
    'cred-rfs': { cnpjs: function (r) { var a = doRF(r.rfId || r.rf); return a.length ? a : doNumero(r.nfNumero || r.nf, 'entrada'); }, recuo: 2, conta: 'fc-contagem' },
    'cred-dfs': { cnpjs: function (r) { return doNumero(r.nfNumero != null ? r.nfNumero : r.numero, 'entrada'); }, recuo: 1 },
    'deb-dfs': { cnpjs: function (r) { return r.cnpjComprador ? [r.cnpjComprador] : doNumero(r.numero, 'saida'); } },
    'pag-rfs': { cnpjs: function (r) { return doRF(r.rfId); }, recuo: 2, conta: 'fp-contagem' },
    'inc-rfs': { cnpjs: function (r) { var a = doRF(r.rfId); return a.length ? a : doNumero(r.nfNumero || r.dfNum || r.nf); }, refazer: 'incRfFiltrar', pagina: function () { return (window._rfIncPagina - 1) * window._rfIncIpp; } },
    'conc-rfs': { cnpjs: function (r) { return doRF(r.id); }, pagina: function () { return (window.rfPaginaAtual - 1) * window.rfItensPorPagina; } },
    'conc-uni': { recuo: 1, pagina: function () { return ((window._concUniPag || 1) - 1) * window._concUniIpp; }, refazer: '_concUnifiedRender', cnpjs: function (r) { if (r.nf && r.nf.numero !== undefined) return r.nf.cnpjComprador ? [r.nf.cnpjComprador] : []; var a = r.adqCnpj ? [r.adqCnpj] : doRF(r.rf); return a.length ? a : doNumero(r.nf); } },
    'admin-contratos': { cnpjs: function (r) { return doContrato(r.id); } },
    'evm-esteira': { cnpjs: function (r) { var ev = r._l && r._l.ev; return ev && ev.cnpjEmpresa ? [ev.cnpjEmpresa] : doNumero(r.doc); } }
  };
  var CFG = {}, ULT = {}, PINTADO = {};   // PINTADO: o subgrupo do cabeçalho na última vez que a listagem foi refeita
  function recortar(id, rows) {
    var ids = ST.filtros[id], g = ST.global && !/^admin-/.test(id) ? ST.global : null;
    // nem toda listagem lê o filtro do cabeçalho: com um subgrupo nele, o recorte é feito aqui
    if (g) rows = (rows || []).filter(function (r) { return casa(LISTAS[id].cnpjs(r), [g]); });
    return ids && ids.length ? (rows || []).filter(function (r) { return casa(LISTAS[id].cnpjs(r), ids); }) : rows;
  }
  function pendurar() {
    var M = window.ShColMgr;
    if (!M || M._sg) return;
    M._sg = true;
    var reg = M.register, ord = M.sortRows, dep = M.afterRender;
    M.register = function (id, cfg) {
      if (LISTAS[id] && on()) {
        var c = {}, csv = cfg.csvCellFn, fa = cfg.allRowsFn, fp = cfg.pageRowsFn;
        Object.keys(cfg).forEach(function (k) { c[k] = cfg[k]; });
        c.cols = cfg.cols.concat([{ key: 'subgrupo', label: 'Subgrupo', type: 'str' }]);
        if (fa) c.allRowsFn = function () { return recortar(id, fa()); };
        if (fp) c.pageRowsFn = function () { return recortar(id, fp()); };
        c.csvCellFn = function (r, col) { return col.key === 'subgrupo' ? texto(LISTAS[id].cnpjs(r)) : csv ? csv(r, col) : null; };
        CFG[id] = c;
        return reg.call(M, id, c);
      }
      return reg.apply(M, arguments);
    };
    M.sortRows = function (id, rows) {
      if (!LISTAS[id] || !on() || !rows) return ord.call(M, id, rows);
      var r = recortar(id, rows);
      r.forEach(function (x) { x.subgrupo = texto(LISTAS[id].cnpjs(x)); });
      return (ULT[id] = ord.call(M, id, r));
    };
    // o gerenciador casa por posição o th que não declara a chave: sem tirar a nossa
    // coluna da conta, ela tomaria o lugar de um cabeçalho que não está no catálogo
    function semNossa(id) {
      var vc = M.visCols;
      M.visCols = function (x) { return vc.call(M, x).filter(function (c) { return x !== id || c.key !== 'subgrupo'; }); };
      try { dep.call(M, id); } finally { M.visCols = vc; }
    }
    M.afterRender = function (id) {
      if (!LISTAS[id] || !on()) return dep.call(M, id);
      semNossa(id);
      try { if (coluna(id)) semNossa(id); botao(id); } catch (e) { console.error('[subgrupos] ' + id, e); }
    };
  }
  // põe o cabeçalho e as células; devolve true quando o cabeçalho entrou agora
  function coluna(id) {
    var L = LISTAS[id], cfg = CFG[id], th0 = cfg && el(cfg.theadId), tr0 = th0 && th0.querySelector('tr'), novoTh = false;
    if (!tr0) return false;
    var tb = th0.closest('table').tBodies[0], vis = window.ShColMgr.visCols(id).some(function (c) { return c.key === 'subgrupo'; });
    var th = tr0.querySelector('th[data-col-key="subgrupo"]');
    if (!vis) {
      if (th) th.remove();
      if (tb) tb.querySelectorAll('td[data-sg]').forEach(function (t) { t.remove(); });
      return false;
    }
    if (!th) {
      th = document.createElement('th');
      th.setAttribute('data-col-key', 'subgrupo'); th.setAttribute('data-sg-th', '1'); th.textContent = 'Subgrupo';
      tr0.insertBefore(th, L.recuo ? tr0.cells[tr0.cells.length - L.recuo] || null : null);
      novoTh = true;
    }
    if (!tb) return novoTh;
    // th que o próprio renderizador fez (esteira de eventos) já vem com a célula, vazia
    var pos = th.cellIndex, pronta = !th.hasAttribute('data-sg-th'), ini = L.pagina ? L.pagina() || 0 : 0, k = 0, rows = ULT[id] || [], total = tr0.cells.length;
    [].forEach.call(tb.rows, function (tr) {
      if (tr.cells.length === 1) { if (tr.cells[0].colSpan > 1) tr.cells[0].colSpan = total; return; }
      var r = L.daLinha ? L.daLinha(tr) : rows[ini + k++];
      var td = tr.querySelector('td[data-sg]');
      if (!td) {
        td = pronta && tr.cells[pos] ? tr.cells[pos] : tr.insertCell(Math.min(pos, tr.cells.length));
        td.setAttribute('data-sg', '1');
      }
      td.innerHTML = r ? etiquetas(L.cnpjs(r)) : '<span class="sg-sub">—</span>';
    });
    if (L.conta && el(L.conta) && ST.filtros[id] && ST.filtros[id].length) el(L.conta).textContent = plural(rows.length, 'registro', 'registros');
    return novoTh;
  }
  function botao(id) {
    var c = el('sh-cm-cols-' + id), ids = ST.filtros[id] || [], b = el('sg-f-' + id);
    var barra = c ? c.parentNode : CFG[id] && document.querySelector(CFG[id].toolbarSel);
    if (!barra) return;
    if (!b) {
      b = document.createElement('button');
      b.type = 'button'; b.id = 'sg-f-' + id;
      b.addEventListener('click', function () {
        abrirSeletor(b, ST.filtros[id] || [], function (v) { ST.filtros[id] = v; refazer(id); });
      });
      barra.insertBefore(b, c);
    }
    b.className = 'sh-cm-btn sg-filtro' + (ids.length ? ' sh-cm-btn-active' : '');
    b.textContent = rotuloFiltro(ids);
  }
  function refazer(id) {
    var L = LISTAS[id];
    PINTADO[id] = ST.global || null;
    try {
      if (L.refazer && window[L.refazer]) window[L.refazer]();
      else if (CFG[id] && CFG[id].reRenderFn) CFG[id].reRenderFn();
    } catch (e) { console.error('[subgrupos] ' + id, e); }
    botao(id);
  }
  // listagem pintada antes de a base chegar: ao aparecer, a coluna é refeita
  function repintar() {
    Object.keys(CFG).forEach(function (id) {
      var t = el(CFG[id].theadId);
      if (t && t.offsetParent) try { if ((PINTADO[id] || null) !== (ST.global || null) && !/^admin-/.test(id)) return refazer(id); coluna(id); botao(id); } catch (e) { console.error('[subgrupos] ' + id, e); }
    });
  }
  // só as listagens da tela de agora: as outras são refeitas ao abrir, em repintar()
  function reaplicarTela() {
    Object.keys(CFG).forEach(function (id) { var t = el(CFG[id].theadId); if (t && t.offsetParent) refazer(id); });
  }

  /* ── Automações: alcance por subgrupo e atalho de CNPJs ──────────────────── */
  function alcance(o) {
    return '<fieldset class="sg-alc" id="sg-alc"><legend>Alcance <span class="sg-sub">— vazio é todo o grupo</span></legend>'
      + '<div class="sg-lbl">Subgrupo econômico</div>' + marcadores(o.subgrupos, 'data-sg-auto')
      + '<p class="sg-nota">Acompanha a composição do subgrupo no dia em que a automação roda.</p>'
      + '<div class="sg-lbl">Empresas e CNPJs</div>' + atalho('sg-auto-cnpj')
      + '<div class="sg-marc">' + orgs().map(function (c) { return '<label class="sg-ck"><input type="checkbox" name="sg-auto-cnpj" value="' + c.cnpj + '"' + ((o.cnpjs || []).indexOf(c.cnpj) >= 0 ? ' checked' : '') + '> <span>' + esc(apelido(c)) + ' <small class="sg-mono">' + c.cnpj + '</small></span></label>'; }).join('') + '</div>'
      + '<p class="sg-nota">O atalho marca os CNPJs de hoje e não muda depois.</p></fieldset>';
  }
  function lerAlcance() {
    if (!el('sg-alc')) return null;
    var q = function (s) { return [].slice.call(document.querySelectorAll('#sg-alc ' + s)); };
    return { subgrupos: q('input[data-sg-auto]:checked').map(function (x) { return x.getAttribute('data-sg-auto'); }),
      cnpjs: q('input[name="sg-auto-cnpj"]:checked').map(function (x) { return x.value; }) };
  }
  function gravarAlcance(o, a) { if (o && a) { o.subgrupos = a.subgrupos; o.cnpjs = a.cnpjs; } }
  function textoAlcance(o) {
    return ((o.subgrupos || []).length ? etiquetasIds(o.subgrupos) : '') + ((o.cnpjs || []).length ? ' <span class="sg-sub">' + plural(o.cnpjs.length, 'CNPJ marcado', 'CNPJs marcados') + '</span>' : '');
  }
  function pendurarAutomacoes() {
    var A = window._automState;
    if (!A || A._sg || !window.automInit) return;
    A._sg = true;
    var rel = function (id) { return A.relatorios.filter(function (x) { return x.id === id; })[0]; };
    if (rel('REL-001')) rel('REL-001').subgrupos = ['SG-02'];
    if (rel('REL-003')) rel('REL-003').subgrupos = ['SG-05'];
    if (A.cobranca[1]) A.cobranca[1].subgrupos = ['SG-01'];
    if (A.itsm.eventos[2]) A.itsm.eventos[2].subgrupos = ['SG-04'];

    var abrir = window._automAbrirModalRel, gravar = window._automSalvarRel;
    window._automAbrirModalRel = function (id) {
      abrir.apply(this, arguments);
      var b = document.querySelector('#_automOverlay > div > div:nth-child(2)');
      if (on() && b) b.insertAdjacentHTML('beforeend', alcance(rel(id) || {}));
    };
    window._automSalvarRel = function (id) {
      var a = lerAlcance(), n = A.relatorios.length;
      gravar.apply(this, arguments);
      if (a && !el('_automOverlay')) { gravarAlcance(id ? rel(id) : A.relatorios.length > n ? A.relatorios[n] : null, a); window.automInit(); }
    };
    // régua de cobrança: o alcance fica no estado do passo a passo, entre as telas
    var wiz = window._automWizRender, cob = window._automSalvarCob, col = window._automWizCollect;
    if (typeof wiz === 'function' && typeof col === 'function') {
      window._automWizCollect = function () { var a = lerAlcance(); if (a) window._automWizState.alc = a; return col.apply(this, arguments); };
      window._automWizRender = function () {
        var ws = window._automWizState, r = wiz.apply(this, arguments);
        if (!on() || !ws) return r;
        if (!ws.alc) { var o = A.cobranca.filter(function (x) { return x.id === ws.id; })[0] || {}; ws.alc = { subgrupos: o.subgrupos || [], cnpjs: o.cnpjs || [] }; }
        var b = document.querySelector('#_automOverlay > div > div:nth-child(3)');
        if (b && ws.step === 1) b.insertAdjacentHTML('beforeend', alcance(ws.alc));
        if (b && ws.step === 3) b.insertAdjacentHTML('beforeend', '<div class="sg-alc-r"><b>Alcance</b> ' + (textoAlcance(ws.alc) || 'todo o grupo') + '</div>');
        return r;
      };
      window._automSalvarCob = function () {
        var ws = window._automWizState, alc = ws && ws.alc, n = A.cobranca.length;
        cob.apply(this, arguments);
        if (alc && !el('_automOverlay')) { gravarAlcance(ws.id ? A.cobranca.filter(function (x) { return x.id === ws.id; })[0] : A.cobranca.length > n ? A.cobranca[n] : null, alc); window.automInit(); }
      };
    }
    var ini = window.automInit;
    window.automInit = function () { var r = ini.apply(this, arguments); if (on()) try { decorarAutomacoes(); } catch (e) { console.error('[subgrupos] automações', e); } return r; };
    // a régua redesenha a própria aba (Painel, Réguas) e cada cartão que abre ou fecha
    envolver('_automRenderCobranca', null, function () { if (on()) decorarAutomacoes(); });
    window.automInit();
  }
  function decorarAutomacoes() {
    var A = window._automState, root = el('autom-root');
    if (!root) return;
    root.querySelectorAll('.sg-auto').forEach(function (x) { x.remove(); });
    function por(o, no) { if (no && textoAlcance(o)) no.insertAdjacentHTML('beforeend', '<div class="sg-auto">Alcance: ' + textoAlcance(o) + '</div>'); }
    if (A.abaAtiva === 'relatorios') A.relatorios.forEach(function (r) {
      var b = root.querySelector('button[onclick="window._automAbrirModalRel(\'' + r.id + '\')"]');
      var card = b && b.parentNode; while (card && card !== root && card.textContent.indexOf('ID: ' + r.id) < 0) card = card.parentNode;
      if (card && card !== root) por(r, card);
    });
    if (A.abaAtiva === 'cobranca') A.cobranca.forEach(function (r) {
      var h = root.querySelector('[onclick="window._automToggleCard(\'' + r.id + '\')"]');
      por(r, h && h.children[1]);
    });
    if (A.abaAtiva === 'itsm') A.itsm.eventos.forEach(function (ev) {
      var t = el('ev-tog-' + ev.id);
      if (!t || !t.parentNode) return;
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'btn sg-btn sg-auto'; b.textContent = rotuloFiltro(ev.subgrupos);
      b.onclick = function () { abrirSeletor(b, ev.subgrupos || [], function (v) { ev.subgrupos = v; b.textContent = rotuloFiltro(v); }, { semSem: true }); };
      t.parentNode.style.flexWrap = 'wrap';
      t.parentNode.appendChild(b);
    });
  }

  /* ── Analytics: crédito por subgrupo ─────────────────────────────────────── */
  function analytics() {
    var v = el('view-inteligencia');
    if (!v || !v.classList.contains('active') || !on()) return;
    var box = el('sg-analytics');
    if (!box) { box = document.createElement('div'); box.id = 'sg-analytics'; box.className = 'tcrd sg-mt'; v.appendChild(box); }
    var ent = (window.nfListaFiltradaGlobal || []).filter(function (nf) { return nf.tipo === 'entrada'; });
    function soma(f) {
      var s = { n: 0, cbs: 0, ibs: 0, pc: 0, pi: 0 };
      ent.forEach(function (nf) {
        if (!f(nf.cnpjComprador)) return;
        s.n++;
        (nf.registrosFiscais || []).forEach(function (rf) {
          var val = rf.valor || 0, st = rf.statusCredito || '', ab = st !== 'apropriado' && st !== 'utilizado' && st !== 'glosado';
          if (rf.tipoFiscal === 'ibs') { s.ibs += val; if (ab) s.pi += val; } else { s.cbs += val; if (ab) s.pc += val; }
        });
      });
      return s;
    }
    function lin(rot, s, cls) { return '<tr' + (cls ? ' class="' + cls + '"' : '') + '><td>' + rot + '</td><td class="r">' + s.n + '</td><td class="r">' + moeda(s.cbs) + '</td><td class="r">' + moeda(s.pc) + '</td><td class="r">' + moeda(s.ibs) + '</td><td class="r">' + moeda(s.pi) + '</td></tr>'; }
    var h = '<div class="tcrd-hdr"><div class="sechdr sg-min0"><h2>Crédito por subgrupo econômico</h2><p>Documentos de entrada, pelo CNPJ comprador. O filtro do cabeçalho vale aqui.</p></div></div>'
      + '<div class="twrap"><table><thead><tr><th>Subgrupo</th><th class="r">Documentos</th><th class="r">CBS destacada</th><th class="r">CBS a apropriar</th><th class="r">IBS destacado</th><th class="r">IBS a apropriar</th></tr></thead><tbody>'
      + ativos().map(function (g) { var cs = compos(g); return lin(etiqueta(g), soma(function (c) { return cs.indexOf(c) >= 0; })); }).join('')
      + lin('<i>Sem subgrupo</i>', soma(function (c) { return !doCnpj(c).length; }))
      + lin('<b>Total, cada documento uma vez</b>', soma(function () { return true; }), 'sg-total') + '</tbody></table></div>'
      + (sobrepostos().length ? '<p class="sg-nota sg-pad">' + avisoSoma() + '</p>' : '');
    if (box.innerHTML !== h) box.innerHTML = h;
  }
  function avisoSoma() { var s = sobrepostos(); return 'Os subtotais não somam o total: ' + lista(s.map(function (c) { return esc(apelido(c)); })) + (s.length === 1 ? ' está' : ' estão') + ' em mais de um subgrupo.'; }

  /* ── Início ──────────────────────────────────────────────────────────────── */
  function css() {
    if (el('sg-css')) return;
    var l = document.createElement('link');
    l.id = 'sg-css'; l.rel = 'stylesheet'; l.href = 'css/subgrupos.css?v=1';
    document.head.appendChild(l);
  }
  function envolver(nomeFn, antes, depois) {
    var f = window[nomeFn];
    if (typeof f !== 'function') return;
    window[nomeFn] = function () { if (antes) antes.apply(this, arguments); var r = f.apply(this, arguments); if (depois) depois.apply(this, arguments); return r; };
  }
  function ganchos() {
    if (!on() || ganchos.ok) return;
    ganchos.ok = true;
    css();
    montarAba();
    window._dashCnpjRenderList = function () {
      var h = listaGlobal();
      ['cnpj-filter-list', 'ah-ge-list'].forEach(function (id) { if (el(id)) el(id).innerHTML = h; });
      filtrarGlobal();
    };
    envolver('_sbAtualizarLabel', null, function () {
      if (!ST.global) return;
      if (el('ah-ge-btn')) el('ah-ge-btn').textContent = nome(ST.global) + ' ▾';
      if (el('co-cnpj-sub')) el('co-cnpj-sub').textContent = 'Subgrupo ' + nome(ST.global);
    });
    ['sbToggleEmpresaItem', 'sbSelecionarTodos', 'filtrarGrupoEconomico'].forEach(function (f) {
      envolver(f, function () { if (f === 'sbToggleEmpresaItem' && ST.global) window._empresasAtivas = []; ST.global = null; });
    });
    envolver('_aplicarFiltroCnpjEmpresa', null, depoisDoGlobal);
    // apuração é da raiz: com um subgrupo no cabeçalho, entra a empresa inteira (RN-SG-01)
    var ap = window.sincronizarApuracao;
    if (typeof ap === 'function') window.sincronizarApuracao = function () {
      if (!ST.global) return ap.apply(this, arguments);
      var ant = window.nfListaFiltradaGlobal, rs = empresasDoFiltro().map(function (e) { return e.raiz; });
      window.nfListaFiltradaGlobal = (window._nfListaCompleta || ant || []).filter(function (nf) { return rs.indexOf(raiz(nf.cnpjComprador)) >= 0; });
      try { return ap.apply(this, arguments); } finally { window.nfListaFiltradaGlobal = ant; }
    };
    // a listagem da Conciliação se desenha sozinha, sem passar pelo gerenciador de colunas
    var cu = window._concUnifiedRender;
    if (typeof cu === 'function') window._concUnifiedRender = function () {
      var toda = window._concUniFiltrada, id = 'conc-uni';
      ULT[id] = window._concUniFiltrada = recortar(id, toda || []);
      if (((window._concUniPag || 1) - 1) * window._concUniIpp >= Math.max(1, ULT[id].length)) window._concUniPag = 1;
      try { return cu.apply(this, arguments); } finally {
        window._concUniFiltrada = toda;
        try { coluna(id); botao(id); } catch (e) { console.error('[subgrupos] ' + id, e); }
      }
    };
    if (typeof cu === 'function' && el('t-conc-uni') && el('t-conc-uni').rows.length > 1) window._concUnifiedRender();
    envolver('orgRenderTabela', mudou, function () { if (ST.aba === 'subgrupos') render(); });
    if (window.radSemearSubgrupos) window.radSemearSubgrupos();
    pendurarAutomacoes();
    var obs = new MutationObserver(function () { avisoRaiz(); analytics(); repintar(); if (on('subgrupos_atendimento') && window.shAt && el('view-inconsistencias') && el('view-inconsistencias').classList.contains('active')) shAt.indicadores(); });
    document.querySelectorAll('.view, .sv').forEach(function (v) { obs.observe(v, { attributes: true, attributeFilter: ['class'] }); });
  }

  window.shSubgrupos = {
    on: on, SEM: SEM, estado: ST, sg: sg, ativos: ativos, ativo: ativo, nome: nome, compos: compos, comComposicao: comComposicao, doCnpj: doCnpj, contem: contem, casa: casa,
    etiquetas: etiquetas, etiquetasIds: etiquetasIds, texto: texto, usos: usos, sobrepostos: sobrepostos, avisoSoma: avisoSoma,
    abrirSeletor: abrirSeletor, rotuloFiltro: rotuloFiltro, marcadores: marcadores, atalho: atalho, marcar: marcar, doNumero: doNumero,
    aba: aba, render: render, editar: editar, mudar: mudar, buscar: buscar, validar: validar, arquivar: arquivar, reativar: reativar, excluir: excluir, historico: historico, verUsos: verUsos, irUso: irUso,
    verArquivados: function (v) { ST.arquivados = v; render(); }, fechar: function () { fechar('sg-modal'); },
    escolher: escolher, soCnpj: soCnpj, buscaGlobal: function (i) { ST.buscaG = i.value; filtrarGlobal(); },
    abrirGlobal: function (id) { ST.abertos[id] = !ST.abertos[id]; window._dashCnpjRenderList(); },
    filtrarLista: function (id, ids) { ST.filtros[id] = ids; refazer(id); }
  };

  pendurar();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(ganchos, 350); });
  else setTimeout(ganchos, 350);
})();
