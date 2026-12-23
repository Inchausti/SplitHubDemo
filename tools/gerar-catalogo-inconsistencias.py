# -*- coding: utf-8 -*-
"""
Gera src/docs/catalogo-inconsistencias.html a partir da tabela CATALOGO abaixo.

Este arquivo e a fonte unica do catalogo de inconsistencias possiveis do
SplitHub. O HTML e derivado: nunca edite o HTML a mao, edite a tabela e rode

    python tools/gerar-catalogo-inconsistencias.py

O script escreve src/docs/catalogo-inconsistencias.html e espelha em
docs/docs/catalogo-inconsistencias.html.

Campos de cada entrada:
  cod         codigo estavel INC-<MOD>-nn; nunca reaproveitar um codigo retirado
  titulo      nome curto da ocorrencia
  fam         chave de familia (ver FAMILIAS)
  gatilho     o fato que a produz, ancorado na regra de negocio do PRD
  regra       codigo(s) de RN / artigo que sustenta o gatilho
  deteccao    como o produto percebe
  crit        critica | alta | media | baixa
  contorno    o que fazer para resolver
  onde        dentro | fora | misto  (onde a acao de resolucao acontece)
  estado      vivo (existe em src/js/inc-catalogo.js) | live (so no Live do tax-rs) | proposto
  chave       chave em inc-catalogo.js (vivo) ou em backend/inconsistencies/lib/catalog.ts (live)
  desligado   True quando o tipo depende de um recurso hoje desligado em todo cliente
              (marca "live . desligado"; ex.: a calculadora desde o PR #93 do tax-rs)
"""
import io
import os
import re
import html as H

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSAO = '1.10'
DATA = '23/12/2026'

# ---------------------------------------------------------------- familias --
FAMILIAS = {
    'documento':    ('A', 'Documento', '--red',
                     u'O documento n&atilde;o passou na entrada e, sem registro fiscal, o cr&eacute;dito n&atilde;o chega a existir; ou '
                     u'entrou com um erro que s&oacute; o emitente corrige.', 'vivo'),
    'cadastro':     ('G', 'Cadastro e v&iacute;nculo', '--amber',
                     u'O documento est&aacute; certo, mas aquilo contra o que ele resolve &mdash; estabelecimento, fornecedor, contrato, acesso &mdash; n&atilde;o est&aacute;. '
                     u'Existe no Live e no Demo do tax-rs desde 21/12/2026 (D110, D116); o app ainda n&atilde;o a tem.', 'live'),
    'fg':           ('H', 'Fato gerador e compet&ecirc;ncia', '--purple',
                     u'A data ou a regra que define quando o fato ocorreu n&atilde;o fecha. Fam&iacute;lia proposta.', 'proposto'),
    'fisco':        ('B', 'Confronto com o &oacute;rg&atilde;o', '--amber',
                     u'O que a plataforma tem n&atilde;o bate com o que o &oacute;rg&atilde;o apurou. &Eacute; a fam&iacute;lia que decide a apropria&ccedil;&atilde;o.', 'vivo'),
    'ciclo':        ('C', 'Ciclo do cr&eacute;dito e do d&eacute;bito', '--purple',
                     u'O &oacute;rg&atilde;o mudou o estado do valor &mdash; glosa, prescri&ccedil;&atilde;o, prazo. O produto segue e evidencia.', 'vivo'),
    'financeiro':   ('D', 'Recolhimento e comprova&ccedil;&atilde;o', '--blue',
                     u'O recolhimento n&atilde;o aconteceu ou n&atilde;o bate com o comprovante. Sem extin&ccedil;&atilde;o n&atilde;o h&aacute; apropria&ccedil;&atilde;o.', 'vivo'),
    'ressarcimento': ('E', 'Ressarcimento', '--teal',
                      u'Inten&ccedil;&atilde;o, pedido, decis&atilde;o e recebimento fora do esperado.', 'vivo'),
    'integracao':   ('F', 'Integra&ccedil;&atilde;o', '--gray',
                     u'O evento n&atilde;o chegou ao sistema do cliente depois de esgotada a retentativa.', 'vivo'),
    'eventos':      ('I', 'Eventos fiscais', '--teal',
                     u'O evento fiscal n&atilde;o se confirmou no &oacute;rg&atilde;o, ou o &oacute;rg&atilde;o moveu o que nenhum evento explica. '
                     u'Aprovada em 30/09/2026 (D-13); os tipos est&atilde;o no <a href="eventos-fiscais-dossie.html#c6">cat&aacute;logo do dossi&ecirc;</a>.', 'aprovado'),
}

FAM_ORDEM = ['documento', 'cadastro', 'fg', 'fisco', 'ciclo', 'financeiro',
             'ressarcimento', 'integracao', 'eventos']

CRIT = {
    'critica': ('Cr&iacute;tica', '--red'),
    'alta':    ('Alta', '--amber'),
    'media':   (u'M&eacute;dia', '--blue'),
    'baixa':   ('Baixa', '--gray'),
}

ONDE = {
    'dentro': (u'No SplitHub', '--green'),
    'misto':  (u'SplitHub + terceiro', '--amber'),
    'fora':   (u'Fora do SplitHub', '--red'),
}

# ---------------------------------------------------------------- modulos ---
# (chave, titulo, prd, abertura)
MODULOS = [
    ('ING', u'Ingest&atilde;o', 'prd-ingestao.html',
     u'A porta de entrada. Quase toda ocorr&ecirc;ncia daqui tem a mesma consequ&ecirc;ncia: '
     u'o registro fiscal n&atilde;o nasce, e sem registro fiscal n&atilde;o h&aacute; cr&eacute;dito a apropriar '
     u'(RN-ING-02). A exce&ccedil;&atilde;o &eacute; o DF sem CBS ou sem IBS destacado (INC-ING-10 e 11): ele entra, e falta o tributo. &Eacute; a fam&iacute;lia mais barata de resolver e a mais cara de ignorar.'),
    ('CAD', u'Cadastro &mdash; organiza&ccedil;&atilde;o, fornecedor e contrato',
     'prd-organizacao.html',
     u'O documento chega correto e mesmo assim n&atilde;o encontra onde pousar. '
     u'S&atilde;o falhas de base, n&atilde;o de documento &mdash; e por isso hoje n&atilde;o viram ocorr&ecirc;ncia '
     u'em nenhum m&oacute;dulo. &Eacute; o maior vazio do cat&aacute;logo atual.'),
    ('FG', u'Classifica&ccedil;&atilde;o de fato gerador', 'prd-classificacao-fg.html',
     u'A data do fato gerador decide a compet&ecirc;ncia, e a compet&ecirc;ncia decide contra qual '
     u'apura&ccedil;&atilde;o o documento ser&aacute; confrontado. Errar aqui produz uma diverg&ecirc;ncia de '
     u'confronto que parece erro de valor e n&atilde;o &eacute;.'),
    ('CONC', u'Concilia&ccedil;&atilde;o com a apura&ccedil;&atilde;o assistida', 'prd-conciliacao.html',
     u'O confronto entre o que a plataforma escriturou e o que o &oacute;rg&atilde;o apurou. '
     u'&Eacute; onde nasce a maior parte das ocorr&ecirc;ncias vivas hoje, e onde a '
     u'aus&ecirc;ncia da API do IBS mais pesa.'),
    ('CRE', u'Cr&eacute;dito', 'prd-credito.html',
     u'O ciclo do direito: nasce, apropria, utiliza, prescreve. As ocorr&ecirc;ncias aqui '
     u'quase nunca s&atilde;o err&oacute;, s&atilde;o prazo &mdash; e prazo n&atilde;o se negocia depois de vencido.'),
    ('DEB', u'D&eacute;bito', 'prd-debito.html',
     u'O outro lado. D&eacute;bito n&atilde;o extinto acumula multa e juros e, no caso do fornecedor, '
     u'trava o cr&eacute;dito do adquirente pelo art. 47.'),
    ('TR', u'Transfer&ecirc;ncia entre estabelecimentos', 'prd-ingestao.html#f-09',
     u'A nota entre dois CNPJs do mesmo contribuinte n&atilde;o tem IBS nem CBS (LC 214, art. 6&ordm;, II) e move o bem de '
     u'um estabelecimento para o outro. As ocorr&ecirc;ncias daqui s&atilde;o a nota que sai como transfer&ecirc;ncia sem ser, '
     u'ou &eacute; transfer&ecirc;ncia e sai como venda. Decididas na proposta da NF de transfer&ecirc;ncia v1.1 (D-TR-06).'),
    ('APU', u'Apura&ccedil;&atilde;o', 'prd-apuracao.html',
     u'A ordem do art. 53 e a separa&ccedil;&atilde;o IBS/CBS s&atilde;o as duas regras que, quebradas, '
     u'produzem um saldo que parece certo e est&aacute; errado.'),
    ('PAG', u'Pagamentos e RAD', 'prd-pagamentos.html',
     u'Onde o dinheiro efetivamente sai. Toda ocorr&ecirc;ncia deste bloco tem custo '
     u'imediato em caixa &mdash; ou porque n&atilde;o saiu, ou porque saiu duas vezes.'),
    ('EXR', u'Execu&ccedil;&atilde;o RAD &mdash; pol&iacute;ticas', 'prd-execucao-rad.html',
     u'A r&eacute;gua que decide quais guias saem sozinhas. A maior parte dos conflitos &eacute; '
     u'barrada no salvamento; sobram os que s&oacute; se medem sobre registros concretos.'),
    ('RES', u'Ressarcimento', 'prd-ressarcimento.html',
     u'Cinco tipos vivos e um conjunto de prazos que correm contra o &oacute;rg&atilde;o. '
     u'CBS e IBS s&atilde;o processos independentes: nada soma (RN-RES-01).'),
    ('INT', u'Integra&ccedil;&otilde;es', 'prd-integracoes.html',
     u'O canal com o ERP. S&oacute; vira ocorr&ecirc;ncia depois de esgotada a retentativa '
     u'(RN-INC-08) &mdash; antes disso &eacute; ru&iacute;do.'),
    ('AUT', u'Automa&ccedil;&otilde;es', 'prd-automacoes.html',
     u'Automa&ccedil;&atilde;o notifica, nunca decide (RN-AUT-01). As ocorr&ecirc;ncias aqui s&atilde;o sobre '
     u'a r&eacute;gua ter falado com quem n&atilde;o devia, ou n&atilde;o ter falado com quem devia.'),
    ('POR', u'Portal do fornecedor', 'prd-portal-fornecedor.html',
     u'Um terceiro dentro da plataforma. As duas ocorr&ecirc;ncias poss&iacute;veis s&atilde;o de '
     u'isolamento, e ambas s&atilde;o cr&iacute;ticas por natureza.'),
]

# ---------------------------------------------------------------- catalogo --
C = []


def add(cod, titulo, fam, gatilho, regra, deteccao, crit, contorno, onde,
        estado='proposto', chave=None, desligado=False):
    assert estado in ('vivo', 'live', 'proposto'), estado
    C.append(dict(cod=cod, titulo=titulo, fam=fam, gatilho=gatilho, regra=regra,
                  deteccao=deteccao, crit=crit, contorno=contorno, onde=onde,
                  estado=estado, chave=chave, desligado=desligado))


# ---- ING -------------------------------------------------------------------
add('INC-ING-01', u'Chave de acesso inv&aacute;lida', 'documento',
    u'A chave de 44 d&iacute;gitos n&atilde;o confere com o documento que a trouxe: d&iacute;gito verificador, UF, ano e '
    u'm&ecirc;s, CNPJ, modelo, s&eacute;rie ou n&uacute;mero (na NFS-e, s&oacute; o d&iacute;gito).',
    'RN-ING-01, RN-ING-02, RF-ING-011',
    u'Confer&ecirc;ncia da chave contra o documento, na entrada e na importa&ccedil;&atilde;o por arquivo. No Live do '
    u'tax-rs, s&oacute; em produ&ccedil;&atilde;o. A chave fora do formato de 44 d&iacute;gitos &eacute; recusada na entrada e '
    u'n&atilde;o chega aqui (se&ccedil;&atilde;o 04). No Live, os 44 d&iacute;gitos s&atilde;o exigidos de todo tipo, '
    u'inclusive da NFS-e, que o tax-rs corrige (DEF-10 da Ingest&atilde;o). Se a causa some, vale a RN-INC-13.',
    'critica',
    u'Reimportar o documento com a chave correta. Se o XML de origem estiver &iacute;ntegro, '
    u'o erro est&aacute; no extrator do ERP &mdash; corrigir l&aacute; evita a recorr&ecirc;ncia.',
    'misto', 'vivo', 'chave_invalida')

add('INC-ING-02', u'Chave repetida &mdash; documento j&aacute; existente', 'documento',
    u'A chave de acesso j&aacute; est&aacute; registrada no mesmo cliente, e o documento que chega com ela &eacute; outro. Aceitar contaria o mesmo '
    u'cr&eacute;dito duas vezes. Em outro cliente a chave entra: a mesma nota &eacute; sa&iacute;da de um e entrada de outro.',
    'RN-ING-01, RF-ING-010',
    u'Chave j&aacute; registrada no mesmo cliente e documento diferente do gravado em emitente, destinat&aacute;rio, n&uacute;mero, '
    u'data de emiss&atilde;o ou valor total. O reenvio do mesmo documento tamb&eacute;m &eacute; recusado, mas n&atilde;o abre ocorr&ecirc;ncia, '
    u'nem com outro identificador de entrada (tax-rs, D112, PR #135). A ocorr&ecirc;ncia aponta o DF que j&aacute; tem a '
    u'chave, uma por chave.',
    'critica',
    u'Conferir qual dos dois documentos &eacute; o certo e descartar o outro. '
    u'Se o ERP est&aacute; emitindo chave duplicada, escalar ao time t&eacute;cnico do cliente.',
    'misto', 'vivo', 'duplicidade_rf')

add('INC-ING-03', u'Leiaute ilegível ou fora do esquema', 'documento',
    u'O arquivo n&atilde;o &eacute; interpret&aacute;vel: XML malformado, esquema de vers&atilde;o n&atilde;o suportada, '
    u'campo obrigat&oacute;rio ausente.',
    'RN-ING-07, RN-INI-05, RF-ING-012',
    u'Falha de parse registrada com a verifica&ccedil;&atilde;o que reprovou. No Live do tax-rs o erro de leiaute '
    u'n&atilde;o abre ocorr&ecirc;ncia: volta ao ERP na resposta ou na lista de recusados da importa&ccedil;&atilde;o, e a NFS-e '
    u'por arquivo recusada cai aqui at&eacute; o tax-rs corrigir (DEF-10 da Ingest&atilde;o, D-AT-cad-12).',
    'alta',
    u'Reenviar o arquivo. Vers&atilde;o de esquema n&atilde;o suportada &eacute; item de roadmap, '
    u'n&atilde;o de opera&ccedil;&atilde;o &mdash; deve escalar ao produto, n&atilde;o ao fiscal.',
    'misto')

add('INC-ING-04', u'CNPJ divergente entre documento e cadastro', 'documento',
    u'O CNPJ do emitente ou do destinat&aacute;rio no documento n&atilde;o corresponde ao cadastrado.',
    'RN-ING-05, RN-ORG-01, RF-ING-012',
    u'Confronto com a base de estabelecimentos e de fornecedores. No Live do tax-rs o gatilho &eacute; nem o emitente '
    u'nem o destinat&aacute;rio serem estabelecimentos do cliente.',
    'alta',
    u'Corrigir o cadastro quando o documento estiver certo; pedir carta de corre&ccedil;&atilde;o '
    u'ou novo documento ao emitente quando for o inverso.',
    'misto', 'vivo', 'cnpj_divergente')

add('INC-ING-05', u'Destinat&aacute;rio n&atilde;o cadastrado ou inativo', 'cadastro',
    u'O CNPJ destinat&aacute;rio n&atilde;o existe na base ou existe inativo. O documento n&atilde;o &eacute; '
    u'associado ao grupo e o cr&eacute;dito existe no papel, n&atilde;o na plataforma.',
    'RN-ING-05, RN-ORG-01',
    u'Resolu&ccedil;&atilde;o do v&iacute;nculo falha na associa&ccedil;&atilde;o ao grupo. No Live do tax-rs o CNPJ '
    u'inativo ainda associa o DF e n&atilde;o abre ocorr&ecirc;ncia; o tax-rs corrige (DEF-08 da Ingest&atilde;o).',
    'critica',
    u'Cadastrar ou reativar o estabelecimento e reprocessar a ingest&atilde;o. '
    u'Enquanto n&atilde;o for feito, o documento n&atilde;o aparece em nenhum KPI &mdash; '
    u'&eacute; a ocorr&ecirc;ncia que mais some da vista.',
    'dentro')

add('INC-ING-06', u'Emitente fora da base de fornecedores', 'cadastro',
    u'O emitente n&atilde;o est&aacute; cadastrado; sem fornecedor n&atilde;o h&aacute; contrato, '
    u'e, sem contrato, o RF nasce no m&eacute;todo padr&atilde;o Fornecedor, e n&atilde;o no contratado.',
    'RN-FORN-01, RN-FORN-02, RN-CTR-09, RN-CTR-16, RF-FORN-045, RN-FORN-16',
    u'Resolu&ccedil;&atilde;o do emitente na ingest&atilde;o. Com o pr&eacute;-cadastro (Fornecedor F-19), o emitente '
    u'nasce sozinho e a ocorr&ecirc;ncia passa a ser o pr&eacute;-cadastro n&atilde;o completado.',
    'alta',
    u'Cadastrar o fornecedor e o contrato. At&eacute; l&aacute;, vale o m&eacute;todo padr&atilde;o Fornecedor '
    u'(RN-CTR-16): o fornecedor recolhe, e o documento anda sem o m&eacute;todo contratado.',
    'dentro')

add('INC-ING-07', u'Data de emiss&atilde;o ausente ou n&atilde;o interpret&aacute;vel', 'fg',
    u'Sem data de emiss&atilde;o n&atilde;o h&aacute; fato gerador, e o cr&eacute;dito &eacute; classificado como '
    u'curto prazo por falha para o lado seguro.',
    'RN-ING-03, RN-CRE-06',
    u'Normaliza&ccedil;&atilde;o de datas na ingest&atilde;o.',
    'alta',
    u'Corrigir a data na origem e reprocessar. A classifica&ccedil;&atilde;o conservadora evita perder '
    u'prazo, mas infla o curto prazo do dashboard enquanto durar.',
    'misto')

add('INC-ING-08', u'Documento sem os dois registros fiscais esperados', 'documento',
    u'Um DF gera tipicamente um RF de IBS e um de CBS. Sair com um s&oacute; &eacute; falha de gera&ccedil;&atilde;o do registro. '
    u'O tributo que o emitente n&atilde;o destacou n&atilde;o cai aqui: &eacute; a INC-ING-10 ou a INC-ING-11.',
    'RN-ING-06, RN-ING-10',
    u'Contagem de RFs por DF ao final da ingest&atilde;o. A transfer&ecirc;ncia entre estabelecimentos fica fora: sem '
    u'tributo, ela n&atilde;o gera RF.',
    'alta',
    u'Reprocessar a ingest&atilde;o do documento. Se faltar o destaque no XML, seguir a INC-ING-10 ou a INC-ING-11.',
    'dentro')

add('INC-ING-09', u'Documento recusado na verifica&ccedil;&atilde;o fiscal', 'documento',
    u'Alguma verifica&ccedil;&atilde;o de conte&uacute;do reprovou &mdash; CST inv&aacute;lido, base incompat&iacute;vel '
    u'com al&iacute;quota. O tributo n&atilde;o destacado n&atilde;o &eacute; recusa: o DF entra e abre a INC-ING-10 ou a INC-ING-11.',
    'RN-ING-02, RN-ING-07',
    u'Bateria de verifica&ccedil;&otilde;es de conte&uacute;do, antes de gerar o RF.',
    'critica',
    u'A corre&ccedil;&atilde;o &eacute; do emitente: carta de corre&ccedil;&atilde;o quando cab&iacute;vel, substitui&ccedil;&atilde;o '
    u'quando n&atilde;o. O SplitHub s&oacute; registra o motivo e cobra pela r&eacute;gua de automa&ccedil;&atilde;o.',
    'fora')

# No Live e no Demo do tax-rs (D107, PR #127; D129, PR #148; D133, PR #159). O app ainda nao abre.
add('INC-ING-10', u'DF sem CBS destacada', 'documento',
    u'O DF entrou e o emitente n&atilde;o destacou a CBS: o grupo do IBS e da CBS n&atilde;o veio no XML; o total da CBS &eacute; zero '
    u'com algum item zerado sem justificativa, ou com item que destaca a CBS; ou o total &eacute; maior que zero e algum item est&aacute; '
    u'zerado sem justificativa. Justificam o zero do item, nesta ordem: CST 410 (imunidade ou n&atilde;o incid&ecirc;ncia), '
    u'CST 620 (tributa&ccedil;&atilde;o monof&aacute;sica), redu&ccedil;&atilde;o de 100% da al&iacute;quota e arredondamento da al&iacute;quota de '
    u'teste de 2026 (0,9% sobre base menor que R$ 0,56). Total zero com todos os itens justificados &eacute; s&oacute; alerta (se&ccedil;&atilde;o 04).',
    'RN-ING-16, RN-ING-06; tax-rs D107, D129 e D133',
    u'Na entrada do DF, pelos itens do XML; sem os itens, pelo total e pela base. Uma por RF, com o valor da CBS do RF e a '
    u'data em que o sistema processou o DF. N&atilde;o julga a transfer&ecirc;ncia entre estabelecimentos (vale a INC-TR-01) nem o '
    u'DF do Simples Nacional aceito sem o grupo de totais. A redu&ccedil;&atilde;o parcial com al&iacute;quota zerada segue abrindo. '
    u'Limite: o DF recebido em JSON n&atilde;o traz o grupo da redu&ccedil;&atilde;o, e o CST 200 zerado abre a ocorr&ecirc;ncia. '
    u'No Live e no Demo do tax-rs; o app ainda n&atilde;o abre.',
    'critica',
    u'Pedir ao emitente a corre&ccedil;&atilde;o ou a substitui&ccedil;&atilde;o do DF, ou confirmar a isen&ccedil;&atilde;o, a imunidade ou a '
    u'n&atilde;o incid&ecirc;ncia (5 dias &uacute;teis). No tax-rs fecha sozinha quando a causa some: &ldquo;Documento substitu&iacute;do&rdquo; '
    u'quando o DF sai, &ldquo;Causa sanada na origem&rdquo; quando o zero passa a ser justificado.',
    'misto', 'live', 'df_sem_cbs_destacada')

