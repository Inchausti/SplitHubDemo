/* @pacote — o estado das flags é reescrito por tools/avaliacao.py promover */
window.shFeature && shFeature.registrar({"id": "AV-MC", "nome": "Detalhe da inconsistência — problema explicado e memória de cálculo", "branch": "feat/inc-memoria-calculo", "entrada": "#/inconsistencias/kanban", "flags": {"inc_memoria_calculo": "avaliacao"}, "rotulos": {"inc_memoria_calculo": "Descrição do problema detalhada no card da inconsistência (o que aconteceu, onde, como foi detectado, impacto e o que encerra) e memória de cálculo passo a passo quando há divergência de valores"}});
/* @fim-pacote */

/* ══ Detalhe da inconsistência — problema explicado e memória de cálculo ═════
   Pedido do usuário em 03/12/2026: no card da inconsistência, a descrição do
   problema dizia só o tipo, em texto genérico. Agora:

     · no topo do painel largo, o bloco Entenda o problema: uma manchete com
       os números do caso, e quatro caixas — o que aconteceu, onde está, como
       o SplitHub detectou, o impacto no crédito ou no débito e o que encerra
       a ocorrência. O órgão é sempre nomeado (Receita Federal para a CBS,
       Comitê Gestor do IBS para o IBS), nunca "Fisco".
     · quando o problema é divergência de valores, a Memória de cálculo: os
       dois lados e a diferença em destaque, e a tabela passo a passo com o
       item, a fórmula, o valor e a fonte de cada número, terminando no
       efeito sobre o crédito. Os números saem dos módulos que criaram a
       ocorrência (parcialidade, glosa, eventos, ressarcimento) quando eles
       guardam os dois lados; nos tipos da base sintética, o lado do órgão é
       derivado do documento de forma determinística, e a nota diz isso.
     · no painel estreito, a Descrição do Problema vira o resumo de uma linha
       e aponta para o detalhamento.

   Divergência nunca aplica valor sozinha: a memória mostra a conta, não
   move saldo. Com a flag desligada, o card de sempre.
   ═══════════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  function on() { return !window.shFeature || shFeature.ligada('inc_memoria_calculo'); }

  (function () {
    if (document.getElementById('mc-css')) return;
    var l = document.createElement('link');
    l.id = 'mc-css'; l.rel = 'stylesheet'; l.href = 'css/inc-memoria-calculo.css?v=2';
    document.head.appendChild(l);
  })();

  /* ── utilitários ─────────────────────────────────────────────────────── */
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function r2(v) { return Math.round((Number(v) || 0) * 100) / 100; }
  function m(v) { return 'R$ ' + (Number(v) || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function ms(v) { return (v < 0 ? '−' : '+') + m(Math.abs(v)); }
  function pct(v, d) { return (Number(v) || 0).toLocaleString('pt-BR', { minimumFractionDigits: d == null ? 2 : d, maximumFractionDigits: d == null ? 2 : d }) + '%'; }
  function br(iso) { var p = String(iso || '').slice(0, 10).split('-'); return p.length === 3 ? p[2] + '/' + p[1] + '/' + p[0] : '—'; }
  function mesAno(iso) { var p = String(iso || '').split('-'); return p.length >= 2 ? p[1] + '/' + p[0] : '—'; }
  function hash(s) { var h = 0; s = String(s || ''); for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0; return h; }

  var ORG = { CBS: 'Receita Federal', IBS: 'Comitê Gestor do IBS' };
  function orgao(T) { return ORG[T] || 'Receita Federal (CBS) e Comitê Gestor do IBS (IBS)'; }
  function daOrg(T) { return T === 'CBS' ? 'da Receita Federal' : T === 'IBS' ? 'do Comitê Gestor do IBS' : 'do órgão de cada tributo'; }
  function peloOrg(T) { return T === 'CBS' ? 'pela Receita Federal' : T === 'IBS' ? 'pelo Comitê Gestor do IBS' : 'pelo órgão de cada tributo'; }

  function contexto(inc) {
    var L = window.nfListaFiltradaGlobal || window._nfListaCompleta || [];
    var nf = null, rf = null;
    if (inc.nfNumero) nf = L.filter(function (n) { return String(n.numero) === String(inc.nfNumero); })[0] || null;
    if (nf && inc.rfId) rf = (nf.registrosFiscais || []).filter(function (r) { return r.id === inc.rfId; })[0] || null;
    var T = String(inc.tipoFiscal || '').toUpperCase();
    if (T !== 'IBS' && T !== 'CBS') T = rf ? String(rf.tipoFiscal || '').toUpperCase() : '—';
    if (T !== 'IBS' && T !== 'CBS') T = '—';
    return { nf: nf, rf: rf, T: T, O: orgao(T), ent: inc.tipoFluxo !== 'saida', h: hash(inc.id + '|' + inc.tipo), per: mesAno(inc.dataISO) };
  }

  /* ── memória de cálculo ──────────────────────────────────────────────────
     { lados: [a, b, dif], passos: [{ item, fx, v, fo, cls }], nota, efeito } */
  function lado(r, v, f, dif) { return { r: r, v: v, f: f || '', dif: !!dif }; }
  function passo(item, fx, v, fo, cls) { return { item: item, fx: fx || '', v: v, fo: fo || '', cls: cls || '' }; }
  var NOTA_SINT = 'Protótipo: o lado do órgão deste tipo é derivado do documento pela base sintética, de forma determinística. Em produção, ele vem da leitura da apuração assistida.';

  function efeitoCredito(c, inc, dif, base) {
    if (!c.ent) return 'Saída: o débito de ' + c.T + ' fica em revisão por <b>' + m(Math.abs(dif)) + '</b>. Se o destaque estiver certo, quem corrige é o órgão; se não, a nota é retificada e o débito acompanha.';
    return 'Crédito de ' + c.T + ' em risco: <b>' + m(Math.abs(dif)) + '</b>'
      + (base != null ? ' de ' + m(base) : '')
      + '. Enquanto a ocorrência estiver aberta, nenhum dos dois valores é aplicado sozinho e o RF não avança na apropriação.';
  }

  var MEM = {};

  MEM.capur_divergente = function (inc, c) {
    var d = inc.divergencia, rf = c.rf, P = window.shParcial;
    if (d && d.tipo === 'mov_orgao_sem_contrapartida') return MEM.mov_orgao_sem_contrapartida(inc, c);
    if (d && rf && rf.balances && P && P.orgao) {
      var o = P.orgao(rf, c.nf), dv = o && o.div;
      if (dv && dv.tipo === 'apurado') {
        var s = r2(rf.balances[dv.parc] || 0), ob = r2(s - dv.valor), tot = r2(rf.valor), totO = r2(tot - dv.valor);
        return {
          lados: [lado('SplitHub · ' + P.rot(dv.parc), s, 'saldo da parcela no RF'), lado(c.O + ' · ' + P.rot(dv.parc), ob, 'leitura da apuração assistida'), lado('Diferença', dv.valor, 'apurado a menos pelo órgão', true)],
          passos: [
            passo(c.T + ' apurado no SplitHub', 'soma das parcelas do RF', tot, 'RF ' + rf.id),
            passo('Parcela ' + P.rot(dv.parc) + ' no SplitHub', '', s, 'RF ' + rf.id + ' · partição'),
            passo('Parcela ' + P.rot(dv.parc) + ' no órgão', '', ob, c.O + ' · apuração assistida ' + c.per),
            passo('Diferença na parcela', '(2) − (3)', dv.valor, 'conciliação de apuração', 'mc-res'),
            passo(c.T + ' apurado pelo órgão', '(1) − (4)', totO, c.O)
          ],
          efeito: efeitoCredito(c, inc, dv.valor, tot)
        };
      }
    }
    var dest = r2(inc.valor), base = r2(inc.valorTotal), pcs = [1.5, 2, 2.5, 3, 4, 5], p = pcs[c.h % pcs.length];
    var dif = r2(dest * p / 100), apu = r2(dest - dif), ps = [];
    if (base > 0) ps.push(passo('Base de cálculo', 'valor da operação no DF', base, inc.dfNum));
    ps.push(passo(c.T + ' destacado no DF', '', dest, inc.dfNum + ' · grupo ' + c.T + ' dos itens'));
    if (base > 0) ps.push(passo('Alíquota efetiva do destaque', '(' + (ps.length) + ') ÷ (1)', pct(dest / base * 100, 4), 'cálculo do SplitHub'));
    var nApu = ps.length + 1;
    ps.push(passo(c.T + ' na apuração assistida', '', apu, c.O + ' · apuração ' + c.per));
    if (base > 0) ps.push(passo('Alíquota efetiva do órgão', '(' + nApu + ') ÷ (1)', pct(apu / base * 100, 4), 'cálculo do SplitHub'));
    var nDest = base > 0 ? 2 : 1;
    ps.push(passo('Diferença', '(' + nDest + ') − (' + nApu + ')', dif, 'conciliação de apuração (CAPUR)', 'mc-res'));
    ps.push(passo('Diferença relativa', '(' + ps.length + ') ÷ (' + nDest + ')', pct(p, 2), ''));
    return {
      lados: [lado('Destacado no DF', dest, inc.dfNum), lado('Apurado ' + peloOrg(c.T), apu, 'apuração assistida ' + c.per), lado('Diferença', dif, pct(p, 2) + ' do destacado', true)],
      passos: ps, nota: NOTA_SINT, efeito: efeitoCredito(c, inc, dif, dest)
    };
  };

  MEM.capur_aliquota = function (inc, c) {
    if (inc.divergencia) return MEM.capur_divergente(inc, c);
    var dest = r2(inc.valor), base = r2(inc.valorTotal);
    if (!(base > 0)) return null;
    var apl = dest / base * 100, ds = [0.25, 0.5, 0.75, 1], dlt = ds[c.h % ds.length];
    var vig = Math.max(0.1, Math.round(apl * 100) / 100 - dlt), esp = r2(base * vig / 100), dif = r2(dest - esp);
    return {
      lados: [lado('Destacado no DF', dest, 'alíquota efetiva ' + pct(apl, 4)), lado('Esperado na alíquota vigente', esp, 'alíquota ' + pct(vig, 2)), lado('Diferença', dif, pct(apl - vig, 4).replace('%', ' p.p.'), true)],
      passos: [
        passo('Base de cálculo', 'valor da operação no DF', base, inc.dfNum),
        passo(c.T + ' destacado no DF', '', dest, inc.dfNum + ' · grupo ' + c.T + ' dos itens'),
        passo('Alíquota aplicada (efetiva)', '(2) ÷ (1)', pct(apl, 4), 'cálculo do SplitHub'),
        passo('Alíquota vigente para a operação', '', pct(vig, 2), c.O + ' · tabela do período ' + c.per),
        passo(c.T + ' esperado', '(1) × (4)', esp, 'cálculo do SplitHub'),
        passo('Diferença no tributo', '(2) − (5)', dif, 'conciliação de apuração (CAPUR)', 'mc-res'),
        passo('Diferença na alíquota', '(3) − (4)', pct(apl - vig, 4).replace('%', ' p.p.'), '')
      ],
      nota: 'Protótipo: a alíquota vigente é simulada a partir do documento. Em produção, ela vem da tabela oficial do órgão para a classificação tributária do item e o período.',
      efeito: c.ent
        ? 'O crédito de ' + c.T + ' só se sustenta até o valor da alíquota vigente: <b>' + m(dif) + '</b> excedem o esperado e ficam em risco de glosa. O RF não avança na apropriação enquanto a ocorrência estiver aberta.'
        : efeitoCredito(c, inc, dif, dest)
    };
  };

  MEM.mov_orgao_sem_contrapartida = function (inc, c) {
    var d = inc.divergencia, rf = c.rf, P = window.shParcial;
    if (!rf || !rf.balances || !P || !P.orgao) return null;
    var o = P.orgao(rf, c.nf), dv = o && o.div;
    if (!dv || dv.tipo !== 'mov') return null;
    var de = r2(rf.balances[dv.de] || 0), para = r2(rf.balances[dv.para] || 0);
    return {
      lados: [lado('SplitHub · ' + P.rot(dv.de), de, 'saldo da parcela no RF'), lado(c.O + ' · ' + P.rot(dv.de), r2(de - dv.valor), 'leitura da apuração assistida'), lado('Movido pelo órgão', dv.valor, 'para ' + P.rot(dv.para), true)],
      passos: [
        passo('Parcela ' + P.rot(dv.de) + ' no SplitHub', '', de, 'RF ' + rf.id + ' · partição'),
        passo('Parcela ' + P.rot(dv.de) + ' no órgão', '', r2(de - dv.valor), c.O + ' · apuração assistida ' + c.per),
        passo('Movimento sem contrapartida', '(1) − (2)', dv.valor, 'conciliação de apuração', 'mc-res'),
        passo('Parcela ' + P.rot(dv.para) + ' no SplitHub', '', para, 'RF ' + rf.id + ' · partição'),
        passo('Parcela ' + P.rot(dv.para) + ' no órgão', '(4) + (3)', r2(para + dv.valor), c.O),
        passo(c.T + ' apurado, nos dois lados', 'soma das parcelas', r2(rf.valor), 'o total fecha; muda só a parcela', 'mc-ok')
      ],
      efeito: 'O órgão trata <b>' + m(dv.valor) + '</b> como ' + P.rot(dv.para).toLowerCase() + ' — na prática, uma glosa que ainda não foi registrada aqui. O valor só muda de parcela no SplitHub depois da análise.'
    };
  };

  MEM.reconhecido_diferente_pago = function (inc, c) {
    var rf = c.rf, P = window.shParcial;
    if (!rf || !P || !P.cfin) return null;
    var f = P.cfin(rf, c.nf); if (!f.diverge) return null;
    var dif = r2(f.pago - f.reconhecido);
    return {
      lados: [lado('Pago no recolhimento', f.pago, 'comprovante'), lado('Reconhecido ' + peloOrg(c.T), f.reconhecido, 'extinção do débito'), lado('Diferença', dif, 'pago sem reconhecimento', true)],
      passos: [
        passo(c.T + ' apurado no RF', '', r2(rf.valor), 'RF ' + rf.id),
        passo('Pago no recolhimento', '', f.pago, 'comprovante de pagamento · ' + (rf.metodoPagamento || 'RAD')),
        passo('Reconhecido como extinção', '', f.reconhecido, c.O + ' · conciliação financeira'),
        passo('Diferença', '(2) − (3)', dif, 'conciliação financeira (CFIN)', 'mc-res'),
        passo('Crédito que pode nascer', 'menor entre (2) e (3)', Math.min(f.pago, f.reconhecido), 'art. 47 · na medida do débito extinto', 'mc-ok')
      ],
      efeito: 'O crédito nasce só na medida do débito extinto (art. 47): <b>' + m(Math.min(f.pago, f.reconhecido)) + '</b>. A diferença de <b>' + m(Math.abs(dif)) + '</b> precisa de explicação — recolhimento a maior, guia de outro documento ou reconhecimento pendente no órgão.'
    };
  };

  MEM.particao_nao_fecha = function (inc, c) {
    var rf = c.rf, P = window.shParcial;
    if (!rf || !rf.balances || !P || !P.PARC) return null;
    var ps = [], n = 0, soma = 0;
    P.PARC.forEach(function (p) {
      var v = r2(rf.balances[p.k] || 0); if (!v) return;
      n++; soma = r2(soma + v);
      ps.push(passo('Parcela ' + p.rot, '', v, 'RF ' + rf.id + ' · partição'));
    });
    var tot = r2(rf.valor), dif = r2(soma - tot);
    ps.push(passo('Soma das parcelas', n ? '(1) + … + (' + n + ')' : '', soma, 'cálculo do SplitHub'));
    ps.push(passo(c.T + ' apurado no RF', '', tot, 'RF ' + rf.id));
    ps.push(passo('Diferença', '(' + (n + 1) + ') − (' + (n + 2) + ')', dif, 'regra: a partição fecha com o apurado', 'mc-res'));
    return {
      lados: [lado('Soma das parcelas', soma, n + ' parcela' + (n === 1 ? '' : 's')), lado('Apurado', tot, 'RF ' + rf.id), lado('Diferença', dif, 'não fecha', true)],
      passos: ps,
      efeito: 'Uma parcela foi informada ou gravada errada. Até a correção, os saldos de ' + c.T + ' deste RF não são confiáveis para apropriar, utilizar ou ressarcir.'
    };
  };

  MEM.cfin_valor = function (inc, c) {
    var apu = r2(inc.valor), pcs = [0.5, 1, 1.5, 2, 3], p = pcs[c.h % pcs.length], dif = r2(apu * p / 100), rec = r2(apu - dif);
    return {
      lados: [lado(c.T + ' apurado', apu, 'a recolher pelo split'), lado('Recolhido no comprovante', rec, 'instituição financeira'), lado('Diferença', dif, pct(p, 1) + ' do apurado', true)],
      passos: [
        passo(c.T + ' apurado no RF', '', apu, inc.rfId ? 'RF ' + inc.rfId : inc.dfNum),
        passo('Recolhido no split', '', rec, 'comprovante da instituição financeira'),
        passo('Diferença', '(1) − (2)', dif, 'conciliação financeira (CFIN)', 'mc-res'),
        passo('Crédito comprovado', '(2)', rec, 'art. 47 · na medida do recolhido', 'mc-ok')
      ],
      nota: NOTA_SINT.replace('da apuração assistida', 'do comprovante da instituição financeira'),
      efeito: c.ent
        ? 'Só <b>' + m(rec) + '</b> têm comprovação de recolhimento. Os <b>' + m(dif) + '</b> restantes não sustentam crédito até o comprovante ser corrigido ou a diferença recolhida.'
        : efeitoCredito(c, inc, dif, apu)
    };
  };

  MEM.cfin_split = function (inc, c) {
    var apu = r2(inc.valor);
    return {
      lados: [lado(c.T + ' a recolher pelo split', apu, 'apurado no RF'), lado('Confirmado pela instituição', 0, 'nenhum comprovante'), lado('Sem comprovação', apu, '100% do apurado', true)],
      passos: [
        passo(c.T + ' apurado no RF', '', apu, inc.rfId ? 'RF ' + inc.rfId : inc.dfNum),
        passo('Split confirmado', '', 0, 'instituição financeira · nenhum comprovante recebido'),
        passo('Sem comprovação', '(1) − (2)', apu, 'conciliação financeira (CFIN)', 'mc-res')
      ],
      efeito: c.ent
        ? 'Sem o recolhimento comprovado, o crédito de <b>' + m(apu) + '</b> não nasce (art. 47). O prazo do tributo segue correndo.'
        : 'O débito de <b>' + m(apu) + '</b> não tem recolhimento confirmado e pode ser cobrado do contribuinte.'
    };
  };

  MEM.glosa = function (inc, c) {
    var G = window.shGlosa, f = G && (G.fichas || []).filter(function (x) { return x.rfId === inc.rfId && x.status !== 'revertida'; })[0];
    if (!f) return null;
    var apu = r2(f.valorApurado || inc.valor), gl = r2(f.valor), rem = r2(apu - gl);
    return {
      lados: [lado(c.T + ' apurado', apu, 'RF ' + f.rfId), lado('Glosado ' + peloOrg(c.T), gl, f.causaNome || '', true), lado('Remanescente', rem, rem > 0 ? 'segue com as próprias datas' : 'nada a apropriar')],
      passos: [
        passo(c.T + ' apurado no RF', '', apu, 'RF ' + f.rfId),
        passo('Valor glosado', '', gl, (f.orgao || c.O) + (f.evidencia ? ' · ' + f.evidencia : '') + (f.baseLegal ? ' · ' + f.baseLegal : ''), 'mc-res'),
        passo('Crédito remanescente', '(1) − (2)', rem, rem > 0 ? 'segue no fluxo' : '—', rem > 0 ? 'mc-ok' : '')
      ],
      nota: 'Causa: ' + esc(f.causaNome || '—') + (f.causaDesc ? ' — ' + esc(f.causaDesc) : '') + '. Prazo para impugnar: ' + br(f.prazoImpugnacao) + '.',
      efeito: 'Saem do fluxo <b>' + m(gl) + '</b> de crédito de ' + c.T + (rem > 0 ? '; os <b>' + m(rem) + '</b> restantes seguem com as próprias datas e prazos.' : '.') + (f.recuperavel ? ' A glosa é recuperável se a causa for sanada.' : '')
    };
  };

  function evInt() { return window.shEvm && window.shEvm._int; }
  function evento(id) { var I = evInt(); return I && I.ST && (I.ST.eventos || []).filter(function (e) { return e.id === id; })[0]; }
  function evNome(ev) { var I = evInt(); return ev.cod + (I && I.CAT && I.CAT[ev.cod] ? ' · ' + I.CAT[ev.cod].nome : ''); }

  MEM.evt_valor = function (inc, c) {
    var ev = evento(inc.evento), x = ev && ev.trib && ev.trib[c.T];
    if (!x) return null;
    var esp = r2(x.antes + x.delta), obs = x.observado == null ? r2(x.antes) : r2(x.observado), dif = r2(obs - esp);
    return {
      lados: [lado('Esperado depois do evento', esp, ev.id), lado('Lido ' + (x.semReflexo ? 'no fim da janela' : 'no órgão'), obs, c.O), lado('Diferença', ms(dif), x.semReflexo ? 'o órgão não moveu nada' : 'lido − esperado', true)],
      passos: [
        passo(c.T + ' do documento antes do evento', '', r2(x.antes), 'SplitHub · ' + inc.dfNum),
        passo('Efeito previsto do evento', evNome(ev), ms(x.delta), ev.id + ' · protocolo ' + (ev.protocolo || '—')),
        passo(c.T + ' esperado', '(1) + (2)', esp, 'cálculo do SplitHub'),
        passo(c.T + ' lido no órgão', '', obs, c.O + (x.semReflexo ? ' · sem reflexo na janela' : '')),
        passo('Diferença', '(4) − (3)', ms(dif), 'confronto do evento', 'mc-res')
      ],
      efeito: 'Nada foi aplicado — divergência nunca aplica valor sozinha. O efeito de ' + ms(x.delta) + ' do ' + ev.id + ' só entra no saldo quando o órgão refletir o mesmo valor.'
    };
  };

  MEM.evt_nao_atribuivel = function (inc, c) {
    var ids = inc.eventos || []; if (!ids.length) return null;
    var ps = [], soma = 0;
    ids.forEach(function (id) {
      var ev = evento(id), x = ev && ev.trib && ev.trib.CBS; if (!x) return;
      soma = r2(soma + x.delta);
      ps.push(passo('Efeito previsto · ' + id, evNome(ev), ms(x.delta), 'evento autorizado na SEFAZ'));
    });
    if (!ps.length) return null;
    var n = ps.length;
    ps.push(passo('Soma dos eventos', '(1) + … + (' + n + ')', ms(soma), 'cálculo do SplitHub'));
    ps.push(passo('Movido pela Receita Federal na leitura', '', ms(soma), 'Receita Federal · mesma leitura'));
    ps.push(passo('Diferença no montante', '(' + (n + 2) + ') − (' + (n + 1) + ')', m(0), 'o montante fecha', 'mc-ok'));
    return {
      lados: [lado('Soma dos eventos', ms(soma), n + ' eventos'), lado('Movido pela Receita Federal', ms(soma), 'uma leitura'), lado('Sem imputação', Math.abs(soma), 'qual evento é qual?', true)],
      passos: ps,
      efeito: 'O montante fecha, mas a Receita Federal moveu tudo numa leitura só: não dá para dizer qual parte é de cada evento. O valor foi aplicado em montante; a imputação por evento fica pendente.'
    };
  };

  MEM.evt_ausente = function (inc, c) {
    var v = r2(inc.valor);
    return {
      lados: [lado('Movido pelo órgão', ms(-v), c.O), lado('Justificado por evento', 0, 'evento esperado não chegou'), lado('Sem justificativa', v, 'aguardando o evento', true)],
      passos: [
        passo(c.T + ' movido pelo órgão no documento', '', ms(-v), c.O),
        passo('Eventos recebidos que explicam o movimento', '', m(0), 'SplitHub · eventos do documento'),
        passo('Movimento sem evento', '|(1)| − (2)', v, 'espera do evento esperado', 'mc-res')
      ],
      efeito: 'O saldo do documento no órgão já mudou, mas o evento que justifica a mudança não chegou. Sem ele, o SplitHub não reflete o valor.'
    };
  };

  MEM.apur_df_sem_registro = function (inc, c) {
    var v = r2(inc.valor);
    return {
      lados: [lado('Tributos no DF', v, inc.dfNum), lado('Na apuração assistida', 0, 'documento não localizado'), lado('Sem lastro no órgão', v, '', true)],
      passos: [
        passo('IBS + CBS do documento', '', v, inc.dfNum),
        passo('Registrado na apuração assistida', '', 0, 'Receita Federal e Comitê Gestor do IBS'),
        passo('Sem lastro', '(1) − (2)', v, 'conciliação de apuração', 'mc-res')
      ],
      efeito: 'Sem o registro no órgão, o crédito não se apropria (art. 47). <b>' + m(v) + '</b> ficam parados até o documento aparecer na apuração assistida.'
    };
  };

  MEM.apur_registro_sem_df = function (inc, c) {
    var v = r2(inc.valor);
    return {
      lados: [lado('Registrado ' + peloOrg(c.T), v, 'apuração assistida'), lado('Documento na plataforma', 0, 'não ingerido'), lado('Sem documento', v, '', true)],
      passos: [
        passo(c.T + ' registrado pelo órgão', '', v, c.O + ' · período ' + c.per),
        passo('Documento correspondente no SplitHub', '', 0, 'ingestão'),
        passo('Sem documento', '(1) − (2)', v, 'conciliação de apuração', 'mc-res')
      ],
      efeito: c.ent
        ? 'Há ' + c.T + ' de <b>' + m(v) + '</b> no órgão sem documento aqui: crédito que pode estar sendo perdido por falta de ingestão.'
        : 'Há débito de <b>' + m(v) + '</b> no órgão sem documento aqui: verifique se a operação é da empresa.'
    };
  };

  MEM.res_saldo_divergente = function (inc, c) {
    var v = r2(inc.valor), pcs = [1, 2, 3, 4], p = pcs[c.h % pcs.length], dif = r2(v * p / 100), rfb = r2(v - dif);
    return {
      lados: [lado('Saldo credor no SplitHub', v, 'RF ' + (inc.rfId || '—')), lado('Saldo credor na Receita Federal', rfb, 'consulta do pedido'), lado('Diferença', dif, pct(p, 0), true)],
      passos: [
        passo('Saldo credor de CBS no SplitHub', '', v, 'ressarcimento · período ' + c.per),
        passo('Saldo credor de CBS na Receita Federal', '', rfb, 'Receita Federal'),
        passo('Diferença', '(1) − (2)', dif, 'conferência do ressarcimento', 'mc-res'),
        passo('Valor que pode ser pedido sem risco', 'menor entre (1) e (2)', rfb, '', 'mc-ok')
      ],
      nota: NOTA_SINT.replace('da apuração assistida', 'do saldo credor da Receita Federal'),
      efeito: 'Pedir ressarcimento acima de <b>' + m(rfb) + '</b> leva a indeferimento parcial. Conciliar o saldo antes de protocolar.'
    };
  };

  MEM.res_pagamento_divergente = function (inc, c) {
    var ped = r2(inc.valorTotal), def = r2(inc.valorLiq), dif = r2(ped - def);
    if (!(ped > 0)) return null;
    return {
      lados: [lado('Pedido', ped, inc.dfNum), lado('Deferido', def, c.O), lado('Remanescente', dif, 'a revisar', true)],
      passos: [
        passo('Valor pedido', '', ped, 'pedido ' + inc.dfNum),
        passo('Valor deferido', '', def, c.O + ' · decisão'),
        passo('Remanescente', '(1) − (2)', dif, '', 'mc-res')
      ],
      efeito: 'Os <b>' + m(dif) + '</b> não deferidos voltam ao saldo credor ou são contestados — decida o destino antes do próximo pedido.'
    };
  };

  MEM.duplicidade_rf = function (inc, c) {
    var v = r2(inc.valor);
    return {
      lados: [lado('Valor do RF', v, inc.dfNum), lado('Registros para o mesmo DF e tributo', '2', 'devia ser 1'), lado('Crédito em duplicidade', v, '', true)],
      passos: [
        passo('Valor do tributo no RF', '', v, inc.dfNum),
        passo('Registros fiscais encontrados', '', '2', 'ingestão'),
        passo('Valor que seria contado duas vezes', '(1) × ((2) − 1)', v, 'regra: um RF por DF e tributo', 'mc-res')
      ],
      efeito: 'Se os dois registros seguirem, <b>' + m(v) + '</b> seriam apropriados duas vezes — crédito indevido.'
    };
  };

  function memoria(inc, c) {
    var t = inc.tipo, f = null;
    if (/^capur_(ibs|cbs)_divergente$/.test(t)) f = MEM.capur_divergente;
    else if (/^capur_(ibs|cbs)_aliquota$/.test(t)) f = MEM.capur_aliquota;
    else if (/^cfin_(ibs|cbs)_valor$/.test(t)) f = MEM.cfin_valor;
    else if (/^cfin_(ibs|cbs)_split$/.test(t)) f = MEM.cfin_split;
    else if (t === 'glosa_credito' || t === 'glosa_parcial') f = MEM.glosa;
    else if (t === 'evt_valor_divergente' || t === 'evt_nao_refletido') f = MEM.evt_valor;
    else f = MEM[t];
    if (!f) return null;
    try { return f(inc, c); } catch (e) { console.error('[memória de cálculo]', inc.id, e); return null; }
  }

  /* ── o texto do problema ─────────────────────────────────────────────────
     { manchete, aconteceu, detectou, impacto, encerra } — todos em HTML. */
  function texto(inc, c, mem) {
    var t = inc.tipo, doc = '<b>' + esc(inc.dfNum) + '</b>', forn = esc(inc.entidade || '—'), T = c.T, O = c.O;
    var L = mem && mem.lados, dif = L ? L[2].v : null;
    var x = {};
    if (/^capur_(ibs|cbs)_divergente$/.test(t) || (/^capur_(ibs|cbs)_aliquota$/.test(t) && inc.divergencia)) {
      if (inc.divergencia && inc.divergencia.tipo === 'mov_orgao_sem_contrapartida') return texto({ tipo: 'mov_orgao_sem_contrapartida', dfNum: inc.dfNum, entidade: inc.entidade, valor: inc.valor, rfId: inc.rfId, divergencia: inc.divergencia, tipoFluxo: inc.tipoFluxo }, c, mem);
      x.manchete = L ? 'O ' + doc + ', de ' + forn + ', tem ' + T + ' de <b>' + m(L[0].v) + '</b> no lado do SplitHub (' + esc(L[0].r) + '), e a apuração assistida ' + daOrg(T) + ' traz <b>' + m(L[1].v) + '</b>. Diferença de <b>' + m(dif) + '</b>.'
        : 'O valor de ' + T + ' do ' + doc + ' não fecha com a apuração assistida ' + daOrg(T) + '.';
      x.aconteceu = 'Na conciliação de apuração do período ' + c.per + ', o SplitHub comparou o ' + T + ' deste documento com o que ' + (T === 'IBS' ? 'o Comitê Gestor do IBS' : 'a Receita Federal') + ' registrou. Os dois valores não fecham. Causas comuns: alíquota errada num item, redução de base que o órgão não reconheceu, ou nota retificada (evento, nota de crédito, NF substituta) que não chegou ao órgão.';
      x.detectou = 'Conciliação de apuração (CAPUR), por tributo: valor do SplitHub × leitura da apuração assistida ' + daOrg(T) + '. Qualquer diferença acima de R$ 0,01 abre a ocorrência.';
    } else if (/^capur_(ibs|cbs)_aliquota$/.test(t)) {
      x.manchete = L ? 'O ' + doc + ', de ' + forn + ', destaca ' + T + ' de <b>' + m(L[0].v) + '</b> (' + esc(L[0].f) + '); na ' + esc(L[1].f) + ' o valor seria <b>' + m(L[1].v) + '</b>. Diferença de <b>' + m(dif) + '</b>.'
        : 'A alíquota de ' + T + ' aplicada no ' + doc + ' não é a vigente para a operação.';
      x.aconteceu = 'A alíquota efetiva do destaque (tributo ÷ base de cálculo) não corresponde à alíquota vigente ' + daOrg(T) + ' para a classificação tributária do item no período ' + c.per + '. O SplitHub recalculou o tributo na alíquota vigente e encontrou a diferença ao lado.';
      x.detectou = 'Validação da alíquota na conciliação de apuração (CAPUR): base do documento × alíquota da tabela do órgão, comparada ao destaque.';
    } else if (t === 'mov_orgao_sem_contrapartida') {
      x.manchete = (inc.divergencia ? esc(inc.divergencia.detalhe || '') : 'O órgão informou um movimento sem contrapartida no SplitHub.');
      x.aconteceu = 'Na leitura da apuração assistida, ' + (T === 'IBS' ? 'o Comitê Gestor do IBS' : 'a Receita Federal') + ' passou parte do ' + T + ' do RF ' + esc(inc.rfId || '—') + ' de uma parcela para outra. O total apurado continua igual nos dois lados; o que muda é a parcela — e o SplitHub não tem o fato que explique o movimento.';
      x.detectou = 'Confronto parcela a parcela da partição do RF com a leitura do órgão (conciliação de apuração).';
    } else if (t === 'reconhecido_diferente_pago') {
      x.manchete = L ? 'Foram pagos <b>' + m(L[0].v) + '</b> de ' + T + ' do ' + doc + ', e ' + (T === 'IBS' ? 'o Comitê Gestor do IBS' : 'a Receita Federal') + ' reconheceu <b>' + m(L[1].v) + '</b> como extinção. Diferença de <b>' + m(dif) + '</b>.' : esc(inc.detalhe || '');
      x.aconteceu = 'O comprovante do recolhimento traz um valor diferente do que o órgão reconheceu como débito extinto. O crédito do adquirente acompanha o reconhecido, não o pago.';
      x.detectou = 'Conciliação financeira (CFIN): comprovante de pagamento × extinção reconhecida pelo órgão, por tributo.';
    } else if (t === 'particao_nao_fecha') {
      x.manchete = L ? 'As parcelas de ' + T + ' do RF ' + esc(inc.rfId || '') + ' somam <b>' + m(L[0].v) + '</b>, e o apurado é <b>' + m(L[1].v) + '</b>. Diferença de <b>' + m(dif) + '</b>.' : esc(inc.detalhe || '');
      x.aconteceu = 'A soma das parcelas da partição (a apropriar, disponível, utilizado, inapropriável…) tem de ser igual ao valor apurado do tributo. Aqui não é: uma parcela foi informada ou gravada errada.';
      x.detectou = 'Regra de integridade da partição, verificada a cada movimento do RF.';
    } else if (/^cfin_(ibs|cbs)_valor$/.test(t)) {
      x.manchete = L ? 'O ' + T + ' apurado do ' + doc + ' é <b>' + m(L[0].v) + '</b>, e o comprovante da instituição financeira mostra <b>' + m(L[1].v) + '</b> recolhidos. Diferença de <b>' + m(dif) + '</b>.' : '';
      x.aconteceu = 'O split payment de ' + T + ' foi executado, mas com valor diferente do apurado. Pode ser erro no comprovante, liquidação parcial ou o recolhimento de outro documento somado a este.';
      x.detectou = 'Conciliação financeira (CFIN): valor do comprovante × ' + T + ' apurado no RF.';
    } else if (/^cfin_(ibs|cbs)_split$/.test(t)) {
      x.manchete = 'O split de ' + T + ' do ' + doc + ', de ' + forn + ', não foi confirmado: <b>' + m(inc.valor) + '</b> sem comprovante de recolhimento.';
      x.aconteceu = 'A operação devia ter o ' + T + ' segregado no pagamento (split payment), mas nenhuma instituição financeira enviou o comprovante, e a plataforma ' + daOrg(T) + ' não registrou o recolhimento.';
      x.detectou = 'Conciliação financeira (CFIN): espera do comprovante do split depois do pagamento do documento.';
    } else if (t === 'glosa_credito' || t === 'glosa_parcial') {
      x.manchete = L ? (T === 'IBS' ? 'O Comitê Gestor do IBS' : 'A Receita Federal') + ' glosou <b>' + m(L[1].v) + '</b> de ' + T + ' do ' + doc + ', de ' + forn + (L[2].v > 0 ? '; <b>' + m(L[2].v) + '</b> seguem no fluxo.' : ' — o crédito inteiro.') : 'Crédito de ' + T + ' do ' + doc + ' glosado.';
      x.aconteceu = 'O órgão negou ' + (t === 'glosa_parcial' ? 'parte do' : 'o') + ' crédito apurado neste RF. A glosa chega com a causa, a evidência e o prazo para impugnar, que estão na memória ao lado.';
      x.detectou = 'Ciência da glosa pelo órgão, registrada na ficha de glosa do RF.';
    } else if (t === 'evt_valor_divergente' || t === 'evt_nao_refletido' || t === 'evt_nao_atribuivel' || t === 'evt_ausente' || t === 'evt_documento_ausente') {
      x.manchete = esc(inc.detalhe || '');
      x.aconteceu = {
        evt_valor_divergente: 'Um evento fiscal autorizado na SEFAZ devia mudar o ' + T + ' do documento, e o órgão refletiu um valor diferente do previsto.',
        evt_nao_refletido: 'Um evento fiscal autorizado devia mudar o ' + T + ' do documento, e a janela de espera fechou sem nenhum reflexo no órgão.',
        evt_nao_atribuivel: 'A Receita Federal moveu a CBS do documento numa leitura só, com o montante de vários eventos. O total confere, mas não dá para dizer quanto é de cada evento.',
        evt_ausente: 'O órgão mudou o ' + T + ' do documento, e o evento fiscal que justificaria a mudança não chegou ao SplitHub.',
        evt_documento_ausente: 'Chegou um evento fiscal para uma chave de documento que não está na plataforma, e o documento não foi ingerido no prazo.'
      }[t];
      x.detectou = 'Confronto de cada evento com a leitura do órgão de cada tributo, dentro da janela de espera do evento.';
    } else if (t === 'apur_df_sem_registro' || t === 'apur_registro_sem_df') {
      x.manchete = esc(inc.detalhe || '');
      x.aconteceu = t === 'apur_df_sem_registro'
        ? 'O documento está no SplitHub, mas não aparece na apuração assistida do órgão depois do prazo de tolerância. Pode ser documento não transmitido, chave errada ou atraso do órgão.'
        : 'O órgão tem um registro de ' + T + ' sem documento correspondente na plataforma. Pode ser documento não ingerido ou operação que não é da empresa.';
      x.detectou = 'Conciliação de apuração: os dois lados (plataforma × apuração assistida) procurados pela chave do documento.';
    } else if (t === 'res_saldo_divergente' || t === 'res_pagamento_divergente') {
      x.manchete = L ? esc(L[0].r) + ': <b>' + m(L[0].v) + '</b> · ' + esc(L[1].r) + ': <b>' + m(L[1].v) + '</b>. Diferença de <b>' + m(dif) + '</b>.' : '';
      x.aconteceu = t === 'res_saldo_divergente'
        ? 'O saldo credor de CBS calculado pelo SplitHub para o período não bate com o saldo que a Receita Federal mostra para o pedido de ressarcimento.'
        : 'O órgão deferiu o pedido de ressarcimento por valor menor que o pedido. O remanescente precisa de destino.';
      x.detectou = 'Conferência do ressarcimento: saldo e decisão do órgão × controle do SplitHub.';
    } else if (t === 'res_impedimento_ibs' || t === 'res_intencao_sem_pedido' || t === 'res_pedido_indeferido') {
      x.manchete = {
        res_impedimento_ibs: 'O Comitê Gestor do IBS apontou impedimento ao ressarcimento do IBS no pedido <b>' + esc(inc.dfNum) + '</b>: <b>' + m(inc.valor) + '</b> não podem ser pagos enquanto ele existir.',
        res_intencao_sem_pedido: 'A intenção de ressarcimento declarada para ' + esc(inc.dfNum) + ' não virou pedido dentro do prazo: <b>' + m(inc.valor) + '</b> parados.',
        res_pedido_indeferido: 'O pedido de ressarcimento <b>' + esc(inc.dfNum) + '</b> foi indeferido: <b>' + m(inc.valor) + '</b> não serão pagos.'
      }[t];
      x.aconteceu = {
        res_impedimento_ibs: 'Na análise do pedido, o Comitê Gestor do IBS registrou uma condição que impede o ressarcimento do IBS. O pedido de CBS, na Receita Federal, segue o próprio caminho — os dois órgãos decidem separadamente.',
        res_intencao_sem_pedido: 'A empresa declarou a intenção de pedir o saldo credor, e o prazo para protocolar o pedido correu sem o protocolo.',
        res_pedido_indeferido: 'O órgão analisou o pedido e negou o ressarcimento. O saldo volta a ser saldo credor ou a decisão é contestada.'
      }[t];
      x.detectou = 'Acompanhamento do pedido de ressarcimento no SplitHub, a cada decisão ou prazo do órgão.';
    } else if (t === 'duplicidade_rf') {
      x.manchete = 'Há dois registros fiscais para o mesmo documento e o mesmo tributo no ' + doc + ', de ' + forn + ': <b>' + m(inc.valor) + '</b> podem ser contados duas vezes.';
      x.aconteceu = 'A ingestão gravou o documento duas vezes (reenvio, mesmo XML por dois canais ou chave repetida).';
      x.detectou = 'Regra de unicidade na ingestão: um RF por documento e tributo.';
    } else if (t === 'chave_invalida') {
      x.manchete = 'A chave de acesso do ' + doc + ', de ' + forn + ', não é válida ou não consta na SEFAZ.';
      x.aconteceu = 'O dígito verificador da chave não confere ou a consulta à SEFAZ não encontra o documento. Pode ser erro de digitação na integração ou documento inidôneo.';
      x.detectou = 'Validação da chave na ingestão (dígito verificador e consulta de situação na SEFAZ).';
    } else if (t === 'cnpj_divergente') {
      x.manchete = 'O CNPJ do emitente no registro (' + esc(inc.cnpj || '—') + ') não é o do ' + doc + '.';
      x.aconteceu = 'O CNPJ gravado no registro fiscal difere do que está no XML do documento. Pode ser erro de cadastro ou crédito atribuído ao estabelecimento errado.';
      x.detectou = 'Validação cruzada na ingestão: CNPJ do registro × CNPJ do XML.';
    } else if (t === 'prazo_expirado') {
      x.manchete = 'O prazo para apuração e extinção do ' + doc + ', de ' + forn + ', venceu ou está vencendo: <b>' + m(inc.valor) + '</b> em jogo.';
      x.aconteceu = 'O documento está pendente na conciliação financeira e o prazo regulamentar do tributo correu sem extinção.';
      x.detectou = 'Controle de prazos do ciclo do crédito, sobre a data do documento.';
    } else if (t === 'integracao_erp') {
      x.manchete = esc(inc.detalhe || 'O ERP não recebeu a última mudança deste crédito.');
      x.aconteceu = 'O SplitHub mudou o estado do crédito, e a entrega dessa mudança ao ERP falhou. O ERP segue com o status anterior.';
      x.detectou = 'Log de entregas da integração com o ERP.';
    }
    var base = window._incDescricaoMap && window._incDescricaoMap[t];
    if (!x.manchete) x.manchete = esc(inc.detalhe || base || 'Inconsistência identificada pelo motor de validação.');
    if (!x.aconteceu) x.aconteceu = esc(base || '');
    if (!x.detectou) x.detectou = 'Motor de validação do SplitHub' + (window.IncCatalogo && IncCatalogo.familiaLabel ? ' · família ' + esc(IncCatalogo.familiaLabel(t) || '—') : '') + '.';
    x.impacto = mem && mem.efeito ? mem.efeito : impactoSemValor(inc, c);
    x.encerra = encerra(inc, c);
    return x;
  }

  function impactoSemValor(inc, c) {
    var t = inc.tipo;
    if (t === 'chave_invalida' || t === 'cnpj_divergente') return 'Sem documento válido não há crédito: os <b>' + m(inc.valor) + '</b> do documento ficam fora do fluxo até a correção.';
    if (t === 'prazo_expirado') return 'Passado o prazo, o crédito pode prescrever e o débito sofrer multa e juros. Prioridade máxima.';
    if (t === 'integracao_erp') return 'O razão do ERP fica diferente do SplitHub até a reentrega: o fechamento contábil do período pode sair errado.';
    if (t === 'evt_documento_ausente') return 'O efeito do evento não pode ser aplicado sem o documento.';
    if (/^res_/.test(t)) return 'Os <b>' + m(inc.valor) + '</b> do pedido ficam sem pagamento até a situação ser resolvida.';
    return 'O RF e o documento ficam marcados com a ocorrência até ela ser tratada.';
  }

  function encerra(inc, c) {
    var t = inc.tipo;
    if (/^capur_|^mov_orgao|^apur_/.test(t)) return 'Fecha quando os dois lados ficam iguais na próxima leitura: o emitente retifica o documento (evento ou nota substituta) ou o órgão reprocessa a apuração. A diferença também pode ser aceita com justificativa, que fica no histórico.';
    if (/^cfin_|^reconhecido_/.test(t)) return 'Fecha quando o comprovante e o reconhecimento do órgão conferem com o apurado — comprovante corrigido, diferença recolhida ou estorno registrado.';
    if (t === 'particao_nao_fecha') return 'Fecha quando a parcela errada é corrigida e a soma volta a ser o apurado.';
    if (/^glosa_/.test(t)) return 'Fecha com a decisão: impugnação aceita (o crédito volta) ou glosa definitiva (o valor sai do fluxo). Prazo para impugnar na memória ao lado.';
    if (/^evt_/.test(t)) return 'Fecha quando o órgão reflete o evento com o valor previsto, ou quando o evento que falta chega e é correlacionado.';
    if (/^res_/.test(t)) return 'Fecha quando o saldo ou a decisão do órgão é conciliado com o controle do ressarcimento.';
    if (t === 'duplicidade_rf') return 'Fecha quando um dos registros é cancelado ou os dois são mesclados.';
    if (t === 'chave_invalida' || t === 'cnpj_divergente') return 'Fecha com o documento corrigido ou reemitido e validado de novo na ingestão.';
    if (t === 'integracao_erp') return 'Fecha quando a reentrega ao ERP é confirmada.';
    return 'Fecha quando a causa é tratada e a ação fica registrada no histórico.';
  }

  /* ── HTML ─────────────────────────────────────────────────────────────── */
  function valorCel(v) { return typeof v === 'number' ? m(v) : esc(v); }
  function htmlMemoria(mem) {
    if (!mem) return '';
    var L = mem.lados, lad = function (x) {
      return '<div class="mc-lado' + (x.dif ? ' mc-dif' : '') + '"><div class="mc-lado-r">' + esc(x.r) + '</div><div class="mc-lado-v">' + (typeof x.v === 'number' ? m(x.v) : esc(x.v)) + '</div>' + (x.f ? '<div class="mc-lado-f">' + esc(x.f) + '</div>' : '') + '</div>';
    };
    var linhas = mem.passos.map(function (p, i) {
      return '<tr class="' + p.cls + '"><td class="mc-n">' + (i + 1) + '</td><td class="mc-it">' + esc(p.item) + '</td><td class="mc-fx">' + esc(p.fx) + '</td><td class="mc-v">' + valorCel(p.v) + '</td><td class="mc-fo">' + esc(p.fo) + '</td></tr>';
    }).join('');
    return '<div class="mc-bloco" id="mc-memoria">'
      + '<div class="mc-tit">Memória de cálculo <span class="mc-sub">cada número com a sua fonte</span></div>'
      + '<div class="mc-lados">' + lad(L[0]) + '<div class="mc-op">−</div>' + lad(L[1]) + '<div class="mc-op">=</div>' + lad(L[2]) + '</div>'
      + '<div class="mc-tab-w"><table class="mc-tab"><thead><tr><th>#</th><th>Item</th><th>Fórmula</th><th style="text-align:right">Valor</th><th>Fonte</th></tr></thead><tbody>' + linhas + '</tbody></table></div>'
      + (mem.efeito ? '<div class="mc-efeito">' + mem.efeito + '</div>' : '')
      + (mem.nota ? '<div class="mc-nota">' + mem.nota + '</div>' : '')
      + '</div>';
  }

  function htmlOnde(inc, c) {
    var K = window.IncCatalogo, fam = K && K.familiaLabel ? K.familiaLabel(inc.tipo) : null;
    var dd = function (k, v) { return '<dt>' + k + '</dt><dd>' + v + '</dd>'; };
    return '<dl class="mc-onde">'
      + dd('Documento', '<span class="mc-mono">' + esc(inc.dfNum) + '</span>' + (inc.dataISO ? ' · ' + br(inc.dataISO) : ''))
      + dd('Registro', inc.rfId ? '<span class="mc-mono">' + esc(inc.rfId) + '</span>' : 'DF direto, sem RF')
      + dd('Tributo', c.T === '—' ? 'IBS e CBS' : c.T + ' · ' + esc(c.O))
      + dd('Contraparte', esc(inc.entidade || '—') + ' · <span class="mc-mono">' + esc(inc.cnpj || '—') + '</span>')
      + dd('Fluxo', inc.tipoFluxo === 'saida' ? 'Saída (débito)' : 'Entrada (crédito)')
      + (fam ? dd('Família', esc(fam)) : '')
      + '</dl>';
  }

  function cx(t, c) { return '<div class="mc-cx"><div class="mc-cx-t">' + t + '</div><div class="mc-cx-c">' + c + '</div></div>'; }

  function injetar(incId) {
    var inc = (window._inconsistenciasGlobal || []).filter(function (i) { return i.id === incId; })[0];
    var modal = document.getElementById('kb-card-modal');
    if (!inc || !modal) return;
    var card = modal.firstElementChild, corpo = card && card.children[1];
    if (!corpo || corpo.children.length < 2) return;
    var esq = corpo.children[0], dir = corpo.children[1];
    corpo.classList.add('mc-corpo');
    var old = dir.querySelector('#mc-problema'); if (old) old.remove();

    var c = contexto(inc), mem = memoria(inc, c), x = texto(inc, c, mem);

    var bloco = document.createElement('div');
    bloco.id = 'mc-problema';
    bloco.innerHTML = '<div class="mc-bloco">'
      + '<div class="mc-tit">Entenda o problema</div>'
      + '<div class="mc-manchete">' + x.manchete + '</div>'
      + '<div class="mc-grade">'
      +   cx('O que aconteceu', x.aconteceu)
      +   cx('Onde está', htmlOnde(inc, c))
      +   cx('Como o SplitHub detectou', x.detectou)
      +   cx('Impacto', x.impacto)
      + '</div>'
      + '<div class="mc-grade" style="margin-top:10px;grid-template-columns:minmax(0,1fr)">' + cx('O que encerra a ocorrência', x.encerra) + '</div>'
      + '</div>'
      + htmlMemoria(mem)
      + '<div class="mc-sep"></div>';
    dir.insertBefore(bloco, dir.firstChild);

    // painel estreito: a descrição vira o resumo, apontando para o detalhamento
    var tits = esq.querySelectorAll('div');
    for (var i = 0; i < tits.length; i++) {
      if (tits[i].textContent === 'Descrição do Problema' && tits[i].nextElementSibling) {
        var box = tits[i].nextElementSibling;
        box.className = 'mc-resumo-esq'; box.removeAttribute('style');
        box.innerHTML = x.manchete + '<br><span class="mc-ver">Detalhamento' + (mem ? ' e memória de cálculo' : '') + ' no painel ao lado →</span>';
        break;
      }
    }
  }

  function instalar() {
    var kb = window.kbAbrirCard;
    if (typeof kb !== 'function' || kb._mc) return;
    window.kbAbrirCard = function (id) {
      var r = kb.apply(this, arguments);
      if (on()) try { injetar(id); } catch (e) { console.error('[memória de cálculo] card', e); }
      return r;
    };
    window.kbAbrirCard._mc = true;
    ['_evf', '_evl', '_at'].forEach(function (k) { if (kb[k]) window.kbAbrirCard[k] = true; });
  }
  instalar();
  window.shMemoriaCalculo = { memoria: function (inc) { return memoria(inc, contexto(inc)); }, injetar: injetar };
})();
