/* ══ Contratos — a troca de método e os DFs em aberto (pacote AV-CT) ══════════
   PRD de Contratos v2.10 (R-424), F-12, RF-CTR-110 a 114, RN-CTR-23 a 25.
   No tax-rs desde o PR #81 (02/12/2026).

   contrato_alcance  O contrato decide o método do DF quando ele entra
                     (RN-CTR-23): a geração da base passa a ler os contratos
                     como estavam na carga, e não o estado atual. Ao gravar um
                     contrato novo, ou uma edição que troca o método, o modal
                     calcula quantos DFs em aberto do fornecedor (sem pagamento
                     e sem apropriação) mudariam e, se algum mudar, pergunta
                     antes de gravar: Ajustar N DFs em aberto, Só os DFs novos
                     ou Voltar (RN-CTR-25). O ajuste só alcança DF em aberto e
                     deixa de fora o recolhimento assumido (RN-CTR-24). Cada DF
                     ajustado ganha CONTRATO REAPLICADO na linha do tempo, e o
                     histórico do contrato registra quantos foram ajustados.

   Com a flag desligada, fica o comportamento de sempre: a base relê o contrato
   atual e a gravação não pergunta nada.
   O protótipo não persiste contrato: os ajustes valem até recarregar a página,
   como as próprias edições do contrato.
   ═══════════════════════════════════════════════════════════════════════════ */