add('INC-ING-11', u'DF sem IBS destacado', 'documento',
    u'Mesma falha no IBS, com a mesma ordem de justificativas. A redu&ccedil;&atilde;o de 100% precisa valer nas duas esferas, ou '
    u'numa delas com a outra sem al&iacute;quota. No arredondamento da al&iacute;quota de teste, a base &eacute; menor que R$ 5,00 (0,1%).',
    'RN-ING-16, RN-ING-06; tax-rs D107, D129 e D133',
    u'Como a INC-ING-10, com o valor do IBS do RF. O zero s&oacute; por arredondamento &eacute; o caso mais comum no IBS e fica no '
    u'alerta. No Live e no Demo do tax-rs; o app ainda n&atilde;o abre.',
    'critica',
    u'Id&ecirc;ntico &agrave; CBS (5 dias &uacute;teis). Sem os dois tributos, abrem duas ocorr&ecirc;ncias, uma por tributo.',
    'misto', 'live', 'df_sem_ibs_destacado')

# ---- CAD -------------------------------------------------------------------
add('INC-CAD-01', u'Vig&ecirc;ncias de contrato sobrepostas, ou DF sem contrato nomeado com multi-contratos', 'cadastro',
    u'Dois contratos vigentes na mesma data tornam amb&iacute;guo qual m&eacute;todo se aplica '
    u'&agrave; nota emitida naquele dia. Com multi-contratos ligado, v&aacute;rios vigentes s&atilde;o permitidos e o DF '
    u'precisa nomear o contrato; sem o nome e com mais de um vigente na emiss&atilde;o, a ocorr&ecirc;ncia abre, e o '
    u'produto n&atilde;o escolhe um deles.',
    'RN-CTR-02, RF-CTR-012, RN-FORN-04',
    u'Valida&ccedil;&atilde;o no cadastro e na edi&ccedil;&atilde;o pela tela, pelo painel da plataforma e pela API de '
    u'contratos (RF-CTR-022 e 023); na entrada do DF, quando h&aacute; mais de um vigente e o DF n&atilde;o nomeia o '
    u'contrato; e em bases importadas. No Live do tax-rs a sobreposi&ccedil;&atilde;o s&oacute; &eacute; checada na tela, e a '
    u'entrada escolhe um contrato sozinha (DEF-15 do PRD de Contratos).',
    'alta',
    u'Encerrar ou corrigir a vig&ecirc;ncia de um dos contratos, ou nomear o contrato no DF (reenvio pelo ERP), e '
    u'reprocessar os RFs do per&iacute;odo sobreposto &mdash; o m&eacute;todo aplicado pode ter sido o errado.',
    'dentro')

add('INC-CAD-02', u'Contrato com datas inv&aacute;lidas', 'cadastro',
    u'Data n&atilde;o interpret&aacute;vel isola o contrato no estado <code>invalido</code>; '
    u'ele deixa de participar da resolu&ccedil;&atilde;o de vig&ecirc;ncia.',
    'RN-CTR-06, RN-CTR-16',
    u'Deriva&ccedil;&atilde;o de status na leitura do contrato.',
    'alta',
    u'Corrigir as datas. Enquanto durar, as notas daquele fornecedor caem no m&eacute;todo padr&atilde;o '
    u'Fornecedor (RN-CTR-16) sem que ningu&eacute;m tenha decidido isso.',
    'dentro')

add('INC-CAD-03', u'Nota emitida em janela sem contrato vigente', 'cadastro',
    u'O contrato expirou e o fornecedor continua emitindo. A cobertura cai abaixo '
    u'de 100% e o m&eacute;todo passa a ser o padr&atilde;o Fornecedor (RN-CTR-16), n&atilde;o o contratado. Vale '
    u'tamb&eacute;m para o contrato suspenso, que n&atilde;o decide o m&eacute;todo enquanto durar (RN-CTR-26).',
    'RN-CTR-11, RN-CTR-16, RN-CTR-26, RN-ING-04',
    u'KPI de cobertura e resolu&ccedil;&atilde;o de m&eacute;todo na ingest&atilde;o.',
    'alta',
    u'Renovar o contrato. Se a renova&ccedil;&atilde;o for retroativa, gravar com o ajuste dos DFs em aberto '
    u'(F-12 do PRD de Contratos) para aplicar o m&eacute;todo correto aos que ainda n&atilde;o foram pagos nem apropriados.',
    'misto')

add('INC-CAD-04', u'M&eacute;todo do RF divergente do m&eacute;todo do contrato', 'cadastro',
    u'O RF carrega um m&eacute;todo que n&atilde;o &eacute; o do contrato vigente na emiss&atilde;o &mdash; '
    u'sem que haja recolhimento assumido que justifique a troca.',
    'RN-CTR-07, RN-CTR-23, RN-ING-04, RN-CRE-17',
    u'Confronto entre <code>metodoPagamento</code> e <code>metodoPagamentoContrato</code>.',
    'alta',
    u'Quando houve recolhimento assumido, ou quando o contrato mudou depois da entrada e quem gravou escolheu '
    u'<em>S&oacute; os DFs novos</em> (RN-CTR-25), a diverg&ecirc;ncia &eacute; leg&iacute;tima e deve ser suprimida. '
    u'Fora disso, ajustar os DFs em aberto pela edi&ccedil;&atilde;o do contrato (F-12 do PRD de Contratos).',
    'dentro')

add('INC-CAD-05', u'CNPJ duplicado na base de estabelecimentos', 'cadastro',
    u'O mesmo CNPJ cadastrado duas vezes faz o documento ser associado duas vezes.',
    'RN-ORG-04, RN-FORN-01',
    u'Unicidade da chave de neg&oacute;cio; alcan&ccedil;a bases importadas.',
    'critica',
    u'Consolidar os dois cadastros e reapontar os documentos. &Eacute; trabalho de migra&ccedil;&atilde;o, '
    u'n&atilde;o de opera&ccedil;&atilde;o &mdash; deve envolver o time t&eacute;cnico.',
    'dentro')

add('INC-CAD-06', u'Agrupamento econ&ocirc;mico resolvido por fallback', 'cadastro',
    u'Sem <code>grupoId</code>, o produto agrupa pela raiz do CNPJ. Grupos reais re&uacute;nem '
    u'entidades de ra&iacute;zes distintas &mdash; o agrupamento fica plaus&iacute;vel e errado.',
    'RN-CTR-14, RN-ORG-02',
    u'Uso do caminho de fallback na resolu&ccedil;&atilde;o de grupo.',
    'media',
    u'Preencher o <code>grupoId</code> de todos os estabelecimentos. '
    u'At&eacute; l&aacute;, os filtros por grupo do dashboard n&atilde;o s&atilde;o confi&aacute;veis.',
    'dentro')

add('INC-CAD-07', u'Score e classifica&ccedil;&atilde;o do fornecedor em desacordo', 'cadastro',
    u'A classifica&ccedil;&atilde;o deve derivar do score de 0 a 100; a f&oacute;rmula e as faixas est&atilde;o em '
    u'decis&atilde;o (D-AT-cad-16). Dois campos independentes contam hist&oacute;rias diferentes sobre o mesmo fornecedor.',
    'RN-FORN-05',
    u'Confronto entre o score e a faixa declarada. No Live do tax-rs o status deriva do score, ent&atilde;o o '
    u'desacordo n&atilde;o ocorre l&aacute;.',
    'baixa',
    u'Recalcular a classifica&ccedil;&atilde;o a partir do score. N&atilde;o afeta apura&ccedil;&atilde;o &mdash; '
    u'afeta a prioridade com que o time cobra o fornecedor.',
    'dentro')

add('INC-CAD-08', u'Acesso ao portal ativo sem contrato vigente', 'cadastro',
    u'Contrato encerrado ou fornecedor inativado, e o acesso externo continua de p&eacute;. '
    u'&Eacute; a forma mais comum de acesso que sobrevive ao v&iacute;nculo.',
    'RN-CTR-22, RN-FORN-14',
    u'Revis&atilde;o obrigat&oacute;ria disparada pelo encerramento; a ocorr&ecirc;ncia registra os '
    u'que n&atilde;o foram revisados.',
    'alta',
    u'Revogar ou reconfirmar cada acesso. Acesso revogado n&atilde;o &eacute; apagado, para '
    u'preservar a autoria dos comprovantes j&aacute; enviados (RN-FORN-10).',
    'dentro')

add('INC-CAD-09', u'Filial remanejada de grupo sem aviso', 'cadastro',
    u'A hierarquia define o alcance dos acessos concedidos. Mud&aacute;-la muda quem '
    u'enxerga o qu&ecirc;, e isso n&atilde;o pode ser silencioso.',
    'RN-FORN-13',
    u'Trilha de auditoria do cadastro.',
    'media',
    u'Conferir os acessos do grupo de origem e do de destino. '
    u'A a&ccedil;&atilde;o &eacute; de revis&atilde;o, n&atilde;o de corre&ccedil;&atilde;o &mdash; o remanejamento pode estar certo.',
    'dentro')

# ---- FG --------------------------------------------------------------------
add('INC-FG-01', u'Documento sem regra de fato gerador aplic&aacute;vel', 'fg',
    u'Nenhuma regra do mapa cobre a combina&ccedil;&atilde;o de tipo de documento, opera&ccedil;&atilde;o e '
    u'natureza. O fato gerador cai no padr&atilde;o.',
    u'PRD de classifica&ccedil;&atilde;o, se&ccedil;&atilde;o 03',
    u'Cobertura do mapa de regras no pipeline de ingest&atilde;o.',
    'media',
    u'Cadastrar a regra no cockpit de fato gerador. O padr&atilde;o costuma acertar; '
    u'o problema &eacute; ningu&eacute;m saber que foi o padr&atilde;o que decidiu.',
    'dentro')

add('INC-FG-02', u'Compet&ecirc;ncia de escritura&ccedil;&atilde;o diferente da compet&ecirc;ncia do fato', 'fg',
    u'A apura&ccedil;&atilde;o se orienta pela data de emiss&atilde;o; usar a data de ingest&atilde;o fecha '
    u'a compet&ecirc;ncia errada.',
    'RN-ING-03',
    u'Confronto entre a compet&ecirc;ncia do RF e o m&ecirc;s da data de emiss&atilde;o.',
    'alta',
    u'Reabrir a compet&ecirc;ncia e reclassificar. Se a compet&ecirc;ncia j&aacute; foi transmitida, '
    u'a corre&ccedil;&atilde;o &eacute; retificadora &mdash; a&ccedil;&atilde;o fora do SplitHub.',
    'misto')

add('INC-FG-03', u'Fato gerador divergente do apurado pelo &oacute;rg&atilde;o', 'fg',
    u'O documento aparece na apura&ccedil;&atilde;o assistida de outra compet&ecirc;ncia. '
    u'Aparenta diverg&ecirc;ncia de valor e &eacute; diverg&ecirc;ncia de data.',
    'RN-CONC-01, RN-ING-03',
    u'Confronto de compet&ecirc;ncia no extrato do &oacute;rg&atilde;o. Na CBS, o tax-rs j&aacute; confere o per&iacute;odo do arquivo '
    u'da Receita Federal com o m&ecirc;s da emiss&atilde;o: &eacute; a INC-CONC-25.',
    'alta',
    u'Corrigir a classifica&ccedil;&atilde;o local quando o &oacute;rg&atilde;o estiver certo. '
    u'Quando o &oacute;rg&atilde;o estiver errado, o caminho &eacute; a impugna&ccedil;&atilde;o &mdash; fora do produto.',
    'misto')

# ---- CONC ------------------------------------------------------------------
add('INC-CONC-01', u'Valor de IBS divergente da apura&ccedil;&atilde;o', 'fisco',
    u'O valor de IBS escriturado n&atilde;o bate com o apurado pelo Comit&ecirc; Gestor.',
    'RN-CONC-01, RN-CONC-07',
    u'Confronto CAPUR, no n&iacute;vel do documento. Com o cr&eacute;dito j&aacute; apropriado, utilizado ou glosado, '
    u'o Live do tax-rs hoje suprime a diverg&ecirc;ncia; o tax-rs corrige para abrir e devolver com o desfecho '
    u'&ldquo;superada pela apura&ccedil;&atilde;o do ente&rdquo; (Concilia&ccedil;&atilde;o DEF-08, D-AT-conc-07).',
    'critica',
    u'Comparar campo a campo com o extrato. Erro local: reprocessar. '
    u'Erro do &oacute;rg&atilde;o: retifica&ccedil;&atilde;o pelo emitente, a&ccedil;&atilde;o fora do SplitHub.',
    'misto', 'vivo', 'capur_ibs_divergente')

add('INC-CONC-02', u'Valor de CBS divergente da apura&ccedil;&atilde;o', 'fisco',
    u'O valor de CBS escriturado n&atilde;o bate com o apurado pela Receita Federal.',
    'RN-CONC-01, RN-CONC-07',
    u'Confronto CAPUR, no n&iacute;vel do documento.',
    'critica',
    u'Mesmo caminho do IBS, com a diferen&ccedil;a de que a API da CBS permite '
    u'reconferir o extrato sob demanda.',
    'misto', 'vivo', 'capur_cbs_divergente')

add('INC-CONC-03', u'Al&iacute;quota de IBS incorreta', 'fisco',
    u'A al&iacute;quota do documento n&atilde;o &eacute; a vigente para a UF, o munic&iacute;pio e a '
    u'classifica&ccedil;&atilde;o tribut&aacute;ria da opera&ccedil;&atilde;o.',
    'RN-CONC-01, RN-CONC-08, RN-CONC-10',
    u'No Live do tax-rs, pela etapa 1 da CAPUR: a calculadora da Receita Federal recalcula o item na entrada do DF '
    u'e compara com a al&iacute;quota destacada, com a toler&acirc;ncia do tipo. Sem a etapa 1 (calculadora desligada, '
    u'n&atilde;o conferido ou pendente), vale o confronto base &times; al&iacute;quota do DF &times; valor do &oacute;rg&atilde;o, '
    u'com folga de 1 centavo (D-LI-08).',
    'critica',
    u'Corrigir a parametriza&ccedil;&atilde;o no ERP para os pr&oacute;ximos; para os emitidos, '
    u'a corre&ccedil;&atilde;o &eacute; documental e cabe ao emitente.',
    'fora', 'vivo', 'capur_ibs_aliquota')

add('INC-CONC-04', u'Al&iacute;quota de CBS incorreta', 'fisco',
    u'Mesma falha na parcela federal.',
    'RN-CONC-01, RN-CONC-08, RN-CONC-10',
    u'Mesmo crit&eacute;rio do IBS: a etapa 1 da CAPUR quando conferida; sem ela, base &times; al&iacute;quota '
    u'&times; valor do &oacute;rg&atilde;o com folga de 1 centavo (D-LI-08).',
    'critica',
    u'Id&ecirc;ntico ao IBS. Divergir nos dois tributos ao mesmo tempo aponta '
    u'erro de cadastro de produto, n&atilde;o de opera&ccedil;&atilde;o.',
    'fora', 'vivo', 'capur_cbs_aliquota')

add('INC-CONC-05', u'DF sem registro na apura&ccedil;&atilde;o assistida', 'fisco',
    u'O documento existe na plataforma e n&atilde;o aparece no extrato do &oacute;rg&atilde;o. '
    u'S&oacute; vira ocorr&ecirc;ncia 30 dias depois da emiss&atilde;o; com dados reais, 30 dias contados da data mais recente '
    u'entre a emiss&atilde;o e a chegada do primeiro arquivo da raiz do CNPJ e do tributo. No documento de sa&iacute;da, o d&eacute;bito '
    u'fica em <em>Em an&aacute;lise pelo &oacute;rg&atilde;o</em>, pela estimativa do SplitHub, at&eacute; o &oacute;rg&atilde;o registr&aacute;-lo (RN-DEB-10).',
    'RN-INC-07, RN-DEB-10, RN-CONC-31, art. 46; tax-rs D106',
    u'Confronto CAPUR por aus&ecirc;ncia, com carência de 30 dias. No Live do tax-rs com dados reais, enquanto n&atilde;o chega o '
    u'primeiro arquivo da apura&ccedil;&atilde;o daquela raiz e daquele tributo, a CAPUR fica pendente, <em>Aguardando o arquivo</em> da '
    u'Receita Federal (CBS) ou do Comit&ecirc; Gestor (IBS), e nada abre; a ocorr&ecirc;ncia que j&aacute; estava aberta fecha. '
    u'Ainda n&atilde;o h&aacute; importa&ccedil;&atilde;o do IBS, ent&atilde;o todo DF com IBS espera. Aguardar &eacute; o padr&atilde;o de cada cliente; ainda n&atilde;o h&aacute; tela para '
    u'mudar. No Simulado vale s&oacute; a car&ecirc;ncia da emiss&atilde;o.',
    'critica',
    u'Conferir se o documento foi efetivamente transmitido. '
    u'Documento n&atilde;o transmitido n&atilde;o gera cr&eacute;dito &mdash; a a&ccedil;&atilde;o &eacute; do emitente.',
    'misto', 'vivo', 'apur_df_sem_registro')

add('INC-CONC-06', u'Registro na apura&ccedil;&atilde;o assistida sem DF', 'fisco',
    u'O &oacute;rg&atilde;o apurou um documento que a plataforma n&atilde;o tem. '
    u'&Eacute; cr&eacute;dito dispon&iacute;vel que ningu&eacute;m est&aacute; aproveitando.',
    'RN-CONC-06',
    u'Confronto CAPUR reverso, a partir do extrato. A importa&ccedil;&atilde;o dos arquivos da CBS no tax-rs n&atilde;o abre este tipo: o '
    u'registro sem DF no cliente &eacute; s&oacute; contado e ignorado (RN-CONC-29, D105).',
    'alta',
    u'Importar o documento faltante. Se o ERP n&atilde;o o tem, a origem &eacute; uma '
    u'opera&ccedil;&atilde;o fora do fluxo &mdash; investigar antes de importar manualmente.',
    'misto', 'vivo', 'apur_registro_sem_df')

add('INC-CONC-07', u'Base de c&aacute;lculo divergente', 'fisco',
    u'Valor e al&iacute;quota batem, a base n&atilde;o. Acontece com desconto, frete e '
    u'exclus&otilde;es tratados de forma diferente pelos dois lados.',
    'RN-CONC-07',
    u'Confronto de <code>vBC</code> no extrato.',
    'alta',
    u'Conferir a composi&ccedil;&atilde;o da base. &Eacute; o tipo que mais frequentemente revela '
    u'erro de parametriza&ccedil;&atilde;o do ERP, n&atilde;o erro pontual.',
    'misto')

add('INC-CONC-08', u'Classifica&ccedil;&atilde;o tribut&aacute;ria divergente', 'fisco',
    u'CST ou <code>cClassTrib</code> do documento diferente do que o &oacute;rg&atilde;o reconheceu. '
    u'Muda o regime, n&atilde;o o valor &mdash; e muda o direito ao cr&eacute;dito.',
    'RN-CONC-01, art. 48',
    u'Confronto de classifica&ccedil;&atilde;o no extrato.',
    'critica',
    u'Reclassificar exige documento novo. Enquanto n&atilde;o houver, o cr&eacute;dito '
    u'deve ser tratado como em risco, n&atilde;o como apropri&aacute;vel.',
    'fora')

add('INC-CONC-09', u'Cr&eacute;dito presumido divergente', 'fisco',
    u'O valor de <code>vCredPres</code> declarado n&atilde;o bate com o reconhecido, '
    u'ou o c&oacute;digo <code>cCredPres</code> n&atilde;o admite o grupo informado.',
    u'arts. 168&ndash;171; NT 2025.002-RTC',
    u'Confronto do grupo de presumido no extrato, quando dispon&iacute;vel.',
    'alta',
    u'Conferir o c&oacute;digo contra a tabela e o indicador de dedu&ccedil;&atilde;o. '
    u'Presumido indevido &eacute; glosa certa &mdash; ver o detalhamento em '
    u'<a href="creditos-sem-df.html#s04">cr&eacute;ditos sem DF</a>.',
    'misto')

add('INC-CONC-10', u'Conciliação financeira avaliada antes da fiscal', 'fisco',
    u'A CFIN s&oacute; deve ser avaliada depois de a CAPUR concluir. Antes disso, '
    u'confirma-se pagamento contra um valor ainda n&atilde;o validado.',
    'RN-CONC-03',
    u'Ordena&ccedil;&atilde;o das duas etapas no motor de concilia&ccedil;&atilde;o.',
    'media',
    u'&Eacute; defeito de orquestra&ccedil;&atilde;o, n&atilde;o de dado. A ocorr&ecirc;ncia serve para '
    u'detectar regress&atilde;o; a corre&ccedil;&atilde;o &eacute; de engenharia.',
    'dentro')

add('INC-CONC-11', u'IBS sem confer&ecirc;ncia autom&aacute;tica dispon&iacute;vel', 'fisco',
    u'Enquanto a integra&ccedil;&atilde;o com a API do Comit&ecirc; Gestor n&atilde;o estiver ligada, '
    u'a detec&ccedil;&atilde;o do lado do IBS depende de confer&ecirc;ncia manual.',
    'RN-INC-06',
    u'Aus&ecirc;ncia de extrato do &oacute;rg&atilde;o para a compet&ecirc;ncia.',
    'alta',
    u'Conferir manualmente pelo portal do Comit&ecirc; Gestor at&eacute; a integra&ccedil;&atilde;o entrar. '
    u'O MOC v1.10 j&aacute; publicou as APIs &mdash; ver '
    u'<a href="integracao-apis-reforma.html#f1">cronograma</a>.',
    'fora')

add('INC-CONC-12', u'Movimento n&atilde;o refletido pelo &oacute;rg&atilde;o', 'fisco',
    u'H&aacute; o fato do nosso lado &mdash; guia RAD paga com comprovante, evento do ERP, compensa&ccedil;&atilde;o da apura&ccedil;&atilde;o, '
    u'ficha de glosa aberta pela ci&ecirc;ncia &mdash; e a Receita Federal, na CBS, ou o Comit&ecirc; Gestor, no IBS, n&atilde;o trouxe o '
    u'movimento correspondente. O valor n&atilde;o se move enquanto o &oacute;rg&atilde;o n&atilde;o confirmar. Uma ocorr&ecirc;ncia por tributo e por evento.',
    'RN-CRE-27, C-01 (complemento de 22/10/2026), D-08 do Ciclo de vida',
    u'S&oacute; depois de esgotada a espera configur&aacute;vel (D-08): a CBS &eacute; consultada at&eacute; quatro vezes por dia e o '
    u'arquivo do IBS &eacute; di&aacute;rio. Antes disso &eacute; processamento normal do &oacute;rg&atilde;o, n&atilde;o ocorr&ecirc;ncia.',
    'critica',
    u'Conferir se o fato chegou ao &oacute;rg&atilde;o &mdash; pagamento compensado, evento autorizado &mdash; e aguardar nova leitura, '
    u'ou abrir chamado. Enquanto aberta, o cr&eacute;dito segue a apropriar.',
    'misto', 'vivo', 'mov_nao_refletido')

