# -*- coding: utf-8 -*-
"""Temas, épicos e funcionalidades agregadas (D-EP-01..08 e D-FA-01..09).

A fonte é tools/agregadas.json. A faixa (M0, M1, M2) é da AGREGADA e vale para todos os
itens dela (D-FA-01, D-FA-05). O item é a funcionalidade do Mapa, identificada por
[módulo, nome]. Funcionalidade nova no Mapa ou em NOVAS precisa entrar num grupo daqui na
mesma entrega: sem isso, gerar-priorizacao.py falha.
"""
import io
import json
import os
import re

AQUI = os.path.dirname(os.path.abspath(__file__))
D = json.load(io.open(os.path.join(AQUI, 'agregadas.json'), encoding='utf-8'))
TEMAS, EPICOS, AGREGADAS = D['temas'], D['epicos'], D['agregadas']
FAIXAS_OK = ('M0', 'M1', 'M2')
TEMA = {t['id']: t for t in TEMAS}
EPICO = {e['id']: e for e in EPICOS}
AG = {a['id']: a for a in AGREGADAS}
# (módulo, nome) retirado por repetição -> (módulo, nome) que ficou (D-FA-06)
RETIRADOS = {tuple(r['de']): tuple(r['para']) for r in D['retirados']}

DE_ITEM = {}
for _a in AGREGADAS:
    assert _a['epico'] in EPICO and _a['id'].startswith(_a['epico'] + '.'), (u'agregada com épico errado', _a['id'])
    assert _a['faixa'] in FAIXAS_OK, (u'faixa inválida na agregada', _a['id'])
    for _g in _a['grupos']:
        for _i in _g['itens']:
            assert tuple(_i) not in DE_ITEM, (u'item em duas agregadas', _i, DE_ITEM.get(tuple(_i)), _a['id'])
            DE_ITEM[tuple(_i)] = _a['id']
assert len(AG) == len(AGREGADAS) and all(e['tema'] in TEMA for e in EPICOS)


def itens(a):
    return [tuple(i) for g in a['grupos'] for i in g['itens']]


def conferir(existentes):
    """existentes: [(módulo, nome)] do mapa e das novas. Falha se algo não tem agregada ou sobrou aqui."""
    ex = set(existentes)
    sem = [i for i in existentes if i not in DE_ITEM]
    sobra = [i for i in DE_ITEM if i not in ex]
    assert not sem, (u'funcionalidade sem agregada: incluir em tools/agregadas.json', sem)
    assert not sobra, (u'agregada cita funcionalidade que não existe mais', sobra)


INI, FIM = '/* EPICOS:INICIO', '/* EPICOS:FIM */'


def gravar_no_mapa(caminho, mods):
    """Escreve no mapa o épico e a agregada de cada funcionalidade, por posição. mods: [(nome, [funcionalidade])]."""
    s = io.open(caminho, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in s else '\n'
    j = lambda o: json.dumps(o, ensure_ascii=False)
    linhas = [INI + u' gerado por tools/gerar-priorizacao.py a partir de tools/agregadas.json; não editar à mão */',
              'var EP_NOME = ' + j({e['id']: e['nome'] for e in EPICOS}) + ';',
              'var AG_NOME = ' + j({a['id']: a['nome'] for a in AGREGADAS}) + ';',
              u'/* agregada de cada funcionalidade, na posição dela em MODS */',
              'var AG_DE = ['] + ['  ' + j([DE_ITEM.get((m, n), '') for n in fs]) + ',' for m, fs in mods] + ['];', FIM]
    bloco = nl.join(linhas)
    if INI in s:
        s = s[:s.index(INI)] + bloco + s[s.index(FIM) + len(FIM):]
    else:
        s = s.replace('var GROUPS', bloco + nl + nl + 'var GROUPS', 1)
    io.open(caminho, 'w', encoding='utf-8', newline='').write(s)
