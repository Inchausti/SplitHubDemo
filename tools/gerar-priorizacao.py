# -*- coding: utf-8 -*-
"""Gera src/docs/priorizacao-mvp.html a partir do Mapa de Funcionalidades.

    python tools/gerar-priorizacao.py

O mapa e a fonte da verdade do INVENTARIO; este arquivo e a fonte da verdade da
PRIORIZACAO. Ao acrescentar funcionalidade ao mapa, acrescente a faixa dela em
FAIXAS, na mesma posicao — o script falha se as duas listas divergirem, e essa
falha e proposital: e o que impede a priorizacao de envelhecer sem ninguem ver.

Desde a v3.0 (D-FA-01, D-FA-05) a faixa que vale e a da funcionalidade AGREGADA, em
tools/agregadas.json. FAIXAS e REVISOES guardam a historia do item ate a v2.28: a diferenca
entre ela e a faixa da agregada aparece na linha do item e na secao 04.

Faixas: M0 (MVP) · M1 (escala) · M2 (inteligencia).
Ver a skill priorizacao-mvp para o procedimento completo.
"""
import io
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(RAIZ, 'src', 'docs') + os.sep
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agregadas as AGR  # noqa: E402  temas, epicos e agregadas (tools/agregadas.json)

DEST = BASE + 'priorizacao-mvp.html'
XLSX = 'priorizacao-mvp.xlsx'      # planilha de revisao, gerada na mesma execucao

VERSAO = u'v3.4'
DATA = u'28/12/2026'
BASE_MAPA = u'Mapa de Funcionalidades v2.27'

# a planilha e aberta fora do site: os links para o PRD precisam ser absolutos
URL_DOCS = 'https://split-hubhq.github.io/app/docs/'


def carregar_mapa():
    """Le MODS do mapa resumido: [[indice, nome, [(funcionalidade, tipo)]]]."""
    s = io.open(BASE + 'mapa-funcionalidades.html', encoding='utf-8').read()
    blocos = re.split(r"/\* \d+ \*/ \{", s)[1:]
    out = []
    for bi, b in enumerate(blocos):
        nome = re.search(r"name:'([^']+)'", b).group(1)
        fs = re.findall(r"\{n:'([^']+)',\s*t:'(\w)'\}", b)
        out.append([bi, nome, fs])
    return out


def carregar_grupos():
    """Le GROUPS do mapa: {indice do modulo: nome do grupo}."""
    s = io.open(BASE + 'mapa-funcionalidades.html', encoding='utf-8').read()
    bloco = s[s.index('var GROUPS'):s.index('var MODS')]
    out = {}
    for nome, mods in re.findall(r"num:'([^']+)'.*?mods:\[([\d,\s]+)\]", bloco, re.S):
        for m in mods.split(','):
            out[int(m)] = nome
    return out


def carregar_detalhe():
    """Le o Mapa detalhado: {(modulo, i): {'n', 't', 'd', 'p'}}.

    O detalhado e a fonte da descricao e do vinculo com o PRD. O resumido continua
    sendo a fonte da lista; os dois precisam concordar item a item, e a geracao
    falha quando nao concordam."""
    s = io.open(BASE + 'mapa-funcionalidades-detalhado.html', encoding='utf-8').read()
    pat = re.compile(r"\{n:'((?:[^'\\]|\\.)*)',\s*t:'(\w)'(?:,\s*d:'((?:[^'\\]|\\.)*)')?"
                     r"(?:,\s*p:'((?:[^'\\]|\\.)*)')?\}")
    out = {}
    for bi, b in enumerate(re.split(r"/\* \d+ \*/ \{", s)[1:]):
        for i, m in enumerate(pat.finditer(b)):
            out[(bi, i)] = {'n': m.group(1).replace("\\'", "'"), 't': m.group(2),
                            'd': (m.group(3) or '').replace("\\'", "'"), 'p': m.group(4)}
    return out


MODS = carregar_mapa()
GRUPO_DE = carregar_grupos()
DETALHE = carregar_detalhe()

# o resumido e o detalhado precisam listar as mesmas funcionalidades, na mesma ordem
for bi, nome, fs in MODS:
    for i, (n, t) in enumerate(fs):
        d = DETALHE.get((bi, i))
        assert d and d['n'] == n, (u'mapa resumido e detalhado divergem', nome, i, n, d and d['n'])
        assert d['d'], (u'funcionalidade sem descricao no mapa detalhado', nome, n)
        assert d['p'], (u'funcionalidade sem vinculo com o PRD no mapa detalhado', nome, n)
assert len(DETALHE) == sum(len(fs) for _, _, fs in MODS), u'o detalhado tem funcionalidade que o resumido nao tem'

_PRD_CACHE = {}


def prd_info(arq):
    """Titulo, blocos F e secoes de um PRD, para montar e conferir o link."""
    if arq not in _PRD_CACHE:
        caminho = BASE + arq
        assert os.path.exists(caminho), (u'PRD inexistente no vinculo', arq)
        s = io.open(caminho, encoding='utf-8').read()
        titulo = re.search(r'<title>PRD — ([^·<]+)', s)
        blocos = {}
        for m in re.finditer(r'<div class="feat" id="([^"]+)"[^>]*>\s*<div class="feat-hdr">\s*'
                             r'<span class="feat-id">([^<]+)</span>\s*<span class="feat-name">(.*?)</span>', s, re.S):
            blocos[m.group(1)] = (m.group(2).strip(), re.sub(r'<[^>]+>', '', m.group(3)).strip())
        secoes = {m.group(1): re.sub(r'<[^>]+>', '', m.group(2)).strip()
                  for m in re.finditer(r'id="(s\d+)".*?sec-title">([^<]+)', s, re.S)}
        # linhas de requisito e de regra com ancora (id="rf-ing-026", id="rn-ing-08"): o destino e o comeco do texto
        outras = {}
        for m in re.finditer(r'<tr id="((?:rf|rn)-[a-z]+-\d+)">\s*<td[^>]*>[^<]*</td>\s*<td>(.*?)</td>', s, re.S):
            t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', m.group(2))).strip()
            outras[m.group(1)] = (t[:90].rsplit(' ', 1)[0] + u'…') if len(t) > 90 else t
        _PRD_CACHE[arq] = {'titulo': titulo.group(1).strip() if titulo else arq, 'blocos': blocos, 'secoes': secoes,
                           'outras': outras}
    return _PRD_CACHE[arq]


def resolver_vinculo(p):
    """Interpreta o campo p do mapa. Link que nao leva a lugar nenhum derruba a geracao.

    Devolve {'nivel', 'href', 'rotulo', 'fid', 'destino'}:
      bloco   prd-x.html#f-04   secao   prd-x.html#s08   externo  https://...
      lacuna  !prd-x.html       sem     -"""
    if p == '-':
        return {'nivel': 'sem', 'href': None, 'rotulo': u'Sem PRD', 'fid': u'', 'destino': u''}
    if p.startswith('http'):
        return {'nivel': 'externo', 'href': p, 'rotulo': u'PRD do módulo, publicado à parte', 'fid': u'', 'destino': u''}
    if p.startswith('!'):
        info = prd_info(p[1:])
        return {'nivel': 'lacuna', 'href': p[1:], 'rotulo': u'Não descrita no PRD de ' + info['titulo'],
                'fid': u'', 'destino': u''}
    if '#' not in p:
        # link para o PRD inteiro, sem ancora: aponta o documento, sem destino interno
        info = prd_info(p)
        return {'nivel': 'prd', 'href': p, 'rotulo': u'PRD de ' + info['titulo'], 'fid': u'', 'destino': u''}
    arq, anc = p.split('#', 1)
    info = prd_info(arq)
    if anc in info['blocos']:
        fid, fnome = info['blocos'][anc]
        return {'nivel': 'bloco', 'href': p, 'rotulo': u'PRD de ' + info['titulo'], 'fid': fid, 'destino': fnome}
    if anc in info['secoes']:
        return {'nivel': 'secao', 'href': p, 'rotulo': u'PRD de ' + info['titulo'],
                'fid': u'Seção ' + anc[1:], 'destino': info['secoes'][anc]}
    if anc in info['outras']:
        # requisito ou regra com ancora propria (ex.: rn-ing-08): o link leva a linha da tabela
        return {'nivel': 'secao', 'href': p, 'rotulo': u'PRD de ' + info['titulo'],
                'fid': anc.upper(), 'destino': info['outras'][anc]}
    raise AssertionError((u'ancora inexistente no PRD', p))

# faixa por modulo: lista com a faixa de cada funcionalidade, na ordem do mapa
FAIXAS = {
    0: ['M0','M2','M2','M2','M0','M0','M1','M1'],
    1: ['M0','M0','M0','M0','M2','M0','M2','M2','M2','M0','M0','M0','M0','M0','M1','M1','M1','M1','M1','M1','M0','M0','M0','M0',
        # v2.19: o detalhe do DF e do RF (AV-DF, AV-RF e AV-HU no app), que era NOVAS, e o direito ao credito (calculadora)
        'M0','M0','M0','M0','M0','M0','M0','M0','M0','M0','M1',
        'M2',   # v2.21: Visao Geral por valor de parcela
        'M1'],   # v3.4: fato gerador (EP-09.6)
    2: ['M0','M0','M1','M1','M0','M1','M1','M1','M1','M1',
        'M1','M1',   # v2.21: detalhe com abas e particao do debito
        'M1'],   # v3.4: fato gerador (EP-09.6)
    3: ['M0','M0','M0','M0','M1','M1','M1','M0','M0','M1','M1','M0','M0','M0','M1',
        'M1','M1','M1','M1'],   # v2.21: cancelar guia, a recuperar, cartoes de situacao, abrir a guia (D-PAG-08, D-PAG-09)
    4: ['M0','M0','M0','M0','M0','M1','M0','M1','M0','M1','M1','M1','M1','M1','M1','M1','M1','M2','M1','M1','M1','M1','M1','M1','M2','M1','M1','M1','M0','M0','M0','M0','M0','M0','M0','M1','M1','M1','M0','M0','M0','M1','M1','M0','M0','M0','M0','M0','M1','M1','M1','M2','M2','M1','M1'],   # v3.3: roteamento e fila por subgrupo
    5: ['M0','M0','M0','M0','M0','M0','M0','M1','M1','M1','M2',
        'M0','M2',
        'M0',   # v2.19: Simples sem IBSCBSTot (D-AT-calc-07) e aviso do XSD (D-AT-calc-03)
        'M0'],   # v2.28: transferência entre estabelecimentos, construída no Live do tax-rs
    6: ['M2','M2','M2','M2','M2','M2','M2','M1','M1','M1','M1','M1','M2'],
    7: ['M2','M2','M2','M2','M2','M2','M1','M1','M1'],
    8: ['M0','M0','M0','M0','M0','M1','M0','M1','M1','M2','M1'],
    9: ['M0','M0','M1','M0','M2','M0','M0','M0','M0','M0','M0','M0','M1','M1',
        'M1',
         'M1'],   # v2.19: regime cadastro x observado
    10: ['M0','M2','M0','M1','M1',
         'M1','M1','M1','M1',   # v2.20: funcionalidades por cliente (D-AT-cad-01)
         'M1',   # v3.1: limpeza do movimento do cliente (D104 do tax-rs)
         'M1','M1','M1'],   # v3.3: subgrupos econômicos (EP-28.5)
    11: ['M0','M0','M1','M1','M1','M1','M1','M0','M1','M1','M0','M1','M1','M1','M2'],
    12: ['M0','M0','M0','M0','M0','M0','M0','M0','X','X','M1','M1','M2','M2','M1','M2'],
    13: ['M0','M1','M1','M1','M1','M1','M0','M0','M1','M1','M1','M0','M1','M1','M1','M1','M1'],   # v3.3: subgrupo na política RAD
    14: ['M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M1','M2','M1','M1'],
    15: ['M0','M0','M0','M0','M1','M0','M0','M1','M1',   # v2.20: na posicao 6, a listagem com a jornada (D-AT-conc-03) no lugar da F-06 retirada (D-AT-conc-04)
         'M1','M1','M1','M1','M1','M1','M1',   # v2.19: etapa 1 da CAPUR (calculadora); pausa pela D-AT-calc-05
         'M1',   # v2.20: conciliacao parcela a parcela por tributo
         'M0'],   # v3.1: importacao do arquivo da apuracao assistida da CBS (D105 do tax-rs)
    16: ['M0','M1','M0','M0','M0','M0','M1','M1','M1','M1','M1','M1','M1','M1','M1'],
    17: ['M2','M2','M2','M2','M2'],
    18: ['M1','M1','M1','M1','M1','M0','M0','M0','M0','M0','M0','M1',
         'M1','M1','M1','M1','M1','M2','M2','M1','M1','M1','M1','M1','M1',   # v2.26: automações do Demo do tax-rs (F-14 a F-26)
         'M0','M1'],   # v3.4: motor (era NOVAS) e tela de escolha
    19: ['M1','M1','M1','M1','M1','M0','M1','M1','M1','M2','M1','M1','M1'],
    20: ['M1','M2','M1','M1','M1','M1','M1','M1','M1','M2','M1','M1','M1','M1','M1'],
    21: ['M0','M0','M0','M1','M0','M1','M0','M1','M0','M1','M1','M1','M2','M1','M1','M2','M1','M1','M2','M1'],
    22: ['M1'] * 28,   # v3.4: lote 3 (EP-13.5) e o 112150 na competência (EP-09.6)
    23: ['M2', 'M2', 'M2'],   # v2.19: Ferramentas fiscais (D-AT-calc-02)
    24: ['M0'] * 16 + ['M1', 'M1', 'M2'],   # v2.25: Suporte SplitHub, sem SLA no M0 (D-REC-00)
}