add('INC-CONC-13', u'Movimento do &oacute;rg&atilde;o sem contrapartida', 'fisco',
    u'O &oacute;rg&atilde;o trouxe um movimento que o SplitHub n&atilde;o esperava &mdash; apropria&ccedil;&atilde;o por RAD sem guia emitida, '
    u'compensa&ccedil;&atilde;o sem apura&ccedil;&atilde;o correspondente, pagamento sem comprovante. O movimento &eacute; gravado, porque '
    u'&eacute; o dado do &oacute;rg&atilde;o; a ocorr&ecirc;ncia pede a origem. A glosa fica de fora: ela j&aacute; abre a ficha.',
    'RN-CRE-27, C-01 (complemento de 22/10/2026)',
    u'Movimento lido do &oacute;rg&atilde;o sem v&iacute;nculo com guia, comprovante, apura&ccedil;&atilde;o ou ficha do SplitHub, '
    u'passada a espera configur&aacute;vel para a contrapartida chegar.',
    'alta',
    u'Achar a origem: pagamento feito fora do produto, recolhimento em duplicidade, evento do ERP n&atilde;o integrado. '
    u'Se for duplicidade, seguir a ocorr&ecirc;ncia de recolhimento em duplicidade.',
    'misto', 'vivo', 'mov_orgao_sem_contrapartida')


# ---- CONC . etapa 1 da CAPUR (calculadora da Receita Federal) --------------
# No Live do tax-rs desde 03/12/2026 (PR #88), so para o cliente com o recurso
# calculadora (PR #91); desde o PR #93 nenhum ambiente chama a calculadora.
_E1 = (u'Etapa 1 da CAPUR: a calculadora da Receita Federal recalcula o DF item a item na entrada. '
       u'Abre s&oacute; com o grupo e o tipo ligados na Confer&ecirc;ncia de c&aacute;lculo (RN-CONC-20).')

add('INC-CONC-14', u'Base IBS divergente do c&aacute;lculo oficial', 'fisco',
    u'A base de c&aacute;lculo do IBS destacada no documento difere da base calculada pela calculadora '
    u'oficial, acima da toler&acirc;ncia do tipo.',
    'RN-CONC-08, RN-CONC-10, RN-CONC-12',
    _E1 + u' Diferente da INC-CONC-07, que confere contra o extrato do &oacute;rg&atilde;o, esta confere '
    u'contra o c&aacute;lculo oficial, antes da apura&ccedil;&atilde;o.',
    'alta',
    u'Conferir o item e pedir ao emitente a corre&ccedil;&atilde;o; quando a apura&ccedil;&atilde;o do Comit&ecirc; Gestor '
    u'chega, a ocorr&ecirc;ncia recebe o valor do ente (uma ocorr&ecirc;ncia s&oacute; por diverg&ecirc;ncia).',
    'misto', 'live', 'capur_ibs_base', desligado=True)

add('INC-CONC-15', u'Base CBS divergente do c&aacute;lculo oficial', 'fisco',
    u'Mesma falha na base da CBS.',
    'RN-CONC-08, RN-CONC-10, RN-CONC-12',
    _E1 + u' Confere contra o c&aacute;lculo oficial, e n&atilde;o contra o extrato da Receita Federal (INC-CONC-07).',
    'alta',
    u'Id&ecirc;ntico ao IBS; a palavra final &eacute; a apura&ccedil;&atilde;o da Receita Federal.',
    'misto', 'live', 'capur_cbs_base', desligado=True)

add('INC-CONC-16', u'NCM/NBS incompat&iacute;vel com a classifica&ccedil;&atilde;o', 'documento',
    u'A NCM ou a NBS do item n&atilde;o &eacute; aceita pela classifica&ccedil;&atilde;o tribut&aacute;ria (cClassTrib) '
    u'informada, na data do fato gerador.',
    'RN-CONC-08, RN-CONC-09',
    _E1 + u' Uma ocorr&ecirc;ncia por documento, tipo e item.',
    'alta',
    u'O emitente corrige o documento (5 dias &uacute;teis). A consulta da tabela oficial na data do fato '
    u'gerador mostra as classifica&ccedil;&otilde;es que aceitam a NCM.',
    'fora', 'live', 'capur_nomenclatura', desligado=True)

add('INC-CONC-17', u'Classifica&ccedil;&atilde;o reprovada na regra oficial', 'documento',
    u'A cClassTrib do item &eacute; reprovada pela regra oficial da calculadora: CST incompat&iacute;vel, '
    u'classifica&ccedil;&atilde;o inexistente ou fora de vig&ecirc;ncia na data do fato gerador.',
    'RN-CONC-08, RN-CONC-09',
    _E1 + u' Diferente da INC-CONC-08 e da INC-ING-09, que recusam na entrada ou confrontam com o &oacute;rg&atilde;o: '
    u'esta aponta a classifica&ccedil;&atilde;o errada antes da apura&ccedil;&atilde;o. O CST incompat&iacute;vel chega por aqui.',
    'critica',
    u'O emitente reclassifica e reemite (5 dias &uacute;teis). Classifica&ccedil;&atilde;o errada muda o direito ao '
    u'cr&eacute;dito do adquirente.',
    'fora', 'live', 'capur_classificacao', desligado=True)

add('INC-CONC-18', u'Classifica&ccedil;&atilde;o n&atilde;o admitida no tipo de DF', 'documento',
    u'A cClassTrib do item n&atilde;o &eacute; admitida no modelo do documento (NF-e, NFC-e, CT-e, NFS-e e outros).',
    'RN-CONC-08, RN-CONC-09',
    _E1 + u' Uma ocorr&ecirc;ncia por documento, tipo e item.',
    'alta',
    u'O emitente corrige a classifica&ccedil;&atilde;o ou o modelo do documento (5 dias &uacute;teis).',
    'fora', 'live', 'capur_tipo_documento', desligado=True)

add('INC-CONC-19', u'Base de c&aacute;lculo ou Imposto Seletivo inconsistente', 'documento',
    u'A composi&ccedil;&atilde;o da base ou o grupo do Imposto Seletivo do item contraria a regra oficial '
    u'para a classifica&ccedil;&atilde;o informada.',
    'RN-CONC-08, RN-CONC-09',
    _E1,
    'alta',
    u'O emitente corrige o documento (5 dias &uacute;teis).',
    'fora', 'live', 'capur_base_is', desligado=True)

add('INC-CONC-20', u'Regime do emitente incoerente no DF', 'documento',
    u'O regime declarado no documento &eacute; incoerente: a combina&ccedil;&atilde;o do CRT com o regime do IBS e da CBS '
    u'(<code>tpRegimeIBSCBS</code>) &eacute; proibida pelo leiaute, ou a calculadora a recusa. Vale sob a '
    u'condi&ccedil;&atilde;o da D-CR-20, com revis&atilde;o at&eacute; 05/03/2027.',
    'RN-CONC-08, RN-CONC-15',
    _E1 + u' Uma ocorr&ecirc;ncia por documento. A diverg&ecirc;ncia s&oacute; com o cadastro do fornecedor '
    u'&eacute; nota, n&atilde;o ocorr&ecirc;ncia (RN-FORN-15).',
    'alta',
    u'O emitente substitui o documento (5 dias &uacute;teis). O produto nunca grava o regime no cadastro: quem '
    u'altera &eacute; o ERP.',
    'fora', 'live', 'capur_regime', desligado=True)

add('INC-CONC-21', u'Dados do Simples inconsistentes no DF', 'documento',
    u'Os dados do Simples Nacional de um item (atividade, al&iacute;quotas declaradas ou valores) s&atilde;o '
    u'reprovados pela calculadora do Simples.',
    'RN-CONC-15, RN-CONC-16',
    _E1 + u' Uma ocorr&ecirc;ncia por documento, tipo e item. O conforme do Simples &eacute; &ldquo;conta '
    u'conforme &middot; al&iacute;quota n&atilde;o conferida&rdquo;, que n&atilde;o abre nada.',
    'media',
    u'O emitente substitui o documento (5 dias &uacute;teis).',
    'fora', 'live', 'capur_simples', desligado=True)

# ---- CONC . campos do arquivo da apuracao assistida da CBS -----------------
# No Live do tax-rs desde a D105 (PRs #125 e #127); o Demo tem um cartao de cada. O app ainda nao abre.
_ARQ = (u'Na importa&ccedil;&atilde;o do arquivo da apura&ccedil;&atilde;o assistida da CBS, da Receita Federal. Uma por chave, tributo e tipo; '
        u'nova importa&ccedil;&atilde;o n&atilde;o reabre. No Live e no Demo do tax-rs; o app ainda n&atilde;o abre.')
_ARQ_FIM = (u' N&atilde;o fecha sozinha: uma pessoa resolve com o desfecho (15 dias &uacute;teis).')

add('INC-CONC-22', u'Registro da apura&ccedil;&atilde;o no sentido contr&aacute;rio ao DF', 'fisco',
    u'A Receita Federal trouxe um registro de cr&eacute;dito para um DF de sa&iacute;da, ou de d&eacute;bito para um DF de entrada. '
    u'O registro n&atilde;o move nenhum valor.',
    'RN-CONC-32, RN-CONC-01; tax-rs D105',
    _ARQ + u' Com o sentido trocado, os outros campos n&atilde;o s&atilde;o comparados.',
    'critica',
    u'Conferir o sentido do DF na apura&ccedil;&atilde;o da Receita Federal ou pedir ao emitente a corre&ccedil;&atilde;o do documento.' + _ARQ_FIM,
    'misto', 'live', 'apur_sentido_trocado')

add('INC-CONC-23', u'Modelo do DF diferente na apura&ccedil;&atilde;o assistida', 'fisco',
    u'O modelo do documento no registro da Receita Federal n&atilde;o &eacute; o do DF. Os valores do registro seguem para o RF, '
    u'e o status da CAPUR continua decidido s&oacute; pelo valor.',
    'RN-CONC-32, RN-CONC-01; tax-rs D105',
    _ARQ,
    'media',
    u'Conferir o modelo na apura&ccedil;&atilde;o da Receita Federal ou pedir ao emitente a corre&ccedil;&atilde;o ou a substitui&ccedil;&atilde;o.' + _ARQ_FIM,
    'misto', 'live', 'apur_modelo_divergente')

add('INC-CONC-24', u'Data de emiss&atilde;o do DF diferente na apura&ccedil;&atilde;o assistida', 'fisco',
    u'A data e hora de emiss&atilde;o no registro da Receita Federal n&atilde;o &eacute; a do DF. O mesmo instante escrito em outro fuso '
    u'n&atilde;o diverge. Os valores seguem para o RF, e o status da CAPUR n&atilde;o muda.',
    'RN-CONC-32, RN-ING-03; tax-rs D105',
    _ARQ,
    'media',
    u'Conferir a data na apura&ccedil;&atilde;o da Receita Federal ou pedir ao emitente a corre&ccedil;&atilde;o ou a substitui&ccedil;&atilde;o.' + _ARQ_FIM,
    'misto', 'live', 'apur_emissao_divergente')

add('INC-CONC-25', u'Per&iacute;odo da apura&ccedil;&atilde;o assistida incompat&iacute;vel com a emiss&atilde;o do DF', 'fisco',
    u'No d&eacute;bito, o per&iacute;odo de apura&ccedil;&atilde;o tem de ser o m&ecirc;s da emiss&atilde;o. No cr&eacute;dito, s&oacute; diverge o per&iacute;odo '
    u'<strong>anterior</strong> &agrave; emiss&atilde;o: o posterior &eacute; apropria&ccedil;&atilde;o leg&iacute;tima. Os valores seguem para o RF, e o '
    u'status da CAPUR n&atilde;o muda.',
    'RN-CONC-32, RN-ING-03; tax-rs D105',
    _ARQ + u' &Eacute; a parte da INC-FG-03 que o tax-rs j&aacute; confere, s&oacute; na CBS.',
    'media',
    u'Conferir o per&iacute;odo na apura&ccedil;&atilde;o da Receita Federal ou pedir ao emitente a corre&ccedil;&atilde;o ou a substitui&ccedil;&atilde;o.' + _ARQ_FIM,
    'misto', 'live', 'apur_periodo_divergente')

add('INC-CONC-26', u'Contribuinte da apura&ccedil;&atilde;o assistida diferente do DF', 'fisco',
    u'A raiz do CNPJ da apura&ccedil;&atilde;o n&atilde;o &eacute; a da empresa no DF: o destinat&aacute;rio na entrada, o emitente na sa&iacute;da. '
    u'O registro n&atilde;o move nenhum valor.',
    'RN-CONC-32, RN-CONC-01; tax-rs D105',
    _ARQ + u' Com o contribuinte diferente, os outros campos n&atilde;o s&atilde;o comparados.',
    'critica',
    u'Conferir o contribuinte na apura&ccedil;&atilde;o da Receita Federal ou pedir ao emitente a corre&ccedil;&atilde;o ou a substitui&ccedil;&atilde;o.' + _ARQ_FIM,
    'misto', 'live', 'apur_contribuinte_divergente')

# ---- CRE -------------------------------------------------------------------
add('INC-CRE-01', u'Glosa total do cr&eacute;dito', 'ciclo',
    u'O &oacute;rg&atilde;o recusou todo o cr&eacute;dito do RF, e o RF fica <code>disallowed</code>. A glosa de parte '
    u'do cr&eacute;dito &eacute; a INC-CRE-10 (D-CD-07). No Live do tax-rs este tipo ainda abre tamb&eacute;m na glosa '
    u'parcial; o tax-rs corrige (LAC-CRE-29 do PRD de Cr&eacute;dito).',
    'RN-CRE-28, RN-CRE-02, RN-APU-07',
    u'Retorno do &oacute;rg&atilde;o ou marca&ccedil;&atilde;o manual.',
    'critica',
    u'A revers&atilde;o vive no contencioso, n&atilde;o na fila de inconsist&ecirc;ncias '
    u'(RN-INC-05). Reunir a documenta&ccedil;&atilde;o de suporte e impugnar.',
    'fora', 'vivo', 'glosa_credito')

add('INC-CRE-02', u'Prazo de apropria&ccedil;&atilde;o expirado', 'ciclo',
    u'O cr&eacute;dito de entrada fica expirado no raz&atilde;o: o ente encerrou a janela de apropria&ccedil;&atilde;o '
    u'ou de uso sem nada a apropriar. Uma ocorr&ecirc;ncia por RF, com o valor do RF.',
    'RN-CRE-04, RN-CRE-05',
    u'Cr&eacute;dito com estado expirado no raz&atilde;o (no Live do tax-rs, <code>credit_status = expired</code>). '
    u'Desde a Concilia&ccedil;&atilde;o 3.9 &eacute; s&oacute; da fam&iacute;lia C, e n&atilde;o mais um tipo da CAPUR '
    u'(D-AT-conc-05). Um fato novo do &oacute;rg&atilde;o que reabre a janela fecha a ocorr&ecirc;ncia.',
    'critica',
    u'Apropriar na compet&ecirc;ncia corrente com a justificativa do atraso. '
    u'Cr&eacute;dito fora de prazo &eacute; o caso mais direto de perda do KPI central.',
    'dentro', 'vivo', 'prazo_expirado')

add('INC-CRE-03', u'Cr&eacute;dito prescrito pelo decurso de cinco anos', 'ciclo',
    u'Uma fatia apropriada passou de cinco anos contados do primeiro dia do per&iacute;odo seguinte ao da sua '
    u'apropria&ccedil;&atilde;o. Cada fatia tem o pr&oacute;prio prazo; o valor a apropriar n&atilde;o prescreve, e '
    u'prescrito n&atilde;o se confunde com vencido recuper&aacute;vel.',
    'RN-CRE-26, RN-CRE-08, art. 54',
    u'Parcela <code>expired</code> informada pela Receita Federal na CBS; no IBS, c&aacute;lculo pelo prazo de cada fatia.',
    'critica',
    u'N&atilde;o h&aacute; contorno: o direito acabou. A ocorr&ecirc;ncia existe para documentar a perda '
    u'e para apontar o que est&aacute; a menos de doze meses da mesma sorte.',
    'dentro')

add('INC-CRE-04', u'Documento parado em estado parcial', 'ciclo',
    u'Um tributo do documento avan&ccedil;ou e o outro ficou parado por mais de uma compet&ecirc;ncia. '
    u'Com o selo por tributo o atraso aparece na tela, mas continua precisando de algu&eacute;m que o trate.',
    'RN-CRE-24, RN-CRE-25',
    u'Idade do valor a apropriar de um tributo enquanto o outro j&aacute; foi apropriado.',
    'alta',
    u'Tratar o tributo atrasado. O estado parcial &eacute; leg&iacute;timo por alguns dias e '
    u'suspeito depois disso &mdash; os dois tributos t&ecirc;m ciclos distintos, n&atilde;o prazos distintos.',
    'dentro')

add('INC-CRE-05', u'Cr&eacute;dito apropriado sem extin&ccedil;&atilde;o do d&eacute;bito do fornecedor', 'financeiro',
    u'O art. 47 condiciona o cr&eacute;dito &agrave; extin&ccedil;&atilde;o do d&eacute;bito correspondente. '
    u'Apropriar antes disso &eacute; antecipar um direito que ainda n&atilde;o nasceu.',
    'RN-CONC-02, art. 47, art. 48',
    u'Confronto CFIN contra a apropria&ccedil;&atilde;o j&aacute; registrada.',
    'critica',
    u'Reverter a apropria&ccedil;&atilde;o at&eacute; a confirma&ccedil;&atilde;o do recolhimento, ou assumir o '
    u'recolhimento pelo RAD quando o contrato e o art. 36 permitirem.',
    'misto')

add('INC-CRE-06', u'Cr&eacute;dito com veda&ccedil;&atilde;o do art. 48 j&aacute; apropriado', 'ciclo',
    u'Bem ou servi&ccedil;o de uso e consumo pessoal apropriado como cr&eacute;dito.',
    'art. 48',
    u'Confronto da natureza da opera&ccedil;&atilde;o com a lista de veda&ccedil;&otilde;es.',
    'critica',
    u'Estornar a apropria&ccedil;&atilde;o na compet&ecirc;ncia corrente. Manter &eacute; risco de glosa '
    u'com multa, n&atilde;o apenas de glosa.',
    'dentro')

add('INC-CRE-07', u'Convers&atilde;o para recolhimento assumido sobre d&eacute;bito j&aacute; extinto',
    'financeiro',
    u'O valor pago pelo RAD s&oacute; quita d&eacute;bito n&atilde;o extinto; o excedente vai ao '
    u'fornecedor pelo art. 36, &sect; 3&ordm;.',
    'RN-CRE-18, art. 36 &sect; 3&ordm;',
    u'Valida&ccedil;&atilde;o na a&ccedil;&atilde;o de assumir o recolhimento.',
    'critica',
    u'A a&ccedil;&atilde;o &eacute; bloqueada quando algum RF j&aacute; est&aacute; apropriado ou utilizado. '
    u'Se a guia saiu mesmo assim, o caminho &eacute; a restitui&ccedil;&atilde;o &mdash; fora do produto.',
    'fora')

add('INC-CRE-08', u'Parti&ccedil;&atilde;o que n&atilde;o fecha no apurado', 'fisco',
    u'A soma das parcelas de um RF &mdash; a apropriar, dispon&iacute;vel, utilizado, inapropri&aacute;vel e as demais &mdash; '
    u'difere do valor apurado do tributo. Algum valor se perdeu no caminho, ou foi contado duas vezes. Uma ocorr&ecirc;ncia por tributo.',
    'RN-CRE-23',
    u'Confer&ecirc;ncia da soma a cada movimento gravado e a cada leitura do &oacute;rg&atilde;o.',
    'alta',
    u'Reler a parti&ccedil;&atilde;o no &oacute;rg&atilde;o. Se o &oacute;rg&atilde;o fecha e n&oacute;s n&atilde;o, o erro &eacute; de processamento: '
    u'reprocessar os movimentos. Se o &oacute;rg&atilde;o n&atilde;o fecha, abrir chamado com a Receita Federal ou o Comit&ecirc; Gestor.',
    'misto', 'vivo', 'particao_nao_fecha')

add('INC-CRE-09', u'Classifica&ccedil;&atilde;o sem direito a cr&eacute;dito', 'ciclo',
    u'A cClassTrib de um ou mais itens nega ao adquirente o cr&eacute;dito do tributo. O cr&eacute;dito esperado '
    u'desconta esses itens; o RF n&atilde;o muda, e se o ente apropriar, vale o ente.',
    'RN-CRE-30',
    u'Indicadores de cr&eacute;dito da calculadora da Receita Federal, na entrada do DF, com o grupo '
    u'&ldquo;Indicadores de cr&eacute;dito&rdquo; ligado. Uma ocorr&ecirc;ncia por RF. Diferente da INC-CRE-06: '
    u'aponta antes da apropria&ccedil;&atilde;o, e n&atilde;o depois.',
    'critica',
    u'Conferir a classifica&ccedil;&atilde;o com o emitente; se estiver certa, aceitar o cr&eacute;dito menor. '
    u'N&atilde;o pausa a CAPUR. No DF de optante do Simples Nacional, o cr&eacute;dito esperado n&atilde;o muda '
    u'at&eacute; o parecer jur&iacute;dico (D-CR-24).',
    'misto', 'live', 'credito_sem_direito', desligado=True)

add('INC-CRE-10', u'Glosa parcial do cr&eacute;dito', 'ciclo',
    u'O &oacute;rg&atilde;o recusou parte do cr&eacute;dito do RF. A parte negada vai para inapropri&aacute;vel, se ainda '
    u'estava a apropriar, ou para inutiliz&aacute;vel, se j&aacute; estava dispon&iacute;vel; o resto segue no fluxo. A '
    u'parcela atingida segue o c&oacute;digo do lan&ccedil;amento do &oacute;rg&atilde;o.',
    'RN-CRE-28, RN-CRE-32',
    u'Glosa parcial informada pelo &oacute;rg&atilde;o, ou glosa n&atilde;o movida por inteiro. A ocorr&ecirc;ncia fica '
    u'aberta at&eacute; a revers&atilde;o &agrave; parcela de origem (RN-CRE-32) ou o fim do contencioso. No app e no Live '
    u'do tax-rs.',
    'critica',
    u'Tratar pela ficha da glosa (Cr&eacute;dito F-13): impugnar ou atribuir dono. A revers&atilde;o devolve o valor '
    u'&agrave; parcela de origem; a impugna&ccedil;&atilde;o em si acontece junto ao &oacute;rg&atilde;o.',
    'misto', 'vivo', 'glosa_parcial')

