"""Leitura de arquivo de texto do SAP2000 (.$2k / .s2k): tabelas → listas de dicionários.

Formato: linhas 'TABLE:  "NOME"' seguidas de registros 'Campo=valor   Campo="valor com espaço"'.
Linhas longas continuam com ' _' no fim. Números podem vir com vírgula decimal (Windows pt-BR).
"""
from __future__ import annotations

import re
from pathlib import Path

_PAR = re.compile(r'(\w+)=("((?:[^"]|"")*)"|\S+)')         # "" dentro das aspas = uma aspa (erros-46)

# Campos que são NOMES (texto) no SAP2000: o valor sem aspas fica texto — antes "12", "007", "1,5", "inf" viravam
# 12.0, 7.0, 1.5, inf (erros-47): a seção "1,5" gravada sem aspas na barra e com aspas na tabela de seções não abria
# ("seção '1.5' não existe"), "007" voltava "7" e "12" e "DEAD" misturavam float e texto nas chaves dos padrões
TEXTO = frozenset(("LoadPat", "LoadName", "Case", "CaseName", "OutputCase", "Combo", "ComboName", "SectionName",
                   "AnalSect", "DesignSect", "StartSect", "EndSect", "Material", "MatProp", "RebarMatL", "RebarMatC",
                   "GroupName", "Pattern", "JtPattern", "LinkProp", "CoordSys", "PlCoordSys", "Name"))


def _campo(c: str, v: str, memo: dict):
    """Valor do campo c (texto cru v): nome sem aspas fica como está; o resto pelo memo (_valor)."""
    return v if c in TEXTO and v[0] != '"' else memo[v]


def _valor(txt: str):
    t = txt.strip()
    if len(t) > 1 and t.startswith('"') and t.endswith('"'):
        return t[1:-1].replace('""', '"')
    try:
        return float(t.replace(",", "."))
    except ValueError:
        return t


def _valor_rapido(t: str):
    """_valor de um campo já separado pela expressão (sem espaços): número sem vírgula vai direto ao float; o resto
    (texto entre aspas, vírgula decimal, palavra) cai no _valor — resultado igual, ~3× mais rápido (17/dez)."""
    if t[0] == '"':
        return _valor(t)
    try:
        return float(t)
    except ValueError:
        return _valor(t)


class _Memo(dict):
    """Campo (texto cru) → valor, convertido uma vez só: num .$2k grande os mesmos textos se repetem (nº de nó,
    "Yes", 0, nome de seção) — 1,35 milhão de campos e ~29 mil textos distintos no andaime de 17 000 barras (rodada 2
    de tempo, 17/dez). Valores imutáveis (float/str): compartilhar o objeto não muda nada."""

    def __missing__(self, t: str):
        v = self[t] = _valor_rapido(t)
        return v


_CHAVE = re.compile(r"\w+").fullmatch
_CHAVES: dict = {}                               # nome de campo → é só \w? (poucos nomes distintos)


def _campos(s: str, memo: dict) -> dict | None:
    """Linha sem aspas: os mesmos campos de _PAR.findall separando por espaço e pelo 1º "=" (18/dez: ~2× mais
    rápido nas 100 mil linhas de carga nodal do modelo grande). None (quem chama usa a expressão) se algum nome de
    campo tem caractere fora de \\w — a expressão pegaria só o pedaço depois dele."""
    reg = {}
    for tok in s.split():
        c, sep, v = tok.partition("=")
        if not c and "=" in v:                    # "=x=1": a expressão acharia x=1 no meio
            return None
        if not v or not c:
            continue
        ok = _CHAVES.get(c)
        if ok is None:
            ok = _CHAVES[c] = _CHAVE(c) is not None
        if not ok:
            return None
        reg[c] = _campo(c, v, memo)
    return reg


def _simples(v: str) -> bool:
    if v[0] == '"':
        return len(v) > 1 and v[-1] == '"' and '"' not in v[1:-1]
    sp = v.split()
    return '"' not in v and len(sp) == 1 and sp[0] == v           # nenhum espaço (nem \xa0, \v…) no valor


