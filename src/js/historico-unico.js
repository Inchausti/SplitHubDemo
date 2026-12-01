/* ══ Detalhe do DF e do RF — Histórico e apuração numa aba só (pacote AV-HU) ══
   Proposta decidida em 01/12/2026 (docs/proposta-detalhe-df-historico.html
   v1.1, R-395): a proposta A, com as seis decisões D-HA.

   historico_unico  As abas Histórico, Apuração · CBS e Apuração · IBS viram
                    uma aba só, que continua chamada Histórico · N (D-HA-02).
                    No topo, um cartão por tributo, nunca somados: o apurado,
                    o saldo de cada parcela agora e a conferência com o
                    apurado; o cartão filtra a trilha pelo tributo. A trilha
                    ganha a coluna Saldo do tributo depois, o mês da apuração
                    e as conciliações, e o atalho Só a apuração (D-HA-04). O
                    CSV é um só, com as colunas da apuração (D-HA-06). Vale no
                    detalhe do DF e no do RF, com um cartão só (D-HA-03).

   O conteúdo da trilha é montado em js/parcialidade-detalhe.js, que pergunta
   window.shDetalhe.historicoUnico(); as abas saem de js/detalhe-df.js e
   js/detalhe-rf.js. Com a flag desligada, o detalhe de sempre fica, com as
   abas de Apuração, para comparar.
   ═══════════════════════════════════════════════════════════════════════════ */
/* @pacote — o estado das flags é reescrito por tools/avaliacao.py promover */
window.shFeature && shFeature.registrar({"id": "AV-HU", "nome": "Detalhe do DF e do RF — Histórico e apuração numa aba só", "branch": "feat/historico-unico", "entrada": "#/creditos/dfs", "flags": {"historico_unico": "avaliacao"}, "rotulos": {"historico_unico": "Histórico, Apuração · CBS e Apuração · IBS numa aba só, com um cartão por tributo e o saldo depois de cada movimento"}});
/* @fim-pacote */
(function () {
  'use strict';
  var X = window.shDetalhe = window.shDetalhe || {};
  X.historicoUnico = function () { return !window.shFeature || shFeature.ligada('historico_unico'); };

  (function () {
    if (document.getElementById('hu-css')) return;
    var l = document.createElement('link');
    l.id = 'hu-css'; l.rel = 'stylesheet'; l.href = 'css/historico-unico.css?v=3';
    document.head.appendChild(l);
  })();
})();