# ---- DEB -------------------------------------------------------------------
add('INC-DEB-01', u'D&eacute;bito vencido e n&atilde;o extinto', 'financeiro',
    u'O vencimento n&atilde;o extingue: apenas acrescenta multa e juros. O d&eacute;bito segue devido.',
    'RN-DEB-02, RN-DEB-06',
    u'R&eacute;gua de vencimento sobre os registros de sa&iacute;da.',
    'critica',
    u'Recolher com os acr&eacute;scimos. Quanto mais tarde, maior o principal &mdash; '
    u'&eacute; a &uacute;nica ocorr&ecirc;ncia do cat&aacute;logo cujo custo cresce sozinho.',
    'dentro')

add('INC-DEB-02', u'D&eacute;bito extinto sem m&eacute;todo ou data registrados', 'financeiro',
    u'O documento consta extinto e nenhum registro traz o m&eacute;todo ou a data. '
    u'A extin&ccedil;&atilde;o existe no status e n&atilde;o na evid&ecirc;ncia.',
    'RN-DEB-04',
    u'Primeiro valor n&atilde;o vazio entre os registros resulta vazio.',
    'alta',
    u'Recuperar o comprovante na origem. Extin&ccedil;&atilde;o sem evid&ecirc;ncia n&atilde;o sustenta '
    u'o cr&eacute;dito do adquirente numa fiscaliza&ccedil;&atilde;o.',
    'misto')

add('INC-DEB-03', u'Documento de sa&iacute;da sem registro de d&eacute;bito', 'documento',
    u'Documento de sa&iacute;da importado que n&atilde;o gerou registro de d&eacute;bito.',
    'RN-DEB-01, RN-DEB-11, RN-ING-06',
    u'Contagem de registros por DF de sa&iacute;da. A sa&iacute;da por transfer&ecirc;ncia entre estabelecimentos, sem destaque, n&atilde;o '
    u'gera d&eacute;bito e fica fora.',
    'alta',
    u'Reprocessar a ingest&atilde;o. Sa&iacute;da sem d&eacute;bito subdeclara a apura&ccedil;&atilde;o do per&iacute;odo &mdash; '
    u'o erro aparece como saldo a recolher menor do que o devido.',
    'dentro')

add('INC-DEB-04', u'D&eacute;bito retido por inconsist&ecirc;ncia aberta', 'ciclo',
    u'D&eacute;bito com ocorr&ecirc;ncia aberta fica fora da fila de extin&ccedil;&atilde;o. &Eacute; consequ&ecirc;ncia '
    u'desejada, mas cria um estoque que ningu&eacute;m acompanha.',
    'RN-APU-05, D-DB-02',
    u'Cruzamento da fila de extin&ccedil;&atilde;o com ocorr&ecirc;ncias abertas.',
    'alta',
    u'Resolver a ocorr&ecirc;ncia de origem. A reten&ccedil;&atilde;o protege contra extinguir valor '
    u'errado; ela vira problema quando dura mais que o vencimento.',
    'dentro')

# ---- TR --------------------------------------------------------------------
# Proposta da NF de transferencia v1.1 (20/12/2026, D-TR-06). No Live do tax-rs desde 21/12/2026
# (D110, PR #131; D120, PR #162) e no Demo, um cartao de cada (D116, PR #138). O app ainda nao abre.
_TR = (u' Uma vez por documento, julgada na entrada: n&atilde;o reabre depois de resolvida. No Live e no Demo do tax-rs; o app '
       u'ainda n&atilde;o abre.')
add('INC-TR-01', u'Transfer&ecirc;ncia com IBS ou CBS destacado', 'documento',
    u'Nota entre estabelecimentos da mesma raiz com valor de IBS ou CBS. A apura&ccedil;&atilde;o assistida lan&ccedil;a o '
    u'd&eacute;bito na sa&iacute;da e o cr&eacute;dito na entrada; o cr&eacute;dito de opera&ccedil;&atilde;o sem incid&ecirc;ncia fica sujeito a glosa '
    u'e o d&eacute;bito precisa ser extinto.',
    'RN-ING-09, RN-ING-10, RN-CRE-35, RN-DEB-11, LC 214 art. 6&ordm; II',
    u'Na ingest&atilde;o: emitente e destinat&aacute;rio da mesma raiz e total de IBS ou CBS maior que zero. Uma por tributo, com o '
    u'valor destacado.' + _TR + u' Limite no Live: s&oacute; os RFs da origem ganham a marca de inconsistente.',
    'alta',
    u'O emitente faz a nota de ajuste, ou cancela e reemite com CST 410 e 410002. At&eacute; l&aacute;, os registros '
    u'seguem como a apura&ccedil;&atilde;o assistida. Fecha sozinha se o DF sai (&ldquo;Documento substitu&iacute;do&rdquo;).',
    'misto', 'live', 'transf_tributo_destacado')

add('INC-TR-02', u'Classifica&ccedil;&atilde;o de transfer&ecirc;ncia entre ra&iacute;zes diferentes', 'documento',
    u'Itens com CST 410 e 410002, mas emitente e destinat&aacute;rio s&atilde;o contribuintes diferentes, mesmo do '
    u'mesmo grupo. &Eacute; opera&ccedil;&atilde;o tributada sem destaque: falta o d&eacute;bito de quem vende e o cr&eacute;dito de quem compra.',
    'RN-ING-09, LC 214 art. 6&ordm; II',
    u'Na ingest&atilde;o: CST 410 com 410002 em algum item e ra&iacute;zes de CNPJ diferentes, ou destinat&aacute;rio CPF. Sem os itens, '
    u'n&atilde;o &eacute; julgada.' + _TR,
    'alta',
    u'O emitente faz a nota de ajuste com o imposto, ou o cliente registra a justificativa. Fecha sozinha se o DF sai '
    u'(&ldquo;Documento substitu&iacute;do&rdquo;).',
    'misto', 'live', 'transf_raizes_diferentes')

add('INC-TR-03', u'Transfer&ecirc;ncia sem a classifica&ccedil;&atilde;o 410002', 'documento',
    u'Nota entre estabelecimentos da mesma raiz, sem destaque, com itens em outra classifica&ccedil;&atilde;o. O efeito '
    u'fiscal &eacute; o mesmo, mas o documento descreve outra opera&ccedil;&atilde;o.',
    'RN-ING-09',
    u'Na ingest&atilde;o: mesma raiz, IBS e CBS zero e algum item sem CST 410 com 410002. Sem os itens, n&atilde;o &eacute; '
    u'julgada.' + _TR,
    'media',
    u'Corrigir a classifica&ccedil;&atilde;o no ERP do emitente, ou registrar a justificativa. Fecha sozinha se o DF sai '
    u'(&ldquo;Documento substitu&iacute;do&rdquo;).',
    'misto', 'live', 'transf_sem_410002')

add('INC-TR-04', u'Estabelecimento da mesma raiz n&atilde;o cadastrado', 'cadastro',
    u'Uma das pontas da transfer&ecirc;ncia &eacute; um CNPJ da raiz do cliente que n&atilde;o est&aacute; no cadastro de estabelecimentos. '
    u'A ponta fica registrada &ldquo;a cadastrar&rdquo;.',
    'RN-ING-11',
    u'Na ingest&atilde;o: CNPJ da mesma raiz do outro lado, fora do cadastro.' + _TR,
    'media',
    u'Cadastrar o estabelecimento. A ponta passa a ele e a ocorr&ecirc;ncia fecha sozinha, com o desfecho &ldquo;Estabelecimento '
    u'cadastrado&rdquo; (no Live do tax-rs, D120). Limite: a ponta de um CNPJ cadastrado antes dessa mudan&ccedil;a s&oacute; passa quando o '
    u'cadastro &eacute; gravado de novo. Se o CNPJ n&atilde;o &eacute; do cliente, resolver com o desfecho &ldquo;CNPJ n&atilde;o &eacute; estabelecimento '
    u'do cliente&rdquo;.',
    'dentro', 'live', 'transf_estab_nao_cadastrado')

# ---- APU -------------------------------------------------------------------
add('INC-APU-01', u'Cr&eacute;dito compensado antes do per&iacute;odo de apropria&ccedil;&atilde;o', 'ciclo',
    u'O cr&eacute;dito s&oacute; compensa a partir do per&iacute;odo em que foi apropriado.',
    'RN-APU-01, art. 47',
    u'Confronto entre a compet&ecirc;ncia de uso e a de apropria&ccedil;&atilde;o.',
    'critica',
    u'Refazer a apura&ccedil;&atilde;o do per&iacute;odo. Se j&aacute; transmitida, a corre&ccedil;&atilde;o &eacute; retificadora.',
    'misto')

add('INC-APU-02', u'Ordem do art. 53 n&atilde;o respeitada', 'ciclo',
    u'A ordem &eacute; saldo vencido, d&eacute;bitos do per&iacute;odo, saldo credor. Fora dela, '
    u'o saldo fecha certo e a composi&ccedil;&atilde;o fica errada.',
    'RN-APU-02, art. 53',
    u'Auditoria da sequ&ecirc;ncia de consumo no motor de apura&ccedil;&atilde;o.',
    'alta',
    u'Reexecutar o motor. O efeito pr&aacute;tico aparece meses depois, quando o vencido '
    u'que deveria ter sido consumido primeiro prescreve.',
    'dentro')

add('INC-APU-03', u'Cr&eacute;dito reservado ainda compensando', 'ressarcimento',
    u'Cr&eacute;dito com inten&ccedil;&atilde;o registrada ou inclu&iacute;do em pedido sai do saldo compens&aacute;vel. '
    u'Compensar e ressarcir o mesmo valor &eacute; pedi-lo duas vezes.',
    'RN-APU-06, RN-RES-11, art. 39',
    u'Cruzamento das marcas de reserva com a base compens&aacute;vel.',
    'critica',
    u'Cancelar a inten&ccedil;&atilde;o ou refazer a compensa&ccedil;&atilde;o. O remanescente volta a '
    u'compensar automaticamente quando o pedido &eacute; parcial ou indeferido (RN-RES-09).',
    'dentro')

add('INC-APU-04', u'Cr&eacute;dito glosado dentro da apura&ccedil;&atilde;o', 'ciclo',
    u'Cr&eacute;dito glosado fica fora da apura&ccedil;&atilde;o enquanto a glosa n&atilde;o for revertida.',
    'RN-APU-07, RN-CRE-02',
    u'Cruzamento do status de glosa com a base compensada.',
    'critica',
    u'Retirar da apura&ccedil;&atilde;o e reprocessar. A revers&atilde;o da glosa recoloca o valor; '
    u'antecip&aacute;-la n&atilde;o.',
    'dentro')

add('INC-APU-05', u'Saldo a recolher coberto por cr&eacute;dito futuro', 'ciclo',
    u'O saldo do per&iacute;odo n&atilde;o espera cr&eacute;dito futuro. Compensar com o que ainda '
    u'vai nascer produz recolhimento a menor.',
    'RN-APU-08, art. 53',
    u'Confronto entre a data de apropria&ccedil;&atilde;o e o fechamento do per&iacute;odo.',
    'critica',
    u'Recolher a diferen&ccedil;a com acr&eacute;scimos e refazer a apura&ccedil;&atilde;o.',
    'misto')

add('INC-APU-06', u'IBS e CBS somados no mesmo saldo', 'ciclo',
    u'Os dois tributos s&atilde;o apurados separadamente e nenhuma ocorr&ecirc;ncia soma os dois.',
    'RN-APU-03, RN-INC-01, RN-RES-01',
    u'Auditoria de agrega&ccedil;&atilde;o por tributo.',
    'critica',
    u'Defeito de engenharia, n&atilde;o de dado. A ocorr&ecirc;ncia existe para barrar regress&atilde;o: '
    u'&eacute; a regra que mais se quebra em refatora&ccedil;&atilde;o.',
    'dentro')

# ---- PAG -------------------------------------------------------------------
add('INC-PAG-01', u'Split de IBS n&atilde;o executado', 'financeiro',
    u'O documento previa reten&ccedil;&atilde;o na liquida&ccedil;&atilde;o e o valor de IBS n&atilde;o foi segregado '
    u'pelo prestador de servi&ccedil;o de pagamento.',
    'RN-CONC-02, art. 31',
    u'Confronto CFIN por aus&ecirc;ncia de reten&ccedil;&atilde;o.',
    'critica',
    u'Cobrar o PSP. Se a liquida&ccedil;&atilde;o j&aacute; ocorreu sem reten&ccedil;&atilde;o, o d&eacute;bito segue com o '
    u'fornecedor &mdash; o PSP n&atilde;o &eacute; respons&aacute;vel tribut&aacute;rio (Decreto 12.955/2026, art. 31, V-b).',
    'fora', 'vivo', 'cfin_ibs_split')

add('INC-PAG-02', u'Split de CBS n&atilde;o executado', 'financeiro',
    u'Mesma falha na parcela federal.',
    'RN-CONC-02, art. 31',
    u'Confronto CFIN por aus&ecirc;ncia de reten&ccedil;&atilde;o.',
    'critica',
    u'Id&ecirc;ntico ao IBS. Falhar nos dois na mesma liquida&ccedil;&atilde;o aponta configura&ccedil;&atilde;o '
    u'do meio de pagamento, n&atilde;o falha pontual.',
    'fora', 'vivo', 'cfin_cbs_split')

add('INC-PAG-03', u'Comprovante de IBS divergente', 'financeiro',
    u'O valor recolhido n&atilde;o corresponde ao devido no registro. Desde a v3.8 do PRD de '
    u'Concilia&ccedil;&atilde;o: no RAD, o principal do comprovante difere do que o Comit&ecirc; Gestor apropriou.',
    'RN-CONC-02, RN-CONC-05, RN-CONC-07',
    u'Confronto CFIN por valor. Na v3.8, s&oacute; o principal, sem toler&acirc;ncia; multa e juros ficam fora. '
    u'No Live do tax-rs, desde 26/11/2026 (PR #54): principal do comprovante RAD &times; acumulado apropriado pelo ente.',
    'critica',
    u'Recolher a diferen&ccedil;a quando a menor; pedir restitui&ccedil;&atilde;o quando a maior. '
    u'Na v3.8 n&atilde;o h&aacute; comprovante complementar: um por DF e tributo. '
    u'A menor trava a apropria&ccedil;&atilde;o pelo art. 47.',
    'misto', 'vivo', 'cfin_ibs_valor')

add('INC-PAG-04', u'Comprovante de CBS divergente', 'financeiro',
    u'Mesma falha na parcela federal.',
    'RN-CONC-02, RN-CONC-07',
    u'Confronto CFIN por valor. Na v3.8, o principal do comprovante contra o que a Receita Federal apropriou. No Live do tax-rs, desde 26/11/2026 (PR #54).',
    'critica',
    u'Mesmo caminho do IBS, com recolhimento complementar pelo c&oacute;digo de receita 5952.',
    'misto', 'vivo', 'cfin_cbs_valor')

add('INC-PAG-05', u'Guia RAD vencida sem pagamento', 'financeiro',
    u'A guia vence no &uacute;ltimo dia do m&ecirc;s seguinte ao do registro, o mesmo prazo da apropria&ccedil;&atilde;o '
    u'(D-PAG-03), e passou dessa data sem pagamento. A reserva do valor continua (RN-PAG-19).',
    'RN-PAG-09, RN-CRE-04, RN-PAG-19',
    u'R&eacute;gua de vencimento sobre as guias geradas.',
    'critica',
    u'Cancelar a guia (Pagamentos F-15) e emitir outra com multa e juros. O adquirente que assumiu o recolhimento '
    u'assume tamb&eacute;m os acr&eacute;scimos do atraso que ele pr&oacute;prio causou.',
    'dentro')

add('INC-PAG-06', u'Guia gerada em duplicidade', 'financeiro',
    u'O mesmo registro entrou em dois lotes e saiu em duas guias. Produz cobran&ccedil;a '
    u'em duplicidade.',
    'RN-EXR-02, RN-EXR-03, RN-EXR-05, RN-EXR-18',
    u'Unicidade de guia por registro fiscal, pela pol&iacute;tica dona do RF (RN-EXR-18).',
    'critica',
    u'Cancelar a segunda guia antes do vencimento. Depois de paga, o caminho &eacute; '
    u'a restitui&ccedil;&atilde;o junto ao &oacute;rg&atilde;o &mdash; a&ccedil;&atilde;o fora do produto.',
    'misto')

add('INC-PAG-07', u'C&oacute;digo de receita incorreto', 'financeiro',
    u'IBS recolhe em 6912 e CBS em 5952. N&atilde;o h&aacute; terceiro caso.',
    'RN-PAG-10',
    u'Confronto do c&oacute;digo com o tributo do registro.',
    'critica',
    u'Recolhimento em c&oacute;digo errado n&atilde;o extingue o d&eacute;bito certo. &Eacute; preciso '
    u'recolher no c&oacute;digo correto e pedir restitui&ccedil;&atilde;o do primeiro.',
    'fora')

add('INC-PAG-08', u'Recebedor incorreto na guia', 'financeiro',
    u'IBS recebe o Comit&ecirc; Gestor; CBS recebe a Receita Federal. S&atilde;o CNPJs distintos '
    u'no comprovante.',
    'RN-PAG-11',
    u'Confronto do recebedor com o tributo do registro.',
    'critica',
    u'Mesmo tratamento do c&oacute;digo de receita: recolher de novo no destino certo '
    u'e pedir restitui&ccedil;&atilde;o.',
    'fora')

add('INC-PAG-09', u'Comprovante sem guia correspondente', 'financeiro',
    u'O ERP enviou comprovante de um recolhimento que a plataforma n&atilde;o gerou.',
    'RN-INT-12',
    u'Confronto do comprovante recebido contra a base de guias.',
    'media',
    u'Vincular manualmente quando o recolhimento for leg&iacute;timo. '
    u'Comprovante rejeitado nunca &eacute; descartado em sil&ecirc;ncio (RN-INT-12).',
    'dentro')

add('INC-PAG-10', u'Recolhimento em duplicidade &mdash; fornecedor e adquirente', 'financeiro',
    u'O fornecedor recolheu e o adquirente tamb&eacute;m emitiu a guia. &Eacute; o risco que o '
    u'aviso do portal existe para evitar.',
    'RN-POR-05, RN-PAG-16, art. 36 &sect; 3&ordm;, II',
    u'Confronto entre comprovante do fornecedor e guia do adquirente no mesmo registro.',
    'critica',
    u'Um dos dois pede restitui&ccedil;&atilde;o. O contorno real &eacute; preventivo: o fornecedor recebe um e-mail '
    u'quando o comprovante do pagamento da guia &eacute; registrado (RN-PAG-16). No Live do tax-rs o aviso s&oacute; '
    u'&eacute; registrado, sem envio (LAC-PAG-04).',
    'fora')

add('INC-PAG-11', u'Registro RAD sem guia e sem comprovante', 'financeiro',
    u'Registro de m&eacute;todo RAD que atravessou o per&iacute;odo sem guia gerada. '
    u'N&atilde;o se confunde com recolhimento assumido, que aguarda guia (RN-CRE-21).',
    'RN-PAG-08, RN-CRE-21',
    u'Bucketing de pagamentos: pendente que n&atilde;o virou guia.',
    'alta',
    u'Gerar a guia. Se o registro estava retido por marca de risco, resolver a marca '
    u'devolve o registro ao lote (RN-EXR-09).',
    'dentro')

add('INC-PAG-12', u'Apropria&ccedil;&atilde;o RAD do IBS sem comprovante', 'financeiro',
    u'O Comit&ecirc; Gestor apropriou o cr&eacute;dito de um DF RAD e o comprovante do cliente n&atilde;o '
    u'chegou &agrave; plataforma em D+2 &uacute;teis, contados da data da apropria&ccedil;&atilde;o.',
    'RN-CONC-02, RN-CONC-05',
    u'Registro com apropria&ccedil;&atilde;o RAD, sem comprovante no tributo, passado o D+2 &uacute;til. '
    u'Quando o comprovante chega, segue a RN-INC-13. No Live do tax-rs desde 26/11/2026 (PR #54). Com dados reais, o prazo s&oacute; corre quando existe a entrada do comprovante pelo cliente.',
    'alta',
    u'Lan&ccedil;ar o comprovante do pagamento na plataforma. Sem ele, a CFIN n&atilde;o fica positiva '
    u'e o cr&eacute;dito n&atilde;o &eacute; apropri&aacute;vel na plataforma.',
    'dentro', 'live', 'cfin_ibs_sem_comprovante')

add('INC-PAG-13', u'Apropria&ccedil;&atilde;o RAD da CBS sem comprovante', 'financeiro',
    u'Mesma falha na parcela federal: a Receita Federal apropriou e o comprovante n&atilde;o chegou em D+2 &uacute;teis.',
    'RN-CONC-02, RN-CONC-05',
    u'Registro com apropria&ccedil;&atilde;o RAD, sem comprovante no tributo, passado o D+2 &uacute;til. No Live do tax-rs desde 26/11/2026 (PR #54). Com dados reais, o prazo s&oacute; corre quando existe a entrada do comprovante pelo cliente.',
    'alta',
    u'Id&ecirc;ntico ao IBS.',
    'dentro', 'live', 'cfin_cbs_sem_comprovante')

add('INC-PAG-14', u'Comprovante de IBS sem apropria&ccedil;&atilde;o', 'financeiro',
    u'O comprovante chegou e o Comit&ecirc; Gestor n&atilde;o apropriou no RAD em D+3 &uacute;teis, contados da '
    u'entrada do comprovante. &Eacute; o sinal de pagamento em duplicidade (o fornecedor ou o split j&aacute; '
    u'recolheu), de DF cancelado ou de cr&eacute;dito glosado.',
    'RN-CONC-02, RN-CONC-05, art. 36 &sect; 3&ordm;, II',
    u'Comprovante no tributo sem apropria&ccedil;&atilde;o RAD do ente, passado o D+3 &uacute;til. '
    u'Quando a apropria&ccedil;&atilde;o RAD chega, segue a RN-INC-13. No Live do tax-rs desde 26/11/2026 (PR #54). Com dados reais, o prazo s&oacute; corre quando existe a entrada do comprovante pelo cliente.',
    'critica',
    u'Conferir com o Comit&ecirc; Gestor se o pagamento foi reconhecido. Se outro m&eacute;todo j&aacute; '
    u'recolheu, ou o DF foi cancelado, pedir restitui&ccedil;&atilde;o &mdash; a&ccedil;&atilde;o fora do produto.',
    'misto', 'live', 'cfin_ibs_sem_apropriacao')

add('INC-PAG-15', u'Comprovante de CBS sem apropria&ccedil;&atilde;o', 'financeiro',
    u'Mesma falha na parcela federal: a Receita Federal n&atilde;o apropriou no RAD em D+3 &uacute;teis.',
    'RN-CONC-02, RN-CONC-05, art. 36 &sect; 3&ordm;, II',
    u'Comprovante no tributo sem apropria&ccedil;&atilde;o RAD do ente, passado o D+3 &uacute;til. No Live do tax-rs desde 26/11/2026 (PR #54). Com dados reais, o prazo s&oacute; corre quando existe a entrada do comprovante pelo cliente.',
    'critica',
    u'Id&ecirc;ntico ao IBS, com a restitui&ccedil;&atilde;o pedida &agrave; Receita Federal.',
    'misto', 'live', 'cfin_cbs_sem_apropriacao')

