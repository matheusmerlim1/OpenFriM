"""Estado de definição do esboço, arrastar, glifos e divisão de linhas."""
from __future__ import annotations
import numpy as np
from nucleo.relacoes.constantes import GLIFO, TOL
from nucleo.relacoes.sistema import Sistema
from nucleo.relacoes.operacoes import _mover_nos
from nucleo.relacoes.referencias import coord, eh_ponto, garantir


def _so_membros(e: dict) -> dict | None:
    """Esboço só de linhas de membro (perfil, aresta ou convertida), sem arco, ponto, relação nem cota — o de todo
    modelo aberto (barras → linhas, adotar): toda ponta é fixa no Sistema, nenhum grupo livre, nenhum resíduo de
    relação/cota → o mesmo resultado do Sistema, sem montá-lo (andaime de 11 mil barras: 0,14 s na 1ª abertura,
    tempo-59). None se não for esse caso."""
    if e["arcos"] or e["pontos"] or e["relacoes"] or e["cotas"]:
        return None
    for o in e["linhas"]:
        if not (o.get("perfil") or o.get("ref_perfil") or o.get("ref_linha")) or "a" not in o or "b" not in o:
            return None
    return {"gl": 0, "conflitos": [], "linhas": dict.fromkeys(range(len(e["linhas"])), "def"), "arcos": {},
            "pontos": {}, "texto": "Totalmente definido"}


def estado(m) -> dict:
    """{'gl': graus de liberdade, 'texto', 'linhas'/'arcos'/'pontos': {índice: 'sub'|'def'|'conf'}, 'conflitos'}."""
    e = garantir(m.esboco)
    rapido = _so_membros(e)
    if rapido is not None:
        return rapido
    S = Sistema(m)
    st = S.estado()
    conf_refs = set()
    for o in st["conflitos"]:
        item = e["relacoes" if o[0] == "rel" else "cotas"][o[1]]
        conf_refs |= {r.split(".")[0] for r in item["refs"]}

    def cor(ref):
        if ref in conf_refs:
            return "conf"
        return "sub" if any(g in st["livres"] for g in S.grupos_de(ref)) else "def"
    out = {"gl": st["gl"], "conflitos": st["conflitos"],
           "linhas": {k: cor(f"L{o['id']}") for k, o in enumerate(e["linhas"])},
           "arcos": {k: cor(f"A{o['id']}") for k, o in enumerate(e["arcos"])},
           "pontos": {k: cor(f"P{o['id']}") for k, o in enumerate(e["pontos"])}}
    if st["conflitos"]:
        out["texto"] = f"Superdefinido — {len(st['conflitos'])} relação(ões)/cota(s) em conflito"
    elif st["gl"] == 0:
        out["texto"] = "Totalmente definido"
    else:
        out["texto"] = f"Subdefinido ({st['gl']} grau(s) de liberdade)"
    return out


_GUARDADO: dict = {}                    # assinatura → estado dos últimos esboços calculados (Ctrl+Z volta a um deles)
_N_GUARDADOS = 6

def _vetor(a: np.ndarray):
    """ndarray no pickle da assinatura: (tipo, forma, bytes) — os mesmos números byte a byte, sem o __reduce_ex__
    do numpy (que faz um import por vetor; com o PySide6 carregado cada import passa pelo gancho dele: 8 mil linhas
    = 16 mil vetores, ~0,12 s por assinatura no andaime grande; rodada 7 de tempo)."""
    return _de_bytes, (a.dtype.str, a.shape, a.tobytes())


def _de_bytes(tipo, forma, dados):
    return np.frombuffer(dados, tipo).reshape(forma)


def assinatura(m) -> bytes:
    """Tudo de que estado(m) depende, exato (pickle: números byte a byte): linhas, arcos, pontos, relações e cotas do
    esboço e as coordenadas dos nós."""
    import copyreg
    import io
    import pickle
    e = garantir(m.esboco)
    nos = np.array(list(getattr(m, "juntas", {}).values()), float).tobytes()
    buf = io.BytesIO()
    p = pickle.Pickler(buf, protocol=5)
    p.dispatch_table = {**copyreg.dispatch_table, np.ndarray: _vetor}
    p.dump([e[c] for c in ("linhas", "arcos", "pontos", "relacoes", "cotas")] + [nos])
    return buf.getvalue()


def estado_guardado(m) -> dict:
    """estado(m), guardado pela assinatura: a árvore e a vista do esboço pedem o mesmo estado a cada desenho
    (abrir, Ctrl+Z, ✓ de feature: ~0,2–0,4 s cada no modelo grande, 18/dez). Guarda os últimos _N_GUARDADOS esboços:
    desfazer/refazer volta a um estado já calculado (rodada 9). Quem recebe não altera o dicionário.
    Esboço só de membros (_so_membros): direto, sem a assinatura (pickle de todas as linhas, ~25 ms no andaime)."""
    rapido = _so_membros(garantir(m.esboco))
    if rapido is not None:
        return rapido
    try:
        a = assinatura(m)
    except Exception:  # noqa: BLE001 — algo no esboço que o pickle não grava: calcula sem guardar
        return estado(m)
    st = _GUARDADO.pop(a, None)
    if st is None:
        st = estado(m)
    _GUARDADO[a] = st                            # o mais recente no fim; sai o mais antigo
    while len(_GUARDADO) > _N_GUARDADOS:
        _GUARDADO.pop(next(iter(_GUARDADO)))
    return st