def _campos_aspas(s: str, memo: dict, simples: dict) -> dict | None:
    """Linha com aspas (seção "TUBO 48.3x3.2", plano "Esboço 3D": 2 linhas por barra num projeto salvo) separada
    pelos 3 espaços que o SAP2000 e o OpenFriM põem entre os campos: cada pedaço tem de ser um 'Nome=valor' inteiro
    (valor entre aspas sem outra aspa dentro, ou sem espaço nem aspa) — aí os campos são os mesmos, na mesma ordem,
    de _PAR.findall. None (quem chama usa a expressão) em qualquer outro caso (tempo-59: ~25 % a menos na leitura
    do andaime de 11 mil barras salvo). simples: valor cru → _simples(valor), um por arquivo (como o memo)."""
    reg: dict = {}
    for tok in s.split("   "):
        if not tok:
            continue
        tok = tok.strip()
        if not tok:
            continue
        c, _, v = tok.partition("=")
        if not v:
            return None
        ok = _CHAVES.get(c)
        if ok is None:
            ok = _CHAVES[c] = _CHAVE(c) is not None
        bom = simples.get(v)
        if bom is None:
            bom = simples[v] = _simples(v)
        if not (ok and bom):
            return None
        reg[c] = _campo(c, v, memo)
    return reg


def _texto(caminho) -> str:
    """Conteúdo do arquivo (erros-45): UTF-8, sem a marca BOM (com ela a 1ª linha "TABLE:" de um arquivo gravado
    pelo Bloco de Notas/Excel não era reconhecida e a 1ª tabela sumia); arquivo que não é UTF-8 válido (gravado em
    ANSI, Windows-1252) é lido nessa codificação — antes os acentos viravam "\ufffd" (nome de seção, grupo, combinação
    "Seção" → "Se\ufffd\ufffdo") e iam assim para o arquivo salvo."""
    from nucleo.sap.entrada_valida import conferir_tamanho          # segurança (tempo-64): não carrega gigabytes
    p = Path(caminho)
    conferir_tamanho(p.stat().st_size, p.name)
    dados = p.read_bytes()
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dados.decode("cp1252", errors="replace")


def ler_tabelas(caminho: str | Path, progresso=None, conferir: bool = True) -> dict[str, list[dict]]:
    """Tabelas do arquivo. progresso(k, n, etapa): chamado a cada 20 000 linhas (barra da janela, 17/dez).
    conferir: arquivo sem tabela ou com número não finito → ArquivoInvalido (nucleo/sap/entrada_valida)."""
    texto = _texto(caminho)
    tabelas: dict[str, list[dict]] = {}
    atual = None
    pendente = ""
    linhas = texto.splitlines()
    n = len(linhas)
    memo = _Memo()
    simples: dict = {}
    for k, linha in enumerate(linhas):
        if progresso is not None and not k % 20000:
            progresso(k, n, "Lendo as tabelas")
        if linha.startswith("TABLE:"):
            partes = linha.split('"')
            atual = partes[1] if len(partes) > 1 else linha[6:].strip()      # TABLE: NOME sem aspas (erros-45)
            tabelas.setdefault(atual, [])
            continue
        if atual is None:
            continue
        s = linha.rstrip()
        if s.endswith(" _"):
            pendente += s[:-2] + " "
            continue
        s = pendente + s
        pendente = ""
        if not s.strip():
            continue
        reg = _campos(s, memo) if '"' not in s else _campos_aspas(s, memo, simples)
        if reg is None:
            reg = {c: _campo(c, v, memo) for c, v, _ in _PAR.findall(s)}
        if reg:
            tabelas[atual].append(reg)
    if conferir:
        from nucleo.sap.entrada_valida import conferir_tabelas      # sem tabela / nan / inf → ArquivoInvalido
        conferir_tabelas(tabelas, texto, memo)
    return tabelas
