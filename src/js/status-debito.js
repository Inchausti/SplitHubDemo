/* ═══════════════════════════════════════════════════════════════════════════
   Status do débito — ciclo e flags
   Proposta src/docs/proposta-status-debito.html (v1.0)

   O registro de saída tinha um campo só, com quatro valores que misturavam
   o estado do ciclo com o problema do documento. Aqui os dois eixos ficam
   separados, como já acontece no crédito:

     ciclo  → nao_extinto · parcial · extinto     (soma o total)
     flags  → vencido · inconsistencia · retido   (cruzam o ciclo)

   Decisões aplicadas, conforme a proposta:
   D-DB-01 · débito vencido entra na fila do art. 53, com prioridade
   D-DB-02 · débito com inconsistência fica retido e fora da fila
   D-DB-03 · existe o estado parcialmente extinto
   ═══════════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  var S = window.shStatusDebito = window.shStatusDebito || {};

  S.CICLO = { nao_extinto: 'Não Extinto', parcial: 'Parcialmente Extinto', extinto: 'Extinto' };
  S.FLAGS = { vencido: 'Vencido', inconsistencia: 'Inconsistência', retido: 'Retido', em_contencioso: 'Em contencioso' };

  function saidas(fn) {
    var L = window._nfListaCompleta || window.nfListaFiltradaGlobal || [];
    L.forEach(function (nf) { if (nf.tipo === 'saida') (nf.registrosFiscais || []).forEach(function (rf) { fn(rf, nf); }); });
  }
  function tem(rf, f) { return (rf.statusFlags || []).indexOf(f) >= 0; }
  function marca(rf, f) { rf.statusFlags = rf.statusFlags || []; if (rf.statusFlags.indexOf(f) < 0) rf.statusFlags.push(f); }
  function desmarca(rf, f) { rf.statusFlags = (rf.statusFlags || []).filter(function (x) { return x !== f; }); }
  S.tem = tem;

  /* ── 1. separação dos dois eixos, antes de qualquer indicador ─────────── */
  S.normalizar = function () {
    saidas(function (rf) {
      if (rf._statusBase === undefined) rf._statusBase = rf.status;
      var base = rf._statusBase, flags = [];
      var ciclo = base === 'extinto' ? 'extinto' : 'nao_extinto';
      if (base === 'vencido') flags.push('vencido');
      if (base === 'inconsistencia') { flags.push('inconsistencia'); flags.push('retido'); }
      rf.statusFlags = flags;
      rf.statusDebito = ciclo;
      rf.status = ciclo;
    });
  };

  /* ── 2. inconsistência apurada vira flag, mesmo onde o rótulo não estava ─
     São os 14 registros que tinham divergência vinculada e não apareciam
     em indicador nenhum (P-01 da proposta). */
  S.flagsDeInconsistencia = function () {
    saidas(function (rf) {
      if ((rf._inconsistencias || []).length) {
        marca(rf, 'inconsistencia');
        if (rf.statusDebito !== 'extinto') marca(rf, 'retido');
      }
    });
  };

  /* ── 3. o ciclo depois do motor ──────────────────────────────────────── */
  S.aplicarCiclo = function (rf, extintoTotal, parcial) {
    rf.statusDebito = extintoTotal ? 'extinto' : parcial ? 'parcial' : 'nao_extinto';
    rf.status = rf.statusDebito;
    if (extintoTotal && tem(rf, 'vencido')) { desmarca(rf, 'vencido'); rf._foiVencido = true; }
  };

  /* ── indicadores: duas leituras ──────────────────────────────────────── */
  function fmt(v) {
    if (v >= 1e6) return 'R$ ' + (v / 1e6).toFixed(1).replace('.', ',') + 'M';
    if (v >= 1e3) return 'R$ ' + Math.round(v / 1e3) + 'K';
    return (window.ff ? ff(v) : 'R$ ' + Math.round(v));
  }
  function set(id, txt) { var e = document.getElementById(id); if (e) e.textContent = txt; }
  function rotulo(id, txt) {
    var e = document.getElementById(id); if (!e) return;
    var card = e.closest ? e.closest('.kcard') : null; if (!card) return;
    var l = card.querySelector('.klbl'); if (!l) return;
    var info = l.querySelector('.periodo-info');
    l.textContent = txt + ' ';
    if (info) l.appendChild(info);
  }
  S.kpis = function (listaRFs) {
    try { S.flagsDeInconsistencia(); } catch (e) {}
    // a composição mensal lê a mesma lista filtrada, para somar igual aos cards
    S._lista = (listaRFs || []).slice();
    var ix = {}; saidas(function (rf) { ix[rf.id] = rf; });
    var t = { total: 0, extinto: 0, parcial: 0, naoExt: 0, vencido: 0, inc: 0, retido: 0, parcialAbatido: 0, exVencido: 0, nVenc: 0, nInc: 0, nExVenc: 0 };
    (listaRFs || []).forEach(function (r) {
      var rf = ix[r.rf] || ix[r.rfId] || {}, v = r.deb || 0, c = rf.statusDebito || r.status;
      t.total += v;
      if (c === 'extinto') t.extinto += v;
      else if (c === 'parcial') { t.parcial += v; t.naoExt += v; t.parcialAbatido += rf._valorCompensado || 0; }
      else t.naoExt += v;
      if (tem(rf, 'vencido')) { t.vencido += v; t.nVenc++; }
      if (tem(rf, 'inconsistencia')) { t.inc += v; t.nInc++; }
      if (tem(rf, 'retido')) t.retido += v;
      if (rf._foiVencido) { t.exVencido += v; t.nExVenc++; }
    });
    // T-08: com a partição do débito, os cards somam o valor de cada parcela
    var P = window.shParcial, part = !!(P && (listaRFs || []).length && (listaRFs || []).every(function (r) { var x = ix[r.rf] || ix[r.rfId]; return x && x.debBalances; }));
    if (part) {
      t.extinto = t.naoExt = t.parcial = t.parcialAbatido = 0; t.susp = 0; t.analise = 0; t.inex = 0; t.devedor = 0; t.nParc = 0;
      (listaRFs || []).forEach(function (r) {
        var b = (ix[r.rf] || ix[r.rfId]).debBalances;
        t.extinto += b.extinguished || 0; t.devedor += b.outstanding || 0; t.susp += b.suspended || 0;
        t.analise += b.unprocessed || 0; t.inex += b.not_enforceable || 0;
        if ((b.extinguished || 0) > 0 && (b.outstanding || 0) + (b.suspended || 0) > 0) { t.nParc++; t.parcial += (b.outstanding || 0) + (b.suspended || 0); t.parcialAbatido += b.extinguished; }
      });
      t.naoExt = t.devedor + t.susp + t.analise;
    }
    var pct = function (v) { return t.total > 0 ? (v / t.total * 100).toFixed(1).replace('.', ',') + '%' : '—'; };
    set('deb-total', fmt(t.total));
    set('deb-extinto', fmt(t.extinto));
    set('deb-extinto-sub', pct(t.extinto) + ' do total — ciclo encerrado');
    set('deb-nao-extinto', fmt(t.naoExt));
    set('deb-nao-extinto-sub', part
      ? pct(t.naoExt) + ' — saldo devedor ' + fmt(t.devedor) + (t.susp > 0 ? ' · suspenso ' + fmt(t.susp) : '') + (t.analise > 0 ? ' · em análise ' + fmt(t.analise) : '') + (t.inex > 0 ? ' · ' + fmt(t.inex) + ' inexigíveis fora da conta' : '')
      : pct(t.naoExt) + ' — ' + (t.parcial > 0 ? fmt(t.parcial) + ' parcialmente extintos (' + fmt(t.parcialAbatido) + ' já abatidos)' : 'nenhum parcialmente extinto'));
    rotulo('deb-vencido', 'Vencidos · flag');
    set('deb-vencido', fmt(t.vencido));
    set('deb-vencido-sub', t.nVenc
      ? t.nVenc + ' RFs em atraso · cruza o ciclo, não soma com ele'
      : (t.nExVenc ? 'nenhum em atraso · ' + fmt(t.exVencido) + ' em ' + t.nExVenc + ' RFs foram extintos por compensação depois de vencer (art. 53)' : 'nenhum débito em atraso'));
    rotulo('deb-inconsist', 'Com inconsistência · flag');
    set('deb-inconsist', fmt(t.inc));
    set('deb-inconsist-sub', t.nInc + ' RFs · ' + fmt(t.retido) + ' retidos, fora da compensação (D-DB-02)');
    set('deb-aguard', fmt(part ? t.devedor : t.naoExt));
    set('deb-aguard-sub', pct(part ? t.devedor : t.naoExt) + ' — recolhimento pendente');
    S._tot = t;
  };

  /* ── composição mensal: por parcela (partição) ou por ciclo ─────────────
     Lê a mesma lista que os cards (S._lista, gravada por S.kpis a partir do
     filtro da tabela), para que a soma das barras bata com "Total de débitos"
     e a fatia Extinto com "Extintos". Cores e rótulos vêm da partição
     (shParcial.PARC_DEB), os mesmos do selo e da barra do RF. A legenda é
     montada a partir das séries desenhadas. Clicar numa fatia abre os
     Registros Fiscais filtrados pelo mês, pela parcela e pelo tributo. */
  var COR_CICLO = { extinto: 'var(--teal-dark)', parcial: 'var(--teal)', nao_extinto: 'var(--amber)' };
  function esc(x) { return String(x == null ? '' : x).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  S.composicao = function (filtroTipo) {
    if (filtroTipo !== undefined) window._composicaoDebitosFiltro = filtroTipo;
    var filtro = window._composicaoDebitosFiltro || '';
    var MES = ['Jan','Fev','Mar','Abr','Mai','Jun','Jul','Ago','Set','Out','Nov','Dez'];
    var ISO = MES.map(function (_, i) { return '2026-' + (i < 9 ? '0' : '') + (i + 1); });
    var P = window.shParcial;
    var ix = {}, part = false;
    saidas(function (rf) { ix[rf.id] = rf; if (rf.debBalances) part = true; });
    part = part && !!(P && P.PARC_DEB);
    var ordem, cor = {}, rotulos = {};
    if (part) {
      // de cima para baixo na pilha: extinto no topo, o que falta pagar logo abaixo
      ordem = ['extinguished', 'outstanding', 'suspended', 'unprocessed', 'not_enforceable'];
      P.PARC_DEB.forEach(function (p) { cor[p.k] = p.cor; rotulos[p.k] = p.rot; });
    } else {
      ordem = ['extinto', 'parcial', 'nao_extinto'];
      cor = COR_CICLO; rotulos = S.CICLO;
    }
    var agg = {}; ISO.forEach(function (m) { agg[m] = {}; ordem.forEach(function (k) { agg[m][k] = 0; }); });
    function somar(rf, v) {
      if (filtro && rf.tipoFiscal !== filtro) return;
      var m = (rf.data || '').slice(0, 7); if (!agg[m]) return;
      if (part && rf.debBalances) { ordem.forEach(function (k) { agg[m][k] += (rf.debBalances[k] || 0) / 1e6; }); return; }
      var c = rf.statusDebito || rf.status || 'nao_extinto';
      if (agg[m][c] === undefined) c = 'nao_extinto';
      agg[m][c] += v / 1e6;
    }
    if (S._lista) {
      // mesma lista dos cards: todos os filtros da tabela já aplicados
      S._lista.forEach(function (r) { var rf = ix[r.rf] || ix[r.rfId]; if (rf) somar(rf, r.deb || rf.valor || 0); });
    } else {
      // antes do primeiro desenho da tabela: período, tipo fiscal, meio e mês da extinção
      var f = window._filtrosDebitos || {};
      saidas(function (rf) {
        if (!window._matchPeriodo(rf.data, f)) return;
        if (f.tipoFiscal && rf.tipoFiscal !== f.tipoFiscal.toLowerCase()) return;
        if (f.metodo && !(window._debTemMeio ? window._debTemMeio(rf, f.metodo) : rf.metodoExtincao === f.metodo)) return;
        if (f.mesExtincao && window._debMesExtincao && window._debMesExtincao(rf) !== f.mesExtincao) return;
        somar(rf, rf.valor || 0);
      });
    }
    var datasets = ordem.map(function (c) {
      return { k: c, label: rotulos[c], color: cor[c], data: ISO.map(function (m) { return Math.round((agg[m][c] || 0) * 100) / 100; }) };
    });
    _svgStackedBar('cDebComposicao', datasets, MES, 200, function (i, di) {
      var d = datasets[di]; if (!d) return;
      S.abrirRFsDaFatia(ISO[i], d.k, part ? 'parcela' : 'ciclo', filtro);
    });
    // legenda: só as séries que têm valor no gráfico, com a mesma cor e o mesmo rótulo
    var leg = document.getElementById('cDebComposicao-leg');
    if (leg) {
      var desenhadas = datasets.filter(function (d) { return d.data.some(function (v) { return v > 0; }); });
      leg.innerHTML = desenhadas.length ? desenhadas.map(function (d) {
        var tot = d.data.reduce(function (a, v) { return a + v; }, 0);
        return '<span class="li" title="' + esc(d.label + ' · R$ ' + tot.toFixed(2).replace('.', ',') + 'M no gráfico') + '"><span class="ls" style="background:' + d.color + '"></span>' + esc(d.label) + '</span>';
      }).join('') : '<span class="li" style="color:var(--txt3)">Nenhum débito para o filtro</span>';
    }
    var sub = document.getElementById('cDebComposicao-sub');
    var trib = filtro ? filtro.toUpperCase() : 'IBS + CBS';
    if (sub) sub.textContent = part ? 'R$ milhões · ' + trib + ' · por parcela do débito'
      : 'R$ milhões · ' + trib + ' · por estado do ciclo · vencido e inconsistência são flags e aparecem nos KPIs';
    ['btn-deb-todos', 'btn-deb-ibs', 'btn-deb-cbs'].forEach(function (id) {
      var b = document.getElementById(id); if (!b) return;
      var on = (id === 'btn-deb-todos' && !filtro) || (id === 'btn-deb-ibs' && filtro === 'ibs') || (id === 'btn-deb-cbs' && filtro === 'cbs');
      b.style.background = on ? 'var(--teal)' : 'transparent';
      b.style.color = on ? '#fff' : 'var(--txt2)';
      b.style.borderColor = on ? 'var(--teal)' : 'var(--brd)';
    });
  };

  /* ── clique numa fatia → Registros Fiscais filtrados ─────────────────────
     Mês: o período do módulo (o mesmo seletor do cabeçalho). Tributo: o botão
     IBS/CBS ativo (com "Todos", o tipo fiscal já filtrado fica como está).
     Parcela: o filtro "Parcela do débito" da tabela (RFs com valor > 0 na
     parcela); sem a partição, o filtro Status com o estado do ciclo. */
  S.abrirRFsDaFatia = function (mesIso, chave, modo, filtro) {
    var f = window._filtrosDebitos = window._filtrosDebitos || {};
    if (filtro) f.tipoFiscal = filtro.toUpperCase();
    if (modo === 'parcela') f.parcela = chave; else { f.status = chave; f.parcela = ''; }
    window._periodoSel = window._periodoSel || {}; window._periodoSel.deb = [mesIso];
    f.mesAnoArr = [mesIso]; f.mesAno = '';
    var val = { 'fd-tipo': f.tipoFiscal || '', 'fd-parcela': f.parcela || '', 'fd-status': f.status || '' };
    Object.keys(val).forEach(function (id) { var e = document.getElementById(id); if (e) e.value = val[id]; });
    try { if (window._pmAtualizarBtn) window._pmAtualizarBtn('deb'); } catch (e) {}
    var aba = null;
    Array.prototype.forEach.call(document.querySelectorAll('#view-debitos .stab'), function (b) {
      if ((b.getAttribute('onclick') || '').indexOf("showSub('deb','rfs'") === 0) aba = b;
    });
    if (aba && typeof window.showSub === 'function') window.showSub('deb', 'rfs', aba); else if (aba) aba.click();
    // subtítulo do período + tabela, cards e gráficos redesenhados com o filtro
    if (typeof window.debitosFiltrarMesAno === 'function') window.debitosFiltrarMesAno();
    else if (window.renderizarTabelaDebitos) window.renderizarTabelaDebitos();
    try { if (window._debAtualizarBadgeFiltros) window._debAtualizarBadgeFiltros(); } catch (e) {}
    var corpo = document.getElementById('fd-corpo');
    if (corpo && corpo.style.display === 'none' && window.shToggleFilterPanel) window.shToggleFilterPanel('fd');
    var wrap = document.getElementById('filtros-debitos-avancado');
    if (wrap && wrap.scrollIntoView) setTimeout(function () { wrap.scrollIntoView({ behavior: 'smooth', block: 'start' }); }, 60);
  };

  /* ── histórico: vencimento e inconsistência viram evento, com data ───── */
  S.historicoRF = function (rf, nf) {
    if (!nf || nf.tipo !== 'saida') return [];
    var F = window._rfFmtTS || function (x) { return x; }, A = window._rfAddDays;
    var out = [], v = rf.valor || 0;
    function ev(ts, tipo, ator, desc, cls) { return { ts: ts, data: F(ts), tipo: tipo, modulo: 'Débitos', ator: ator, desc: desc, cls: cls }; }
    function money(x) { return 'R$ ' + (Math.round((x || 0) * 100) / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
    var venc = rf.dataPrevExtincao || (A ? A(String(nf.data).slice(0, 10), 40) : null);
    if (venc && (tem(rf, 'vencido') || rf._foiVencido)) {
      out.push(ev(String(venc).slice(0, 10) + 'T23:59', 'VENCIMENTO', 'SplitHub',
        'Prazo de recolhimento do débito de ' + (rf.tipoFiscal || '').toUpperCase() + ' vencido em ' + String(venc).slice(0, 10).split('-').reverse().join('/')
        + ' sem extinção · ' + money(v) + ' em atraso · acréscimos legais sobre o valor não extinto'
        + (rf._foiVencido ? ' · extinto depois, por compensação na ordem do art. 53' : ''), rf._foiVencido ? 'pending' : 'erro'));
    }
    var su = rf.suspensao;
    if (su && su.desde) {
      var Tt = (rf.tipoFiscal || '').toUpperCase();
      out.push(ev(su.desde + 'T10:00', 'SUSPENSÃO', Tt === 'IBS' ? 'Comitê Gestor' : 'Receita Federal',
        money(su.valor) + ' de ' + Tt + ' com a exigibilidade suspensa · causa: ' + su.causaRot + ' (CTN, art. 151, ' + su.causa + ') · processo ' + su.processo
        + (su.semMovimento ? ' · o Comitê Gestor não informa a parcela suspenso: a ficha registra o processo e o valor não se move (C-01)' : ' · o valor sai da fila do art. 53 e da cobrança'),
        su.semMovimento ? 'pending' : 'ok'));
      if (su.desfecho === 'ganho' && su.decisaoEm) out.push(ev(su.decisaoEm + 'T11:00', 'INEXIGÍVEL', 'Receita Federal',
        'Decisão definitiva favorável no processo ' + su.processo + ' · ' + money(su.valor) + ' saem do saldo devedor e ficam inexigíveis · nada a pagar', 'ok'));
    }
    if (tem(rf, 'retido')) {
      var inc = (rf._inconsistencias || [])[0];
      out.push(ev(String(nf.data).slice(0, 10) + 'T11:20', 'RETIDO', 'SplitHub',
        'Débito retido para compensação enquanto houver inconsistência aberta'
        + (inc ? ' · ' + (inc.tipoLabel || inc.tipo) : '') + ' · a extinção por crédito só ocorre depois da regularização (D-DB-02)', 'pending'));
    }
    return out;
  };

  /* ── ganchos ─────────────────────────────────────────────────────────── */
  function ganchos() {
    if (typeof window.atualizarKPIsDebitos === 'function' && !window.atualizarKPIsDebitos._sd) {
      window.atualizarKPIsDebitos = function (lista) { try { S.kpis(lista); } catch (e) { console.error('[status-debito] kpis', e); } };
      window.atualizarKPIsDebitos._sd = true;
    }
    if (typeof window.renderizarComposicaoDebitos === 'function' && !window.renderizarComposicaoDebitos._sd) {
      window.renderizarComposicaoDebitos = function (f) { try { S.composicao(f); } catch (e) { console.error('[status-debito] composição', e); } };
      window.renderizarComposicaoDebitos._sd = true;
    }
    // a tela de Debito pode ter sido pintada antes dos ganchos entrarem
    if (typeof window.showView === 'function' && !window.showView._sd) {
      var sv = window.showView;
      window.showView = function (id) {
        var r = sv.apply(this, arguments);
        if (id === 'debitos') setTimeout(function () { try { window.renderizarTabelaDebitos(); } catch (e) {} }, 0);
        return r;
      };
      Object.keys(sv).forEach(function (k) { window.showView[k] = sv[k]; });
      window.showView._sd = true;
    }
    if (typeof window._rfGerarHistorico === 'function' && !window._rfGerarHistorico._sd) {
      var gh = window._rfGerarHistorico;
      window._rfGerarHistorico = function (rf, nf) {
        var ev = gh.apply(this, arguments);
        try { S.historicoRF(rf, nf).forEach(function (e) { ev.push(e); }); } catch (e) { console.error('[status-debito] histórico', e); }
        return ev;
      };
      window._rfGerarHistorico._sd = true;
    }
  }
  // os ganchos precisam estar no lugar antes do primeiro calculo de indicadores.
  // data-sync-fixed.js é grande e pode chegar depois de 1 s (cache frio, celular):
  // com só 20 tentativas o gancho se perdia e o painel ficava com as funções
  // antigas (barras por rótulo, legenda errada). Tenta até 20 s e no DOMContentLoaded.
  (function tentar(n) {
    ganchos();
    if (!(window.atualizarKPIsDebitos && window.atualizarKPIsDebitos._sd) && (n || 0) < 400) setTimeout(function () { tentar((n || 0) + 1); }, 50);
  })(0);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { try { ganchos(); } catch (e) {} });
})();