def arrastar(m, antigo, novo) -> dict:
    """Arrasto de um ponto respeitando as relações e cotas (o resto do esboço se acomoda). Sem relação envolvida,
    é o mover simples. ValueError se o ponto está preso (fixo, membro) ou não dá para chegar lá."""
    from nucleo.esboco import mover_ponto
    e = garantir(m.esboco)
    if not e["relacoes"] and not e["cotas"]:
        from nucleo.esboco_modelo.regenerar import regenerar
        r = mover_ponto(m, antigo, novo)
        regenerar(m)                                        # plano pelo ponto / linha convertida vão junto
        return r
    S = Sistema(m)
    g = S.grupo_em(antigo)
    if g is None:
        return {"pontas": 0, "no": None}
    if S.fixo[g] and not any(np.linalg.norm(q - np.asarray(antigo)) <= TOL for q in m.juntas.values()):
        raise ValueError("ponto fixo (relação Fixa, origem ou ponta de membro)")
    novo = _na_linha_fixa(e, S, g, novo)
    S2 = Sistema(m, {g: novo})
    if not S2.resolver():
        raise ValueError("as relações/cotas não deixam o ponto ir até aí")
    andou = S2.aplicar()
    no = next((j for j, q in m.juntas.items() if np.linalg.norm(q - np.asarray(antigo)) <= TOL), None)
    if no is not None:
        m.juntas[no] = np.asarray(novo, float).copy()
    _mover_nos(m, [(a, b) for a, b in andou if np.linalg.norm(a - np.asarray(antigo)) > TOL])
    return {"pontas": len(andou), "no": no, "pos": np.asarray(novo, float)}


def _na_linha_fixa(e, S, g, novo) -> np.ndarray:
    """Ponta de linha com relação Fixa: só desliza na reta da linha (o alvo vira a projeção nela); ponta de duas
    linhas fixas não paralelas não anda."""
    retas = []
    for r in e["relacoes"]:
        if r["tipo"] == "fixa" and r.get("linha") is not None and g in S.grupos_de(r["refs"][0]):
            p0, p1 = (np.asarray(x, float) for x in r["linha"])
            retas.append((p0, (p1 - p0) / np.linalg.norm(p1 - p0)))
    novo = np.asarray(novo, float)
    if not retas:
        return novo
    p0, d = retas[0]
    if any(np.linalg.norm(np.cross(d, d2)) > 1e-6 for _, d2 in retas[1:]):
        raise ValueError("ponto fixo (ponta de duas linhas fixas)")
    return p0 + float((novo - p0) @ d) * d


def glifos(m) -> list[tuple[np.ndarray, str]]:
    """Posição e símbolo de cada relação (para desenhar ao lado da entidade, como os ícones do SOLIDWORKS)."""
    e = garantir(m.esboco)
    out = []
    for r in e["relacoes"]:
        P = []
        for ref in r["refs"]:
            if ref == "O":
                P.append(np.zeros(3))
            elif eh_ponto(ref):
                P.append(coord(e, ref))
            elif ref[0] == "L":
                P.append(coord(e, ref + ".m"))
            else:
                P.append(coord(e, ref + ".c"))
        out.append((np.mean(P, axis=0), GLIFO.get(r["tipo"], "?")))
    out += [((ln["a"] + ln["b"]) / 2, GLIFO["em_aresta"]) for ln in e["linhas"] if ln.get("ref_linha")]
    return out


def ao_dividir_linha(e: dict, id_velho: int, id_novo: int):
    """Linha dividida em duas: relações de direção valem para as duas; cotas de comprimento saem."""
    novas = []
    for r in e.get("relacoes", []):
        if f"L{id_velho}" in r["refs"] and r["tipo"] in ("horizontal", "vertical", "ao_longo_x", "ao_longo_y",
                                                          "ao_longo_z", "paralela", "perpendicular", "colinear",
                                                          "fixa"):
            novas.append({**r, "refs": [f"L{id_novo}" if x == f"L{id_velho}" else x for x in r["refs"]]})
    e.setdefault("relacoes", []).extend(novas)
    e["relacoes"] = [r for r in e["relacoes"] if not (r["tipo"] in ("igual", "ponto_medio", "simetrica")
                                                      and f"L{id_velho}" in r["refs"])]
    e["cotas"] = [c for c in e.get("cotas", []) if f"L{id_velho}" not in c["refs"]]