# ── revisoes de faixa ──────────────────────────────────────────────────────
# FAIXAS acima e a atribuicao original; aqui ficam as revisoes feitas depois,
# por quem revisou. A faixa anterior nao e declarada: e lida de FAIXAS na hora
# de aplicar, para o registro nunca divergir do que estava valendo.
# (modulo, trecho do nome da funcionalidade, nova faixa)
REVISOES = [
    (u'Revisão de priorização', u'Toshio', u'15/09/2026', [
        (u'Créditos IBS/CBS', u'Top 5 e Top 10 fornecedores', 'M0'),
        (u'Pagamentos RAD', u'Gestão de colunas e exportação CSV', 'M1'),
        (u'Pagamentos RAD', u'Aba Execução Programada', 'M0'),
        (u'Inconsistências', u'Filtros multiselect por tipo e DF', 'M1'),
        (u'Inconsistências', u'Atribuição de responsável', 'M0'),
        (u'Inteligência', u'Score de risco por fornecedor', 'M0'),
        (u'Inteligência', u'Critério: créditos em risco', 'M0'),
        (u'Inteligência', u'badge verde', 'M0'),
        (u'Inteligência', u'Ranking Top 5 Melhores e Top 5 Piores', 'M0'),
        (u'Inteligência', u'Mapa de bolhas risco', 'M0'),
        (u'Contratos', u'Modelo Split Payment', 'M2'),
        (u'Fornecedores', u'Revogação com motivo e trilha', 'M1'),
        (u'Fornecedores', u'Pré-visualização e relatório da importação', 'M1'),
        (u'Portal Fornecedor', u'Envio de comprovante RAD/PIX', 'M0'),
        (u'Execução RAD', u'Orquestração por CNPJ', 'M0'),
        (u'Execução RAD', u'Orquestração por contrato', 'M0'),
        (u'Execução RAD', u'Auditoria com diff campo a campo', 'M0'),
        (u'Integrações', u'Catálogo dos seis contextos da API', 'M0'),
        (u'Integrações', u'Comprovantes recebidos do ERP', 'M0'),
        (u'Conciliação', u'Próxima ação sugerida por documento', 'M0'),
        (u'Conciliação', u'Recorte por múltiplos períodos', 'M0'),
        (u'Automações', u'Integração ITSM por evento', 'M2'),
        (u'Usuários e Acessos', u'Painel de acessos externos', 'M0'),
    ]),
    (u'Roadmap planejado de dezembro', u'Vitor', u'08/12/2026', [
        (u'Eventos fiscais', u'Esteira de eventos fiscais', 'M0'),
        (u'Eventos fiscais', u'Estado por tributo, sem somar CBS e IBS', 'M0'),
        (u'Eventos fiscais', u'Filtros e busca da esteira', 'M0'),
        (u'Eventos fiscais', u'Detalhe do evento em quatro fases', 'M0'),
        (u'Eventos fiscais', u'Confirmação por órgão', 'M0'),
        (u'Eventos fiscais', u'Divergência sem valor aplicado', 'M0'),
        (u'Eventos fiscais', u'Pedido de evento no detalhe do documento', 'M0'),
        (u'Eventos fiscais', u'Emissão pelo ERP por webhook', 'M0'),
        (u'Eventos fiscais', u'Nota de ajuste com aceite, rejeição e cancelamento', 'M0'),
        (u'Eventos fiscais', u'Configuração de eventos fiscais', 'M0'),
        (u'Eventos fiscais', u'Transmissão direta à SEFAZ', 'M0'),
        (u'Eventos fiscais', u'Importação de eventos por CSV', 'M0'),
        (u'Eventos fiscais', u'Eventos e linha do tempo fiscal no documento', 'M0'),
    ]),
    (u'Recorte sem SLA (PRD R-525)', u'Vitor', u'15/12/2026', [
        (u'Inconsistências', u'Diagnóstico guiado — árvore de decisão', 'M0'),
        (u'Inconsistências', u'Filtros multiselect por tipo e DF', 'M0'),
        (u'Inconsistências', u'Família Ressarcimento de inconsistências', 'M0'),
        (u'Inconsistências', u'Ocorrência de falha de integração com o ERP', 'M0'),
        (u'Inconsistências', u'DF sem registro na apuração assistida', 'M0'),
        (u'Inconsistências', u'Registro na apuração assistida sem DF', 'M0'),
        (u'Inconsistências', u'Catálogo tipificado em sete famílias', 'M0'),
        (u'Inconsistências', u'Prioridade calculada por valor em risco e prazo', 'M0'),
        (u'Inconsistências', u'Reabertura pela reincidência da mesma causa', 'M0'),
        (u'Inconsistências', u'Responsável e prazo por família de ocorrência', 'M0'),
        (u'Inconsistências', u'Reenvio do evento a partir da ocorrência', 'M0'),
        (u'Inconsistências', u'Volume financeiro em risco como indicador', 'M0'),
        (u'Inconsistências', u'Filtro por família de inconsistência', 'M0'),
        (u'Inconsistências', u'Coluna Família na listagem de ocorrências', 'M0'),
        (u'Inconsistências', u'Filtro de família e de tipo no kanban', 'M0'),
        (u'Inconsistências', u'Evento fiscal ou nota de ajuste como ação', 'M0'),
        (u'Inconsistências', u'Prévia do efeito antes de pedir o evento', 'M0'),
        (u'Inconsistências', u'Inconsistência acompanha a solicitação do evento', 'M0'),
        (u'Inconsistências', u'Ocorrências da família I, uma por tributo', 'M0'),
        (u'Inconsistências', u'Alertas de competência', 'M0'),
        (u'Inconsistências', u'Testar uma combinação de roteamento', 'M0'),
        (u'Inconsistências', u'Matriz de cobertura do roteamento', 'M0'),
        (u'Inconsistências', u'Redistribuição de chamados', 'M0'),
        (u'Inconsistências', u'Ações para resolver no card', 'M0'),
        (u'Inconsistências', u'Sugestão de classificação na ocorrência', 'M0'),
        (u'Inconsistências', u'Dashboard de atendimento', 'M0'),
        (u'Inconsistências', u'Ocorrência com grupo e SLA no detalhe do documento', 'M0'),
        (u'Inconsistências', u'Indicadores por grupo', 'M0'),
        (u'Inconsistências', u'Tipos de SLA', 'M1'),
        (u'Inconsistências', u'Regras de SLA e SLA padrão por família', 'M1'),
        (u'Inconsistências', u'Relógio de SLA na ocorrência', 'M1'),
    ]),
]