add('INC-PAG-16', u'Reconhecido diferente do pago', 'financeiro',
    u'O &oacute;rg&atilde;o reconheceu, para o tributo, um valor diferente do que o comprovante pago diz: a Receita '
    u'Federal na CBS, o Comit&ecirc; Gestor no IBS. O cr&eacute;dito s&oacute; vale na medida do d&eacute;bito extinto.',
    'RN-CRE-27, RN-CONC-02, art. 47',
    u'Confronto, por tributo, do valor reconhecido pelo &oacute;rg&atilde;o com o comprovante. No app desde o lote 2 da '
    u'parcialidade; o Live do tax-rs tamb&eacute;m detecta.',
    'critica',
    u'Conferir o comprovante e a leitura do &oacute;rg&atilde;o. Pago a menor: recolher a diferen&ccedil;a. Reconhecido a '
    u'menor: contestar com o &oacute;rg&atilde;o, a&ccedil;&atilde;o fora do produto.',
    'misto', 'vivo', 'reconhecido_diferente_pago')

add('INC-PAG-17', u'Pagamento acima do d&eacute;bito a recuperar do fornecedor', 'financeiro',
    u'O adquirente recolheu, por RAD, mais do que o valor do RF, e o excedente virou valor a recuperar do '
    u'fornecedor (RN-PAG-20). A ocorr&ecirc;ncia abre quando esse valor a recuperar vence sem ser recuperado.',
    'RN-PAG-20, art. 36 &sect; 3&ordm;',
    u'Valor a recuperar do fornecedor vencido (Pagamentos F-16). No Live do tax-rs; o app ainda n&atilde;o tem a '
    u'lista A recuperar.',
    'alta',
    u'Cobrar o fornecedor ou compensar em pagamento futuro a ele; a cobran&ccedil;a acontece fora do produto.',
    'misto', 'live', 'pagamento_acima_debito')

# ---- EXR -------------------------------------------------------------------
add('INC-EXR-01', u'Registro retido por marca de risco', 'financeiro',
    u'A nota foi separada do lote por uma marca de risco e est&aacute; fora da gera&ccedil;&atilde;o '
    u'autom&aacute;tica at&eacute; a causa ser resolvida.',
    'RN-EXR-09',
    u'Fila de retidos da pol&iacute;tica, com o motivo.',
    'alta',
    u'Resolver a marca de origem. O registro volta ao pool sozinho &mdash; '
    u'descart&aacute;-lo esconderia cr&eacute;dito em risco.',
    'dentro')

add('INC-EXR-02', u'Sobreposi&ccedil;&atilde;o entre pol&iacute;ticas de modelos diferentes', 'financeiro',
    u'Uma pol&iacute;tica por CNPJ e outra por faixa de valor alcan&ccedil;am o mesmo registro. A preced&ecirc;ncia '
    u'(contrato, faixa de valor, CNPJ; no empate, a mais antiga) d&aacute; o RF a uma s&oacute;, e a guia n&atilde;o '
    u'duplica; o risco &eacute; a pol&iacute;tica dona ser a errada.',
    'RN-EXR-06, RN-EXR-07, RN-EXR-18',
    u'Medi&ccedil;&atilde;o de interse&ccedil;&atilde;o sobre os registros do per&iacute;odo.',
    'media',
    u'Ajustar o escopo de uma das duas. A listagem nomeia o par &mdash; '
    u'a decis&atilde;o de qual ajustar &eacute; do time fiscal.',
    'dentro')

add('INC-EXR-03', u'Pol&iacute;tica ativa sem conex&atilde;o de destino', 'integracao',
    u'A pol&iacute;tica gera a guia e a mant&eacute;m na plataforma. A gera&ccedil;&atilde;o tem valor; '
    u'o que n&atilde;o se pode &eacute; fingir que entregou.',
    'RN-EXR-12',
    u'Aus&ecirc;ncia de conex&atilde;o <code>rad_erp</code> vinculada &agrave; pol&iacute;tica ativa.',
    'media',
    u'Vincular a conex&atilde;o ou baixar as guias manualmente. '
    u'O risco &eacute; o ERP n&atilde;o saber que a guia existe. No Live do tax-rs s&oacute; h&aacute; o modo '
    u'&ldquo;somente plataforma&rdquo; (LAC-EXR-01 da Execu&ccedil;&atilde;o RAD).',
    'dentro')

add('INC-EXR-04', u'Pol&iacute;tica apontando para conex&atilde;o desativada', 'integracao',
    u'A conex&atilde;o foi desativada e a pol&iacute;tica continua ativa. A entrega das guias '
    u'daquelas pol&iacute;ticas est&aacute; interrompida.',
    'RN-INT-10, RN-EXR-11',
    u'Confronto entre o estado da conex&atilde;o e as pol&iacute;ticas que a usam.',
    'alta',
    u'Reativar a conex&atilde;o ou repontar a pol&iacute;tica. A desativa&ccedil;&atilde;o pede confirma&ccedil;&atilde;o '
    u'nomeando o impacto &mdash; a ocorr&ecirc;ncia cobre quem confirmou e n&atilde;o voltou.',
    'dentro')

# ---- RES -------------------------------------------------------------------
add('INC-RES-01', u'Inten&ccedil;&atilde;o registrada sem pedido no prazo', 'ressarcimento',
    u'A inten&ccedil;&atilde;o trava o cr&eacute;dito em M+1 e o pedido n&atilde;o foi protocolado at&eacute; o '
    u'&uacute;ltimo dia &uacute;til do m&ecirc;s seguinte.',
    'RN-RES-03, RN-RES-04',
    u'R&eacute;gua de prazo sobre as inten&ccedil;&otilde;es abertas.',
    'alta',
    u'Protocolar o pedido ou cancelar a inten&ccedil;&atilde;o. Inten&ccedil;&atilde;o vencida devolve '
    u'o remanescente &agrave; compensa&ccedil;&atilde;o (RN-RES-09) &mdash; mas s&oacute; depois de vencer.',
    'dentro', 'vivo', 'res_intencao_sem_pedido')

add('INC-RES-02', u'Saldo do pedido divergente do saldo credor', 'ressarcimento',
    u'O valor pedido n&atilde;o corresponde ao saldo apropriado, n&atilde;o utilizado e sem veda&ccedil;&atilde;o.',
    'RN-RES-02, RN-RES-11',
    u'Confronto do valor bloqueado com a base ressarc&iacute;vel.',
    'alta',
    u'Retificar o pedido antes da decis&atilde;o. Depois dela, a diferen&ccedil;a vira '
    u'indeferimento parcial.',
    'misto', 'vivo', 'res_saldo_divergente')

add('INC-RES-03', u'Pedido indeferido', 'ressarcimento',
    u'O &oacute;rg&atilde;o recusou o ressarcimento, total ou parcialmente.',
    'RN-RES-09',
    u'Retorno da decis&atilde;o.',
    'alta',
    u'O remanescente volta a compensar automaticamente. A contesta&ccedil;&atilde;o do '
    u'indeferimento &eacute; processo administrativo, fora do produto.',
    'fora', 'vivo', 'res_pedido_indeferido')

add('INC-RES-04', u'Pagamento do ressarcimento divergente', 'ressarcimento',
    u'O valor recebido n&atilde;o bate com o deferido, ou chegou sem a corre&ccedil;&atilde;o devida.',
    'RN-RES-07',
    u'Confronto do cr&eacute;dito em conta com o valor deferido mais corre&ccedil;&atilde;o.',
    'alta',
    u'Conferir a Selic aplicada a partir do segundo m&ecirc;s mais 1%. '
    u'Diferen&ccedil;a de corre&ccedil;&atilde;o &eacute; pedido administrativo, n&atilde;o ajuste interno.',
    'misto', 'vivo', 'res_pagamento_divergente')

add('INC-RES-05', u'Impedimento do art. 486 no IBS', 'ressarcimento',
    u'O contribuinte incorre em um dos impedimentos que barram o ressarcimento do IBS.',
    'RN-RES-08, art. 486',
    u'Alerta na abertura do pedido de IBS.',
    'alta',
    u'Regularizar o impedimento antes de pedir. Pedir com impedimento ativo '
    u'consome o prazo sem chance de deferimento.',
    'fora', 'vivo', 'res_impedimento_ibs')

add('INC-RES-06', u'Prazo de an&aacute;lise vencido sem manifesta&ccedil;&atilde;o', 'ressarcimento',
    u'Passaram 30, 60 ou 180 dias conforme o caso e o &oacute;rg&atilde;o n&atilde;o se manifestou. '
    u'Sem manifesta&ccedil;&atilde;o, o pagamento &eacute; devido em 15 dias.',
    'RN-RES-05, RN-RES-06',
    u'R&eacute;gua de prazo sobre os pedidos protocolados.',
    'alta',
    u'Cobrar o pagamento pelos 15 dias. Fiscaliza&ccedil;&atilde;o suspende o prazo por at&eacute; '
    u'360 dias &mdash; a ocorr&ecirc;ncia precisa distinguir sil&ecirc;ncio de suspens&atilde;o.',
    'fora')

add('INC-RES-07', u'Cr&eacute;dito ressarcido abatendo d&eacute;bito na apura&ccedil;&atilde;o', 'ressarcimento',
    u'Ressarcimento n&atilde;o &eacute; compensa&ccedil;&atilde;o: o valor recebido em dinheiro n&atilde;o abate '
    u'd&eacute;bito.',
    'RN-RES-12',
    u'Cruzamento dos pedidos pagos com a base compensada.',
    'critica',
    u'Refazer a apura&ccedil;&atilde;o. &Eacute; a mesma falha do INC-APU-03 no outro extremo do '
    u'ciclo &mdash; o valor foi aproveitado duas vezes.',
    'dentro')

# ---- INT -------------------------------------------------------------------
add('INC-INT-01', u'Falha de entrega ao ERP ap&oacute;s esgotada a retentativa', 'integracao',
    u'O evento n&atilde;o chegou ao sistema do cliente e a pol&iacute;tica de retentativa terminou. '
    u'Antes disso n&atilde;o vira ocorr&ecirc;ncia.',
    'RN-INC-08, RN-INT-11',
    u'Fim da fila de retentativa sem <code>200 OK</code>.',
    'alta',
    u'Time t&eacute;cnico, do lado do cliente ou do SplitHub. Prazo sugerido de 1 dia &uacute;til &mdash; '
    u'&eacute; a fam&iacute;lia com o menor prazo do cat&aacute;logo.',
    'misto', 'vivo', 'integracao_erp')

add('INC-INT-02', u'Credencial rotacionada com janela vencida', 'integracao',
    u'A rota&ccedil;&atilde;o mant&eacute;m o segredo anterior aceito por 24 horas. Passada a janela, '
    u'o ERP que n&atilde;o trocou para de autenticar. No tax-rs, a janela de 24 horas vale s&oacute; para o segredo '
    u'do webhook; o segredo da credencial n&atilde;o roda, s&oacute; se revoga e se emite outro, e a rota&ccedil;&atilde;o '
    u'fica a cargo do tax-rs (D-AT-cad-11; Integra&ccedil;&otilde;es 2.4, DEF-03).',
    'RN-INT-03',
    u'Erros de autentica&ccedil;&atilde;o concentrados ap&oacute;s uma rota&ccedil;&atilde;o.',
    'alta',
    u'Atualizar o segredo no ERP. O segredo n&atilde;o &eacute; recuper&aacute;vel (RN-INT-02): '
    u'perdido o valor, a sa&iacute;da &eacute; nova rota&ccedil;&atilde;o. Revogar vale para os tokens novos; o '
    u'j&aacute; emitido dura at&eacute; expirar (RN-INT-14).',
    'misto')

add('INC-INT-03', u'Chamada fora do escopo declarado', 'integracao',
    u'O ERP chama um endpoint que a conex&atilde;o n&atilde;o autoriza e recebe <code>403</code>.',
    'RN-INT-05',
    u'Concentra&ccedil;&atilde;o de <code>403</code> na mesma conex&atilde;o.',
    'media',
    u'Ampliar o escopo da conex&atilde;o, se leg&iacute;timo, ou corrigir o ERP. '
    u'Escopo s&oacute; vale se for aplicado &mdash; ampliar por conveni&ecirc;ncia anula a prote&ccedil;&atilde;o.',
    'misto')

add('INC-INT-04', u'Credencial de sandbox em uso produtivo', 'integracao',
    u'Credencial marcada como de sandbox chamando o ambiente de produ&ccedil;&atilde;o, ou o inverso.',
    'RN-INT-04',
    u'Confronto da marca de ambiente da credencial com o ambiente de origem. O formato da marca n&atilde;o &eacute; '
    u'prescrito (D-AT-cad-11). No tax-rs a credencial ainda n&atilde;o carrega a marca, ent&atilde;o a detec&ccedil;&atilde;o '
    u's&oacute; existe depois da corre&ccedil;&atilde;o (Integra&ccedil;&otilde;es 2.4, DEF-03).',
    'critica',
    u'Trocar a credencial imediatamente. A marca &eacute; a &uacute;ltima defesa contra usar '
    u'a chave errada &mdash; se ele foi acionado, tudo antes falhou.',
    'misto')

add('INC-INT-05', u'Conex&atilde;o sem tr&aacute;fego', 'integracao',
    u'Aus&ecirc;ncia de tr&aacute;fego n&atilde;o &eacute; estado de falha: integra&ccedil;&atilde;o ociosa e morta '
    u'chegam id&ecirc;nticas ao painel.',
    'RN-INT-08',
    u'Janela sem chamadas em conex&atilde;o ativa.',
    'baixa',
    u'Sondar a conex&atilde;o, quando o tipo permitir (RN-INT-07). '
    u'A ocorr&ecirc;ncia &eacute; um convite a conferir, n&atilde;o um diagn&oacute;stico.',
    'dentro')

add('INC-INT-06', u'Comprovante rejeitado na entrada', 'integracao',
    u'O ERP enviou comprovante que a valida&ccedil;&atilde;o recusou. O ERP acharia que pagou '
    u'e o SplitHub n&atilde;o teria registro.',
    'RN-INT-12',
    u'Recusa na rota de comprovantes.',
    'alta',
    u'Corrigir e reenviar. O comprovante rejeitado fica vis&iacute;vel com o motivo &mdash; '
    u'nunca &eacute; descartado em sil&ecirc;ncio.',
    'misto')

# ---- AUT -------------------------------------------------------------------
add('INC-AUT-01', u'R&eacute;gua disparando sobre registro j&aacute; resolvido', 'integracao',
    u'A condi&ccedil;&atilde;o da etapa deveria filtrar o disparo; a cobran&ccedil;a saiu para quem '
    u'j&aacute; pagou. O texto sai em nome da organiza&ccedil;&atilde;o e chega a terceiro.',
    'RN-AUT-06, RN-AUT-08',
    u'Confronto do envio com o estado do registro no momento do disparo.',
    'alta',
    u'Corrigir a condi&ccedil;&atilde;o da etapa. O dano &eacute; reputacional e imediato &mdash; '
    u'n&atilde;o h&aacute; como recolher a mensagem enviada.',
    'dentro')

add('INC-AUT-02', u'Teto de envios excedido', 'integracao',
    u'O teto vale por registro, n&atilde;o por fornecedor. Estourar significa mesma '
    u'cobran&ccedil;a repetida al&eacute;m do configurado.',
    'RN-AUT-05',
    u'Contagem de envios por registro contra <code>maxEnvios</code>.',
    'media',
    u'Revisar a r&eacute;gua. O teto existe para n&atilde;o transformar cobran&ccedil;a em ass&eacute;dio.',
    'dentro')

add('INC-AUT-03', u'R&eacute;gua pr&eacute;-vencimento sem escalada', 'integracao',
    u'A &uacute;ltima etapa da r&eacute;gua pr&eacute; deve escalar para a p&oacute;s. Sem isso, '
    u'o registro vence e ningu&eacute;m &eacute; avisado.',
    'RN-AUT-03, RN-AUT-04',
    u'Auditoria da configura&ccedil;&atilde;o da r&eacute;gua.',
    'media',
    u'Ligar a escalada. &Eacute; falha de configura&ccedil;&atilde;o que s&oacute; aparece no dia do vencimento.',
    'dentro')

add('INC-AUT-04', u'Par&acirc;metro alterado sem justificativa na trilha', 'integracao',
    u'Altera&ccedil;&atilde;o de par&acirc;metro de r&eacute;gua exige justificativa. A regra est&aacute; declarada '
    u'e n&atilde;o &eacute; aplicada pelo produto hoje.',
    'RN-AUT-07',
    u'Trilha de auditoria com justificativa vazia.',
    'baixa',
    u'Registrar a justificativa retroativamente. A aus&ecirc;ncia n&atilde;o afeta apura&ccedil;&atilde;o &mdash; '
    u'afeta a defesa numa auditoria.',
    'dentro')

# ---- POR -------------------------------------------------------------------
add('INC-POR-01', u'Documento vis&iacute;vel a acesso sem v&iacute;nculo', 'cadastro',
    u'Um acesso enxergou documento de CNPJ a que n&atilde;o est&aacute; vinculado. '
    u'A filtragem &eacute; do servidor, nunca da tela.',
    'RN-POR-01, RN-POR-06',
    u'Auditoria de leitura contra os v&iacute;nculos do acesso.',
    'critica',
    u'Incidente de isolamento: revogar o acesso, apurar o alcance e notificar. '
    u'N&atilde;o &eacute; ocorr&ecirc;ncia fiscal &mdash; escala para seguran&ccedil;a, n&atilde;o para o fiscal.',
    'dentro')

add('INC-POR-02', u'Comprovante enviado por acesso revogado', 'cadastro',
    u'O acesso foi revogado e um envio chegou depois. O acesso revogado n&atilde;o '
    u'&eacute; apagado, para preservar a autoria dos envios anteriores.',
    'RN-FORN-10, RN-POR-03',
    u'Confronto da data do envio com a data da revoga&ccedil;&atilde;o.',
    'alta',
    u'Conferir a validade do comprovante antes de aceitar. A revoga&ccedil;&atilde;o &eacute; ato do '
    u'adquirente; envio posterior indica sess&atilde;o que sobreviveu &agrave; revoga&ccedil;&atilde;o.',
    'dentro')

# ---------------------------------------------------------------- render ----


def chip(txt, cor):
    return (u'<span class="tag" style="background:color-mix(in srgb, var(%s) 12%%, transparent);'
            u'color:var(%s)">%s</span>' % (cor, cor, txt))


def linha(e):
    fl, fnome, fcor, _, _ = FAMILIAS[e['fam']]
    ct, ccor = CRIT[e['crit']]
    ot, ocor = ONDE[e['onde']]
    if e['estado'] == 'vivo':
        est = u'<span class="tag ok">no produto</span>'
    elif e['estado'] == 'live':
        est = (u'<span class="tag live">no Live do tax-rs</span>'
               + (u'<div class="cel-reg">live &middot; desligado</div>' if e['desligado'] else ''))
    else:
        est = u'<span class="tag pend">proposta</span>'
    ch = (u'<br><code>%s</code>' % e['chave']) if e['chave'] else ''
    return (u'''      <tr id="%(cod)s">
        <td class="mono"><strong>%(cod)s</strong>%(ch)s</td>
        <td><strong>%(titulo)s</strong><div class="cel-sub">%(gatilho)s</div>
            <div class="cel-reg">%(regra)s</div></td>
        <td>%(fam)s</td>
        <td>%(crit)s</td>
        <td>%(deteccao)s</td>
        <td>%(contorno)s<div class="cel-onde">%(onde)s</div></td>
        <td>%(est)s</td>
      </tr>
''' % dict(cod=e['cod'], ch=ch, titulo=e['titulo'], gatilho=e['gatilho'],
           regra=e['regra'], fam=chip(u'%s &middot; %s' % (fl, fnome), fcor),
           crit=chip(ct, ccor), deteccao=e['deteccao'], contorno=e['contorno'],
           onde=chip(ot, ocor), est=est))


def bloco(mod):
    ch, titulo, prd, abertura = mod
    itens = [e for e in C if e['cod'].split('-')[1] == ch]
    if not itens:
        return ''
    vivos = sum(1 for e in itens if e['estado'] == 'vivo')
    lives = sum(1 for e in itens if e['estado'] == 'live')
    o = [u'<h3 id="m-%s">%s</h3>' % (ch.lower(), titulo)]
    o.append(u'<p>%s</p>' % abertura)
    o.append(u'<p class="cel-reg">%d ocorr&ecirc;ncias &middot; %d no produto hoje &middot; '
             u'%s%d propostas &middot; <a href="%s">PRD do m&oacute;dulo</a></p>'
             % (len(itens), vivos,
                (u'%d s&oacute; no Live do tax-rs &middot; ' % lives) if lives else '',
                len(itens) - vivos - lives, prd))
    o.append(u'<div class="table-wrap"><table class="tbl-cat"><thead><tr>'
             u'<th>C&oacute;digo</th><th>Ocorr&ecirc;ncia e gatilho</th><th>Fam&iacute;lia</th>'
             u'<th>Criticidade</th><th>Como o produto percebe</th>'
             u'<th>Contorno sugerido</th><th>Estado</th>'
             u'</tr></thead><tbody>')
    o.extend(linha(e) for e in itens)
    o.append(u'</tbody></table></div>')
    return '\n'.join(o)


def placar():
    tot = len(C)
    vivos = sum(1 for e in C if e['estado'] == 'vivo')
    por_crit = {}
    por_onde = {}
    por_fam = {}
    for e in C:
        por_crit[e['crit']] = por_crit.get(e['crit'], 0) + 1
        por_onde[e['onde']] = por_onde.get(e['onde'], 0) + 1
        por_fam[e['fam']] = por_fam.get(e['fam'], 0) + 1
    return tot, vivos, por_crit, por_onde, por_fam


TOT, VIVOS, POR_CRIT, POR_ONDE, POR_FAM = placar()
LIVE = sum(1 for e in C if e['estado'] == 'live')
LIVE_DESL = sum(1 for e in C if e['estado'] == 'live' and e['desligado'])
PROP = TOT - VIVOS - LIVE

