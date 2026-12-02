/* ══ Histórico com a apuração — correção das conciliações (pacote AV-H2) ═══
   Correção do AV-HU (no app desde 02/12/2026, ee0b51c), achada ao levar a
   aba única ao Demo do tax-rs.

   historico_unico_conc  A conciliação de apuração e a financeira já estavam
                    na trilha (CONC APURAÇÃO e CONC FINANCEIRA). O AV-HU
                    acrescentava outra linha para cada uma, e a cópia
                    aparecia também em Alertas e na Linha do tempo. Com a
                    flag, a linha que já existia passa a ser a da apuração,
                    com a situação e o mês; só entra linha nova quando a
                    trilha não tem a conciliação. E o atalho Só a apuração e
                    a coluna Saldo do tributo depois só aparecem onde há
                    apuração: o documento de entrada com partição e o RF
                    com partição. Saída e documento sem partição voltam à
                    trilha de antes, como o AV-HU-01 já dizia.

   A lógica está em js/parcialidade-detalhe.js, que pergunta
   window.shDetalhe.huConc(). Com a flag desligada, fica o AV-HU como subiu.
   ═══════════════════════════════════════════════════════════════════════════ */
/* @pacote — o estado das flags é reescrito por tools/avaliacao.py promover */
window.shFeature && shFeature.registrar({"id": "AV-H2", "nome": "Histórico com a apuração — conciliações sem duplicar", "branch": "fix/historico-unico-conc", "entrada": "#/creditos/dfs", "flags": {"historico_unico_conc": "avaliacao"}, "rotulos": {"historico_unico_conc": "A conciliação que já está na trilha vira a linha da apuração, sem cópia em Histórico, Alertas e Linha do tempo; atalho e coluna só onde há apuração"}});
/* @fim-pacote */
(function () {
  'use strict';
  var X = window.shDetalhe = window.shDetalhe || {};
  X.huConc = function () { return !window.shFeature || shFeature.ligada('historico_unico_conc'); };
})();
