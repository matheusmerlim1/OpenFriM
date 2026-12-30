"""Bateria OpenFriM × SAP2000 (casca-6, 29/dez): pórtico em U com mãos-francesas na análise INTELIGENTE com a
geometria REAL da ligação (nucleo/casca_ligacoes: a viga para na face do pilar, o tubo da mão-francesa termina na
mesa com a boca inclinada, soldados por interpolação — sem corpo rígido dentro da ligação).

O programa roda o modelo (testes/portico_u_casca5, 1ª ordem, solver interno). O SAP2000 26 (instância própria e
oculta, testes/sap_rodar_norma, área de trabalho virtual 3) recebe a MESMA cópia mista (casca_inteligente.
modelo_misto) com:
- corpos rígidos que sobram (pontas da principal, base, transição barra → casca) → aranha de barras rígidas
  (bateria_sap_casca5_misto.aranha);
- cada ponto SOLDADO (mc.casca_amarras: u do ponto = Σ N·u dos 4 nós do elemento da parede) → o SAP2000 não tem
  restrição linear com pesos: o ponto entra na malha da parede ("imprint"): o elemento onde ele cai é partido em
  triângulos com o ponto como vértice (no lado de dois elementos, os dois são partidos; no canto, nó comum).
  A malha fica conforme — é o que a interpolação aproxima.
Medidas: U1 do topo do pilar esquerdo, U3 dos nós das mãos-francesas na viga, maior |U|, Σ reações e σ de von Mises
(pior face, centro do elemento; no SAP2000 a média dos nós de ELEMENT STRESSES - AREA SHELLS) nos elementos do
canto direito (viga–pilar) que não foram partidos.

    python -P -m testes.bateria_sap_casca6_real <saida.json>"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

SNAP, RAIO = 0.03, 320.0                  # ponto a < 3 % do lado do elemento vai para o lado; raio do canto (mm)


def modelo():
    from nucleo import casca_config as CC
    from nucleo import casca_ligacoes as CL
    from testes.portico_u_casca5 import portico_u
    m, n, fs = portico_u()
    CC.definir_modelo(m, "inteligente")
    CL.definir(m, real=True)
    return m, n


def _canto(ma, n, vm: dict) -> list:
    """Áreas de casca com o centro a menos de RAIO do canto direito (junta 3 do pórtico)."""
    c = np.asarray(ma.juntas[n[3]], float)
    out = []
    for k in vm:
        a = ma.areas.get(k)
        if a is not None and np.linalg.norm(np.mean([ma.juntas[j] for j in a["nos"]], axis=0) - c) <= RAIO:
            out.append(k)
    return sorted(out)


def openfrim(pasta: Path) -> dict:
    from nucleo.casca_conversao import modelo_analise
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_reacoes
    from testes.bateria_sap_casca5_misto import _medir
    m, n = modelo()
    pj = Projeto.abrir(escrever_s2k(m, pasta / "of.$2k"), pasta / "t")
    r = pj.rodar("DEAD", "1a", "interno")
    ma, mp = modelo_analise(pj), pj.mapa("DEAD")
    U = {int(x["Joint"]): [float(x[c]) for c in ("U1", "U2", "U3")]
         for x in tabela_deslocamentos(ma, mp, r.final, "DEAD")}
    R = {str(x["Joint"]): [float(x[c]) * 1e3 for c in ("F1", "F2", "F3")]
         for x in tabela_reacoes(ma, mp, r.final, "DEAD")}
    cs = pj.cascas("DEAD", r)
    vm = {int(a): float(v) for a, v in zip(cs["area"], cs["vm"])}
    out = _medir(U, R, n)
    out["VM"] = {k: vm[k] for k in _canto(ma, n, vm)}
    out["nos_areas"] = {k: [list(map(float, ma.juntas[j])) for j in ma.areas[k]["nos"]] for k in out["VM"]}
    return out


# ---- imprint dos pontos soldados ------------------------------------------------------------------------------
def _param(Q, p):
    a, b = Q[1] - Q[0], Q[3] - Q[0]
    return float((p - Q[0]) @ a / (a @ a)), float((p - Q[0]) @ b / (b @ b))


def _bary(T, p):
    v0, v1, v2 = T[1] - T[0], T[2] - T[0], p - T[0]
    d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
    den = d00 * d11 - d01 * d01
    v, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
    return np.array([1 - v - w, v, w])


def _inserir(tris, X, q, tol=1e-6):
    """Põe o nó q nos triângulos (lista de 3 nós; X = coordenadas): dentro → 3, num lado → 2 em cada vizinho."""
    p = X[q]
    for t in list(tris):
        b = _bary(np.array([X[i] for i in t]), p)
        if b.min() < -tol:
            continue
        zero = [i for i in range(3) if abs(b[i]) <= tol]
        if len(zero) >= 2:
            return                                          # já é vértice
        tris.remove(t)
        if not zero:
            tris += [(t[0], t[1], q), (t[1], t[2], q), (t[2], t[0], q)]
        else:                                               # no lado oposto ao vértice zero
            z = zero[0]
            a, c = t[(z + 1) % 3], t[(z + 2) % 3]
            tris += [(t[z], a, q), (t[z], q, c)]
    return


def _angulo(X, a, b, c) -> float:
    """Ângulo no vértice c do triângulo (a, b, c)."""
    u, v = X[a] - X[c], X[b] - X[c]
    return float(np.arccos(np.clip(u @ v / (np.linalg.norm(u) * np.linalg.norm(v)), -1.0, 1.0)))


def _trocar_diagonais(tris, X) -> None:
    """Lawson: troca a aresta interna de dois triângulos quando os ângulos opostos somam mais de 180° (Delaunay) —
    sem lascas finas; as arestas do contorno do elemento original (só num triângulo) não mudam."""
    for _ in range(200):
        arestas: dict = {}
        for t in tris:
            for i in range(3):
                arestas.setdefault(frozenset((t[i], t[(i + 1) % 3])), []).append(t)
        feito = False
        for e, ts in arestas.items():
            if len(ts) != 2:
                continue
            a, b = tuple(e)
            c = next(x for x in ts[0] if x not in e)
            d = next(x for x in ts[1] if x not in e)
            if _angulo(X, a, b, c) + _angulo(X, a, b, d) > np.pi + 1e-9:
                t0 = ts[0]
                k = t0.index(c)                                 # mantém o sentido (normal) do triângulo
                p, q = t0[(k + 1) % 3], t0[(k + 2) % 3]
                tris.remove(ts[0])
                tris.remove(ts[1])
                tris += [(c, p, d), (c, d, q)]
                feito = True
                break
        if not feito:
            return


def imprimir(mc) -> int:
    """mc.casca_amarras → os pontos na malha da parede (ver o cabeçalho). Devolve quantos elementos partiu."""
    am = getattr(mc, "casca_amarras", None) or []
    X = {j: np.asarray(p, float) for j, p in mc.juntas.items()}
    quads = {k: a for k, a in mc.areas.items() if len(a["nos"]) == 4 and a["secao"] != "CORPO_CASCA"}
    por_no: dict = {}
    for k, a in quads.items():
        for j in a["nos"]:
            por_no.setdefault(j, set()).add(k)
    troca, pontos = {}, {}
    for j, pesos in am:
        base = next(k for k in por_no[pesos[0][0]] if {n for n, _ in pesos} <= set(quads[k]["nos"]))
        Q = np.array([X[i] for i in quads[base]["nos"]])
        xi, eta = (0.0 if v < SNAP else 1.0 if v > 1 - SNAP else v for v in _param(Q, X[j]))
        P = (1 - xi) * (1 - eta) * Q[0] + xi * (1 - eta) * Q[1] + xi * eta * Q[2] + (1 - xi) * eta * Q[3]
        perto = [i for i in quads[base]["nos"] if np.linalg.norm(X[i] - P) < 1e-6]
        if perto:                                           # canto do elemento: nó comum
            troca[j] = perto[0]
            continue
        X[j] = P
        for k in set().union(*(por_no[i] for i in quads[base]["nos"])):
            Qk = np.array([X[i] for i in quads[k]["nos"]])
            nq = np.cross(Qk[1] - Qk[0], Qk[3] - Qk[0])
            u, v = _param(Qk, P)
            if abs((P - Qk[0]) @ nq) / np.linalg.norm(nq) < 1e-6 and -1e-9 <= u <= 1 + 1e-9 and -1e-9 <= v <= 1 + 1e-9:
                pontos.setdefault(k, []).append(j)
    prox = max(mc.areas) + 1
    for k, js in pontos.items():
        a = mc.areas.pop(k)
        n0 = a["nos"]
        tris = [(n0[0], n0[1], n0[2]), (n0[0], n0[2], n0[3])]
        for j in js:
            _inserir(tris, X, j)
        _trocar_diagonais(tris, X)
        for t in tris:
            mc.areas[prox] = {**a, "nos": list(t)}
            prox += 1
    for j, alvo in troca.items():                           # ponto no canto do elemento: o nó da parede
        for a in mc.areas.values():
            a["nos"] = [alvo if y == j else y for y in a["nos"]]
        for p in mc.padroes.values():
            p.nos = [(alvo if y == j else y, F) for y, F in p.nos]
        mc.juntas.pop(j, None)
    for j in X:
        if j in mc.juntas:
            mc.juntas[j] = X[j]
    mc.casca_amarras = []
    return len(pontos)


IMPRINT = "--sem-imprint" not in sys.argv


def separar(mc, originais: set, d: float = 1.0) -> list:
    """Junta original (mestre de corpo rígido, só ligada às barras rígidas) no mesmo lugar de um nó de casca → 1 mm
    para fora do plano do pórtico (Y): na abertura o SAP2000 para num aviso modal com nós coincidentes soltos."""
    X = {j: np.asarray(p, float) for j, p in mc.juntas.items()}
    out = []
    for j in sorted(originais & set(X)):
        if any(k != j and np.linalg.norm(X[k] - X[j]) < 1e-6 for k in X):
            mc.juntas[j] = X[j] + [0.0, d, 0.0]
            out.append(j)
    return out


COINCIDENTES = "par(es) de nós coincidentes (não ligados entre si)"


def _validar(orig):
    """Sem o aviso de nós coincidentes: a junta do canto (mestre do corpo rígido da ponta estendida do pilar) cai
    sobre um nó da alma do pilar com que não tem ligação — no programa e no SAP2000 são dois nós separados."""
    def v(s2k, liberar=()):
        r = orig(s2k, liberar)
        r["erros"] = [e for e in r["erros"] if COINCIDENTES not in e]
        return r
    return v


def sap(pasta: Path, areas: list) -> dict:
    from nucleo import casca_inteligente as CI
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes import bateria_sap_casca2 as B2
    from testes import sap_rodar_norma as R
    from testes.bateria_sap_casca5_misto import _medir, aranha
    if not getattr(R.validar, "casca6", False):
        R.validar = _validar(B2._validar(R.validar))
        R.validar.casca2 = R.validar.casca6 = True
    m, n = modelo()
    mc = CI.modelo_misto(m, ["DEAD"])
    partidos = imprimir(mc) if IMPRINT else 0
    mc = aranha(mc)
    separar(mc, set(m.juntas))
    s2k = escrever_s2k(mc, pasta / "sap.$2k", limpo=True)
    sobra = [k for k in areas if k in mc.areas]
    ops = json.dumps({"tabelas": {"ELEMENT STRESSES - AREA SHELLS": {"Area": sobra}}})
    T = R.rodar(s2k, pasta / "sap.json", "nenhum", "ASD", "DEAD", oapi=ops, abertura_s=150)
    U = {B2._no(x["Joint"]): [float(x[c]) for c in ("U1", "U2", "U3")] for x in T["DESLOC"]}
    Rr = {str(B2._no(x["Joint"])): [float(x[c]) for c in ("F1", "F2", "F3")] for x in T["REACOES"]}
    out = _medir({k: v for k, v in U.items() if isinstance(k, int)}, Rr, n)
    out["VM"] = {k: B2.vm_sap(T["ELEMENT STRESSES - AREA SHELLS"], k) for k in sobra}
    out["nos_areas"] = {k: [list(map(float, mc.juntas[j])) for j in mc.areas[k]["nos"]] for k in sobra}
    out["partidos"], out["LOG"] = partidos, T.get("LOG", [])
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        of = openfrim(Path(tmp))
        res = {"portico_u_real": {"OF": of, "SAP": sap(Path(tmp), list(of["VM"]))}}
    print({k: v for k, v in res["portico_u_real"]["SAP"].items() if k not in ("VM", "nos_areas")}, flush=True)
    saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