CSS = u'''
:root {
  --bg: #F7F8FA; --sur: #FFFFFF; --sur2: #F0F2F6; --sur3: #E8EBF2; --brd: #DDE1EA;
  --txt1: #131720; --txt2: #4A5568; --txt3: #8A92A3;
  --teal: #0E9E8E; --teal-d: rgba(14,158,142,.1);
  --blue: #1D5FCC; --blue-d: rgba(29,95,204,.08);
  --red: #D63A49; --red-d: rgba(214,58,73,.08);
  --amber: #B97A10; --amber-d: rgba(185,122,16,.08);
  --green: #1A7940; --green-d: rgba(26,121,64,.08);
  --purple: #6B3FA0; --purple-d: rgba(107,63,160,.08);
  --gray: #6B7280; --gray-d: rgba(107,114,128,.08);
  --mono: #EDF0F5;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0D1117; --sur: #161C25; --sur2: #1E2533; --sur3: #232C3D; --brd: #262E3F;
    --txt1: #E4E8EF; --txt2: #8A99B4; --txt3: #4F5B73;
    --teal: #1FBAAA; --teal-d: rgba(31,186,170,.12);
    --blue: #4D9FFF; --blue-d: rgba(77,159,255,.1);
    --red: #F04B5C; --red-d: rgba(240,75,92,.1);
    --amber: #F59E0B; --amber-d: rgba(245,158,11,.1);
    --green: #22C55E; --green-d: rgba(34,197,94,.1);
    --purple: #A78BFA; --purple-d: rgba(167,139,250,.1);
    --gray: #9CA3AF; --gray-d: rgba(156,163,175,.1);
    --mono: #1A2030;
  }
}
:root[data-theme="dark"] {
  --bg: #0D1117; --sur: #161C25; --sur2: #1E2533; --sur3: #232C3D; --brd: #262E3F;
  --txt1: #E4E8EF; --txt2: #8A99B4; --txt3: #4F5B73;
  --teal: #1FBAAA; --teal-d: rgba(31,186,170,.12);
  --blue: #4D9FFF; --blue-d: rgba(77,159,255,.1);
  --red: #F04B5C; --red-d: rgba(240,75,92,.1);
  --amber: #F59E0B; --amber-d: rgba(245,158,11,.1);
  --green: #22C55E; --green-d: rgba(34,197,94,.1);
  --purple: #A78BFA; --purple-d: rgba(167,139,250,.1);
  --gray: #9CA3AF; --gray-d: rgba(156,163,175,.1);
  --mono: #1A2030;
}
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg); color: var(--txt1); font: 14px/1.65 'Inter', system-ui, sans-serif; padding: 40px 20px 80px; }
.doc { max-width: 1240px; margin: 0 auto; }
.back { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 600; color: var(--txt3); text-decoration: none; margin-bottom: 28px; }
.back:hover { color: var(--teal); }
.eyebrow { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .1em; color: var(--teal); margin-bottom: 10px; }
h1 { font-size: 29px; font-weight: 800; line-height: 1.16; margin-bottom: 8px; text-wrap: balance; }
.subtitle { font-size: 14.5px; color: var(--txt2); margin-bottom: 24px; max-width: 840px; }
.meta-bar { display: flex; flex-wrap: wrap; gap: 10px 18px; padding: 14px 18px; background: var(--sur); border: 1px solid var(--brd); border-radius: 8px; margin-bottom: 20px; align-items: center; }
.meta-pill { display: flex; align-items: center; gap: 5px; font-size: 11px; }
.meta-label { color: var(--txt3); font-weight: 500; }
.meta-val { color: var(--txt1); font-weight: 700; }

.toc { background: var(--sur); border: 1px solid var(--brd); border-radius: 8px; padding: 18px 22px; margin-bottom: 40px; }
.toc-title { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .07em; color: var(--txt3); margin-bottom: 12px; }
.toc-list { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 24px; list-style: none; }
@media (max-width: 620px) { .toc-list { grid-template-columns: 1fr; } }
.toc-list a { font-size: 12.5px; color: var(--txt2); text-decoration: none; display: flex; gap: 8px; }
.toc-list a:hover { color: var(--teal); }
.toc-num { color: var(--txt3); font-family: 'JetBrains Mono', monospace; font-size: 11px; flex-shrink: 0; }

.section { margin-bottom: 52px; scroll-margin-top: 20px; }
.sec-hdr { display: flex; align-items: center; gap: 10px; margin-bottom: 18px; padding-bottom: 10px; border-bottom: 2px solid var(--brd); }
.sec-num { font-size: 11px; font-weight: 700; color: var(--teal); background: var(--teal-d); border-radius: 4px; padding: 2px 7px; font-family: 'JetBrains Mono', monospace; }
.sec-title { font-size: 18px; font-weight: 700; color: var(--txt1); }
h3 { font-size: 15px; font-weight: 700; color: var(--txt1); margin: 34px 0 8px; scroll-margin-top: 20px; }
p { font-size: 13px; color: var(--txt2); margin-bottom: 10px; }
p strong { color: var(--txt1); }
a { color: var(--teal); }
ul.plain { list-style: none; display: flex; flex-direction: column; gap: 7px; margin: 10px 0; }
ul.plain li { font-size: 13px; color: var(--txt2); display: flex; align-items: baseline; gap: 8px; }
ul.plain li::before { content: "\\00B7"; color: var(--teal); font-weight: 900; flex-shrink: 0; }
ul.plain li strong { color: var(--txt1); }

.callout { border-radius: 8px; padding: 14px 18px; margin: 14px 0; border-left: 3px solid; }
.callout.warn { background: var(--amber-d); border-color: var(--amber); }
.callout.warn .ct { color: var(--amber); }
.callout.info { background: var(--blue-d); border-color: var(--blue); }
.callout.info .ct { color: var(--blue); }
.callout.ok { background: var(--green-d); border-color: var(--green); }
.callout.ok .ct { color: var(--green); }
.callout.red { background: var(--red-d); border-color: var(--red); }
.callout.red .ct { color: var(--red); }
.ct { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; margin-bottom: 5px; }
.callout p:last-child { margin-bottom: 0; }

.table-wrap { overflow-x: auto; -webkit-overflow-scrolling: touch; margin: 14px 0; border-radius: 8px; border: 1px solid var(--brd); }
table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
thead tr { background: var(--sur2); }
th { padding: 9px 13px; text-align: left; font-weight: 700; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--txt2); border-bottom: 1px solid var(--brd); white-space: nowrap; }
td { padding: 11px 13px; border-bottom: 1px solid var(--brd); color: var(--txt2); vertical-align: top; }
tbody tr:last-child td { border-bottom: none; }
tbody tr:hover { background: var(--sur2); }
tbody tr:target { background: var(--teal-d); }
td strong { color: var(--txt1); font-weight: 600; }
td code, th code, p code, li code { background: var(--mono); border-radius: 3px; padding: 1px 5px; font-family: 'JetBrains Mono', monospace; font-size: 11px; color: var(--blue); }
td.mono { font-family: 'JetBrains Mono', monospace; font-size: 11px; white-space: nowrap; }
.cel-sub { font-size: 12px; color: var(--txt2); margin-top: 4px; font-weight: 400; }
/* o catalogo tem sete colunas de texto: abaixo de ~1080px ele rola em vez de espremer */
.tbl-cat { min-width: 1080px; }
.tbl-cat th:nth-child(2), .tbl-cat td:nth-child(2) { min-width: 320px; }
.tbl-cat th:nth-child(5), .tbl-cat td:nth-child(5) { min-width: 170px; }
.tbl-cat th:nth-child(6), .tbl-cat td:nth-child(6) { min-width: 280px; }
.cel-reg { font-size: 11px; color: var(--txt3); margin-top: 5px; font-family: 'JetBrains Mono', monospace; }
.cel-onde { margin-top: 6px; }
.tag { display: inline-block; font-size: 10px; font-weight: 700; padding: 2px 8px; border-radius: 20px; white-space: nowrap; }
.tag.ok { background: var(--green-d); color: var(--green); }
.tag.pend { background: var(--amber-d); color: var(--amber); }
.tag.live { background: var(--blue-d); color: var(--blue); }

.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin: 16px 0; }
.kpi { background: var(--sur); border: 1px solid var(--brd); border-radius: 8px; padding: 14px 16px; }
.kpi-n { font-size: 26px; font-weight: 800; color: var(--txt1); font-variant-numeric: tabular-nums; line-height: 1.1; }
.kpi-l { font-size: 11px; color: var(--txt3); font-weight: 600; text-transform: uppercase; letter-spacing: .05em; margin-top: 4px; }
.kpi-d { font-size: 12px; color: var(--txt2); margin-top: 6px; }

.bar-row { display: grid; grid-template-columns: 170px 1fr 52px; gap: 12px; align-items: center; margin-bottom: 7px; font-size: 12px; }
.bar-lab { color: var(--txt2); font-weight: 600; }
.bar-track { background: var(--sur3); border-radius: 4px; height: 16px; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 4px; }
.bar-val { text-align: right; font-family: 'JetBrains Mono', monospace; font-size: 11.5px; color: var(--txt2); font-variant-numeric: tabular-nums; }
@media (max-width: 620px) { .bar-row { grid-template-columns: 110px 1fr 44px; } }

.flow { display: flex; flex-wrap: wrap; align-items: stretch; gap: 8px; margin: 16px 0; }
.flow-step { flex: 1 1 150px; background: var(--sur); border: 1px solid var(--brd); border-left: 3px solid var(--teal); border-radius: 6px; padding: 11px 13px; }
.flow-k { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; color: var(--teal); }
.flow-t { font-size: 12.5px; font-weight: 700; color: var(--txt1); margin-top: 3px; }
.flow-d { font-size: 11.5px; color: var(--txt2); margin-top: 4px; }
'''

TOC = [
    ('01', u'Por que este cat&aacute;logo existe', 's01'),
    ('02', u'Taxonomia: as fam&iacute;lias', 's02'),
    ('03', u'A r&eacute;gua de criticidade', 's03'),
    ('04', u'A fronteira: o que n&atilde;o vira ocorr&ecirc;ncia', 's04'),
    ('05', u'Cat&aacute;logo por m&oacute;dulo', 's05'),
    ('06', u'Eventos fiscais', 's06'),
    ('07', u'Placar: cobertura e distribui&ccedil;&atilde;o', 's07'),
    ('08', u'Onde cada ocorr&ecirc;ncia se resolve', 's08'),
    ('09', u'Decis&otilde;es em aberto', 's09'),
    ('10', u'Como manter este cat&aacute;logo', 's10'),
]


def barras(dic, mapa, ordem):
    o = []
    mx = max(dic.values()) if dic else 1
    for k in ordem:
        if k not in dic:
            continue
        rot, cor = mapa[k]
        pct = int(round(dic[k] * 100.0 / mx))
        o.append(u'<div class="bar-row"><div class="bar-lab">%s</div>'
                 u'<div class="bar-track"><div class="bar-fill" style="width:%d%%;background:var(%s)"></div></div>'
                 u'<div class="bar-val">%d</div></div>' % (rot, pct, cor, dic[k]))
    return '\n'.join(o)


FAM_CURTO = {
    'documento': 'Documento', 'cadastro': 'Cadastro', 'fg': 'Fato gerador',
    'fisco': '&Oacute;rg&atilde;o', 'ciclo': 'Ciclo', 'financeiro': 'Recolhimento',
    'ressarcimento': 'Ressarcimento', 'integracao': u'Integra&ccedil;&atilde;o',
    'eventos': 'Eventos fiscais',
}
FAM_MAPA = dict((k, (u'%s &middot; %s' % (FAMILIAS[k][0], FAM_CURTO[k]), FAMILIAS[k][2]))
                for k in FAMILIAS)

HTML = u'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Cat&aacute;logo de inconsist&ecirc;ncias</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap">
<style>%(css)s</style>
</head>
<body>
<div class="doc">
<a class="back" href="prds.html">&larr; Hub de PRDs</a>
<div class="eyebrow">M&oacute;dulo de Inconsist&ecirc;ncias &middot; documento de apoio</div>
<h1>Cat&aacute;logo de inconsist&ecirc;ncias poss&iacute;veis</h1>
<p class="subtitle">Todas as ocorr&ecirc;ncias que o fluxo do SplitHub pode produzir, lidas uma a uma
nas regras de neg&oacute;cio dos dezenove PRDs vivos. Cada uma com o gatilho que a cria, a fam&iacute;lia a
que pertence, a criticidade sugerida, o contorno e o lugar onde a a&ccedil;&atilde;o de resolu&ccedil;&atilde;o
acontece &mdash; que nem sempre &eacute; dentro do produto.</p>

<div class="meta-bar">
  <div class="meta-pill"><span class="meta-label">Vers&atilde;o</span><span class="meta-val">v%(versao)s</span></div>
  <div class="meta-pill"><span class="meta-label">Data</span><span class="meta-val">%(data)s</span></div>
  <div class="meta-pill"><span class="meta-label">Ocorr&ecirc;ncias</span><span class="meta-val">%(tot)d</span></div>
  <div class="meta-pill"><span class="meta-label">No produto hoje</span><span class="meta-val">%(vivos)d</span></div>
  <div class="meta-pill"><span class="meta-label">S&oacute; no Live do tax-rs</span><span class="meta-val">%(live)d</span></div>
  <div class="meta-pill"><span class="meta-label">Propostas</span><span class="meta-val">%(prop)d</span></div>
  <div class="meta-pill"><span class="meta-label">PRDs lidos</span><span class="meta-val">19</span></div>
</div>

<div class="toc">
  <div class="toc-title">Neste documento</div>
  <ul class="toc-list">%(toc)s</ul>
</div>

<div class="section" id="s01">
  <div class="sec-hdr"><span class="sec-num">01</span><span class="sec-title">Por que este cat&aacute;logo existe</span></div>
  <p>O m&oacute;dulo de Inconsist&ecirc;ncias tem hoje <strong>%(vivos)d tipos</strong> em
  <code>src/js/inc-catalogo.js</code>, e esses tipos chegaram l&aacute; por acr&eacute;scimo: cada m&oacute;dulo
  que precisou abrir uma ocorr&ecirc;ncia inventou o seu r&oacute;tulo. O resultado &eacute; um cat&aacute;logo que
  descreve bem o que a base sint&eacute;tica produz e mal o que a aplica&ccedil;&atilde;o pode produzir.</p>
  <p>Este documento faz o caminho inverso. Partiu das <strong>regras de neg&oacute;cio dos dezenove
  PRDs vivos</strong> e perguntou, regra a regra: <em>o que acontece quando esta regra &eacute;
  violada?</em> Quando a resposta foi &ldquo;o produto barra na entrada&rdquo;, a regra virou uma
  valida&ccedil;&atilde;o &mdash; e est&aacute; na se&ccedil;&atilde;o 04. Quando foi &ldquo;o dado entra errado e algu&eacute;m
  precisa resolver&rdquo;, virou uma linha do cat&aacute;logo.</p>
  <p>O resultado s&atilde;o <strong>%(tot)d ocorr&ecirc;ncias</strong>, das quais %(vivos)d j&aacute; existem no
  produto (app), %(live)d s&atilde;o detectadas s&oacute; no Live do tax-rs (%(live_desl)d delas
  dependem de um recurso hoje desligado; o Demo mostra exemplos de parte delas) e <strong>%(prop)d s&atilde;o propostas</strong>. Nenhuma das propostas &eacute; especula&ccedil;&atilde;o:
  cada uma cita a regra que a sustenta.</p>
  <div class="callout info">
    <div class="ct">O crit&eacute;rio que ordena tudo</div>
    <p>A pergunta que classifica cada ocorr&ecirc;ncia &eacute; sempre a mesma: <strong>quanto isso amea&ccedil;a a
    apropria&ccedil;&atilde;o do cr&eacute;dito de IBS e CBS?</strong> &Eacute; o que separa uma diverg&ecirc;ncia de
    al&iacute;quota &mdash; cr&iacute;tica, porque a Receita Federal ou o Comit&ecirc; Gestor glosa &mdash; de uma conex&atilde;o sem tr&aacute;fego &mdash;
    baixa, porque ningu&eacute;m perde dinheiro enquanto ela dorme.</p>
  </div>
</div>

<div class="section" id="s02">
  <div class="sec-hdr"><span class="sec-num">02</span><span class="sec-title">Taxonomia: as fam&iacute;lias</span></div>
  <p>A fam&iacute;lia responde <strong>de onde a falha veio</strong>, e por consequ&ecirc;ncia quem a resolve.
  Seis fam&iacute;lias j&aacute; existem no produto. A leitura dos PRDs mostrou duas lacunas: a G, que o tax-rs j&aacute; tem e o
  app ainda n&atilde;o, e a H, que segue proposta. E uma terceira, a dos <strong>eventos fiscais</strong>, foi aprovada em 30/09/2026 pela D-13, com cat&aacute;logo pr&oacute;prio.</p>
  <div class="table-wrap"><table><thead><tr>
    <th>Letra</th><th>Fam&iacute;lia</th><th>O que re&uacute;ne</th><th>Ocorr&ecirc;ncias</th><th>Estado</th>
  </tr></thead><tbody>%(famtab)s</tbody></table></div>
  <div class="callout warn">
    <div class="ct">Duas fam&iacute;lias novas, e por qu&ecirc;</div>
    <p><strong>G &mdash; Cadastro e v&iacute;nculo</strong> re&uacute;ne %(g)d ocorr&ecirc;ncias que no app n&atilde;o t&ecirc;m
    onde morar. No tax-rs a fam&iacute;lia existe desde 21/12/2026 (D110) e abre %(g_live)d delas, a
    <a href="#INC-TR-04">INC-TR-04</a>. O dono (Administrador do cliente, com o time fiscal) e o prazo de 5 dias &uacute;teis
    s&atilde;o hip&oacute;tese do tax-rs, a confirmar na DC-04, e a fam&iacute;lia ainda n&atilde;o entra na matriz do Atendimento. O documento chega perfeito e mesmo assim n&atilde;o produz cr&eacute;dito, porque o
    estabelecimento n&atilde;o est&aacute; cadastrado, o contrato venceu ou duas vig&ecirc;ncias se sobrep&otilde;em.
    N&atilde;o &eacute; falha de documento &mdash; for&ccedil;&aacute;-las na fam&iacute;lia A faria o time fiscal procurar
    o erro no XML, onde ele n&atilde;o est&aacute;.</p>
    <p><strong>H &mdash; Fato gerador e compet&ecirc;ncia</strong> re&uacute;ne %(h)d ocorr&ecirc;ncias de data.
    Elas se disfar&ccedil;am de diverg&ecirc;ncia de valor no confronto com o &oacute;rg&atilde;o: o documento aparece
    na apura&ccedil;&atilde;o de outro m&ecirc;s, e o operador procura a diferen&ccedil;a de reais que n&atilde;o existe.
    Separar a fam&iacute;lia &eacute; o que faz o diagn&oacute;stico certo aparecer no lugar certo.</p>
  </div>
</div>

<div class="section" id="s03">
  <div class="sec-hdr"><span class="sec-num">03</span><span class="sec-title">A r&eacute;gua de criticidade</span></div>
  <p>A criticidade da tabela &eacute; a <strong>criticidade de tipo</strong>: o quanto aquela esp&eacute;cie de
  falha amea&ccedil;a a apropria&ccedil;&atilde;o, independentemente do valor envolvido. &Eacute; diferente da
  <strong>prioridade da ocorr&ecirc;ncia concreta</strong>, que o produto calcula somando valor em risco
  e prazo corrente, e que nunca &eacute; digitada pelo usu&aacute;rio (RN-INC-03).</p>
  <div class="callout info">
    <div class="ct">Como as duas se combinam</div>
    <p>A criticidade de tipo &eacute; o <strong>piso</strong>. Uma ocorr&ecirc;ncia de tipo cr&iacute;tico nunca
    entra na fila abaixo de Alta, mesmo com valor baixo; uma de tipo baixo pode subir at&eacute;
    Cr&iacute;tica se o valor for alto e o prazo estiver correndo. O tipo diz o quanto aquilo
    costuma custar; a ocorr&ecirc;ncia diz quanto custa hoje.</p>
  </div>
  <div class="table-wrap"><table><thead><tr>
    <th>N&iacute;vel</th><th>Quando o tipo recebe este n&iacute;vel</th><th>Exemplo do cat&aacute;logo</th><th>Tipos</th>
  </tr></thead><tbody>
    <tr><td>%(c_crit)s</td>
      <td>Impede a apropria&ccedil;&atilde;o do cr&eacute;dito, extingue o d&eacute;bito errado, ou faz dinheiro sair
      duas vezes. O preju&iacute;zo &eacute; direto e muitas vezes irrevers&iacute;vel.</td>
      <td><a href="#INC-CRE-03">INC-CRE-03</a> &mdash; cr&eacute;dito prescrito. N&atilde;o h&aacute; contorno: o direito acabou.</td>
      <td class="mono">%(n_crit)d</td></tr>
    <tr><td>%(c_alta)s</td>
      <td>O cr&eacute;dito existe e est&aacute; preso a um prazo que corre. Resolve-se, mas a janela fecha.</td>
      <td><a href="#INC-RES-01">INC-RES-01</a> &mdash; inten&ccedil;&atilde;o sem pedido: o cr&eacute;dito est&aacute; travado at&eacute; protocolar.</td>
      <td class="mono">%(n_alta)d</td></tr>
    <tr><td>%(c_media)s</td>
      <td>Diverg&ecirc;ncia de informa&ccedil;&atilde;o sem efeito imediato sobre saldo. Precisa ser explicada,
      n&atilde;o corrida.</td>
      <td><a href="#INC-CAD-06">INC-CAD-06</a> &mdash; agrupamento por fallback: o n&uacute;mero fecha, a leitura por grupo n&atilde;o.</td>
      <td class="mono">%(n_media)d</td></tr>
    <tr><td>%(c_baixa)s</td>
      <td>Cadastral ou operacional. N&atilde;o toca saldo nem prazo; toca a confiabilidade do que
      se l&ecirc; na tela.</td>
      <td><a href="#INC-INT-05">INC-INT-05</a> &mdash; conex&atilde;o sem tr&aacute;fego: pode ser ociosa, pode estar morta.</td>
      <td class="mono">%(n_baixa)d</td></tr>
  </tbody></table></div>
  <p>Os prazos sugeridos por fam&iacute;lia est&atilde;o na
  <a href="prd-inconsistencias.html#s05">se&ccedil;&atilde;o 05 do PRD</a>. Este documento n&atilde;o os redefine.</p>
</div>

