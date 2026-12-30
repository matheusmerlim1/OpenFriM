"""Troca de família de perfil na Análise otimizada (pedido de 29/dez: "trocar o perfil de W para um tubo quadrado,
circular…"). Além da ordem dentro da família (faixas.vizinhos), o usuário marca as famílias permitidas — W (AISC),
tubo quadrado, tubo retangular, tubo circular, cantoneira, U… — e a faixa passa a ser a dos perfis de TODAS elas
juntas, ordenados pela massa por metro (área) ou pela altura d, com o perfil atual no meio.

Famílias: as do catálogo de perfis (nucleo.edicao.secoes.catalogo: "W (AISC)", "TUBO QUADRADO (…)"…) e as
paramétricas da treliça (chave "param:<FAM>": L, U, SHS, RHS, TUBO…). Cada família tem um TIPO (forma) para
agrupar na janela: perfil I/H, tubo quadrado, tubo retangular, tubo circular, cantoneira, U, T, barras.
Sem Qt."""
from __future__ import annotations

from functools import lru_cache

from nucleo import trelica_perfis as TP

PARAM = "param:"
TIPOS = {"I": "Perfil I / W / H", "quadrado": "Tubo quadrado", "retangular": "Tubo retangular",
         "circular": "Tubo circular", "L": "Cantoneira", "C": "U / C", "T": "Perfil T", "outro": "Barras e outros"}
_TIPO_FORMA = {"I": "I", "Pipe": "circular", "L": "L", "C": "C", "T": "T"}
_TIPO_PARAM = {"L": "L", "2L": "L", "2LU": "L", "U": "C", "SHS": "quadrado", "RHS": "retangular", "TUBO": "circular",
               "CHATA": "outro", "BARRA": "outro"}


def _cat(cat):
    if cat is None:
        from nucleo.edicao.secoes import catalogo
        cat = catalogo()
    return cat


def _tipo_box(itens: list[dict]) -> str:
    quad = sum(1 for c in itens if abs(float(c.get("d", 0) or 0) - float(c.get("bf", 0) or 0)) < 1e-6)
    return "quadrado" if quad * 2 >= len(itens) else "retangular"


_CACHE: dict = {}


def _indice(cat: dict) -> dict:
    """{chave da família: {"rotulo", "tipo", "perfis": [(nome, A, d)]}} — catálogo + paramétricas."""
    grupos: dict = {}
    for n, c in cat.items():
        if c.get("Composto") or not c.get("familia"):
            continue
        grupos.setdefault((c["familia"], c.get("forma")), []).append((n, c))
    fams: dict = {}
    for (fam, forma), itens in grupos.items():
        chave = fam if fam not in fams else f"{fam} [{forma}]"
        tipo = _tipo_box([c for _, c in itens]) if forma == "Box" else _TIPO_FORMA.get(forma, "outro")
        fams[chave] = {"rotulo": chave, "tipo": tipo, "forma": forma,
                       "perfis": [(n, float(c.get("A", 0) or 0), float(c.get("d", 0) or 0)) for n, c in itens]}
    from nucleo.perfis_lista import parametricos
    for n in parametricos():
        p = TP.parametrico(n)
        if p is None:
            continue
        ch = PARAM + p[0]
        f = fams.setdefault(ch, {"rotulo": f"{TP.FAMILIAS.get(p[0], p[0])} (paramétrico {p[0]})",
                                 "tipo": _TIPO_PARAM.get(p[0], "outro"), "forma": p[0], "perfis": []})
        f["perfis"].append((n, _area_param(n), float(p[1].get("d", 0) or 0)))
    return fams


@lru_cache(maxsize=4096)
def _area_param(nome: str) -> float:
    s = TP.secao_parametrica(nome, "A36")
    return float(s.get("Area", 0) or 0) if s else 0.0