def _norm(t):
    import unicodedata
    t = unicodedata.normalize('NFKD', t.lower())
    t = u''.join(c for c in t if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', ' ', t).strip()


def aplicar_revisoes():
    """Aplica REVISOES sobre FAIXAS. Devolve (faixas, historico).

    Falha quando o nome nao casa com exatamente uma funcionalidade do modulo:
    nome que mudou no mapa tem de ser corrigido aqui, nao ignorado em silencio.
    """
    fx = {bi: list(v) for bi, v in FAIXAS.items()}
    hist = []
    for titulo, autor, data, itens in REVISOES:
        for mod, trecho, para in itens:
            alvo = [m for m in MODS if _norm(m[1]) == _norm(mod)]
            assert len(alvo) == 1, (u'modulo da revisao nao resolvido', mod, len(alvo))
            bi, nome, fs = alvo[0]
            hits = [i for i, (n, _t) in enumerate(fs) if _norm(trecho) in _norm(n)]
            assert len(hits) == 1, (u'funcionalidade da revisao nao resolvida', nome, trecho, len(hits))
            i = hits[0]
            de = fx[bi][i]
            fx[bi][i] = para
            hist.append({'bi': bi, 'i': i, 'modulo': nome, 'func': fs[i][0],
                         'de': de, 'para': para, 'autor': autor, 'data': data, 'titulo': titulo})
    return fx, hist


FAIXAS_REV, REV_HIST = aplicar_revisoes()
HIST_ITEM = {}
for h in REV_HIST:
    HIST_ITEM.setdefault((h['bi'], h['i']), []).append(h)

CORES = {'M0': 'teal', 'M1': 'info', 'M2': 'ref'}
ROTULO = {'M0': 'M0', 'M1': 'M1', 'M2': 'M2', 'X': 'Fora'}

# funcionalidades que NAO existem no produto e entram na priorizacao mesmo assim
NOVAS = {
    18: [
        (u'Envio de e-mail transacional', 'c', 'M0', None,
         u'Provedor de envio, com registro de entrega e devolução. Serve à régua e também ao convite do fornecedor, '
         u'que hoje é simulado na tela. Sem ele, régua ativa é régua que não cobra ninguém.'),
    ],
    11: [
        (u'Painel inicial do fornecedor', 'g', 'M0', None,
         u'O que ele deve, o que já foi recolhido e o que vence a seguir, em quatro números. É a tela que responde '
         u'“preciso fazer alguma coisa hoje?” antes de qualquer listagem.'),
        (u'Comprovantes de pagamento disponíveis ao fornecedor', 'l', 'M0', None,
         u'Quando o adquirente recolhe — por RAD ou por recolhimento assumido —, o comprovante fica disponível ao '
         u'fornecedor no próprio documento. Hoje o fluxo existe só na direção contrária: o fornecedor envia o dele.'),
    ],
    14: [
        (u'Integração com a Receita Federal — CBS', 'c', 'M0', 'P1',
         u'Apuração assistida da CBS na Plataforma da RFB: autenticação, solicitação e retirada do resultado '
         u'apurado por período. É a metade federal do confronto que hoje a conciliação simula.'),
        (u'Integração com o Comitê Gestor — IBS', 'c', 'M0', 'P1',
         u'Apuração assistida do IBS no CG-IBS: credencial própria, recebimento por webhook e arquivo diferencial, '
         u'com a conta corrente fiscal por operação. É a outra metade do confronto.'),
        (u'Integração RAD', 'a', 'M0', 'P1',
         u'Geração e liquidação da guia de recolhimento pelo adquirente junto ao órgão arrecadador, com retorno do '
         u'pagamento. A emissão real pelo órgão ainda não existe.'),
        (u'Integração Databricks para comprovantes', 'c', 'M0', 'P2',
         u'Ingestão de comprovantes de recolhimento a partir do lakehouse do cliente, em vez de upload arquivo a '
         u'arquivo. É o que alimenta a conciliação financeira em volume.'),
    ],
    12: [(u'Login próprio por e-mail e senha', 'a', 'M0', 'P1',
          u'E-mail e senha da própria pessoa, em provedor de identidade gerenciado, com convite, primeiro acesso, '
          u'recuperação de senha, sessão de 30 minutos sem uso e trilha de entrada. Não existe no produto: hoje o acesso '
          u'é uma senha no código. Entrou no MVP pela D20, no lugar do SSO.'),
         (u'Login via SSO corporativo', 'a', 'M1', None,
          u'Entrada pelo provedor de identidade da empresa (SAML 2.0 ou OIDC), com provisionamento e revogação '
          u'vindos de lá pelo SCIM. Fase 2 da gestão de usuários (D-USR-08); desceu do M0 pela D20.')],
}

# ja estao no mapa, porque foram para os PRDs, mas ainda nao existem no produto: mantem o selo Novo (regra de 28/12/2026)
NOVO_NO_MAPA = {
    u'Subgrupos econômicos',
    u'Subgrupo no filtro global do cabeçalho',
    u'Coluna e filtro de subgrupo nas listagens',
    u'Roteamento e fila por subgrupo econômico',
    u'Subgrupo econômico na política RAD',
    u'Saldo após eventos no registro fiscal',
    u'Fase, origem do estado e marcos do crédito',
    u'Efeito de evento no débito',
    u'Competência a recalcular no PCONT',
    u'Três pontas na conciliação',
    u'O 112110 no recolhimento assumido',
}

# vinculo com o PRD das funcionalidades que ainda nao existem
NOVAS_PRD = {
    u'Login próprio por e-mail e senha': 'prd-organizacao.html#s15',
    u'Login via SSO corporativo': 'prd-organizacao.html#s15',
}

# contextos da API (src/js/integracoes.js), com a faixa de cada um
CONTEXTOS = [
    (u'Ingestão de documentos fiscais', u'entrada', 'M0',
     u'<code>POST /v1/dfs</code> individual e em lote, consulta e correção. É a porta de entrada do documento — '
     u'sem ela, todo piloto começa por upload de arquivo.'),
    (u'RAD ↔ ERP', u'as duas direções', 'M0',
     u'<code>rad.darf_recebida</code> leva a guia ao ERP; <code>POST /v1/rad/proofs</code> traz o comprovante de volta. '
     u'É o contexto que fecha o ciclo financeiro sem digitação.'),
    (u'Garantia de crédito', u'saída', 'M0',
     u'<code>credito.status_alterado</code> e <code>debito.status_alterado</code> — o ciclo de vida do crédito, '
     u'com o documento que o consumiu e os créditos que abateram cada débito. É o que a contabilidade do cliente consome.'),
    (u'Base de fornecedores', u'entrada', 'M1',
     u'Cadastro por API. No M0 o fornecedor é cadastrado na tela — o volume de um piloto não justifica a integração.'),
    (u'Contratos entre CNPJs', u'entrada', 'M1',
     u'Contrato por API. Mesma lógica: no M0 o contrato é cadastrado na tela, e é ele que define quem recolhe.'),
    (u'Automações', u'saída', 'M1',
     u'<code>automation.executed</code> e <code>automation.failed</code>. Acompanha o módulo de Automações, que é M1 inteiro.'),
]

# ── contagens ──────────────────────────────────────────────────────────────
TIT_AGR, AUT_AGR, DATA_AGR = u'Faixa pela funcionalidade agregada', u'Vitor', u'22/12/2026'
INFO = {}      # (modulo, i) -> tipo, descricao e vinculo resolvido
ITEM = {}      # (nome do modulo, funcionalidade) -> tudo que a linha mostra
NOVAS_N = 0
for (bi, i), d in DETALHE.items():
    INFO[(bi, i)] = {'t': d['t'], 'd': d['d'], 'v': resolver_vinculo(d['p'])}
for bi, nome, fs in MODS:
    f = list(FAIXAS_REV[bi])
    assert len(f) == len(fs), (bi, nome, len(f), len(fs))
    linhas = [(n, t, n in NOVO_NO_MAPA, fx, u'') for (n, t), fx in zip(fs, f)]
    for (n, t, fx, pr, d) in NOVAS.get(bi, []):
        INFO[(bi, len(linhas))] = {'t': t, 'd': d, 'v': resolver_vinculo(NOVAS_PRD.get(n, '-'))}
        linhas.append((n, t, True, fx, pr or u''))
        NOVAS_N += 1
    for i, (n, t, novo, fx, pr) in enumerate(linhas):
        ITEM[(nome, n)] = {'bi': bi, 'i': i, 'mod': nome, 'n': n, 't': t, 'novo': novo, 'de': fx, 'pr': pr}
AGR.conferir(list(ITEM))

# a faixa da agregada vale para todos os itens dela; o que mudou entra no historico do item
MUDOU = []
for k, x in ITEM.items():
    x['ag'] = AGR.AG[AGR.DE_ITEM[k]]
    x['fx'] = x['ag']['faixa']
    x['hist'] = list(HIST_ITEM.get((x['bi'], x['i']), []))
    if x['fx'] != x['de']:
        h = {'modulo': x['mod'], 'func': x['n'], 'de': x['de'], 'para': x['fx'], 'autor': AUT_AGR,
             'data': DATA_AGR, 'titulo': TIT_AGR, 'ag': x['ag']['id']}
        x['hist'].append(h)
        MUDOU.append(h)
# o total oficial e o das agregadas (D-FA-02)
tot = {'M0': 0, 'M1': 0, 'M2': 0}
for a in AGR.AGREGADAS:
    tot[a['faixa']] += 1
TOTAL = sum(tot.values())
N_ITENS = len(ITEM)
ITENS_M0 = sum(x['fx'] == 'M0' for x in ITEM.values())
ITENS_M0_ANTES = sum(x['de'] == 'M0' for x in ITEM.values())
DO_MAPA = N_ITENS - NOVAS_N
N_MODS = len(MODS)   # contado, nunca escrito a mao: o numero ja envelheceu uma vez
for arq in ('mapa-funcionalidades.html', 'mapa-funcionalidades-detalhado.html'):
    AGR.gravar_no_mapa(BASE + arq, [(nome, [n for n, _t in fs]) for _bi, nome, fs in MODS])


def pct(n):
    return int(round(100.0 * n / TOTAL))


TIPO_ROTULO = {'l': u'Listagem', 'a': u'Ação', 'r': u'Risco/Inc.', 'g': u'Analítico', 'c': u'Configuração',
               'p': u'Transversal'}


def linha_expansivel(x):
    """A linha fechada diz o nome e o tipo; aberta, traz a descricao, a historia da faixa e o PRD."""
    info = INFO[(x['bi'], x['i'])]
    mud = [h for h in x['hist'] if h['de'] != h['para']]
    rv = u''
    if mud:
        rv = (u' <span class="rev-tag" title="%s">%s → %s</span>'
              % (u' · '.join(u'%s → %s, %s, %s' % (ROTULO[h['de']], ROTULO[h['para']], h['autor'], h['data']) for h in mud),
                 ROTULO[mud[-1]['de']], ROTULO[mud[-1]['para']]))
    nv = u' <span class="chip warn">Novo</span>' if x['novo'] else u''
    if x['hist']:
        faixa = u'; '.join((u'%s → %s · %s · %s · %s' % (ROTULO[h['de']], ROTULO[h['para']], h['titulo'], h['autor'], h['data']))
                           if h['de'] != h['para'] else (u'%s, confirmada · %s · %s' % (ROTULO[h['para']], h['autor'], h['data']))
                           for h in x['hist'])
    else:
        faixa = u'%s desde a proposta original' % ROTULO[x['fx']]
    meta = [u'<span><b>Módulo</b> %s</span>' % x['mod'],
            u'<span><b>Tipo</b> %s</span>' % TIPO_ROTULO.get(info['t'], info['t']),
            u'<span><b>Origem</b> %s</span>' % (u'Nova — ainda não existe no produto' if x['novo'] else u'Mapa'),
            u'<span><b>Faixa</b> %s</span>' % faixa]
    if x['pr']:
        meta.append(u'<span><b>Ordem de construção</b> %s</span>' % x['pr'])
    v = info['v']
    if v['nivel'] in ('bloco', 'secao'):
        lk = (u'<a class="prd-link" href="%s" target="_blank" rel="noopener">Descrição completa no %s '
              u'<span class="fid">%s</span> %s ↗</a>' % (v['href'], v['rotulo'], v['fid'], v['destino']))
    elif v['nivel'] == 'externo' or v['nivel'] == 'prd':
        lk = u'<a class="prd-link" href="%s" target="_blank" rel="noopener">%s ↗</a>' % (v['href'], v['rotulo'])
    elif v['nivel'] == 'lacuna':
        lk = u'<span class="prd-sem">%s — <a href="%s" target="_blank" rel="noopener">abrir o PRD ↗</a></span>' % (
            v['rotulo'], v['href'])
    else:
        lk = u'<span class="prd-sem">%s</span>' % (u'Sem PRD — ainda não especificada' if x['novo'] else u'Sem PRD')
    prs = u'<span class="pr">%s</span>' % x['pr'] if x['pr'] else u''
    return (u'<li><details class="fd%s"><summary><span class="chev" aria-hidden="true">▶</span>'
            u'%s<span class="nm">%s%s%s</span><span class="fd-mod">%s</span></summary>'
            u'<div class="fd-body"><div class="fd-desc">%s</div><div class="fd-meta">%s</div>%s</div></details></li>'
            % (' is-m0' if x['fx'] == 'M0' else '', prs, x['n'], nv, rv, x['mod'], info['d'], u''.join(meta), lk))


def ancora(ag):
    return ag.lower().replace('.', '-')


def agregada(a):
    """Uma funcionalidade agregada: a faixa e dela; os itens ficam dentro."""
    n = len(AGR.itens(a))
    lis = []
    for g in a['grupos']:
        if len(a['grupos']) > 1:
            lis.append(u'<li class="ag-sub">%s</li>' % g['nome'])
        lis += [linha_expansivel(ITEM[tuple(i)]) for i in g['itens']]
    return (u'<details class="ag%s" id="%s"><summary><span class="chev" aria-hidden="true">▶</span>%s'
            u'<span class="ag-id">%s</span><span class="ag-nm">%s</span><span class="ag-n">%d ite%s</span>'
            u'<span class="ag-ent">%s</span></summary><ul class="fx-list">%s</ul></details>'
            % (u' is-m0' if a['faixa'] == 'M0' else u'', ancora(a['id']), chip(a['faixa']), a['id'], a['nome'], n,
               u'm' if n == 1 else u'ns', u' '.join(g['entrega'] for g in a['grupos']), u''.join(lis)))


def chip(faixa):
    return u'<span class="chip %s">%s</span>' % (CORES[faixa], ROTULO[faixa])


# ── head reaproveitado ─────────────────────────────────────────────────────
src = io.open(BASE + 'duplicata-escritural-rad-validacao.html', encoding='utf-8').read()
head = src[:src.index('</head>')]
head = head.replace(u'<title>Duplicata Escritural — Validação RAD · SplitHub</title>',
                    u'<title>Priorização para o MVP · SplitHub</title>')

EXTRA = u"""
/* ── Barra de faixas ── */
.faixa-bar { display: flex; height: 34px; border-radius: 8px; overflow: hidden; border: 1px solid var(--brd); margin: 18px 0 10px; }
.faixa-seg { display: flex; align-items: center; justify-content: center; font-size: 11px; font-weight: 800; color: var(--sur); }
.seg-m0 { background: var(--teal); }
.seg-m1 { background: var(--blue); }
.seg-m2 { background: var(--purple); }
.seg-x  { background: var(--txt3); }
.faixa-key { display: flex; flex-wrap: wrap; gap: 16px; font-size: 11.5px; color: var(--txt2); }
.faixa-key span b { color: var(--txt1); }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 6px; }

/* ── Módulo ── */
.mod { background: var(--sur); border: 1px solid var(--brd); border-radius: 10px; margin: 14px 0; box-shadow: var(--shadow-sm); overflow: hidden; }
.mod-hdr { display: flex; flex-wrap: wrap; align-items: baseline; gap: 10px; padding: 13px 18px; background: var(--sur2); border-bottom: 1px solid var(--brd); }
.mod-name { font-size: 13.5px; font-weight: 700; color: var(--txt1); }
.mod-count { font-size: 11px; color: var(--txt3); font-weight: 600; margin-left: auto; white-space: nowrap; }
.mod-note { padding: 12px 18px 4px; font-size: 12.5px; color: var(--txt2); }
.mod-list { list-style: none; padding: 8px 18px 16px; display: flex; flex-direction: column; gap: 0; }
.mod-list li { display: flex; gap: 10px; align-items: baseline; padding: 6px 0; border-bottom: 1px solid var(--brd); font-size: 12.5px; color: var(--txt2); min-width: 0; }
.mod-list li:last-child { border-bottom: none; }
.mod-list .fx { flex-shrink: 0; width: 42px; }
.mod-list .pr { flex-shrink: 0; width: 24px; font-family: 'JetBrains Mono', monospace; font-size: 10.5px; font-weight: 700; color: var(--txt3); }
.mod-list .nm { min-width: 0; overflow-wrap: anywhere; }
.mod-list li.is-m0 .nm { color: var(--txt1); font-weight: 600; }

/* ── Linha expansível ── */
.fx-list { list-style: none; margin: 0; padding: 4px 18px 14px; }
.fx-list > li { border-bottom: 1px solid var(--brd); }
.fx-list > li:last-child { border-bottom: none; }
.fd > summary { list-style: none; display: flex; gap: 10px; align-items: baseline; padding: 7px 0; cursor: pointer; font-size: 12.5px; color: var(--txt2); min-width: 0; }
.fd > summary::-webkit-details-marker { display: none; }
.fd > summary:focus-visible { outline: 2px solid var(--teal); outline-offset: 2px; border-radius: 4px; }
.fd > summary .chev { flex-shrink: 0; width: 12px; color: var(--txt3); font-size: 10px; transition: transform .15s; }
.fd[open] > summary .chev { transform: rotate(90deg); color: var(--teal); }
.fd > summary .fx { flex-shrink: 0; width: 42px; }
.fd > summary .pr { flex-shrink: 0; width: 24px; font-family: 'JetBrains Mono', monospace; font-size: 10.5px; font-weight: 700; color: var(--txt3); }
.fd > summary .nm { min-width: 0; flex: 1; overflow-wrap: anywhere; }
.fd.is-m0 > summary .nm { color: var(--txt1); font-weight: 600; }
.fd > summary:hover .nm { color: var(--teal); }
.fd-body { margin: 0 0 12px 64px; padding: 10px 14px; background: var(--sur2); border-left: 2px solid var(--teal); border-radius: 0 6px 6px 0; font-size: 12.5px; color: var(--txt2); }
.fd-desc { color: var(--txt1); line-height: 1.55; }
.fd-meta { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 8px; font-size: 11px; color: var(--txt3); }
.fd-meta b { color: var(--txt2); font-weight: 600; }
.prd-link { display: inline-flex; flex-wrap: wrap; align-items: baseline; gap: 6px; margin-top: 9px; font-size: 11.5px; font-weight: 600; color: var(--teal); text-decoration: none; border-bottom: 1px dotted var(--teal); }
.prd-link:hover { border-bottom-style: solid; }
.prd-link .fid { font-family: 'JetBrains Mono', monospace; font-size: 10.5px; font-weight: 800; }
.prd-sem { display: inline-block; margin-top: 9px; font-size: 11.5px; font-weight: 600; color: var(--amber); }
.prd-sem a { color: var(--amber); }
.mod-tools { display: flex; flex-wrap: wrap; gap: 8px; padding: 8px 18px 0; }
.mini-btn { font-size: 11px; font-weight: 600; color: var(--teal); background: none; border: 1px solid var(--brd); border-radius: 20px; padding: 3px 11px; cursor: pointer; }
.mini-btn:hover { border-color: var(--teal); }
.mini-btn:focus-visible { outline: 2px solid var(--teal); outline-offset: 2px; }
@media (max-width: 600px) { .fd-body { margin-left: 0; } }
@media (prefers-reduced-motion: reduce) { .fd > summary .chev { transition: none; } }

/* ── Tema, épico e agregada (v3.0) ── */
.tema { margin: 30px 0 0; scroll-margin-top: 16px; }
.tema-hdr { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 12px; padding-bottom: 8px; border-bottom: 2px solid var(--teal); }
.tema-id { font-family: 'JetBrains Mono', monospace; font-size: 12px; font-weight: 800; color: var(--teal); }
.tema-nm { font-size: 16px; font-weight: 800; color: var(--txt1); }
.tema-perg { font-size: 12.5px; color: var(--txt2); margin: 8px 0 0; }
.mod-name .ag-id { margin-right: 6px; }
.ag-id { flex-shrink: 0; font-family: 'JetBrains Mono', monospace; font-size: 10.5px; font-weight: 700; color: var(--txt3); }
.ag { border-top: 1px solid var(--brd); scroll-margin-top: 16px; }
.ag > summary { list-style: none; display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; padding: 10px 18px; cursor: pointer; }
.ag > summary::-webkit-details-marker { display: none; }
.ag > summary:focus-visible { outline: 2px solid var(--teal); outline-offset: -2px; }
.ag > summary .chev { width: 12px; color: var(--txt3); font-size: 10px; transition: transform .15s; }
.ag[open] > summary .chev { transform: rotate(90deg); color: var(--teal); }
.ag > summary .chip { min-width: 34px; text-align: center; }
.ag-nm { flex: 1 1 200px; min-width: 0; font-size: 13px; font-weight: 600; color: var(--txt2); }
.ag.is-m0 .ag-nm { color: var(--txt1); font-weight: 700; }
.ag > summary:hover .ag-nm { color: var(--teal); }
.ag-n { font-size: 11px; font-weight: 600; color: var(--txt3); white-space: nowrap; }
.ag-ent { flex-basis: 100%; padding-left: 66px; font-size: 12.5px; color: var(--txt2); }
.ag > .fx-list { padding-left: 40px; background: var(--sur); }
.fx-list > li.ag-sub { font-size: 11.5px; font-weight: 700; color: var(--txt2); padding: 12px 0 4px; }
.fd-mod { flex-shrink: 0; font-size: 11px; color: var(--txt3); }
.tot-l { font-weight: 700; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
.rev-tab table { min-width: 720px; }
.rev-tab td { word-break: normal; overflow-wrap: normal; }
.rev-tab a { color: var(--teal); }
@media (max-width: 600px) { .ag-ent { padding-left: 22px; } .ag > .fx-list { padding-left: 18px; } .fd-mod { display: none; } }
@media (prefers-reduced-motion: reduce) { .ag > summary .chev { transition: none; } }

/* ── Revisão de faixa ── */
.rev-tag { display: inline-block; font-family: 'JetBrains Mono', monospace; font-size: 9.5px; font-weight: 700; color: var(--amber); background: var(--amber-d); border-radius: 4px; padding: 1px 6px; margin-left: 6px; white-space: nowrap; vertical-align: 1px; }
.rev-aut { display: inline-flex; align-items: center; gap: 7px; font-size: 12px; color: var(--txt2); background: var(--sur2); border: 1px solid var(--brd); border-radius: 20px; padding: 4px 12px; }
.rev-aut b { color: var(--txt1); }
.rev-de { font-family: 'JetBrains Mono', monospace; font-weight: 700; color: var(--txt3); }
.rev-para { font-family: 'JetBrains Mono', monospace; font-weight: 700; }
.sobe { color: var(--teal); }
.desce { color: var(--purple); }

/* ── Download da planilha ── */
.dl-pill { display: inline-flex; align-items: center; gap: 6px; font-size: 11.5px; font-weight: 700; color: var(--sur); background: var(--teal); border-radius: 20px; padding: 5px 13px; text-decoration: none; white-space: nowrap; }
.dl-pill:hover { filter: brightness(1.08); }
.dl-card { display: flex; flex-wrap: wrap; gap: 18px; align-items: center; background: var(--sur); border: 1px solid var(--teal); border-radius: 10px; padding: 18px; margin: 18px 0 4px; box-shadow: var(--shadow-sm); }
.dl-card .dl-body { flex: 1 1 320px; min-width: 0; }
.dl-card .dl-title { font-size: 13.5px; font-weight: 700; color: var(--txt1); margin-bottom: 5px; }
.dl-card .dl-desc { font-size: 12.5px; color: var(--txt2); }
.dl-big { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 700; color: var(--sur); background: var(--teal); border-radius: 8px; padding: 11px 20px; text-decoration: none; white-space: nowrap; }
.dl-big:hover { filter: brightness(1.08); }
.dl-cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(0, 1fr)); gap: 0; margin-top: 12px; }

/* ── Decisão ── */
.dec { display: flex; gap: 14px; padding: 14px 0; border-bottom: 1px solid var(--brd); align-items: flex-start; }
.dec:last-child { border-bottom: none; }
.dec-num { font-family: 'JetBrains Mono', monospace; font-size: 12px; font-weight: 800; color: var(--teal); background: var(--teal-d); border-radius: 4px; padding: 2px 8px; flex-shrink: 0; }
.dec-body { min-width: 0; }
.dec-q { font-size: 13px; font-weight: 700; color: var(--txt1); margin-bottom: 4px; }
.dec-r { font-size: 12.5px; color: var(--txt2); }
.dec-r em { color: var(--teal); font-style: normal; font-weight: 700; }
"""
head = head.replace(u'</style>', EXTRA + u'</style>')

# ── corpo ──────────────────────────────────────────────────────────────────
B = []
A = B.append

A(u'</head>\n<body>\n<div class="doc">')
A(u'<a class="back" href="prds.html">← Hub de PRDs</a>')
A(u'<div class="eyebrow">SplitHub <span class="eyebrow-sep">·</span> Produto <span class="eyebrow-sep">·</span> Proposta</div>')
A(u'<h1>Priorização para o MVP</h1>')
A(u'<p class="subtitle">As %d funcionalidades do produto, em %d temas e %d épicos, distribuídas em três faixas de entrega '
  u'por um único critério: a cadeia mínima que faz um crédito nascer, ser garantido e ser apropriado.</p>'
  % (TOTAL, len(AGR.TEMAS), len(AGR.EPICOS)))

A(u'<div class="meta-bar">'
  u'<div class="meta-pill"><span class="meta-label">Versão</span><span class="meta-val">%s</span></div>'
  u'<div class="meta-pill"><span class="meta-label">Status</span><span class="chip ok">Aprovada · em implementação</span></div>'
  u'<div class="meta-pill"><span class="meta-label">Base</span><span class="meta-val">%s</span></div>'
  u'<div class="meta-pill"><span class="meta-label">Escopo</span><span class="meta-val">%d funcionalidades · %d épicos · %d temas</span></div>'
  u'<div class="meta-pill"><span class="meta-label">Data</span><span class="meta-val">%s</span></div>'
  u'<div class="meta-pill" style="margin-left:auto"><a class="dl-pill" href="%s" download>↓ Planilha de revisão</a></div>'
  u'</div>' % (VERSAO, BASE_MAPA, TOTAL, len(AGR.EPICOS), len(AGR.TEMAS), DATA, XLSX))

# 01 criterio
A(u'<div class="section">')
A(u'<div class="sec-hdr"><span class="sec-num">01</span><span class="sec-title">O critério</span></div>')
A(u'<p class="sec-sub">Um corte por módulo não serve. Quase todo módulo tem uma parte essencial e uma parte de conforto — '
  u'Crédito tem a listagem que sustenta a operação e quatro gráficos que a explicam; Execução RAD tem a geração da guia e '
  u'onze funcionalidades que decidem <em>quando</em> gerá-la. Cortar por módulo levaria as duas coisas juntas, nos dois sentidos.</p>')
A(u'<p class="sec-sub">O critério é a <strong>cadeia mínima do crédito</strong>. Uma funcionalidade entra no MVP se a cadeia '
  u'não se fecha sem ela:</p>')
A(u'<div class="flow">')
CADEIA = [
    (u'1', 'teal', u'O documento entra', u'Sem ingestão não há o que apurar. Documento rejeitado vira stub e inconsistência — não desaparece.'),
    (u'2', 'teal', u'O método de pagamento é conhecido', u'RAD, Fornecedor ou Split Payment. É o contrato que diz quem recolhe, e disso depende todo o resto.'),
    (u'3', 'blue', u'O tributo é recolhido', u'Pela via que couber: a guia gerada pela política, ou o recolhimento assumido pelo adquirente quando o fornecedor não recolhe.'),
    (u'4', 'blue', u'O recolhimento é confirmado', u'Conciliação contra a Apuração Assistida e contra o comprovante. Sem isso o crédito é afirmação sem lastro.'),
    (u'5', 'amber', u'O crédito é apropriado', u'A apuração da competência transforma o crédito confirmado em número exigível.'),
    (u'6', 'amber', u'O que falhou vira tratável', u'Toda quebra da cadeia aparece como inconsistência com dono, estado e histórico.'),
]
for i, (num, cor, tit, desc) in enumerate(CADEIA):
    A(u'<div class="flow-step"><div class="flow-left"><div class="flow-dot %s">%s</div>%s</div>'
      u'<div class="flow-body"><div class="flow-title">%s</div><div class="flow-desc">%s</div></div></div>'
      % (cor, num, u'' if i == len(CADEIA) - 1 else u'<div class="flow-connector"></div>', tit, desc))
A(u'</div>')
A(u'<div class="callout info"><div class="callout-title">Consequência do critério</div>'
  u'<p>Analytics, FCT e Inteligência ficam fora do MVP <strong>mesmo estando prontos</strong>. '
  u'Eles explicam o crédito; não o garantem. Prontidão não é argumento de prioridade.</p></div>')
A(u'</div>')

# 02 faixas
A(u'<div class="section">')
A(u'<div class="sec-hdr"><span class="sec-num">02</span><span class="sec-title">As três faixas</span></div>')
A(u'<div class="faixa-bar">')
for f, cls in (('M0', 'seg-m0'), ('M1', 'seg-m1'), ('M2', 'seg-m2')):
    A(u'<div class="faixa-seg %s" style="width:%d%%">%s</div>' % (cls, pct(tot[f]), ROTULO[f] if pct(tot[f]) > 4 else u''))
A(u'</div>')
A(u'<div class="table-wrap"><table><thead><tr><th>Faixa</th><th>Funcs.</th><th>%</th><th>O que é</th></tr></thead><tbody>')
FX = [
    ('M0', u'MVP', u'A cadeia do crédito, ponta a ponta, para uma operação e um time pequeno.'),
    ('M1', u'Escala', u'O que tira o operador do meio: orquestração, ERP, portal do fornecedor, automações, multiusuário.'),
    ('M2', u'Inteligência', u'Projeção, score e assistente — valor construído sobre a base que o M0 e o M1 produzem.'),
]
for f, nome, desc in FX:
    A(u'<tr><td>%s <strong>%s</strong></td><td><strong>%d</strong></td><td>%d%%</td><td>%s</td></tr>'
      % (chip(f), nome, tot[f], pct(tot[f]), desc))
A(u'</tbody></table></div>')
A(u'<div class="callout info"><div class="callout-title">Como ler a faixa</div>'
  u'<p>A faixa é da funcionalidade, e uma funcionalidade reúne os itens de uma mesma seção de tela ou de um mesmo assunto. '
  u'Se um item precisa estar no M0, a seção inteira entra; mudar de faixa é mudar a seção inteira. '
  u'Cada item guarda a faixa que tinha antes.</p></div>')
A(u'</div>')

# 03 tema a tema
A(u'<div class="section" id="s03">')
A(u'<div class="sec-hdr"><span class="sec-num">03</span><span class="sec-title">Tema, épico e funcionalidade</span></div>')
A(u'<p class="sec-sub">Abra uma funcionalidade para ver os itens dela, e um item para ver a descrição, a história da faixa e '
  u'o link do PRD. O módulo de cada item aparece à direita.</p>')
A(u'<div class="table-wrap rev-tab"><table><thead><tr><th>Tema</th><th class="num">Épicos</th><th class="num">M0</th>'
  u'<th class="num">M1</th><th class="num">M2</th><th class="num">Funcionalidades</th></tr></thead><tbody>')
EPS_DE, AGS_DE = {}, {}
for e in AGR.EPICOS:
    EPS_DE.setdefault(e['tema'], []).append(e)
for a in AGR.AGREGADAS:
    AGS_DE.setdefault(a['epico'], []).append(a)
for t in AGR.TEMAS:
    ags = [a for e in EPS_DE[t['id']] for a in AGS_DE.get(e['id'], [])]
    q = [sum(a['faixa'] == k for a in ags) for k in ('M0', 'M1', 'M2')]
    A(u'<tr><td><a href="#%s">%s</a> <strong>%s</strong></td><td class="num">%d</td><td class="num"><strong>%d</strong></td>'
      u'<td class="num">%d</td><td class="num">%d</td><td class="num">%d</td></tr>'
      % (t['id'].lower(), t['id'], t['nome'], len(EPS_DE[t['id']]), q[0], q[1], q[2], len(ags)))
A(u'<tr class="tot-l"><td>Total</td><td class="num">%d</td><td class="num">%d</td><td class="num">%d</td><td class="num">%d</td>'
  u'<td class="num">%d</td></tr></tbody></table></div>' % (len(AGR.EPICOS), tot['M0'], tot['M1'], tot['M2'], TOTAL))
A(u'<div class="mod-tools" style="padding:12px 0 0"><button class="mini-btn" type="button" data-expandir="sec03" data-abrir="1" '
  u'data-que="details.ag">Abrir as %d funcionalidades</button><button class="mini-btn" type="button" data-expandir="sec03" '
  u'data-abrir="0" data-que="details">Recolher tudo</button></div>' % TOTAL)
A(u'<div id="sec03">')
for t in AGR.TEMAS:
    A(u'<div class="tema" id="%s"><div class="tema-hdr"><span class="tema-id">%s</span><span class="tema-nm">%s</span></div>'
      u'<p class="tema-perg">%s</p>' % (t['id'].lower(), t['id'], t['nome'], t['pergunta']))
    for e in EPS_DE[t['id']]:
        ags = AGS_DE.get(e['id'], [])
        c = u' · '.join(u'%s %d' % (k, sum(a['faixa'] == k for a in ags)) for k in ('M0', 'M1', 'M2')
                        if any(a['faixa'] == k for a in ags))
        A(u'<div class="mod" id="%s"><div class="mod-hdr"><span class="mod-name"><span class="ag-id">%s</span>%s</span>'
          u'<span class="mod-count">%s</span></div><div class="mod-note" style="padding-bottom:12px">%s <strong>Faixa:</strong> %s</div>'
          % (e['id'].lower(), e['id'], e['nome'], c or u'sem funcionalidade no mapa', e['objetivo'], e['nota']))
        for a in ags:
            A(agregada(a))
        A(u'</div>')
    A(u'</div>')
A(u'</div>')

# exportacao para revisao
A(u'<div class="dl-card">'
  u'<div class="dl-body">'
  u'<div class="dl-title">Revisar esta lista numa planilha</div>'
  u'<div class="dl-desc">A página é para ler; a planilha é para revisar. Cada uma das <strong>%d</strong> '
  u'funcionalidades vira uma linha, com o tema, o épico e a faixa ao lado de três colunas em branco — '
  u'<em>faixa revisada</em>, <em>concorda?</em> e <em>comentário</em>. Sai da mesma execução que gera esta página, '
  u'então nunca descreve uma priorização diferente da que está acima.</div>'
  u'</div>'
  u'<a class="dl-big" href="%s" download>↓ Baixar .xlsx</a>'
  u'</div>' % (TOTAL, XLSX))
A(u'<div class="table-wrap" style="margin-top:14px"><table><thead><tr><th>Aba</th><th>O que traz</th></tr></thead><tbody>'
  u'<tr><td><strong>Priorização</strong></td><td>Uma linha por funcionalidade: tema, épico, nome, o que entrega, itens e faixa. '
  u'Filtro em todas as colunas e cabeçalho fixo; as colunas de revisão têm lista de valores, para a resposta voltar padronizada</td></tr>'
  u'<tr><td><strong>Itens</strong></td><td>Os itens de cada funcionalidade, com a descrição, o módulo, o link do PRD e a faixa que tinham antes</td></tr>'
  u'<tr><td><strong>Resumo</strong></td><td>Os épicos com a contagem por faixa e o motivo do corte</td></tr>'
  u'<tr><td><strong>Como revisar</strong></td><td>O critério, as três faixas, o que escrever em cada coluna, e '
  u'a ficha desta fotografia: versão, data e escopo</td></tr>'
  u'</tbody></table></div>')
A(u'<p class="sec-sub" style="margin-top:10px">A planilha é <strong>entrada</strong> da revisão, nunca fonte da '
  u'verdade: o que voltar preenchido é aplicado em <code>tools/agregadas.json</code>, e o gerador refaz a página '
  u'e a própria planilha.</p>')
A(u'</div>')

# 04 revisoes de faixa
A(u'<div class="section">')
A(u'<div class="sec-hdr"><span class="sec-num">04</span><span class="sec-title">Revisões de faixa</span></div>')
A(u'<p class="sec-sub">Toda mudança de faixa fica registrada aqui: de onde saiu, para onde foi, por quem e quando. '
  u'A partir da v3.0 a faixa muda na funcionalidade inteira. As revisões anteriores foram item a item.</p>')


def tabela_rev(titulo, autor, data, hs, aberta):
    mudou = [h for h in hs if h['de'] != h['para']]
    conf = len(hs) - len(mudou)
    entrou = sum(h['para'] == 'M0' for h in mudou)
    saiu = sum(h['de'] == 'M0' for h in mudou)
    txt = u'%d mudança%s' % (len(mudou), u's' if len(mudou) != 1 else u'')
    if conf:
        txt += u' · %d confirmaç%s' % (conf, u'ões' if conf != 1 else u'ão')
    A(u'<details class="ag"%s><summary><span class="chev" aria-hidden="true">▶</span><span class="ag-nm">%s</span>'
      u'<span class="ag-n">%s · %s</span><span class="ag-ent">%s. No M0, entram %d itens e saem %d.</span></summary>'
      % (u' open' if aberta else u'', titulo, autor, data, txt, entrou, saiu))
    A(u'<div class="table-wrap rev-tab" style="margin:0 18px 16px"><table><thead><tr><th>Módulo</th><th>Item</th><th>De</th><th>Para</th>'
      u'<th>Funcionalidade</th></tr></thead><tbody>')
    for h in hs:
        if h['de'] == h['para']:
            mov = u'<span class="rev-para" style="color:var(--txt3)">mantida</span>'
        else:
            sobe = ORDEM.index(h['para']) < ORDEM.index(h['de'])
            mov = u'<span class="rev-para %s">%s</span>' % ('sobe' if sobe else 'desce', ROTULO[h['para']])
        ag = AGR.DE_ITEM.get((h['modulo'], h['func']))
        A(u'<tr><td>%s</td><td>%s</td><td><span class="rev-de">%s</span></td><td>%s</td><td><a href="#%s">%s</a> %s</td></tr>'
          % (h['modulo'], h['func'], ROTULO[h['de']], mov, ancora(ag), ag, AGR.AG[ag]['nome']))
    A(u'</tbody></table></div></details>')


ORDEM = ('M0', 'M1', 'M2', 'X')
MUDOU.sort(key=lambda h: [a['id'] for a in AGR.AGREGADAS].index(h['ag']))
tabela_rev(TIT_AGR, AUT_AGR, DATA_AGR, MUDOU, False)
for titulo, autor, data, _itens in reversed(REVISOES):
    tabela_rev(titulo, autor, data, [h for h in REV_HIST if h['titulo'] == titulo and h['data'] == data], False)
A(u'</div>')

# 05 o novo M0
lk = lambda i: u'<a href="#%s">%s</a> %s' % (ancora(i), i, AGR.AG[i]['nome'])
SAIRAM = [
    (['EP-23.1', 'EP-23.2'], u'Cobrar não garante o recolhimento. Quando o fornecedor não recolhe, a cadeia fecha com o recolhimento assumido, que fica no M0.',
     u'D15, de 14/09: a régua no M0'),
    (['EP-30.2'], u'Só executa a régua e os relatórios agendados, que estão em M1.', u'D15, que trouxe o motor junto com a régua'),
    (['EP-24.1', 'EP-24.2'], u'Vem depois da apropriação, e o pagamento da competência já é M1. A divergência com o ente continua coberta pela Conciliação e pelas inconsistências.',
     u'A entrada do PCONT no M0, em 29/10'),
    (['EP-33.1'], u'Explica o risco, não garante o crédito, e a fórmula ainda está em decisão (D-AT-cad-16).', u'Revisão de 15/09, que subiu o score'),
    (['EP-16.5'], u'Mede o atendimento, que funciona sem ele.', u'Recorte sem SLA, de 15/12'),
    (['EP-18.4'], u'Encerramento automático, pesquisa e avisos melhoram o suporte; abrir, responder e fechar ficam no M0.', u'Recorte sem SLA, de 15/12'),
]
for ids, _m, _r in SAIRAM:
    for i in ids:
        assert AGR.AG[i]['faixa'] == 'M1', (u'secao 05 diz que saiu do M0', i)
A(u'<div class="section">')
A(u'<div class="sec-hdr"><span class="sec-num">05</span><span class="sec-title">O novo M0</span></div>')
A(u'<p class="sec-sub">Decidido em 22/12/2026 (D-FA-08 e D-FA-09), com a seção inteira como unidade. O M0 fica com '
  u'<strong>%d funcionalidades</strong>.</p>' % tot['M0'])
A(u'<h3>O que saiu do M0 para o M1</h3>')
A(u'<div class="table-wrap rev-tab"><table><thead><tr><th>Funcionalidade</th><th>Por que sai</th><th>O que revê</th></tr></thead><tbody>')
for ids, m, rv in SAIRAM:
    A(u'<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (u'<br>'.join(lk(i) for i in ids), m, rv))
A(u'</tbody></table></div>')
SUBIRAM = {}
for h in MUDOU:
    if h['para'] == 'M0':
        SUBIRAM.setdefault(h['ag'], []).append(h['func'])
A(u'<h3>O que subiu junto com a seção</h3>')
A(u'<p class="sec-sub">Itens que estavam em M1 ou M2 e entram no M0 porque a seção deles é M0.</p>')
A(u'<div class="table-wrap rev-tab"><table><thead><tr><th>Funcionalidade</th><th>Itens que subiram</th></tr></thead><tbody>')
for i, ns in SUBIRAM.items():
    A(u'<tr><td>%s</td><td>%s</td></tr>' % (lk(i), u'; '.join(ns)))
A(u'</tbody></table></div>')
A(u'<div class="callout warn"><div class="callout-title">O trabalho do M0 cresceu</div>'
  u'<p>A lista ficou menor, mas o M0 passou de %d itens, já sem o repetido, para <strong>%d</strong>: entraram %d e saíram %d. '
  u'As horas de dezembro precisam ser estimadas de novo, agora por funcionalidade, no '
  u'<a href="roadmap-proposta-a.html">roadmap planejado</a>.</p></div>'
  % (ITENS_M0_ANTES, ITENS_M0, sum(len(v) for v in SUBIRAM.values()), sum(h['de'] == 'M0' for h in MUDOU)))
A(u'<div class="callout info"><div class="callout-title">O que ficou no M0 de propósito</div>'
  u'<p>As políticas de execução RAD, porque sem elas a guia é gerada à mão. Os eventos fiscais, porque a ação da inconsistência '
  u'depende da emissão. E o suporte básico, que já está construído.</p></div>')
A(u'</div>')

# 06 portal
A(u'<div class="section">')
A(u'<div class="sec-hdr"><span class="sec-num">06</span><span class="sec-title">Dentro do Portal do Fornecedor</span></div>')
A(u'<p class="sec-sub">No M0, o fornecedor entra com credencial própria, vê o que deve, acompanha os documentos contra o comprador '
  u'e troca comprovantes nos dois sentidos. O que faz ele discutir pelo portal, e a gestão da conta, espera.</p>')
A(u'<div class="table-wrap rev-tab"><table><thead><tr><th>Faixa</th><th>Funcionalidade</th><th>O que entrega</th></tr></thead><tbody>')
for a in AGS_DE['EP-22']:
    A(u'<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (chip(a['faixa']), lk(a['id']), u' '.join(g['entrega'] for g in a['grupos'])))
A(u'</tbody></table></div>')
assert AGR.AG[AGR.DE_ITEM[(u'Portal Fornecedor', u'Aviso de recolhimento assumido pelo adquirente')]]['faixa'] == 'M1'
A(u'<div class="callout red"><div class="callout-title">O que fica de fora, e custa dinheiro</div>'
  u'<p>O <strong>aviso de recolhimento assumido</strong> dentro do portal continua em M1, com a contestação e a conversa. '
  u'É a marca que diz ao fornecedor <em>não recolha, o adquirente já recolheu este documento</em>. Sem ela, o fornecedor pode recolher de novo: '
  u'o excedente volta em até três dias úteis (LC 214/2025, art. 36, § 3º, II), mas o caixa saiu duas vezes. '
  u'No M0, quem dá o recado é o e-mail de aviso do recolhimento (D-PAG-07).</p></div>')
A(u'<div class="callout ok"><div class="callout-title">Como o fornecedor entra — decidido em 14/09</div>'
  u'<p><strong>Convite por e-mail com senha própria.</strong> O fornecedor define a própria senha, e o adquirente revoga o acesso '
  u'quando o contrato termina. Já está implementado.</p></div>')
A(u'</div>')

# 06 contextos da API
A(u'<div class="section">')
A(u'<div class="sec-hdr"><span class="sec-num">07</span><span class="sec-title">Dentro das Integrações</span></div>')
A(u'<p class="sec-sub">A API tem seis contextos. A decisão de 14/09 coloca <strong>três</strong> no M0 — os que movem '
  u'documento, dinheiro e crédito. Os outros três são cadastro e notificação, e a tela dá conta deles no volume de um piloto.</p>')
A(u'<div class="callout info"><div class="callout-title">Contexto é capacidade; módulo é tela</div>'
  u'<p>Os três contextos do M0 dizem <strong>o que trafega</strong>. O módulo de Integrações — as 16 '
  u'funcionalidades de catálogo, conexão, credencial, escopo e log — é <strong>como se administra isso pela '
  u'interface</strong>, e ficou em M1, com a configuração por variável de ambiente. Duas voltaram ao M0 em '
  u'15/09: o <em>catálogo dos contextos</em>, que é a documentação viva que o time de ERP consulta, e os '
  u'<em>comprovantes recebidos do ERP</em>.</p>'
  u'<p style="margin-top:8px">O que isso custa: sem tela, conexão nova exige deploy; a credencial é rotacionada por '
  u'quem tem acesso ao ambiente; e o <em>log de entregas com inspeção de payload</em> — que estava no M0 justamente '
  u'para a conversa com o time de ERP não virar troca de e-mails — sai junto. Depurar divergência no piloto passa a '
  u'depender do log do servidor.</p></div>')
A(u'<div class="table-wrap"><table><thead><tr><th>Faixa</th><th>Contexto</th><th>Direção</th><th>O que trafega</th></tr></thead><tbody>')
for nome, dire, fx, desc in CONTEXTOS:
    A(u'<tr><td>%s</td><td><strong>%s</strong></td><td>%s</td><td>%s</td></tr>' % (chip(fx), nome, dire, desc))
A(u'</tbody></table></div>')
A(u'<p class="sec-sub" style="margin-top:18px">As funcionalidades de plataforma — conexões nas duas direções, '
  u'assistente de nova conexão, emissão de credencial, exibição única do segredo, escopos, alcance por CNPJ, '
  u'exemplo da primeira chamada, log de entregas com payload, reenvio e teste de conexão — servem os três '
  u'contextos e ficam em M1. Elas não se multiplicam por contexto: o que o M1 adiciona é escopo, não '
  u'infraestrutura.</p>')
A(u'<h3>7.1 As integrações externas, a desenvolver</h3>')
A(u'<p>Os seis contextos acima são a API <em>do SplitHub</em> — como o ERP do cliente conversa com o produto. '
  u'Falta o outro lado: como o produto conversa com quem está fora dele. Quatro integrações, nenhuma existente hoje, '
  u'todas em <strong>M0</strong> por decisão de 14/09.</p>')
A(u'<div class="table-wrap"><table><thead><tr><th>Faixa</th><th>Integração</th><th>Com quem</th>'
  u'<th>O que destrava</th></tr></thead><tbody>')
for nome, quem, o_que in [
    (u'Receita Federal — CBS', u'Plataforma da RFB',
     u'A apuração assistida da CBS. Sem ela, a conciliação CAPUR do lado federal continua sendo simulação.'),
    (u'Comitê Gestor — IBS', u'CG-IBS',
     u'A apuração assistida do IBS, com webhook, arquivo diferencial e a conta corrente fiscal por operação.'),
    (u'RAD', u'Órgão arrecadador',
     u'Gerar e liquidar a guia de verdade, com retorno do pagamento. A emissão real pelo órgão ainda não existe.'),
    (u'Databricks', u'Lakehouse do cliente',
     u'Comprovantes em volume, em vez de upload arquivo a arquivo. É o que faz a conciliação financeira escalar.'),
]:
    A(u'<tr><td>%s</td><td><strong>%s</strong></td><td>%s</td><td>%s</td></tr>' % (chip('M0'), nome, quem, o_que))
A(u'</tbody></table></div>')
A(u'<div class="callout red"><div class="callout-title">As duas primeiras mudam o que o produto pode afirmar</div>'
  u'<p>Enquanto a apuração assistida não chega da Receita e do Comitê Gestor, a conciliação compara o que o '
  u'SplitHub escriturou contra <strong>um resultado que ele mesmo gerou</strong>. O confronto só vira confronto '
  u'quando a outra leitura vem de fora — e é o confronto que sustenta a garantia do crédito.</p>'
  u'<p style="margin-top:8px">São também as duas que não dependem só do time: a API do IBS estava '
  u'<em>em construção</em> na última publicação consultada. O M0 passa a ter uma data que ninguém aqui controla.</p></div>')

A(u'<div class="callout warn"><div class="callout-title">A dependência que isto cria</div>'
  u'<p>Os três contextos do M0 são justamente os que precisam de alguém do outro lado: o ERP do cliente tem que enviar '
  u'documento, receber guia, devolver comprovante e consumir o evento de crédito. <strong>O prazo do MVP passa a incluir '
  u'o calendário de um time que não é o seu</strong> — e a ferramenta que tornaria essa conversa suportável, o '
  u'log de entregas com inspeção de payload, está em M1. No MVP, depurar divergência depende do log do '
  u'servidor.</p></div>')
A(u'</div>')

# 07 decisoes
A(u'<div class="section">')
A(u'<div class="sec-hdr"><span class="sec-num">08</span><span class="sec-title">Decisões</span></div>')
DEC = [
    ('ok', u'D-FA-08 e D-FA-09 · O novo M0 e os ajustes de fronteira',
     u'<strong>Decidido em 22/12/2026.</strong> Oito funcionalidades saem do M0 para o M1: a régua de cobrança (duas), o motor de automações, o PCONT (duas), o score, o dashboard de atendimento e o encerramento do suporte, '
     u'além dos ajustes que mantêm fora o que já estava fora: Split Payment, SSO, gráficos do crédito e do Início. O motor aparecia no M0 na contagem da '
     u'<a href="versoes/proposta-funcionalidades-agregadas-v1.1.html">proposta v1.1</a>, mas o texto da decisão o punha em M1 com a régua; vale o texto. Ver seção 05.'),
    ('ok', u'D-FA-01 a D-FA-07 · Funcionalidades agregadas por seção',
     u'<strong>Decidido em 22/12/2026</strong>, na <a href="proposta-funcionalidades-agregadas.html">proposta das agregadas</a>. Uma funcionalidade por seção de tela ou assunto (01); o total oficial é o das agregadas (02); '
     u'as funcionalidades de antes viram itens, com a documentação de cada uma (03); o esforço se digita na agregada (04); mudar de faixa é mudar a agregada inteira (05). '
     u'Dos cinco casos de repetição conferidos nos PRDs (06), cinco itens foram fundidos: o filtro de grupo econômico, a apropriação reconhecida pelo ente, a conciliação financeira do RAD e dois do comprovante recebido do ERP. '
     u'Ficam separados os comprovantes rejeitados (F-16 de Integrações) e o multi-contratos do cadastro (F-05 do Fornecedor), que são funcionalidades diferentes.'),
    ('ok', u'D-EP-01 a D-EP-08 · Temas de negócio e épicos',
     u'<strong>Decidido em 21/12/2026</strong>, na <a href="proposta-temas-epicos.html">proposta de temas e épicos</a>. Três níveis: tema, épico e funcionalidade. O épico é a unidade do cartão do roadmap, um por épico e mês. '
     u'O SLA fica dentro do épico de cada atendimento; o EP-17 foi extinto e o código não se reaproveita. Aplicado nesta versão, no roadmap e no mapa.'),
    ('ok', u'D-REC-00 · Recorte sem SLA na primeira entrega',
     u'<strong>Decidido em 15/12/2026.</strong> Atendimento, Inconsistências e Suporte Positivo entram, todos sem o SLA. Em Inconsistências, 28 funcionalidades sobem a M0 e tipos, regras e relógio de SLA descem a M1. '
     u'Ficam em aberto no <a href="prd-recorte-atendimento.html#s11">PRD do recorte</a> as D-REC-01 a 04; a priorização segue a recomendada da D-REC-04 (suspensão e prazo por família fora). Em 17/12/2026 (v2.25) o Suporte entra no mapa como módulo próprio: 16 funcionalidades em M0 e as três de SLA fora dele.'),
    ('ok', u'D-AT-cad-09 · Hierarquia CNPJ em M0, com o cadastro pelo próprio cliente',
     u'<strong>Decidido em 07/12/2026.</strong> O M0 exige que o próprio cliente cadastre os seus CNPJs. No Live do tax-rs só a SplitHub cadastra, no painel da plataforma: '
     u'a F-03 de Organização fica Parcial (DEF-13), e o tax-rs constrói o cadastro pelo cliente. A faixa não muda.'),
    ('ok', u'D-AT-cad-08 · Login próprio continua nas novas',
     u'<strong>Decidido em 07/12/2026.</strong> O PRD de Organização mantém o provedor de identidade que já descreve (§15). O login próprio do Live vira divergência, a corrigir no tax-rs; '
     u'o item não entra no mapa e não sai das novas.'),
    ('ok', u'D-PAG-03 a D-PAG-10 · Pagamentos RAD e Execução RAD',
     u'<strong>Decidido em 07/12/2026.</strong> A guia vence no último dia do mês seguinte (D-PAG-03); precedência entre políticas e uma guia por RF (D-PAG-04); só a recusa com motivo vai ao PRD (D-PAG-05); '
     u'em_risco pela flag do RF, até 10 dias (D-PAG-06); o aviso ao fornecedor vai por e-mail, e no Live só se registra (D-PAG-07); abrir a guia emitida e o PDF dela são produto, em M1 (D-PAG-08); '
     u'cartões de situação das guias em M1 (D-PAG-09); uma guia por tributo, Receita Federal e Comitê Gestor separados (D-PAG-10).'),
    ('ok', u'D-CD-05 a D-CD-09 · Crédito e Débito',
     u'<strong>Decidido em 07/12/2026.</strong> Unidade dos gráficos pela maior pilha (D-CD-05); “Em análise pelo órgão” fica no PRD do Débito (D-CD-06); glosa parcial como tipo próprio, com a parcela pelo código do lançamento (D-CD-07); '
     u'a emissão do credit.released na §16 do Crédito (D-CD-08); o pagamento acima do exigível que consome o suspenso fica só como nota do Live (D-CD-09). As faixas não mudam.'),
    ('ok', u'D-AT-ini-01, D-AT-ini-02, D-AT-anl-01 e D-AT-anl-02 · Início e Inteligência',
     u'<strong>Decidido em 07/12/2026.</strong> O aproveitamento soma o ressarcimento e lê o valor de parcela (D-AT-ini-01); o cartão de inconsistências do Início divide pela família do catálogo (D-AT-ini-02); '
     u'a pontuação do fornecedor é a saúde de 0 a 100, verde a partir de 70 e âmbar a partir de 50 (D-AT-anl-01), com a fórmula em decisão; uma alíquota efetiva só (D-AT-anl-02).'),
    ('ok', u'D-AT-cad-05 a D-AT-cad-18 · Plataforma e cadastros',
     u'<strong>Decidido em 07/12/2026.</strong> Sem contrato vigente, o método padrão é Fornecedor (05); vários contratos vigentes só com multi-contratos e o contrato nomeado no DF (06); contrato de um dia e estado Suspenso (07); '
     u'documentação da API v1.4.0, sem a base de cálculo (10); credenciais emitidas pela SplitHub na v1 (11); recusa de NFS-e por arquivo corrigida no tax-rs (12); os dois leiautes do CSV (13); '
     u'Captura SEFAZ só como nota, sem item no mapa (15); unicidade da chave do DF por cliente (17); número derivado “não informado” para quem não cobre todos os CNPJs ativos (18). As 08 e 09 estão acima.'),
    ('ok', u'D-AT-evf-01 a 03, D-AT-res-01 e 02 e D-AT-arc-01 · Eventos, Ressarcimento e Arcabouço',
     u'<strong>Decidido em 07/12/2026.</strong> Certificado por raiz de CNPJ no modo direto à SEFAZ (evf-01); competência fechada no PCONT, por tributo (evf-02); webhooks de Eventos em Integrações (evf-03); '
     u'no deferimento parcial vale a data da decisão (res-01); intenção limitada ao saldo credor transportado (res-02); disponibilidade por cliente como regra transversal de interface (arc-01). As faixas não mudam.'),
    ('ok', u'D-AT-cad-14 · Transferência entre estabelecimentos da mesma empresa',
     u'<strong>Decidido em 20/12/2026</strong> pela <a href="proposta-nf-transferencia.html">proposta da NF de transferência</a> v1.1 (D-TR-01 a 08): reconhecida pela raiz do CNPJ, '
     u'duas pontas vinculadas, sem IBS e CBS quando correta, NF-e e CT-e juntos. Entra em Ingestão como nova, em M0: a cadeia começa no documento entrar, e a transferência era recusada sem aviso. Construída no Live do tax-rs em 21/12/2026 (<a href="taxrs-plano-transferencia.html">plano</a> v1.1): sai das novas e entra no mapa (v2.28).'),
    ('ab', u'D-AT-cad-16 · Fórmula do score do fornecedor',
     u'<strong>Em aberto desde 07/12/2026.</strong> A escala de 0 a 100, com verde a partir de 70 e âmbar a partir de 50, está decidida (D-AT-anl-01); a fórmula ainda precisa ser montada. '
     u'Desde 22/12/2026 o score está em M1 (D-FA-08), numa funcionalidade só, e deixa de prender o M0.'),
    ('ok', u'D-AT-conc-03 · Listagem por DF com a jornada na linha em M0',
     u'<strong>Decidido em 04/12/2026.</strong> A listagem com a jornada é a F-05 da Conciliação tornada explícita e entra em M0: é onde o analista vê, por DF, a etapa em que a jornada parou e o motivo. '
     u'Está no tax-rs (Demo e Live) desde 03/12/2026; não está no app. O M0 ganha uma.'),
    ('ok', u'D-AT-conc-04 · Listagem de registros com oito filtros retirada',
     u'<strong>Decidido em 04/12/2026.</strong> A F-06 da Conciliação sai do PRD, com os RF-CONC-017 e 018, e sai do mapa e da priorização. Era M0: o M0 perde uma, e fica em 147 com a listagem da jornada.'),
    ('ok', u'D-ATL-03 · Teto do SLA pelo prazo do crédito em M1',
     u'<strong>Decidido em 04/12/2026.</strong> Encerra a D-14 da proposta de Grupos e SLA e a D-12 do PRD de Inconsistências. O teto vem ligado por padrão e é configurável, com folga de 5 dias (3 na família D); '
     u'as famílias A e F ficam sem teto. Entra no mapa (F-30 do PRD 1.9) em M1: tira o operador da conta, e a cadeia fecha sem ele.'),
    ('ok', u'D-AT-cad-01 · Funcionalidades por cliente no PRD de Organização',
     u'<strong>Decidido em 04/12/2026.</strong> O painel da plataforma vai à seção 16 do PRD de Organização (v2.6), até o AV-BO ser decidido. As quatro funcionalidades (F-08 a F-11) entram no mapa, no módulo Organização, em M1.'),
    ('ok', u'DT-03 · “Novo” é o que não existe nem no app nem no tax-rs',
     u'<strong>Decidido em 04/12/2026.</strong> O selo <em>Novo</em> passa a valer só para o que não existe no app nem no tax-rs (Live ou Demo com a flag aprovada). '
     u'Item das novas que passa a existir sai de NOVAS e vai a FAIXAS, com a mesma faixa, no dia em que entra no mapa (desde 28/12/2026 o item entra no mapa quando vai para o PRD e guarda o selo até existir). Na v2.19 saem as onze do detalhe do DF e do RF, que já estão no app; '
     u'as novas que já rodam no tax-rs saem nas próximas ondas: o lote 2 do atendimento saiu na v2.20 (DT-02). O login próprio fica nas novas: o PRD mantém o provedor de identidade (D-AT-cad-08).'),
    ('ok', u'D-AT-calc-07 · DF do Simples sem IBSCBSTot no M0',
     u'<strong>Decidido em 04/12/2026.</strong> O aceite do DF de optante sem o grupo IBSCBSTot, com os totais zerados e a marca, vai para o M0: sem ele, a nota é recusada e o crédito não começa. '
     u'Está no Live do tax-rs e não depende da calculadora. O M0 ganha uma.'),
    ('ok', u'D-AT-calc-06 · Direito ao crédito e crédito esperado em M1',
     u'<strong>Decidido em 04/12/2026.</strong> Vira a F-12 do PRD de Crédito, em M1: a cadeia fecha pela apuração do ente, e o crédito esperado antecipa a perda e diz a causa.'),
    ('ok', u'D-AT-calc-05 · Pausa da CAPUR como funcionalidade própria, em M1',
     u'<strong>Decidido em 04/12/2026.</strong> A pausa da CAPUR até resolver a inconsistência da etapa 1 é funcionalidade de risco própria na Conciliação (F-12), em M1.'),
    ('ok', u'D-AT-calc-03 · Aviso do XSD da Receita Federal na Ingestão, em M2',
     u'<strong>Decidido em 04/12/2026.</strong> O aviso entra na Ingestão (RF-ING-026), em M2: nunca recusa o documento e não se confunde com a validação de leiaute do produto.'),
    ('ok', u'D20 · Autenticação do MVP: login próprio no lugar do SSO',
     u'<strong>Decidido em 26/10/2026.</strong> Com a autenticação de pessoas no escopo do produto (D-USR-01) e o SSO com SCIM '
     u'na fase 2 (D-USR-08), o <strong>login próprio por e-mail e senha</strong> entra como novo em M0 e o <strong>SSO corporativo</strong> '
     u'desce a M1. Revê a D6. O MVP deixa de depender do provedor de identidade do cliente.'),
    ('ok', u'D19 · Parcialidade do crédito pela gravidade',
     u'<strong>Decidido em 22/10/2026 (D-PAR-10 da proposta de aprovação da parcialidade).</strong> O que o relatório de parcialidade '
     u'classificou como gravidade alta entra no M0, a média no M1 e a baixa no M2. A primeira leva — partição, selo por tributo, '
     u'detalhe do documento e histórico de movimentos — entra como nova, em M0. Passou ao mapa em 26/10/2026, com o protótipo '
     u'incorporado ao master.'),
    ('ok', u'D17 · Ressarcimento de M1 em diante — o M0 não muda',
     u'<strong>Decidido em 18/09/2026.</strong> Tudo o que o ressarcimento trouxe aos outros módulos entra em M1: o card do Início, '
     u'o painel do Crédito, o aviso do Débito, a família de inconsistências, o enquadramento na Organização e a saída para '
     u'ressarcimento na Apuração. O próprio módulo segue com 13 em M1 e 2 em M2. O M0 continua em 114.'),
    ('ok', u'D18 · Motor de compensação pela ordem do art. 53',
     u'<strong>Fechada em 21/09/2026, na v2.6.</strong> O motor casa o crédito com o débito por tributo e período, na ordem do art. 53, e está em M1. O M0 não muda.'),
    ('ok', u'D16 · Ressarcimento fora do M0',
     u'<strong>Decidido em 18/09/2026.</strong> O módulo foi implementado no protótipo, em simulação 2026, e entra no mapa com '
     u'15 funcionalidades — nenhuma no M0: 13 em M1 e 2 em M2. Substitui a sugestão da proposta, que levava 8 ao M0. '
     u'O M0 não muda de tamanho.'),
    ('ok', u'D3 · API no M0, em três contextos — <em>revista</em>',
     u'<strong>Decidido em 14/09/2026, revisto no mesmo dia.</strong> Os três contextos continuam no M0: ingestão de '
     u'DFs, RAD ↔ ERP e garantia de crédito. Mas o <strong>módulo de Integrações sai do M0</strong>: no primeiro '
     u'momento a configuração é por variável de ambiente, e as 16 funcionalidades de gestão — catálogo, conexões, '
     u'credenciais, escopos, rotação, log de entregas — ficam para o M1, junto com o vínculo da política com a conexão.'),
    ('ok', u'D13 · As quatro integrações externas entram no M0',
     u'<strong>Decidido em 14/09/2026.</strong> Receita Federal (CBS), Comitê Gestor (IBS), RAD e Databricks para '
     u'comprovantes. Nenhuma existe hoje. As duas primeiras são o que transforma a conciliação em confronto de '
     u'verdade — e trazem ao MVP uma data que o time não controla.'),
    ('ok', u'D4 · Portal do Fornecedor no M0 — <em>recortado</em>',
     u'<strong>Decidido em 14/09/2026, recortado no mesmo dia.</strong> O M0 fica com quatro entregas: acesso por '
     u'convite, painel inicial, listagem dos documentos contra o comprador e disponibilização dos comprovantes de '
     u'pagamento. As outras oito — envio de comprovante, contestação, chat, score, grupo econômico, contratos, '
     u'papéis e o aviso de recolhimento assumido — vão para M1.'),
    ('ok', u'D15 · Régua de cobrança no M0 — <em>revista pela D-FA-08</em>',
     u'<strong>Decidido em 14/09/2026, revisto em 22/12/2026:</strong> a régua e o motor passam a M1; o e-mail fica no M0. As seis funcionalidades de régua — pré e pós-vencimento, etapas, '
     u'template, disparos e auditoria — entram no MVP; relatórios agendados e integração ITSM ficam em M1. '
     u'A decisão arrasta dois itens que <strong>não existem</strong>: o motor de execução e o envio de e-mail '
     u'transacional. Sem os dois, régua ativa é régua que não cobra ninguém.'),
    ('ok', u'D14 · O fornecedor se informa antes de agir',
     u'<strong>Decidido em 14/09/2026.</strong> O portal do MVP é de leitura: o fornecedor vê o que deve e encontra o '
     u'comprovante do que foi recolhido. Toda ação dele pelo portal fica para o M1 — e, até lá, continua acontecendo '
     u'por e-mail, como acontece hoje.'),
    ('ok', u'D6 · SSO corporativo no M0 — <em>revista pela D20</em>',
     u'<strong>Decidido em 14/09/2026, revisto em 26/10/2026.</strong> Funcionalidade nova, não presente no mapa nem no produto. '
     u'Substituiria a senha de acesso que hoje está no código. Pela D20, quem a substitui no MVP é o login próprio, e o SSO vai a M1.'),
    ('ok', u'D7 · Acesso do fornecedor externo por convite',
     u'<strong>Decidido em 14/09/2026.</strong> Convite por e-mail com senha própria, em vez de link assinado por '
     u'documento ou federação com o provedor do fornecedor. Entra como funcionalidade nova no núcleo do portal.'),
    ('ok', u'D1 · O critério é a cadeia do crédito, e não módulos inteiros',
     u'<strong>Aprovado em 14/09/2026.</strong> É o que autoriza cortar dentro de um módulo pronto: Crédito entra com '
     u'10 de 14, Execução RAD com 5 de 15, Integrações com 12 de 16. Sem esta decisão, o M0 deixaria de ser um recorte '
     u'e viraria uma lista de módulos.'),
    ('ok', u'D2 · Execução RAD reduzida a 5 de 15 no M0',
     u'<strong>Aprovado em 14/09/2026.</strong> Entram a política de execução, a janela, os critérios de inclusão, a '
     u'listagem com o lote ao vivo e o vínculo com a conexão de destino. Ficam fora a orquestração por CNPJ, por contrato '
     u'e por faixa de valor, as quatro bases de comparação, a simulação e os alertas de sobreposição. '
     u'<em>Revisar se o piloto tiver volume alto de documentos por dia</em> — aí a orquestração deixa de ser conforto.'),
]
for est, q, r in DEC:
    A(u'<div class="dec"><div class="dec-num" style="%s">%s</div><div class="dec-body">'
      u'<div class="dec-q">%s</div><div class="dec-r">%s</div></div></div>'
      % (u'color:var(--green);background:var(--green-d)' if est == 'ok' else u'',
         u'✓' if est == 'ok' else u'?', q, r))
A(u'</div>')

# 07 historico
A(u'<div class="section">')
A(u'<div class="sec-hdr"><span class="sec-num">09</span><span class="sec-title">Histórico de versões</span></div>')
A(u'<div class="ver-row"><div class="ver-num">v3.4</div><div class="ver-desc">'
  u'28/12/2026 — Base: <strong>Mapa v2.27</strong>. Entram dez itens já construídos e o motor das automações passa a contar no mapa. Duas funcionalidades novas, com faixa <strong>M1 provisória, a confirmar</strong>: <strong>Fato gerador separado da emissão</strong> (EP-09.6) e <strong>Efeito dos eventos nos módulos</strong> (EP-13.5, lote 3 em avaliação). '
  u'A tela de escolha entra em Motor e histórico de automações (EP-30.2). O M0 não muda. <a href="versoes/priorizacao-mvp-v3.3.html">v3.3 arquivada</a>.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v3.3</div><div class="ver-desc">'
  u'28/12/2026 — Base: <strong>Mapa v2.26</strong>. Os cinco itens de <strong>Subgrupos econômicos</strong> (EP-28.5) passam a contar no mapa, porque já estão nos PRDs, e seguem com o selo Novo até a promoção no app. '
  u'Regra nova: o que sai de proposta e vai para os PRDs entra na mesma entrega no roadmap, no mapa e aqui. Nenhuma faixa nem total muda. <a href="versoes/priorizacao-mvp-v3.2.html">v3.2 arquivada</a>.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v3.2</div><div class="ver-desc">'
  u'23/12/2026 — Entra a funcionalidade <strong>Subgrupos econômicos</strong> (EP-28.5), com cinco itens novos, da <a href="proposta-subgrupos-economicos.html">proposta</a> aprovada nesta data: '
  u'cadastro, filtro global, coluna e filtro nas listagens, roteamento e fila, e política RAD. Fica em <strong>M1</strong>: tira o operador de marcar CNPJ a CNPJ, e a cadeia do crédito fecha sem ela. '
  u'São %d funcionalidades e %d itens; o <strong>M0 não muda</strong> (%d). O mapa só muda quando forem construídos. <a href="versoes/priorizacao-mvp-v3.1.html">v3.1 arquivada</a>.</div></div>'
  % (102, 443, 53))   # números da v3.2, congelados
A(u'<div class="ver-row"><div class="ver-num">v3.1</div><div class="ver-desc">'
  u'23/12/2026 — Base: <strong>Mapa v2.25</strong>, com os PRDs em dia com o tax-rs de 22/12/2026. Entram dois itens já construídos no tax-rs. '
  u'A <a href="prd-conciliacao.html#f-14">importação do arquivo da apuração assistida da CBS</a> vai para “Confronto com a apuração assistida” (EP-06.2), em M0: sem a leitura do ente a cadeia não fecha. '
  u'A <a href="prd-organizacao.html#f-12">limpeza do movimento do cliente</a> é funcionalidade nova (EP-28.4), em M1, a faixa das outras ferramentas do painel da plataforma. '
  u'O total vai de 100 para %d funcionalidades (M0 %d, M1 %d, M2 %d) e de 436 para %d itens; nenhuma faixa anterior muda. <a href="versoes/priorizacao-mvp-v3.0.html">v3.0 arquivada</a>.</div></div>'
  % (101, 53, 40, 8, 438))   # números da v3.1, congelados
A(u'<div class="ver-row"><div class="ver-num">v3.0</div><div class="ver-desc">'
  u'22/12/2026 — Base: <strong>Mapa v2.24</strong>. A priorização passa a ser lida em <strong>Tema → Épico → Funcionalidade</strong>, e cada funcionalidade reúne os itens de uma seção '
  u'(<a href="proposta-temas-epicos.html">D-EP-01 a 08</a> e <a href="proposta-funcionalidades-agregadas.html">D-FA-01 a 09</a>). As 441 de antes viram <strong>%d funcionalidades</strong>, com %d itens: '
  u'cinco itens repetidos foram fundidos. A faixa passa a ser da funcionalidade: <strong>M0 %d</strong>, M1 %d e M2 %d. '
  u'Em itens, o M0 vai de 204 para %d. As duas de engenharia que estavam sem faixa entram com a base visual, no M0. '
  u'A nota de cada módulo dá lugar à de cada épico. <a href="versoes/priorizacao-mvp-v2.28.html">v2.28 arquivada</a>.</div></div>'
  % (100, 436, 53, 39, 8, 236))   # números da v3.0, congelados
A(u'<div class="ver-row"><div class="ver-num">v2.28</div><div class="ver-desc">'
  u'21/12/2026 — Base: <strong>Mapa v2.23</strong>. A <strong>Transferência entre estabelecimentos</strong> foi construída no Live do tax-rs (<a href="taxrs-plano-transferencia.html">plano</a> v1.1, TR-0 a TR-5; <a href="prd-ingestao.html#f-09">PRD de Ingestão 2.9, F-09</a>): '
  u'sai das novas e entra no mapa, em Ingestão, com a mesma faixa, <strong>M0</strong>. O total e o M0 não mudam: a funcionalidade passa de nova a mapeada.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.27</div><div class="ver-desc">'
  u'20/12/2026 — Decidida a <strong>D-AT-cad-14</strong>, transferência entre estabelecimentos, pela <a href="proposta-nf-transferencia.html">proposta da NF de transferência</a> v1.1. '
  u'Entra em Ingestão, como nova, a <strong>Transferência entre estabelecimentos</strong> (<a href="prd-ingestao.html#f-09">PRD de Ingestão 2.8, F-09</a>), em <strong>M0</strong>: '
  u'é o primeiro elo da cadeia, o documento entrar, e hoje a nota é recusada sem aviso ou entra como venda. Fica nas novas até ser construída no tax-rs; o mapa não muda. O M0 sobe para 204.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.26</div><div class="ver-desc">'
  u'18/12/2026 — Base: <strong>Mapa v2.22, com 430 funcionalidades em 25 módulos</strong>. Entram em Automações as 13 funcionalidades da <a href="taxrs-automacoes-demo.html">proposta de Automações no Demo</a> v1.5.3, construídas no Demo do tax-rs (<a href="prd-automacoes.html#f-demo">PRD de Automações v1.5</a>, F-14 a F-26): '
  u'<strong>11 em M1</strong> (visão geral, histórico, filtro estruturado, relatórios e o que a régua ganhou: várias réguas, editor, aprovação do texto, simulação, acompanhamento e RAD corretivo) e as <strong>2 do ITSM em M2</strong>, como a integração ITSM. '
  u'Nenhuma em M0: as seis da régua já no M0 fecham a cadeia; as novas tiram o operador do meio. O M0 não muda.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.25</div><div class="ver-desc">'
  u'17/12/2026 — Base: <strong>Mapa v2.21, com 417 funcionalidades em 25 módulos</strong>. Entra o módulo <strong>Suporte SplitHub</strong>, os chamados de suporte do tax-rs e do ITSM, com 19 funcionalidades: '
  u'<strong>16 em M0</strong>, pela D-REC-00 (o Suporte entra sem SLA), e as três de SLA fora do M0 — contrato e relógios em M1, indicadores em M2. '
  u'Total de <strong>427</strong>; o <strong>M0 sobe de 187 para 203</strong>.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.24</div><div class="ver-desc">'
  u'15/12/2026 — Base: <strong>Mapa v2.20</strong>, o mesmo da v2.23. Pela priorização do roadmap, <strong>Atendimento e Inconsistências entram sem o SLA</strong> '
  u'(<a href="prd-recorte-atendimento.html">PRD do recorte</a>, D-REC-00): <strong>28 funcionalidades de Inconsistências sobem a M0</strong> e <strong>3 de SLA descem a M1</strong> '
  u'(tipos, regras e relógio), seção 04. O Suporte Positivo também entra sem SLA, mas não está no mapa: os chamados de suporte são um módulo à parte e não foram inventariados. '
  u'Total de <strong>408</strong>, sem mudar; o <strong>M0 sobe de 162 para 187</strong>.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.23</div><div class="ver-desc">'
  u'09/12/2026 — Base: <strong>Mapa v2.20, com 398 funcionalidades</strong>, sobre o PRD de Inconsistências 1.10. Entra o <strong>Entenda o problema e memória de cálculo</strong> (F-40), '
  u'em <strong>M0</strong> por decisão do usuário: o card explica a divergência com os números do caso e mostra a conta de cada lado. Está no Live do tax-rs desde 03/12/2026; no app, em avaliação (AV-MC). '
  u'Total de <strong>408</strong>; o <strong>M0 sobe de 161 para 162</strong>.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.22</div><div class="ver-desc">'
  u'08/12/2026 — Base: <strong>Mapa v2.19</strong>, o mesmo da v2.21. Pela decisão do <a href="roadmap-proposta-a.html">roadmap planejado</a> de dezembro, '
  u'<strong>treze funcionalidades de Eventos fiscais sobem de M1 a M0</strong> (seção 04): as que o roadmap põe em dezembro e em janeiro e que estavam com a faixa a rever. '
  u'As outras oito do módulo seguem em M1. Corrige também o texto de três funcionalidades de Inconsistências que diziam “o Fisco”: agora nomeiam a Receita Federal e o Comitê Gestor, ou o órgão. '
  u'Total de <strong>407</strong>, sem mudar; o <strong>M0 sobe de 148 para 161</strong>.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.21</div><div class="ver-desc">'
  u'07/12/2026 — Base: <strong>Mapa v2.19, com 397 funcionalidades em 24 módulos</strong>, sobre os PRDs das ondas 3 a 5 (Crédito 3.6, Débito 1.7, Pagamentos 2.13, Ingestão 2.6, Fornecedor 2.8, Organização 2.7 e outros). '
  u'Entram nove: <strong>importação de arquivos pela API com prévia</strong> em M0; o <strong>detalhe do débito com abas</strong> e a <strong>partição do débito por tributo</strong> em M1; '
  u'<strong>cancelar guia RAD</strong>, <strong>a recuperar do fornecedor</strong>, os <strong>cartões de situação das guias</strong> e <strong>abrir a guia emitida</strong> em M1; '
  u'o <strong>pré-cadastro do fornecedor</strong> em M1; a <strong>Visão Geral por valor de parcela</strong> em M2. '
  u'A glosa passa a “Tratar a glosa pela ficha”, na mesma faixa. A Hierarquia CNPJ segue em M0, com o cadastro pelo próprio cliente (D-AT-cad-09). '
  u'A Integração RAD deixa de dizer como a guia é feita hoje: a emissão real pelo órgão ainda não existe. O login próprio continua nas novas (D-AT-cad-08). '
  u'Decisões de 07/12 registradas com data; D-AT-cad-14 e D-AT-cad-16 em aberto. '
  u'Total de 398 para <strong>407</strong> (397 do mapa + 10 novas); o <strong>M0 sobe para 148</strong>.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.20</div><div class="ver-desc">'
  u'04/12/2026 — Base: <strong>Mapa v2.18, com 388 funcionalidades em 24 módulos</strong>, sobre os PRDs de Conciliação 3.10, Inconsistências 1.9 e Organização 2.6. '
  u'<strong>Conciliação:</strong> entra a <strong>listagem por DF com a jornada na linha</strong> em M0 (D-AT-conc-03) e sai a <strong>listagem de registros com oito filtros</strong> (F-06, D-AT-conc-04), que era M0; '
  u'entra a <strong>conciliação parcela a parcela por tributo</strong> em M1; o painel unificado da jornada passa a ser só o pipeline do Dashboard, na mesma faixa; mudam as descrições da conciliação financeira, da próxima ação e do link da inconsistência, que vale para toda divergência da jornada. '
  u'<strong>Inconsistências:</strong> pela DT-02, as <strong>nove do lote 2 do atendimento</strong>, no Live do tax-rs desde 30/11/2026, saem das novas e passam ao mapa com as faixas de antes (M0 4, M1 3, M2 2); '
  u'entra o <strong>teto do SLA pelo prazo do crédito</strong> em M1 (D-ATL-03); mudam as descrições do kanban por grupo, das ações do card, da atribuição pela menor carga e da elegibilidade. '
  u'<strong>Organização:</strong> entram as quatro <strong>funcionalidades por cliente</strong>, em M1 (D-AT-cad-01). '
  u'Total de 392 para <strong>398</strong> (388 do mapa + 10 novas); o <strong>M0 fica em 147</strong>: entra a jornada (+1) e sai a F-06 (−1).</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.19</div><div class="ver-desc">'
  u'04/12/2026 — Base: <strong>Mapa v2.17, com 373 funcionalidades em 24 módulos</strong>, sobre os PRDs de Conciliação 3.9, Crédito 3.4, Inconsistências 1.8, Fornecedor 2.7, Ingestão 2.5 e o novo PRD de Ferramentas fiscais 1.0. '
  u'Entram as <strong>16 funcionalidades da calculadora da Receita Federal</strong>, todas no tax-rs e nenhuma no app: sete na Conciliação (a etapa 1 da CAPUR), três no módulo novo Ferramentas fiscais, duas em Inconsistências, uma em Créditos, uma em Fornecedores e duas na Ingestão. '
  u'Faixas: <strong>M0 1</strong> (o DF do Simples sem IBSCBSTot, D-AT-calc-07), <strong>M1 11</strong> e <strong>M2 4</strong> (as três das Ferramentas fiscais e o aviso do XSD, D-AT-calc-03). '
  u'O <strong>detalhe do DF e do RF</strong> (AV-DF, AV-RF e AV-HU, no app) sai das novas e passa ao mapa: onze novas viram dez funcionalidades em M0, porque a Aba Movimentos do RF se fundiu ao Histórico de movimentos de valor (DT-03). '
  u'Mudam também nomes e descrições: “Conciliação financeira pela apropriação do ente” no lugar de “pelos comprovantes”, “Catálogo tipificado em sete famílias”, o confronto como etapa 2 da CAPUR, as taxonomias CAPUR e CFIN, o painel da jornada, o kanban com “Aguardando terceiro”, '
  u'a próxima ação sugerida, a conciliação financeira do recolhimento com a Receita Federal (CBS) e o Comitê Gestor (IBS) nomeados e o upload de comprovante, que deixa de dizer que desbloqueia a apropriação (D-03). Nenhuma faixa existente muda. '
  u'Total de 377 para <strong>392</strong> (373 do mapa + 19 novas); o <strong>M0 fica em 147</strong>: entra o Simples (+1) e sai uma pela fusão da Aba Movimentos (−1).</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.18.3</div><div class="ver-desc">'
  u'03/12/2026 — Débito (PRD 1.6.4, commit <code>097f3ec</code>): os dois gráficos da Visão Geral passam a funcionar — a <strong>composição mensal por parcela do débito</strong> (F-07) e o <strong>valor extinto por meio</strong> (F-08), com Todos/IBS/CBS, totais iguais aos cards e o clique que abre os Registros Fiscais filtrados — e os filtros (F-05) ganham parcela do débito, mês da extinção, parcialmente extinto e split/guia no método. '
  u'<strong>Nenhuma faixa nova e nenhuma faixa muda</strong>: são evoluções de funcionalidades que já estavam no mapa (<em>3 abas: Visão Geral · RFs · DFs</em> e <em>Filtros multi-seleção</em>, ambas em M1); só as descrições, lidas do mapa detalhado, mudam. O total e o M0 seguem iguais.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.18.2</div><div class="ver-desc">'
  u'02/12/2026 — Contratos ganha a funcionalidade <strong>Ajuste dos DFs em aberto ao trocar o método</strong> (F-12 do PRD de Contratos v2.10, no tax-rs pelo PR #81): '
  u'quem grava um contrato que troca o método decide se os DFs em aberto do fornecedor acompanham ou se vale só para os novos. Faixa <strong>M1</strong>: a cadeia fecha sem ela, pelo recolhimento assumido DF a DF, e ela tira o operador desse trabalho.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.18.1</div><div class="ver-desc">'
  u'02/12/2026 — Correção. Duas das 11 novas do detalhe do DF e do RF passam a descrever o detalhe com o AV-HU, no app desde 02/12: '
  u'o <strong>Histórico do documento</strong> leva a apuração por tributo dentro dele, com os cartões, o saldo depois, o atalho Só a apuração e um CSV só, '
  u'e a <strong>linha do tempo do documento</strong> fica como funcionalidade própria, no lugar de “Apuração por tributo e linha do tempo”, que descrevia as abas antigas. '
  u'No RF, o histórico também traz a apuração do tributo, e o detalhe tem seis abas. Nenhuma faixa muda; seguem como novas, porque ainda não estão no produto do time.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.18</div><div class="ver-desc">'
  u'02/12/2026 — Base: <strong>Mapa v2.16, com 346 funcionalidades</strong>. O <strong>lote 1 do atendimento de Inconsistências</strong> entrou no app (AV-GS, aprovado em 02/12): '
  u'13 funcionalidades saem das novas e passam ao mapa, 10 em M0 e 3 em M1, com a mesma faixa. O total não muda; as novas caem de 43 para 30, e as 9 do lote 2 do atendimento continuam entre elas.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.17</div><div class="ver-desc">'
  u'27/11/2026 — Base: <strong>Mapa v2.15, com 333 funcionalidades</strong>. Entra o <strong>novo detalhe do documento e do registro fiscal</strong>, '
  u'com abas no topo, a pedido do usuário para o roadmap de dezembro: 11 funcionalidades no módulo Créditos IBS/CBS, todas em M0. A estrutura foi aprovada em 10/11 '
  u'(D-DF-01..07 e D-RF-01..10) e está no protótipo do app desde 11/11, mas ainda não no produto do time, por isso entram como novas. '
  u'As abas de eventos dependem do módulo de Eventos fiscais, que segue em M1: até ele entrar, a aba aparece com o quadro de ajustes e o estado vazio.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.16</div><div class="ver-desc">'
  u'12/11/2026 — Base: <strong>Mapa v2.15, com 333 funcionalidades</strong>. Entra o <strong>atendimento de Inconsistências</strong> — grupos, roteamento, '
  u'sorteio pela menor carga e SLA —, aprovado na proposta de Grupos e SLA e escrito no PRD v1.6: 22 funcionalidades novas, que ainda não estão no produto, '
  u'14 em M0, 6 em M1 e 2 em M2, com a faixa sugerida na proposta. O teto do SLA pelo prazo do crédito fica fora enquanto a decisão dele estiver em aberto.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.15</div><div class="ver-desc">'
  u'10/11/2026 — Base: <strong>Mapa v2.14, com 333 funcionalidades</strong>. Entra o <strong>lote 2 de Eventos fiscais</strong> (AV-E2), '
  u'promovido ao app no mesmo dia: cinco funcionalidades no módulo 22, a família I e os alertas de competência em Inconsistências e o sétimo '
  u'contexto da API em Integrações. As oito em M1, com o módulo, cuja faixa segue provisória até a decisão de escopo. O M0 não muda.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.14</div><div class="ver-desc">'
  u'09/11/2026 \u2014 Base: <strong>Mapa v2.13, com 325 funcionalidades</strong>. Entra a <strong>importação de eventos por CSV</strong> '
  u'no módulo 22, corrigida no app pela DV-11 do PRD de Eventos fiscais, em M1 como o resto do módulo: tira o operador do meio para quem ainda '
  u'não integrou, e a cadeia mínima do crédito fecha sem ela. O M0 não muda.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.13</div><div class="ver-desc">'
  u'09/11/2026 \u2014 Base: <strong>Mapa v2.12, com 324 funcionalidades</strong>. Entram os pacotes <strong>AV-EV</strong> e '
  u'<strong>AV-EF</strong>, promovidos ao app depois de aprovados: 3 funcionalidades em Inconsistências (2 em M1 e 1 em M2) e o '
  u'módulo 22, <strong>Eventos fiscais</strong>, com 15, todas em M1 em caráter provisório, até a decisão de escopo. O M0 não muda.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.12</div><div class="ver-desc">'
  u'29/10/2026 \u2014 Base: <strong>Mapa v2.11, com 306 funcionalidades</strong>. Entra o módulo <strong>PCONT</strong>, promovido ao app '
  u'depois de aprovado (AV-PC), com 20 funcionalidades: 6 em M0, 11 em M1 e 3 em M2. O painel executivo e a auditoria das ações vieram '
  u'com ele. O M0 passa de 116 para 122.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.11</div><div class="ver-desc">'
  u'26/10/2026 \u2014 Base: <strong>Mapa v2.10, com 286 funcionalidades</strong>. <strong>D20 decidida:</strong> entra como novo o '
  u'<strong>login próprio por e-mail e senha</strong>, em M0, e o <strong>SSO corporativo</strong> desce a M1. Sai do mapa a '
  u'<em>troca de perfil in-session</em>, que estava em M0 e passa a ser só do protótipo (D-USR-06), e entra o '
  u'<em>escopo por CNPJ do usuário</em>, em M1 (D-USR-05). O M0 passa de 117 para 116.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.10</div><div class="ver-desc">'
  u'26/10/2026 \u2014 Base: <strong>Mapa v2.9, com 286 funcionalidades</strong>. O app de avaliação foi incorporado ao '
  u'master, e as quatro funcionalidades da parcialidade deixam de ser novas e passam ao mapa, no módulo de Créditos, '
  u'com a mesma faixa, <strong>M0</strong>. A gestão de usuários implementada traz duas ao mapa, ambas em <strong>M1</strong>: '
  u'histórico do usuário e redefinição de senha pelo administrador; as abas por situação viraram filtro. '
  u'<strong>O M0 não muda.</strong> Entra a D20, em aberto: login próprio no M0 e SSO em M1, pelas decisões da gestão de usuários.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.9</div><div class="ver-desc">'
  u'22/10/2026 \u2014 <strong>Parcialidade do crédito.</strong> Entram como novas, todas em <strong>M0</strong>, as quatro '
  u'funcionalidades do PRD de Crédito 3.3: partição do crédito por tributo, selo por tributo no documento, detalhe do documento '
  u'com as duas partições e histórico de movimentos de valor. Ficam como novas até o protótipo da branch <code>parcialidade-prototipo</code> '
  u'ser aprovado; aí passam ao mapa. A faixa segue a D-PAR-10: o que o relatório de parcialidade classificou como gravidade alta entra no M0.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.8</div><div class="ver-desc">'
  u'24/09/2026 \u2014 Base: <strong>Mapa v2.8, com 280 funcionalidades</strong>. Entram as <strong>tr\u00eas'
  u' funcionalidades</strong> do cat\u00e1logo de inconsist\u00eancias \u2014 filtro por fam\u00edlia, coluna'
  u' Fam\u00edlia na listagem e filtro de fam\u00edlia e tipo no kanban \u2014 todas em <strong>M1</strong>.'
  u' <strong>O M0 n\u00e3o muda.</strong></div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.7.1</div><div class="ver-desc">'
  u'24/09/2026 — Correção, sem mudança de faixa. A contagem de módulos era escrita à mão em três lugares e ainda dizia '
  u'<strong>20</strong> depois que o mapa passou a ter <strong>21</strong>. Agora é contada do próprio mapa, como o total de '
  u'funcionalidades já era. Entram também as notas de v2.6 e v2.7, que tinham ficado sem registro aqui.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.7</div><div class="ver-desc">'
  u'22/09/2026 — Base: <strong>Mapa v2.7, com 277 funcionalidades</strong>. Entram <strong>52 itens</strong> do inventário '
  u'revisto — 41 em <strong>M1</strong> e 11 em <strong>M2</strong>. <strong>O M0 não muda.</strong> Com as nove '
  u'funcionalidades que ainda não existem no produto, a proposta passa a cobrir <strong>286 itens</strong>.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.6</div><div class="ver-desc">'
  u'21/09/2026 — Entram as funcionalidades do <strong>motor de compensação do art. 53</strong>, da glosa por causa, do ciclo '
  u'do débito, das integrações com o ERP e da conciliação com a apuração assistida. Tudo em <strong>M1</strong>, fechando a '
  u'decisão D18. <strong>O M0 não muda.</strong></div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.5</div><div class="ver-desc">'
  u'18/09/2026 — Entram <strong>seis itens de ressarcimento nos outros módulos</strong>, todos em <strong>M1</strong> (D17): card do '
  u'Início, painel do Crédito, aviso do Débito, família de inconsistências, enquadramento na Organização e saída para ressarcimento '
  u'na Apuração. <strong>O M0 não muda.</strong> Descrições do método de extinção, da composição de créditos e do resumo da '
  u'apuração corrigidas pela auditoria. Nova decisão em aberto: motor de compensação do art. 53 (D18). Base: Mapa v2.4.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.4</div><div class="ver-desc">'
  u'18/09/2026 — Entra o módulo <strong>Ressarcimento</strong>, implementado no protótipo em simulação 2026: 15 funcionalidades, '
  u'<strong>nenhuma no M0</strong> (D16) — 13 em M1 e 2 em M2. O M0 não muda. Base: Mapa de Funcionalidades v2.3.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.3</div><div class="ver-desc">'
  u'16/09/2026 — <strong>Cada funcionalidade abre a própria descrição.</strong> Clicar na linha mostra o que ela '
  u'faz, o tipo, a origem, a história da faixa, a ordem de construção e o link para a descrição completa no PRD do '
  u'módulo — com botões para expandir um módulo ou a página inteira. Os vínculos foram conferidos um a um no texto '
  u'dos PRDs e ficam registrados no Mapa detalhado; o gerador falha se algum levar a uma âncora que não existe. '
  u'Onde não há PRD, a linha diz <em>sem PRD</em>. A planilha ganha as colunas Descrição e PRD.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.2</div><div class="ver-desc">'
  u'15/09/2026 — Entra o <strong>aviso ao fornecedor do recolhimento</strong> (Pagamentos RAD), em <strong>M0</strong>: '
  u'paga a guia, o fornecedor recebe o comprovante e o recado que impede o pagamento em duplicidade. É a contrapartida '
  u'do que o recorte do portal tinha deixado de fora, e chega por e-mail em vez de exigir que ele entre no portal. '
  u'O mapa vai de 183 para 184 funcionalidades; o M0, de 113 para 114.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.1</div><div class="ver-desc">'
  u'15/09/2026 — <strong>Revisão de faixa por Toshio:</strong> 22 mudanças e 1 confirmação, registradas uma a '
  u'uma na seção 04, com a faixa anterior ao lado da nova. O M0 passa de 102 para 113. As entradas de maior '
  u'efeito: <em>Inteligência</em> quase inteira (5 de 6), a orquestração de <em>Execução RAD</em> por CNPJ e por '
  u'contrato, <em>Conciliação</em> completa, e o envio de comprovante pelo portal. A saída de maior efeito: '
  u'<em>Split Payment</em> vai para M2, e o piloto passa a cobrir dois dos três métodos de recolhimento. '
  u'O gerador passa a aplicar as revisões sobre a atribuição original em vez de reescrevê-la, para que a faixa '
  u'anterior, o autor e a data sobrevivam à próxima revisão.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v2.0</div><div class="ver-desc">'
  u'15/09/2026 — <strong>A priorização passa a ser exportável para revisão.</strong> A mesma execução que gera esta '
  u'página grava <code>priorizacao-mvp.xlsx</code>: uma linha por funcionalidade, com a faixa proposta ao lado das '
  u'colunas em branco que o revisor preenche, mais o resumo por módulo e as instruções. Nenhuma faixa mudou — o que '
  u'muda é que revisar deixa de exigir transcrever a página à mão.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v1.9</div><div class="ver-desc">'
  u'14/09/2026 — <strong>Régua de cobrança entra no M0.</strong> Seis funcionalidades do módulo de Automações; '
  u'relatórios agendados e ITSM permanecem em M1. A decisão traz junto dois itens novos, ambos inexistentes: '
  u'o <em>motor de execução</em> — sem ele o módulo só desenha automações — e o <em>envio de e-mail transacional</em>, '
  u'que passa a atender também o convite do fornecedor. M0 passa de 94 para 102.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v1.8</div><div class="ver-desc">'
  u'14/09/2026 — <strong>Portal do Fornecedor recortado.</strong> O M0 fica com quatro entregas: acesso por convite, '
  u'<em>painel inicial</em> e <em>comprovantes de pagamento disponíveis ao fornecedor</em> — as duas novas, que não '
  u'existem hoje — e a listagem dos documentos contra o comprador. As outras oito vão para M1, inclusive o aviso de '
  u'recolhimento assumido, cujo custo está declarado na seção 06. M0 passa de 100 para 94.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v1.7</div><div class="ver-desc">'
  u'14/09/2026 — <strong>O módulo de Integrações sai do M0</strong>: no primeiro momento a configuração é por '
  u'variável de ambiente, e as 16 funcionalidades de gestão vão para M1, junto com o vínculo da política de execução '
  u'com a conexão de destino. Os três contextos da API e as quatro integrações externas <em>permanecem</em> no M0 — '
  u'contexto é capacidade, módulo é tela. M0 passa de 113 para 100.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v1.6</div><div class="ver-desc">'
  u'14/09/2026 — Entram quatro <strong>integrações externas a desenvolver</strong>, todas em M0: Receita Federal '
  u'(CBS), Comitê Gestor (IBS), RAD e Databricks para comprovantes. Nenhuma existe hoje. As duas primeiras são o '
  u'que transforma a conciliação em confronto de verdade — e trazem ao MVP uma data que o time não controla. '
  u'M0 passa de 109 para 113; as funcionalidades fora do mapa, de 1 para 5.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v1.5</div><div class="ver-desc">'
  u'14/09/2026 — O acesso do fornecedor por convite e a importação em massa por CSV foram <strong>implementados</strong>. '
  u'As onze funcionalidades deixam de ser previsão e entram no mapa, que vai de 172 para 183. '
  u'M0 passa de 99 para 109; das funcionalidades fora do mapa resta apenas o SSO corporativo.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v1.4</div><div class="ver-desc">'
  u'14/09/2026 — <strong>Proposta aprovada.</strong> D1 (o critério é a cadeia do crédito) e D2 (Execução RAD em 5 de 15) '
  u'aprovadas, fechando as seis decisões da proposta. Escopo do MVP definido em 99 funcionalidades.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v1.3</div><div class="ver-desc">'
  u'14/09/2026 — Removida a seção de pré-requisitos de fundação (persistência, autenticação, Apuração Assistida, '
  u'motor de automações e cálculo de juros e multa), e com ela a decisão D5, que existia só para aprová-los. '
  u'A proposta passa a tratar apenas do escopo funcional.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v1.2</div><div class="ver-desc">'
  u'14/09/2026 — A API no M0 passa a ter escopo declarado: três dos seis contextos (ingestão de DFs, RAD ↔ ERP e '
  u'garantia de crédito). D7 decidida — o fornecedor entra por convite com senha própria, o que acrescenta a segunda '
  u'funcionalidade nova. M0 em 99 de 173.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v1.1</div><div class="ver-desc">'
  u'14/09/2026 — Três decisões tomadas: <strong>API</strong>, <strong>Portal do Fornecedor</strong> e <strong>SSO</strong> '
  u'no M0. O MVP passa de 71 para 98 funcionalidades. Acrescenta a ordem de construção interna do portal (P1/P2/P3), '
  u'o SSO como funcionalidade nova fora do mapa, e a decisão D7 sobre o acesso do fornecedor externo.</div></div>')
A(u'<div class="ver-row"><div class="ver-num">v1.0</div><div class="ver-desc">'
  u'14/09/2026 — Primeira proposta, sobre o Mapa de Funcionalidades v2.1 (172 funcionalidades, 20 módulos). '
  u'Quatro faixas, atribuição item a item, cinco pré-requisitos de fundação e cinco decisões em aberto.</div></div>')
A(u'</div>')

A(u'''</div>
<script>
/* Expandir e recolher. As linhas abrem e fecham sem script; ele so move varias de uma vez. */
document.addEventListener('click', function (e) {
  var b = e.target.closest('[data-expandir]');
  if (!b) return;
  var alvo = document.getElementById(b.getAttribute('data-expandir'));
  if (!alvo) return;
  var abrir = b.getAttribute('data-abrir') === '1';
  alvo.querySelectorAll(b.getAttribute('data-que') || 'details.fd').forEach(function (d) { d.open = abrir; });
});
/* link para uma funcionalidade abre a linha dela */
function abrirAncora() {
  var el = document.getElementById(location.hash.slice(1));
  if (el && el.tagName === 'DETAILS') { el.open = true; el.scrollIntoView(); }
}
window.addEventListener('hashchange', abrirAncora);
abrirAncora();
</script>
</body>
</html>
''')

io.open(DEST, 'w', encoding='utf-8', newline='').write(head + u'\n'.join(B))
print('gerado', DEST)
print('funcionalidades: M0=%d M1=%d M2=%d total=%d; itens: %d, no M0 %d (antes %d)' % (tot['M0'], tot['M1'], tot['M2'], TOTAL, N_ITENS, ITENS_M0, ITENS_M0_ANTES))

# ── planilha de revisao ────────────────────────────────────────────────────
# A pagina e para ler; a planilha e para revisar. As duas saem da mesma fonte
# na mesma execucao, para nao existir versao da priorizacao que so uma conheca.
try:
    import priorizacao_xlsx
except ImportError:
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import priorizacao_xlsx
    except ImportError as e:
        priorizacao_xlsx = None
        print('AVISO: planilha nao gerada (%s). Instale com: pip install openpyxl' % e)

if priorizacao_xlsx:
    n = priorizacao_xlsx.gerar(
        BASE + XLSX, AGR, ITEM, INFO, REV_HIST + MUDOU, URL_DOCS,
        {'tot': tot, 'total': TOTAL, 'itens': N_ITENS, 'versao': VERSAO, 'data': DATA, 'base': BASE_MAPA})
    print('gerado', BASE + XLSX, '-', n, 'linhas')