<div class="section" id="s04">
  <div class="sec-hdr"><span class="sec-num">04</span><span class="sec-title">A fronteira: o que n&atilde;o vira ocorr&ecirc;ncia</span></div>
  <p>Nem toda regra violada produz uma inconsist&ecirc;ncia. Tr&ecirc;s categorias de regra foram lidas e
  deliberadamente deixadas fora do cat&aacute;logo &mdash; e sab&ecirc;-lo &eacute; t&atilde;o &uacute;til quanto a lista. Outras duas
  vieram de decis&otilde;es: o alerta de compet&ecirc;ncia (D-14) e o alerta informativo do destaque zero justificado (tax-rs, D107).</p>
  <div class="flow">
    <div class="flow-step"><div class="flow-k">n&atilde;o entra</div><div class="flow-t">Valida&ccedil;&atilde;o bloqueante</div>
      <div class="flow-d">O produto recusa no salvamento. N&atilde;o h&aacute; estado inconsistente para registrar.</div></div>
    <div class="flow-step"><div class="flow-k">n&atilde;o entra</div><div class="flow-t">Estado derivado</div>
      <div class="flow-d">O valor &eacute; calculado a cada leitura. N&atilde;o pode divergir de si mesmo.</div></div>
    <div class="flow-step"><div class="flow-k">n&atilde;o entra</div><div class="flow-t">Car&ecirc;ncia declarada</div>
      <div class="flow-d">O fato existe e ainda n&atilde;o &eacute; ocorr&ecirc;ncia. S&oacute; vira depois do prazo.</div></div>
    <div class="flow-step"><div class="flow-k">n&atilde;o entra</div><div class="flow-t">Alerta de compet&ecirc;ncia</div>
      <div class="flow-d">O dado est&aacute; certo; o per&iacute;odo &eacute; que j&aacute; fechou. Pede decis&atilde;o, n&atilde;o corre&ccedil;&atilde;o.</div></div>
    <div class="flow-step"><div class="flow-k">n&atilde;o entra</div><div class="flow-t">Alerta informativo</div>
      <div class="flow-d">O dado est&aacute; certo e chama a aten&ccedil;&atilde;o. O detalhe mostra o motivo; n&atilde;o h&aacute; o que resolver.</div></div>
  </div>
  <div class="table-wrap"><table><thead><tr>
    <th>Regra</th><th>Por que n&atilde;o vira ocorr&ecirc;ncia</th><th>Categoria</th>
  </tr></thead><tbody>
    <tr><td class="mono">RN-EXR-03<br>RN-EXR-04<br>RN-EXR-05</td>
      <td>Um CNPJ em duas pol&iacute;ticas, um contrato em duas pol&iacute;ticas e faixas cruzadas sobre a
      mesma base s&atilde;o <strong>barrados no salvamento</strong>. O conflito nunca chega a existir.
      O que sobra &eacute; a sobreposi&ccedil;&atilde;o entre modelos diferentes, que s&oacute; se mede sobre registros
      concretos &mdash; essa sim est&aacute; no cat&aacute;logo, em <a href="#INC-EXR-02">INC-EXR-02</a>.</td>
      <td>Valida&ccedil;&atilde;o bloqueante</td></tr>
    <tr><td class="mono">RN-CTR-05<br>RN-CTR-20</td>
      <td>Contrato com fim anterior ao in&iacute;cio &eacute; rejeitado; altera&ccedil;&atilde;o vazia &eacute; recusada com
      aviso. Nada &eacute; gravado, nada precisa ser reconciliado depois.</td>
      <td>Valida&ccedil;&atilde;o bloqueante</td></tr>
    <tr><td class="mono">RN-CTR-24<br>RN-CTR-25</td>
      <td>Trocar o m&eacute;todo de um contrato que alcan&ccedil;a DFs em aberto <strong>pede a escolha no salvamento</strong>:
      ajustar os DFs em aberto ou valer s&oacute; para os novos. O ajuste nunca acontece sem essa escolha, e um DF j&aacute;
      pago ou apropriado que fica no m&eacute;todo antigo est&aacute; certo por regra, n&atilde;o em falha.</td>
      <td>Valida&ccedil;&atilde;o bloqueante</td></tr>
    <tr><td class="mono">D-ATL-12</td>
      <td>Chave de acesso <strong>fora do formato de 44 d&iacute;gitos</strong> &eacute; recusada na entrada. O erro &eacute; do
      remetente e n&atilde;o h&aacute; registro para conferir. A chave no formato que n&atilde;o confere com o documento
      &eacute; a INC-ING-01.</td>
      <td>Valida&ccedil;&atilde;o bloqueante</td></tr>
    <tr><td class="mono">RF-ING-010</td>
      <td><strong>Reenvio do mesmo documento</strong>: a chave j&aacute; est&aacute; no cliente e emitente, destinat&aacute;rio, n&uacute;mero, data
      de emiss&atilde;o e valor total s&atilde;o os gravados. &Eacute; recusado, sem ocorr&ecirc;ncia (tax-rs, D112). Se algum deles
      for diferente, &eacute; a <a href="#INC-ING-02">INC-ING-02</a>.</td>
      <td>Valida&ccedil;&atilde;o bloqueante</td></tr>
    <tr><td class="mono">RN-ING-16</td>
      <td>CBS ou IBS zero com <strong>todos os itens justificados</strong> &mdash; CST 410, CST 620 (monof&aacute;sica), redu&ccedil;&atilde;o de
      100%% da al&iacute;quota ou arredondamento da al&iacute;quota de teste &mdash; fica s&oacute; como alerta na aba Alertas do DF e do RF, com o motivo.
      Sem justificativa em algum item, &eacute; a <a href="#INC-ING-10">INC-ING-10</a> ou a <a href="#INC-ING-11">INC-ING-11</a>.</td>
      <td>Alerta informativo</td></tr>
    <tr><td class="mono">RN-ORG-13<br>RN-ORG-14</td>
      <td>Nas funcionalidades por cliente do painel da plataforma, o salvamento que desliga o In&iacute;cio, passa de 64
      rotas ou traz rota fora do formato <strong>&eacute; recusado inteiro</strong>.</td>
      <td>Valida&ccedil;&atilde;o bloqueante</td></tr>
    <tr><td class="mono">RN-CONC-28</td>
      <td>Excedente informado pela Receita Federal (CBS) acima do valor do DF (D02 no d&eacute;bito, C12 no cr&eacute;dito) vai
      para <strong>N&atilde;o processado</strong>, fora do apurado. N&atilde;o abre diverg&ecirc;ncia da CAPUR.</td>
      <td>Estado derivado</td></tr>
    <tr><td class="mono">RN-CONC-27</td>
      <td>O confronto parcela a parcela (Concilia&ccedil;&atilde;o F-13), inclusive a glosa ainda n&atilde;o registrada aqui,
      <strong>s&oacute; mostra</strong>: nada se move e nenhuma ocorr&ecirc;ncia pr&oacute;pria abre. A parti&ccedil;&atilde;o que
      n&atilde;o fecha &eacute; a INC-CRE-08.</td>
      <td>Estado derivado</td></tr>
    <tr><td class="mono">RN-DEB-09</td>
      <td>A compensa&ccedil;&atilde;o do art. 53 <strong>s&oacute; consome o exig&iacute;vel</strong> do d&eacute;bito: o
      suspenso e o inexig&iacute;vel ficam fora. O motor barra; nenhuma ocorr&ecirc;ncia abre.</td>
      <td>Valida&ccedil;&atilde;o bloqueante</td></tr>
    <tr><td class="mono">RN-DEB-10</td>
      <td>D&eacute;bito de documento de sa&iacute;da que o &oacute;rg&atilde;o ainda n&atilde;o registrou (sem o D01 da CBS ou o
      IBS-02 do IBS) fica na parcela <strong>Em an&aacute;lise pelo &oacute;rg&atilde;o</strong>, pela estimativa do SplitHub.
      A parcela &eacute; derivada da aus&ecirc;ncia do registro e zera quando ele chega; fica fora do art. 53 e dos vencidos.
      O registro que n&atilde;o chega em 30 dias, contados como na RN-CONC-31, &eacute; a <a href="#INC-CONC-05">INC-CONC-05</a>; o valor registrado
      diferente da estimativa &eacute; a <a href="#INC-CONC-01">INC-CONC-01</a> ou a <a href="#INC-CONC-02">INC-CONC-02</a>;
      o que passa do apurado &eacute; o n&atilde;o processado da RN-CONC-28.</td>
      <td>Car&ecirc;ncia declarada</td></tr>
    <tr><td class="mono">D&eacute;bito F-11</td>
      <td>D&eacute;bito <strong>suspenso</strong> por fato do &oacute;rg&atilde;o (CTN, art. 151) &eacute; parcela da
      parti&ccedil;&atilde;o, com selo e causa. N&atilde;o &eacute; inconsist&ecirc;ncia.</td>
      <td>Estado derivado</td></tr>
    <tr><td class="mono">RN-CRE-33</td>
      <td>Lan&ccedil;amento C04 ou C08 <strong>sem causa</strong> s&oacute; move o saldo, sem glosa; com causa, &eacute;
      glosa e vale a INC-CRE-01 ou a INC-CRE-10.</td>
      <td>Estado derivado</td></tr>
    <tr><td class="mono">RN-PAG-19</td>
      <td>Guia RAD vencida <strong>mant&eacute;m a reserva</strong> do valor at&eacute; ser cancelada: &eacute; estado da
      guia, n&atilde;o ocorr&ecirc;ncia. A guia vencida sem pagamento &eacute; a INC-PAG-05.</td>
      <td>Estado derivado</td></tr>
    <tr><td class="mono">RN-CTR-27</td>
      <td>O CNPJ comprador do contrato &eacute; <strong>s&oacute; descritivo</strong>: n&atilde;o restringe a
      resolu&ccedil;&atilde;o do contrato do DF.</td>
      <td>Estado derivado</td></tr>
    <tr><td class="mono">RN-ORG-15<br>RN-ORG-16</td>
      <td>Desativar ou rebaixar o <strong>&uacute;ltimo Administrador ativo</strong>, ou alterar o pr&oacute;prio perfil,
      escopo ou acesso, &eacute; recusado no salvamento.</td>
      <td>Valida&ccedil;&atilde;o bloqueante</td></tr>
    <tr><td class="mono">RN-CONC-02<br>D30 (CFIN)</td>
      <td>Apropria&ccedil;&atilde;o RAD sem comprovante, com dados reais e sem canal de entrada do comprovante pelo cliente,
      <strong>fica pendente, sem prazo e sem ocorr&ecirc;ncia</strong>, at&eacute; existir essa entrada. Com ela, vale a
      INC-PAG-12 ou 13.</td>
      <td>Car&ecirc;ncia declarada</td></tr>
    <tr><td class="mono">RN-CTR-03<br>RN-FORN-03<br>RN-DEB-02</td>
      <td>Status de contrato, situa&ccedil;&atilde;o contratual do fornecedor e status do documento de
      d&eacute;bito s&atilde;o <strong>derivados na leitura, nunca armazenados</strong>. N&atilde;o existe um segundo
      valor com que possam divergir.</td>
      <td>Estado derivado</td></tr>
    <tr><td class="mono">RN-INC-07<br>RN-CONC-31</td>
      <td>DF sem registro na apura&ccedil;&atilde;o assistida <strong>s&oacute; vira ocorr&ecirc;ncia 30 dias depois da
      emiss&atilde;o</strong>. Antes disso, a aus&ecirc;ncia &eacute; esperada &mdash; o &oacute;rg&atilde;o ainda est&aacute; processando.
      Com dados reais no tax-rs (D106), sem o primeiro arquivo da raiz do CNPJ e do tributo a CAPUR fica
      <em>Aguardando o arquivo</em>, sem prazo; quando ele chega, os 30 dias contam da data mais recente entre a emiss&atilde;o e
      essa chegada.</td>
      <td>Car&ecirc;ncia declarada</td></tr>
    <tr><td class="mono">RN-INC-08</td>
      <td>Falha de integra&ccedil;&atilde;o <strong>s&oacute; vira ocorr&ecirc;ncia depois de esgotada a retentativa</strong>.
      Abrir antes transformaria ru&iacute;do de rede em fila de trabalho.</td>
      <td>Car&ecirc;ncia declarada</td></tr>
    <tr><td class="mono">RN-CRE-21</td>
      <td>A convers&atilde;o para recolhimento assumido <strong>n&atilde;o gera &ldquo;Sem comprovante&rdquo;</strong>:
      o registro est&aacute; aguardando guia, n&atilde;o em falta. &Eacute; a &uacute;nica supress&atilde;o expl&iacute;cita
      declarada em PRD.</td>
      <td>Car&ecirc;ncia declarada</td></tr>
    <tr><td class="mono">RN-ORG-23, 29 e 31</td>
      <td>Subgrupo sem CNPJ, com CNPJ de outro grupo econ&ocirc;mico ou com nome repetido n&atilde;o &eacute; salvo. Subgrupo em uso
      n&atilde;o &eacute; exclu&iacute;do, s&oacute; arquivado, e mudar a composi&ccedil;&atilde;o de um usado em pol&iacute;tica RAD ativa exige
      confirma&ccedil;&atilde;o.</td>
      <td>Valida&ccedil;&atilde;o bloqueante</td></tr>
    <tr><td class="mono">RN-ORG-26</td>
      <td>A composi&ccedil;&atilde;o do subgrupo &eacute; lida no dia em que o filtro, o roteamento ou a pol&iacute;tica rodam. N&atilde;o h&aacute;
      c&oacute;pia para divergir.</td>
      <td>Estado derivado</td></tr>
    <tr><td class="mono">RN-AUT-01</td>
      <td>Automa&ccedil;&atilde;o notifica e nunca decide. Nenhuma r&eacute;gua altera documento, m&eacute;todo ou valor &mdash;
      logo, nenhuma r&eacute;gua pode produzir diverg&ecirc;ncia fiscal. As ocorr&ecirc;ncias do bloco AUT s&atilde;o
      sobre <em>com quem a r&eacute;gua falou</em>, n&atilde;o sobre o que ela mudou.</td>
      <td>Fronteira de m&oacute;dulo</td></tr>
    <tr><td class="mono">RN-INC-10</td>
      <td>Nenhum outro m&oacute;dulo resolve ocorr&ecirc;ncia; todos podem criar. Uma ocorr&ecirc;ncia fechada
      em outro m&oacute;dulo n&atilde;o &eacute; inconsist&ecirc;ncia de dados &mdash; &eacute; defeito, e vai para a
      <a href="prd-inconsistencias.html#s14">lista de decis&otilde;es</a>.</td>
      <td>Fronteira de m&oacute;dulo</td></tr>
    <tr><td class="mono">D-14</td>
      <td>Evento confirmado que cai em <strong>apura&ccedil;&atilde;o j&aacute; fechada</strong> n&atilde;o diverge de nada &mdash; o &oacute;rg&atilde;o
      confirmou. Falta decidir o que fazer com o per&iacute;odo, e o SplitHub n&atilde;o reabre sozinho. Vai para a
      <a href="proposta-inconsistencias-alertas.html">aba de Alertas</a>. S&oacute; vira ocorr&ecirc;ncia se a janela de ajuste
      fechar sem tratamento. O per&iacute;odo fechado &eacute; o fechado no PCONT, por tributo (RN-EVF-15, D-AT-evf-02).</td>
      <td>Alerta de compet&ecirc;ncia</td></tr>
  </tbody></table></div>
</div>

<div class="section" id="s05">
  <div class="sec-hdr"><span class="sec-num">05</span><span class="sec-title">Cat&aacute;logo por m&oacute;dulo</span></div>
  <p>Quatorze blocos, na ordem do pipeline: o documento entra, encontra o cadastro, ganha
  compet&ecirc;ncia, &eacute; confrontado com o &oacute;rg&atilde;o, vira cr&eacute;dito e d&eacute;bito, apura, paga, ressarce.
  Cada linha tem uma &acirc;ncora est&aacute;vel &mdash; <code>#INC-CONC-05</code> abre direto na ocorr&ecirc;ncia.</p>
  %(blocos)s
</div>

<div class="section" id="s06">
  <div class="sec-hdr"><span class="sec-num">06</span><span class="sec-title">Eventos fiscais</span></div>
  <p>Os eventos fiscais da NT 2025.002-RTC produzem uma fam&iacute;lia pr&oacute;pria de inconsist&ecirc;ncias &mdash;
  a <strong>I &middot; Eventos fiscais</strong>, aprovada em 30/09/2026 pela D-13 &mdash;, catalogada em separado:
  <strong>trinta e nove tipos ativos</strong>, segregados por tipo de documento e tipo de evento, no
  <a href="eventos-fiscais-dossie.html#s07">dossi&ecirc; de eventos fiscais, se&ccedil;&atilde;o 07</a>.</p>
  <p>Aquele cat&aacute;logo n&atilde;o &eacute; repetido aqui por uma raz&atilde;o de m&eacute;todo: ele nasce de um
  <strong>leiaute externo ainda em homologa&ccedil;&atilde;o</strong>, e muda quando a nota t&eacute;cnica muda.
  Este cat&aacute;logo nasce das regras de neg&oacute;cio do produto, e muda quando o produto muda.
  Misturar os dois faria cada revis&atilde;o da NT reabrir o documento inteiro.</p>
  <div class="callout warn">
    <div class="ct">O achado que liga os dois</div>
    <p>Dos trinta e nove tipos ativos de inconsist&ecirc;ncia de evento fiscal, <strong>apenas sete se resolvem
    dentro do SplitHub</strong> &mdash; os outros trinta e dois dependem do emitente, do ERP ou do
    &oacute;rg&atilde;o. Neste cat&aacute;logo a propor&ccedil;&atilde;o &eacute; quase oposta: <strong>%(n_dentro)d das %(tot)d
    fecham dentro</strong>. A diferen&ccedil;a n&atilde;o &eacute; ru&iacute;do &mdash; ela diz de onde vem cada cat&aacute;logo.
    Inconsist&ecirc;ncia de evento nasce de um leiaute que terceiros preenchem, e por isso terceiros
    a corrigem. Inconsist&ecirc;ncia de fluxo nasce das nossas pr&oacute;prias regras, e a maior parte
    delas &eacute; nossa para resolver.</p>
  </div>
</div>

<div class="section" id="s07">
  <div class="sec-hdr"><span class="sec-num">07</span><span class="sec-title">Placar: cobertura e distribui&ccedil;&atilde;o</span></div>
  <div class="cards">
    <div class="kpi"><div class="kpi-n">%(tot)d</div><div class="kpi-l">Ocorr&ecirc;ncias mapeadas</div>
      <div class="kpi-d">Lidas nas regras de neg&oacute;cio de dezenove PRDs.</div></div>
    <div class="kpi"><div class="kpi-n">%(vivos)d</div><div class="kpi-l">J&aacute; no produto</div>
      <div class="kpi-d">Existem em <code>inc-catalogo.js</code> e alcan&ccedil;am o filtro e o kanban.</div></div>
    <div class="kpi"><div class="kpi-n">%(prop)d</div><div class="kpi-l">Propostas</div>
      <div class="kpi-d">Cada uma cita a regra de neg&oacute;cio que a sustenta.</div></div>
    <div class="kpi"><div class="kpi-n">%(cob)d%%</div><div class="kpi-l">Cobertura atual</div>
      <div class="kpi-d">Fra&ccedil;&atilde;o do cat&aacute;logo que o produto j&aacute; sabe abrir.</div></div>
  </div>
  <h3>Por criticidade</h3>
  %(bar_crit)s
  <h3>Por fam&iacute;lia</h3>
  %(bar_fam)s
  <div class="callout red">
    <div class="ct">O que o placar diz</div>
    <p><strong>%(n_crit)d ocorr&ecirc;ncias s&atilde;o de tipo cr&iacute;tico e %(n_alta)d de tipo alto</strong> &mdash;
    juntas, %(pct_ca)d%% do cat&aacute;logo toca saldo ou prazo. A cobertura atual do produto se
    concentra em tr&ecirc;s fam&iacute;lias, B, E e D, que s&atilde;o exatamente as que a base sint&eacute;tica j&aacute;
    produz. As fam&iacute;lias <strong>G (cadastro) e H (fato gerador) t&ecirc;m cobertura zero no app</strong>:
    s&atilde;o %(gh)d ocorr&ecirc;ncias reais, com regra de neg&oacute;cio escrita. O Live do tax-rs abre %(g_live)d da G, a INC-TR-04,
    e nenhuma da H; as outras hoje ningu&eacute;m v&ecirc;, porque nenhum m&oacute;dulo as abre.</p>
  </div>
</div>

<div class="section" id="s08">
  <div class="sec-hdr"><span class="sec-num">08</span><span class="sec-title">Onde cada ocorr&ecirc;ncia se resolve</span></div>
  <p>A coluna <em>contorno</em> do cat&aacute;logo carrega uma marca que vale ler em conjunto: onde a
  a&ccedil;&atilde;o de resolu&ccedil;&atilde;o realmente acontece. &Eacute; a informa&ccedil;&atilde;o que decide se a fila do m&oacute;dulo
  &eacute; uma fila de trabalho ou uma fila de espera.</p>
  %(bar_onde)s
  <div class="table-wrap"><table><thead><tr>
    <th>Lugar</th><th>O que significa para a fila</th><th>Ocorr&ecirc;ncias</th>
  </tr></thead><tbody>
    <tr><td>%(o_dentro)s</td>
      <td>O operador abre a ocorr&ecirc;ncia e resolve. Corrigir cadastro, reprocessar, gerar guia,
      vincular comprovante. S&atilde;o as &uacute;nicas em que o prazo do SLA &eacute; inteiramente nosso.</td>
      <td class="mono">%(n_dentro)d</td></tr>
    <tr><td>%(o_misto)s</td>
      <td>Come&ccedil;a dentro e termina fora, ou o inverso. Pedir carta de corre&ccedil;&atilde;o e depois
      reprocessar; cobrar o ERP e depois revalidar. O prazo depende de terceiro, e a fila
      precisa de um estado que diga isso &mdash; &eacute; o que <code>ag_emitente</code> faz (RN-INC-09).</td>
      <td class="mono">%(n_misto)d</td></tr>
    <tr><td>%(o_fora)s</td>
      <td>O SplitHub evidencia e n&atilde;o resolve. Impugna&ccedil;&atilde;o de glosa, restitui&ccedil;&atilde;o de
      recolhimento indevido, corre&ccedil;&atilde;o de al&iacute;quota no documento j&aacute; emitido. Para estas, o
      valor do produto est&aacute; em <strong>descobrir cedo</strong>, n&atilde;o em fechar r&aacute;pido.</td>
      <td class="mono">%(n_fora)d</td></tr>
  </tbody></table></div>
  <div class="callout info">
    <div class="ct">Consequ&ecirc;ncia de produto</div>
    <p>Com %(pct_fora)d%% das ocorr&ecirc;ncias dependendo de terceiro para fechar, um indicador de
    &ldquo;tempo m&eacute;dio de resolu&ccedil;&atilde;o&rdquo; medido sem distinguir os tr&ecirc;s lugares mede, na
    maior parte, a velocidade de quem n&atilde;o usa o SplitHub. O KPI honesto &eacute; o
    <strong>tempo at&eacute; a detec&ccedil;&atilde;o</strong> &mdash; esse &eacute; inteiramente nosso.</p>
  </div>
</div>