def indice(cat: dict | None = None) -> dict:
    cat = _cat(cat)
    c = _CACHE.get(id(cat))
    if c is None or c[0] is not cat:
        _CACHE.clear()                                  # um catálogo por vez (o do programa)
        c = _CACHE[id(cat)] = (cat, _indice(cat))
    return c[1]


def familia_de(nome: str, cat: dict | None = None) -> str | None:
    """Chave da família do perfil (catálogo ou "param:<FAM>"); None se é seção só do modelo."""
    cat = _cat(cat)
    c = cat.get(nome)
    if c is not None and c.get("familia"):
        fams = indice(cat)
        ch = c["familia"]
        return ch if ch in fams and fams[ch]["forma"] == c.get("forma") else f"{ch} [{c.get('forma')}]"
    p = TP.parametrico(nome)
    return PARAM + p[0] if p else None


def disponiveis(cat: dict | None = None) -> list[dict]:
    """[{"chave", "rotulo", "tipo", "n"}] de todas as famílias, na ordem dos TIPOS e do nome."""
    fams = indice(cat)
    ordem = list(TIPOS)
    out = [{"chave": k, "rotulo": f["rotulo"], "tipo": f["tipo"], "n": len(f["perfis"])} for k, f in fams.items()]
    return sorted(out, key=lambda x: (ordem.index(x["tipo"]) if x["tipo"] in ordem else 99, x["rotulo"].lower()))


def perfis(familias, cat: dict | None = None) -> list[tuple[str, float, float]]:
    """[(nome, área mm², d mm)] dos perfis das famílias dadas (sem repetir)."""
    fams = indice(cat)
    vistos, out = set(), []
    for ch in familias:
        for x in (fams.get(ch) or {}).get("perfis", []):
            k = TP.canonico(x[0]) if TP.parametrico(x[0]) else x[0]
            if k not in vistos:
                vistos.add(k)
                out.append(x)
    return out


def vizinhos(nome: str, familias, menos: int, mais: int, ordem: str = "massa", cat: dict | None = None,
             area: float | None = None) -> list[str]:
    """Os `menos` perfis abaixo e os `mais` acima do atual na lista de TODAS as famílias marcadas (ordenada pela
    massa por metro ou pela altura d), com o atual no meio. O atual entra na lista mesmo se a família dele não
    está marcada (é a referência da comparação); seção só do modelo (sem família): entra pela `area` dela."""
    cat = _cat(cat)
    lista = perfis(familias, cat)
    can = TP.canonico(nome) if TP.parametrico(nome) else nome
    if not any((TP.canonico(n) if TP.parametrico(n) else n) == can for n, _, _ in lista):
        c = cat.get(nome)
        if c is not None:
            lista.append((nome, float(c.get("A", 0) or 0), float(c.get("d", 0) or 0)))
        elif TP.parametrico(nome):
            lista.append((nome, _area_param(nome), float(TP.parametrico(nome)[1].get("d", 0) or 0)))
        elif area:
            lista.append((nome, float(area), 0.0))
        else:
            return [nome]
    k = 2 if ordem == "altura" else 1
    lista = sorted(lista, key=lambda x: (x[k], x[1] if k == 2 else x[2], x[0]))
    nomes = [x[0] for x in lista]
    i = next(j for j, n in enumerate(nomes) if n == nome or (TP.parametrico(n) and TP.canonico(n) == can))
    return nomes[max(0, i - int(menos)):i] + [nome] + nomes[i + 1:i + 1 + int(mais)]


def texto(familias, cat: dict | None = None, max_itens: int = 2) -> str:
    """"W (AISC) + TUBO QUADRADO (…)" — o rótulo curto do botão."""
    fams = indice(cat)
    nomes = [fams[ch]["rotulo"] if ch in fams else ch for ch in familias]
    if len(nomes) > max_itens:
        return f"{', '.join(nomes[:max_itens])} +{len(nomes) - max_itens}"
    return " + ".join(nomes)