/* @pacote — o estado das flags é reescrito por tools/avaliacao.py promover */
window.shFeature && shFeature.registrar({"id": "AV-CT", "nome": "Contratos — a troca de método e os DFs em aberto", "branch": "feat/contrato-alcance", "entrada": "#/configuracoes/contratos", "flags": {"contrato_alcance": "avaliacao"}, "rotulos": {"contrato_alcance": "Ao trocar o método do contrato, perguntar se ajusta os DFs em aberto do fornecedor ou só os novos"}});
/* @fim-pacote */
(function () {
  'use strict';
  var A = window.shCtrAlcance = window.shCtrAlcance || {};
  function ligada() { return !window.shFeature || shFeature.ligada('contrato_alcance'); }

  // ── Os contratos como estavam quando os DFs da base entraram ─────────────
  function listaAtual() {
    return (window.contratosGlobal && window.contratosGlobal.length) ? window.contratosGlobal
      : (typeof _contratosData !== 'undefined' ? _contratosData : []);
  }
  var entrada = null;
  function fotoDaEntrada() {
    if (!entrada) entrada = JSON.parse(JSON.stringify(listaAtual()));
    return entrada;
  }
  fotoDaEntrada();
  function iso(br) { return typeof _brToISOLocal === 'function' ? _brToISOLocal(br) : br; }
  function cobre(c, cnpj, dataISO) { return c.cnpj === cnpj && dataISO >= iso(c.inicio) && dataISO <= iso(c.fim); }
  function buscarNa(lista, cnpj, dataISO) {
    for (var i = 0; i < lista.length; i++) if (cobre(lista[i], cnpj, dataISO)) return lista[i];
    return null;
  }

  // Recolhimento assumido à mão (log do módulo RAD): fica como está (RN-CTR-24)
  function assumidos() {
    var log = [];
    try { log = JSON.parse(localStorage.getItem('sh_acoes_rad_v1') || '[]') || []; } catch (e) { log = []; }
    var rev = {}, out = {};
    log.forEach(function (a) { if (a.tipo === 'reverter') rev[a.conversaoId] = true; });
    log.forEach(function (a) { if (a.tipo === 'assumir' && !rev[a.id]) out[String(a.nfNumero)] = true; });
    return out;
  }

  var ajustes = [];   // {ct, cnpj, em, por, n}
  var marcados = {};  // número do DF → ajuste aplicado na última geração
  var _assumidos = null;

  /* Chamado pela geração da base (nfRenderLista), DF a DF de entrada. */
  A.contratoNaEntrada = function (nf, statusCredito) {
    if (!ligada()) return typeof buscarContrato === 'function' ? buscarContrato(nf.cnpj, nf.data) : null;
    if (statusCredito === 'nao_apropriado') {
      if (!_assumidos) _assumidos = assumidos();
      for (var i = ajustes.length - 1; i >= 0; i--) {
        var aj = ajustes[i];
        if (cobre(aj.ct, nf.cnpj, nf.data) && !_assumidos[String(nf.numero)]) { marcados[String(nf.numero)] = aj; return aj.ct; }
      }
    }
    return buscarNa(fotoDaEntrada(), nf.cnpj, nf.data);
  };

  function agora() {
    var d = new Date(), p = function (n) { return String(n).padStart(2, '0'); };
    return { iso: d.toISOString(), br: p(d.getDate()) + '/' + p(d.getMonth() + 1) + '/' + d.getFullYear() + ' ' + p(d.getHours()) + ':' + p(d.getMinutes()) };
  }
  function rotulo(m) { return typeof contratoMetodoCfg === 'function' ? contratoMetodoCfg(m).rf : m; }
  function registrar(obj, ev) {
    obj._eventos = obj._eventos || [];
    if (!obj._eventos.some(function (e) { return e.id === ev.id; })) obj._eventos.push(ev);
  }

  // Depois de cada geração: o evento nos DFs que o ajuste alcançou
  function marcarEventos() {
    var lista = window.nfListaFiltradaGlobal || [];
    lista.forEach(function (rec) {
      if (rec.subTipo !== 'nf' || rec.tipo !== 'entrada') return;
      var aj = marcados[String(rec.numero)];
      if (!aj) return;
      var desc = 'Contrato reaplicado (' + aj.ct.id + '): recolhimento de ' + aj.de[String(rec.numero)] + ' para ' + rotulo(aj.ct.metodo)
        + ' · ajuste dos DFs em aberto escolhido ao gravar o contrato';
      var base = { ts: aj.em.iso, data: aj.em.br, tipo: 'CONTRATO REAPLICADO', modulo: 'Créditos', ator: aj.por, desc: desc, cls: 'pending' };
      rec.metodoPagamentoOrigem = 'contrato_reaplicado';
      registrar(rec, Object.assign({ id: 'ctr-' + aj.id + ':df', dfEvento: false }, base));
      (rec.registrosFiscais || []).forEach(function (rf) {
        rf.metodoPagamentoOrigem = 'contrato_reaplicado';
        registrar(rf, Object.assign({ id: 'ctr-' + aj.id + ':rf-' + rf.id, dfEvento: true }, base,
          { desc: desc + ' · ' + String(rf.tipoFiscal || '').toUpperCase() }));
      });
    });
  }

  if (typeof window.nfRenderLista === 'function') {
    var gerar = window.nfRenderLista;
    window.nfRenderLista = function () {
      marcados = {}; _assumidos = null;
      var r = gerar.apply(this, arguments);
      try { if (ligada()) marcarEventos(); } catch (e) { console.error('[AV-CT] eventos do ajuste', e); }
      return r;
    };
  }

  // ── A prévia: quantos DFs em aberto mudariam (RF-CTR-110, mesma regra do ajuste) ──
  function emAberto(cnpj, iniStr, fimStr) {
    var ini = iso(iniStr), fim = iso(fimStr), ass = assumidos();
    return (window._nfListaCompleta || window.nfListaFiltradaGlobal || []).filter(function (r) {
      return r.subTipo === 'nf' && r.tipo === 'entrada' && r.cnpj === cnpj && r.data >= ini && r.data <= fim
        && r.statusCredito === 'nao_apropriado' && r.metodoPagamentoOrigem !== 'alteracao_manual' && !ass[String(r.numero)];
    });
  }
  A.previa = function (cnpj, iniStr, fimStr, metodo) {
    var alvo = rotulo(metodo), por = { RAD: 0, Fornecedor: 0, 'Split Payment': 0 }, dfs = [];
    emAberto(cnpj, iniStr, fimStr).forEach(function (r) {
      if ((r.metodoPagamento || 'Fornecedor') === alvo) return;
      por[alvo] = (por[alvo] || 0) + 1; dfs.push(r);
    });
    return { total: dfs.length, alvo: alvo, dfs: dfs };
  };

  // ── A pergunta (RF-CTR-111) ─────────────────────────────────────────────
  var escolhas = {}, previas = {};
  (function css() {
    if (document.getElementById('ctr-alcance-css')) return;
    var s = document.createElement('style');
    s.id = 'ctr-alcance-css';
    s.textContent = ''
      + '.ctr-alc{margin:4px 0 12px;padding:12px 14px;border:1px solid rgba(var(--amber-rgb),.55);border-left:3px solid var(--amber);'
      + 'border-radius:8px;background:rgba(var(--amber-rgb),.10)}'
      + '.ctr-alc-t{font-size:13px;font-weight:700;color:var(--txt1);margin-bottom:4px}'
      + '.ctr-alc-d{font-size:12px;line-height:1.5;color:var(--txt2);margin-bottom:10px}'
      + '.ctr-alc-a{display:flex;flex-wrap:wrap;gap:8px}'
      + '.ctr-alc-a button{padding:7px 12px;border-radius:999px;border:1px solid var(--border);background:none;color:var(--txt1);'
      + 'font-size:12px;font-family:inherit;cursor:pointer}'
      + '.ctr-alc-a button.ok{background:var(--teal);border-color:var(--teal);color:var(--bg);font-weight:600}'
      + '@media (max-width:640px){.ctr-alc-a button{flex:1 1 100%}}';
    document.head.appendChild(s);
  })();

  function botaoSalvar(ancora) {
    var el = document.getElementById(ancora);
    var modal = el && (el.closest('#ctr-edit-overlay') || el.closest('#contrato-modal-overlay') || document);
    if (!modal) return null;
    return Array.prototype.find.call(modal.querySelectorAll('button'), function (b) {
      var oc = b.getAttribute('onclick') || '';
      return oc.indexOf('contratosSalvarEdicao') !== -1 || oc.indexOf('contratosCadastrar') !== -1;
    }) || null;
  }
  function fecharPergunta(ancora) {
    var box = document.getElementById('ctr-alcance-box');
    if (box) box.remove();
    var b = botaoSalvar(ancora);
    if (b) { b.disabled = false; b.style.opacity = ''; b.style.cursor = 'pointer'; }
  }

  /* Antes de gravar. Devolve true quando a pergunta ficou aberta (quem chamou
     não grava agora; a resposta chama ctx.salvar de novo). */
  A.perguntar = function (ctx) {
    if (!ligada() || !ctx.mudou) { delete escolhas[ctx.chave]; return false; }
    if (escolhas[ctx.chave]) return false;
    var pv = A.previa(ctx.cnpj, ctx.iniStr, ctx.fimStr, ctx.metodo);
    previas[ctx.chave] = pv;
    if (!pv.total) { escolhas[ctx.chave] = 'novos'; return false; }   // RF-CTR-112
    var ancora = document.getElementById(ctx.ancora);
    if (!ancora) return false;
    fecharPergunta(ctx.ancora);
    var n = pv.total, paraRad = pv.alvo === 'RAD', paraForn = pv.alvo === 'Fornecedor';
    var sentido = paraRad ? n + ' passariam a RAD' : paraForn ? n + ' voltariam ao fornecedor' : n + ' passariam a Split Payment';
    var box = document.createElement('div');
    box.id = 'ctr-alcance-box'; box.className = 'ctr-alc';
    box.setAttribute('role', 'alertdialog');
    box.setAttribute('aria-label', 'Ajustar o método dos DFs em aberto');
    box.innerHTML = '<div class="ctr-alc-t">Ajustar o método dos DFs em aberto?</div>'
      + '<div class="ctr-alc-d">Este contrato muda o método de recolhimento de ' + n + ' DF' + (n === 1 ? '' : 's') + ' em aberto deste fornecedor ('
      + sentido + '). Em aberto é o DF de entrada ainda sem pagamento nem apropriação. DFs com recolhimento assumido à mão ficam como estão.</div>'
      + '<div class="ctr-alc-a"><button type="button" data-r="voltar">Voltar</button>'
      + '<button type="button" data-r="novos">Só os DFs novos</button>'
      + '<button type="button" class="ok" data-r="abertos">Ajustar ' + n + ' DF' + (n === 1 ? '' : 's') + ' em aberto</button></div>';
    box.addEventListener('click', function (e) {
      var r = e.target && e.target.getAttribute && e.target.getAttribute('data-r');
      if (!r) return;
      fecharPergunta(ctx.ancora);
      if (r === 'voltar') { delete escolhas[ctx.chave]; return; }
      escolhas[ctx.chave] = r;
      ctx.salvar();
    });
    ancora.parentNode.insertBefore(box, ancora);
    var b = botaoSalvar(ctx.ancora);
    if (b) { b.disabled = true; b.style.opacity = '.5'; b.style.cursor = 'not-allowed'; }
    return true;
  };

  /* Depois de gravar o contrato. Com "Ajustar", guarda o ajuste, regera a base
     e devolve a linha do histórico do contrato. */
  A.gravado = function (chave, ct) {
    var escolha = escolhas[chave], pv = previas[chave];
    delete escolhas[chave]; delete previas[chave];
    if (!ligada() || escolha !== 'abertos' || !pv || !pv.total) return null;
    var de = {};
    pv.dfs.forEach(function (r) { de[String(r.numero)] = r.metodoPagamento || 'Fornecedor'; });
    var foto = JSON.parse(JSON.stringify(ct));
    ajustes.push({ id: Date.now().toString(36), ct: foto, cnpj: ct.cnpj, em: agora(), de: de, n: pv.total,
      por: (typeof CONTRATO_USUARIO_ATUAL !== 'undefined' && CONTRATO_USUARIO_ATUAL) || 'Usuário' });
    setTimeout(function () {
      [function () { nfRenderLista(); },
       function () { if (typeof creditosDFsRender === 'function') creditosDFsRender(); },
       function () { window.renderizarTabelaCreditos && window.renderizarTabelaCreditos(); },
       function () { window.renderizarTabelaPagamentos && window.renderizarTabelaPagamentos(); },
       function () { window.renderizarPagamentosMetodo && window.renderizarPagamentosMetodo(); },
       function () { window.atualizarKPIsDashboard && window.atualizarKPIsDashboard(); },
       function () { if (typeof contratosRenderTabela === 'function') contratosRenderTabela(); }
      ].forEach(function (fn) { try { fn(); } catch (e) {} });
    }, 0);
    return { campo: 'DFs em aberto ajustados ao método', de: '—', para: String(pv.total) };
  };
  A._ajustes = function () { return ajustes.slice(); };
})();