<div class="section" id="s09">
  <div class="sec-hdr"><span class="sec-num">09</span><span class="sec-title">Decis&otilde;es em aberto</span></div>
  <div class="table-wrap"><table><thead><tr>
    <th>#</th><th>Decis&atilde;o</th><th>Por que precisa ser decidida</th><th>Trava</th>
  </tr></thead><tbody>
    <tr><td class="mono">DC-01</td>
      <td>Criar a fam&iacute;lia <strong>H &mdash; Fato gerador e compet&ecirc;ncia</strong>? A G &mdash; Cadastro e v&iacute;nculo foi
      decidida em 21/12/2026 (tax-rs, D110): existe no tax-rs, e falta lev&aacute;-la a <code>inc-catalogo.js</code>.</td>
      <td>S&atilde;o %(h)d ocorr&ecirc;ncias sem casa. For&ccedil;&aacute;-las nas fam&iacute;lias existentes manda o operador
      procurar o erro no lugar errado.</td>
      <td class="mono">%(h)d tipos</td></tr>
    <tr><td class="mono">DC-02</td>
      <td>Qual subconjunto das %(prop)d propostas entra na pr&oacute;xima vers&atilde;o?</td>
      <td>Implementar todas de uma vez encheria a fila de ocorr&ecirc;ncias que ningu&eacute;m tem
      processo para tratar. A sugest&atilde;o &eacute; come&ccedil;ar pelas cr&iacute;ticas de resolu&ccedil;&atilde;o interna.</td>
      <td class="mono">roadmap</td></tr>
    <tr><td class="mono">DC-03</td>
      <td>A criticidade de tipo deve <strong>limitar por baixo</strong> a prioridade calculada, ou
      apenas informar?</td>
      <td>A se&ccedil;&atilde;o 03 prop&otilde;e que limite. Sem isso, uma prescri&ccedil;&atilde;o de valor baixo entra na
      fila como Baixa e prescreve na posi&ccedil;&atilde;o em que entrou.</td>
      <td class="mono">RN-INC-03</td></tr>
    <tr><td class="mono">DC-04</td>
      <td>Os prazos por fam&iacute;lia da
      <a href="prd-inconsistencias.html#resp">se&ccedil;&atilde;o 05 do PRD</a> foram estendidos &agrave;s seis
      fam&iacute;lias vivas. Falta confirmar o dono e o prazo da G &mdash; o tax-rs usa, como hip&oacute;tese, o Administrador do
      cliente com o time fiscal e 5 dias &uacute;teis (D110) &mdash; e decidir os da H.</td>
      <td>G e H s&atilde;o de resolu&ccedil;&atilde;o interna e quase sempre r&aacute;pidas &mdash; mas travam documentos
      inteiros enquanto duram. Um prazo longo demais esconde cr&eacute;dito que nem chegou &agrave; base.</td>
      <td class="mono">2 fam&iacute;lias</td></tr>
    <tr><td class="mono">DC-05</td>
      <td>Ocorr&ecirc;ncias de isolamento (<a href="#INC-POR-01">INC-POR-01</a>) devem entrar na mesma
      fila das fiscais?</td>
      <td>S&atilde;o cr&iacute;ticas, mas quem resolve &eacute; seguran&ccedil;a, n&atilde;o o time fiscal. Misturar as duas
      filas atrasa as duas.</td>
      <td class="mono">2 tipos</td></tr>
    <tr><td class="mono">DC-06</td>
      <td>Ocorr&ecirc;ncias que s&atilde;o defeito de engenharia &mdash; <a href="#INC-APU-06">INC-APU-06</a>,
      <a href="#INC-CONC-10">INC-CONC-10</a> &mdash; devem virar ocorr&ecirc;ncia ou teste de regress&atilde;o?</td>
      <td>Como ocorr&ecirc;ncia, aparecem para o cliente. Como teste, nunca chegam a produ&ccedil;&atilde;o.
      A recomenda&ccedil;&atilde;o &eacute; teste, com a ocorr&ecirc;ncia como rede de seguran&ccedil;a.</td>
      <td class="mono">3 tipos</td></tr>
  </tbody></table></div>
</div>

<div class="section" id="s10">
  <div class="sec-hdr"><span class="sec-num">10</span><span class="sec-title">Como manter este cat&aacute;logo</span></div>
  <p>Este HTML &eacute; <strong>derivado</strong>. A fonte &eacute; a tabela <code>CATALOGO</code> em
  <code>tools/gerar-catalogo-inconsistencias.py</code>. Editar o HTML &agrave; m&atilde;o faz a pr&oacute;xima
  gera&ccedil;&atilde;o apagar a edi&ccedil;&atilde;o.</p>
  <div class="flow">
    <div class="flow-step"><div class="flow-k">1</div><div class="flow-t">A funcionalidade muda</div>
      <div class="flow-d">Nova regra de neg&oacute;cio, novo estado, novo campo, nova integra&ccedil;&atilde;o.</div></div>
    <div class="flow-step"><div class="flow-k">2</div><div class="flow-t">Pergunte pela viola&ccedil;&atilde;o</div>
      <div class="flow-d">O que acontece quando esta regra n&atilde;o vale? Barra, deriva, ou entra errado?</div></div>
    <div class="flow-step"><div class="flow-k">3</div><div class="flow-t">Entra ou n&atilde;o entra</div>
      <div class="flow-d">Barra e deriva v&atilde;o para a se&ccedil;&atilde;o 04. Entra errado vira linha do cat&aacute;logo.</div></div>
    <div class="flow-step"><div class="flow-k">4</div><div class="flow-t">Regere e espelhe</div>
      <div class="flow-d">Rode o script, espelhe em <code>docs/docs/</code>, atualize o card e o changelog.</div></div>
  </div>
  <p>O procedimento completo &mdash; incluindo quando tamb&eacute;m se mexe em <code>inc-catalogo.js</code>,
  no PRD e no mapa de funcionalidades &mdash; est&aacute; na skill
  <code>catalogo-inconsistencias</code>, que roda automaticamente depois de qualquer altera&ccedil;&atilde;o
  de funcionalidade.</p>
  <div class="callout ok">
    <div class="ct">Regra de c&oacute;digo</div>
    <p>C&oacute;digos <code>INC-&lt;MOD&gt;-nn</code> s&atilde;o <strong>est&aacute;veis e n&atilde;o se reaproveitam</strong>.
    Uma ocorr&ecirc;ncia retirada do cat&aacute;logo deixa o n&uacute;mero vago para sempre &mdash; &eacute; o que permite
    que um chamado de dois anos atr&aacute;s ainda signifique alguma coisa.</p>
  </div>
</div>

<div class="section" id="chg">
  <div class="sec-hdr"><span class="sec-num">&mdash;</span><span class="sec-title">Hist&oacute;rico</span></div>
  <div class="table-wrap"><table><thead><tr>
    <th>Vers&atilde;o</th><th>Data</th><th>Mudan&ccedil;a</th>
  </tr></thead><tbody>
    <tr><td class="mono">v1.10</td><td class="mono">%(data)s</td>
      <td><strong>Subgrupos econ&ocirc;micos</strong> (Organiza&ccedil;&atilde;o 2.9, RN-ORG-22 a 31; Inconsist&ecirc;ncias 1.12,
      RN-GRP-08 a 10; Execu&ccedil;&atilde;o RAD 2.4, RN-EXR-34 a 36). Nenhum tipo novo: o subgrupo &eacute; recorte, n&atilde;o
      dado fiscal. A fronteira ganha duas linhas, o cadastro inv&aacute;lido e a composi&ccedil;&atilde;o lida no dia.</td></tr>
    <tr><td class="mono">v1.9</td><td class="mono">23/12/2026</td>
      <td><strong>O que o tax-rs passou a abrir em dezembro.</strong> Sete tipos novos, no Live e no Demo do tax-rs e ainda fora do
      app: <strong>INC-ING-10 e 11</strong>, DF sem CBS e sem IBS destacado, com as justificativas do zero que ficam s&oacute; em alerta
      (D107, D129 e D133; PRs #127, #148 e #159), e <strong>INC-CONC-22 a 26</strong>, os cinco campos do arquivo da
      apura&ccedil;&atilde;o assistida da CBS conferidos com o DF (D105; PRs #125 e #127). INC-ING-08 e 09 deixam de tratar o tributo
      n&atilde;o destacado. <strong>INC-TR-01 a 04</strong> passam a <em>no Live do tax-rs</em>, com a chave (D110 e D116; PRs #131 e
      #138), e a INC-TR-04 fecha com o cadastro do estabelecimento (D120, PR #162). A <strong>fam&iacute;lia G</strong> existe no
      tax-rs: a DC-01 fica s&oacute; com a H, e o dono e o prazo da G seguem hip&oacute;tese na DC-04. <strong>INC-CONC-05</strong> espera o
      primeiro arquivo da raiz do CNPJ e do tributo (D106, PR #127). <strong>INC-ING-02</strong> s&oacute; abre quando o documento
      reenviado &eacute; diferente do gravado (D112, PR #135). A fronteira ganha o reenvio do mesmo documento e o alerta do
      destaque zero justificado. Acompanha Ingest&atilde;o 2.10 e Concilia&ccedil;&atilde;o 3.11. Vers&atilde;o anterior: <a href="versoes/catalogo-inconsistencias-v1.8.html">v1.8</a>.</td></tr>
    <tr><td class="mono">v1.8</td><td class="mono">20/12/2026</td>
      <td><strong>Transfer&ecirc;ncia entre estabelecimentos</strong> (Ingest&atilde;o 2.8, RN-ING-09 a 12; Cr&eacute;dito 3.6.2;
      D&eacute;bito 1.7.3). Bloco novo, <strong>TR</strong>, com quatro tipos propostos, da
      <a href="proposta-nf-transferencia.html">proposta da NF de transfer&ecirc;ncia</a> v1.1 (D-TR-06): destaque indevido
      (INC-TR-01), 410002 entre ra&iacute;zes diferentes (INC-TR-02), transfer&ecirc;ncia sem 410002 (INC-TR-03) e
      estabelecimento da mesma raiz n&atilde;o cadastrado (INC-TR-04). Os c&oacute;digos seguem os da proposta.
      A sa&iacute;da por transfer&ecirc;ncia sem d&eacute;bito n&atilde;o abre a INC-DEB-03 (RN-DEB-11).</td></tr>
    <tr><td class="mono">v1.7</td><td class="mono">11/12/2026</td>
      <td><strong>Em an&aacute;lise pelo &oacute;rg&atilde;o</strong> (D&eacute;bito 1.7.2, RN-DEB-10). Nenhum tipo novo: a parcela
      &eacute; a car&ecirc;ncia antes de o &oacute;rg&atilde;o registrar o d&eacute;bito e entra na fronteira. A
      <strong>INC-CONC-05</strong> passa a citar a RN-DEB-10: no documento de sa&iacute;da, o d&eacute;bito fica em an&aacute;lise
      at&eacute; o registro, e a ocorr&ecirc;ncia s&oacute; abre depois dos 30 dias. Valor registrado diferente da estimativa
      segue na INC-CONC-01 e 02.</td></tr>
    <tr><td class="mono">v1.6</td><td class="mono">04/12/2026</td>
      <td><strong>Ondas 3 a 5 do alinhamento com o tax-rs</strong> (Cr&eacute;dito 3.6, D&eacute;bito 1.7, Pagamentos 2.13,
      Execu&ccedil;&atilde;o RAD 1.9, Contratos 2.11, Organiza&ccedil;&atilde;o 2.7, Integra&ccedil;&otilde;es 2.4, Ingest&atilde;o 2.6,
      Fornecedor 2.8, Eventos 1.6). Entram a <strong>INC-CRE-10</strong>, glosa parcial (no produto), e a
      <strong>INC-PAG-17</strong>, pagamento acima do d&eacute;bito a recuperar do fornecedor (no Live do tax-rs). A
      <strong>INC-CRE-01</strong> passa a ser s&oacute; a glosa total (D-CD-07). Alteradas: INC-PAG-05 (vencimento no
      &uacute;ltimo dia do m&ecirc;s seguinte, D-PAG-03), INC-PAG-06 e INC-EXR-02 (preced&ecirc;ncia entre pol&iacute;ticas,
      RN-EXR-18), INC-PAG-10 (e-mail ao fornecedor, D-PAG-07), INC-ING-01 a 06 (chave por cliente, pr&eacute;-cadastro,
      estado do Live), INC-CAD-01 a 03 (m&eacute;todo padr&atilde;o Fornecedor e multi-contratos), INC-CAD-07 (f&oacute;rmula do
      score em decis&atilde;o), INC-INT-02 e 04 (credenciais) e INC-EXR-03 (conferida). A fronteira ganha RN-DEB-09, a
      suspens&atilde;o do d&eacute;bito, RN-CRE-33, RN-PAG-19, RN-CTR-27, RN-ORG-15 e 16, e o alerta de compet&ecirc;ncia passa a
      ler o fechamento do PCONT. A transfer&ecirc;ncia entre estabelecimentos fica fora: a regra est&aacute; em
      decis&atilde;o.</td></tr>
    <tr><td class="mono">v1.5</td><td class="mono">04/12/2026</td>
      <td><strong>Concilia&ccedil;&atilde;o 3.10, Inconsist&ecirc;ncias 1.9 e Organiza&ccedil;&atilde;o 2.6.</strong> Entra a <strong>INC-PAG-16</strong>, reconhecido diferente do pago (fam&iacute;lia D, no produto). <strong>INC-PAG-12 a 15</strong> ganham a chave e passam a <em>no Live do tax-rs</em> (PR #54, 26/11), com a ressalva do prazo com dados reais &mdash; a CF-0 de 25/11, que as criou, n&atilde;o tinha ganhado linha aqui. INC-PAG-03 e 04 com a nota do Live; INC-ING-01 e 02 como o Live detecta (D-ATL-12); INC-CONC-01 com o DEF-08 (D-AT-conc-07). A fronteira ganha cinco linhas: a chave fora do formato, o salvamento das funcionalidades por cliente, o excedente do &oacute;rg&atilde;o (RN-CONC-28), o confronto parcela a parcela e a apropria&ccedil;&atilde;o RAD sem canal de comprovante. As frases de tela ficam no PRD (D-AT-conc-11).</td></tr>
    <tr><td class="mono">v1.4</td><td class="mono">04/12/2026</td>
      <td><strong>Calculadora da Receita Federal</strong> (Concilia&ccedil;&atilde;o 3.9, Cr&eacute;dito 3.4, Inconsist&ecirc;ncias 1.8). Novo estado <strong>no Live do tax-rs</strong>, para o tipo que o tax-rs detecta e o app n&atilde;o, e a marca <strong>live &middot; desligado</strong>, para o que depende de um recurso hoje desligado em todo cliente (a calculadora, desde o PR #93). Entram nove tipos, todos assim: <strong>INC-CONC-14 e 15</strong>, base divergente do c&aacute;lculo oficial (fam&iacute;lia B); <strong>INC-CONC-16 a 21</strong>, a fam&iacute;lia A da etapa 1 da CAPUR, que o emitente corrige em 5 dias &uacute;teis (D-AT-calc-11), com o regime sob a condi&ccedil;&atilde;o da D-CR-20; e <strong>INC-CRE-09</strong>, a classifica&ccedil;&atilde;o sem direito a cr&eacute;dito (fam&iacute;lia C, RN-CRE-30). <strong>INC-CONC-12, INC-CONC-13 e INC-CRE-08</strong> passam a <em>no produto</em>. INC-CRE-02 alinhada ao Cr&eacute;dito 3.4: expirado no raz&atilde;o, por RF. A fam&iacute;lia B deixa o r&oacute;tulo &ldquo;Fisco&rdquo; e passa a <em>Confronto com o &oacute;rg&atilde;o</em>; o texto continua dizendo qual: Receita Federal na CBS, Comit&ecirc; Gestor no IBS: est&atilde;o no cat&aacute;logo do app desde o lote 2 da parcialidade e o Live do tax-rs os detecta. INC-CONC-03 e 04 passam a ser detectadas pela etapa 1, com o crit&eacute;rio do Live (D-LI-08) quando ela n&atilde;o confere.</td></tr>
    <tr><td class="mono">v1.3</td><td class="mono">02/12/2026</td>
      <td><strong>Troca de m&eacute;todo e DFs em aberto</strong> (PRD de Contratos 2.10, F-12). Nenhum tipo novo: as tr&ecirc;s regras novas caem na fronteira ou explicam diverg&ecirc;ncias j&aacute; catalogadas. A fronteira ganha RN-CTR-24 e RN-CTR-25 (o ajuste s&oacute; com a escolha de quem grava, e s&oacute; nos DFs em aberto). <strong>INC-CAD-04</strong> passa a citar RN-CTR-23 e reconhece como leg&iacute;tima a diverg&ecirc;ncia de quem escolheu <em>S&oacute; os DFs novos</em>; INC-CAD-03 e INC-CAD-04 passam a indicar o ajuste pela grava&ccedil;&atilde;o do contrato no lugar do reprocessamento.</td></tr>
    <tr><td class="mono">v1.2</td><td class="mono">22/10/2026</td>
      <td><strong>Parcialidade do cr&eacute;dito</strong> (PRD de Cr&eacute;dito 3.3). Entram tr&ecirc;s tipos: <strong>INC-CRE-08</strong>, a parti&ccedil;&atilde;o que n&atilde;o fecha no apurado (RN-CRE-23); <strong>INC-CONC-12</strong>, o movimento n&atilde;o refletido pelo &oacute;rg&atilde;o, e <strong>INC-CONC-13</strong>, o movimento do &oacute;rg&atilde;o sem contrapartida &mdash; o complemento da C-01, de 22/10/2026 (RN-CRE-27). A glosa passa a ser inteira ou parcial (RN-CRE-28), a prescri&ccedil;&atilde;o corre por fatia apropriada (RN-CRE-26) e o estado parcial passa a ser por tributo (RN-CRE-24).</td></tr>
    <tr><td class="mono">v1.1</td><td class="mono">30/09/2026</td>
      <td>Fam&iacute;lia <strong>I &middot; Eventos fiscais</strong>, aprovada pela D-13, entra na taxonomia com os tipos no
      cat&aacute;logo do dossi&ecirc; &mdash; trinta e nove ativos depois da retirada de um pela AE-07. A fronteira ganha o
      <strong>alerta de compet&ecirc;ncia</strong> (D-14): evento confirmado em apura&ccedil;&atilde;o fechada n&atilde;o &eacute;
      inconsist&ecirc;ncia, &eacute; decis&atilde;o, e vai para a aba de Alertas.</td></tr>
    <tr><td class="mono">v1.0</td><td class="mono">25/09/2026</td>
      <td>Primeira edi&ccedil;&atilde;o. 83 ocorr&ecirc;ncias lidas nas regras de neg&oacute;cio dos dezenove PRDs
      vivos, em oito fam&iacute;lias &mdash; seis existentes e duas propostas. Se&ccedil;&atilde;o de fronteira
      com as oito regras que deliberadamente n&atilde;o produzem ocorr&ecirc;ncia. Documento gerado por
      <code>tools/gerar-catalogo-inconsistencias.py</code>.</td></tr>
  </tbody></table></div>
</div>

</div>
</body>
</html>
'''

famtab = []
for k in FAM_ORDEM:
    letra, nome, cor, desc, est = FAMILIAS[k]
    n = POR_FAM.get(k, 0)
    nv = sum(1 for e in C if e['fam'] == k and e['estado'] == 'vivo')
    nl = sum(1 for e in C if e['fam'] == k and e['estado'] == 'live')
    tag = {'vivo': u'<span class="tag ok">no produto</span>',
           'live': u'<span class="tag live">no Live do tax-rs</span>',
           'aprovado': u'<span class="tag ok">aprovada &middot; a implementar</span>'}.get(
        est, u'<span class="tag pend">proposta</span>')
    qtd = (u'39<div class="cel-reg">no dossi&ecirc;</div>' if k == 'eventos'
           else u'%d<div class="cel-reg">%d no produto%s</div>'
           % (n, nv, (u' &middot; %d s&oacute; no Live do tax-rs' % nl) if nl else ''))
    famtab.append(u'<tr><td>%s</td><td><strong>%s</strong></td><td>%s</td>'
                  u'<td class="mono">%s</td><td>%s</td></tr>'
                  % (chip(letra, cor), nome, desc, qtd, tag))

toc = ''.join(u'<li><a href="#%s"><span class="toc-num">%s</span>%s</a></li>' % (a, n, t)
              for n, t, a in TOC)

saida = HTML % dict(
    css=CSS, versao=VERSAO, data=DATA, toc=toc,
    tot=TOT, vivos=VIVOS, prop=PROP, live=LIVE, live_desl=LIVE_DESL,
    cob=int(round(VIVOS * 100.0 / TOT)),
    famtab='\n'.join(famtab),
    g=POR_FAM.get('cadastro', 0), h=POR_FAM.get('fg', 0),
    g_live=sum(1 for e in C if e['fam'] == 'cadastro' and e['estado'] == 'live'),
    gh=POR_FAM.get('cadastro', 0) + POR_FAM.get('fg', 0),
    c_crit=chip(CRIT['critica'][0], CRIT['critica'][1]),
    c_alta=chip(CRIT['alta'][0], CRIT['alta'][1]),
    c_media=chip(CRIT['media'][0], CRIT['media'][1]),
    c_baixa=chip(CRIT['baixa'][0], CRIT['baixa'][1]),
    n_crit=POR_CRIT.get('critica', 0), n_alta=POR_CRIT.get('alta', 0),
    n_media=POR_CRIT.get('media', 0), n_baixa=POR_CRIT.get('baixa', 0),
    blocos='\n'.join(bloco(m) for m in MODULOS),
    bar_crit=barras(POR_CRIT, CRIT, ['critica', 'alta', 'media', 'baixa']),
    bar_fam=barras(POR_FAM, FAM_MAPA, FAM_ORDEM),
    bar_onde=barras(POR_ONDE, ONDE, ['dentro', 'misto', 'fora']),
    o_dentro=chip(ONDE['dentro'][0], ONDE['dentro'][1]),
    o_misto=chip(ONDE['misto'][0], ONDE['misto'][1]),
    o_fora=chip(ONDE['fora'][0], ONDE['fora'][1]),
    n_dentro=POR_ONDE.get('dentro', 0), n_misto=POR_ONDE.get('misto', 0),
    n_fora=POR_ONDE.get('fora', 0),
    pct_fora=int(round((POR_ONDE.get('fora', 0) + POR_ONDE.get('misto', 0)) * 100.0 / TOT)),
    pct_ca=int(round((POR_CRIT.get('critica', 0) + POR_CRIT.get('alta', 0)) * 100.0 / TOT)),
)

for destino in (os.path.join(RAIZ, 'src', 'docs', 'catalogo-inconsistencias.html'),
                os.path.join(RAIZ, 'docs', 'docs', 'catalogo-inconsistencias.html')):
    io.open(destino, 'w', encoding='utf-8').write(saida)

print('catalogo-inconsistencias.html  %d ocorrencias  %d vivas  %d propostas  %d bytes'
      % (TOT, VIVOS, PROP, len(saida)))
cods = [e['cod'] for e in C]
assert len(cods) == len(set(cods)), 'codigo duplicado'
