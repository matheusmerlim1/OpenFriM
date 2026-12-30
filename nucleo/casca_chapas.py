"""Casca-5 (29/dez): CHAPAS na análise em CASCAS — como o "converter em casca" do SOLIDWORKS, toda chapa (feita no
programa por esboço ou por barras, ou lida do SOLIDWORKS — nucleo/sw_corpos) vira casca de verdade:

- POSIÇÃO: a casca vai para a SUPERFÍCIE MÉDIA da chapa (plano do esboço + o meio da extrusão: cego = t/2 para o
  lado da normal, ou o contrário com "inverter"; plano médio = o próprio plano). Antes a chapa ficava no plano do
  esboço, que é o eixo das vigas desenhadas nele (ponto de inserção 10): a casca atravessava o perfil e, com a viga
  posta embaixo da chapa (ponto de inserção 8, topo), não encostava em nó nenhum do perfil — presa só nos cantos (a
  chapa de 8 mm sobre duas W200 com 5 kN/m² fletia 516 mm em vez de ~1,6 mm);
- CONTATO: em cada barra convertida paralela à chapa, a fileira de pontos da seção mais perto dela (a face que
  encosta: mesa de cima com a chapa por cima; a alma quando a chapa corta o perfil) — se o perfil encosta na chapa
  (folga ≤ tolerância de união entre as faces) ou a atravessa. Cada ponto dessa fileira, em cada estação da malha
  da barra e dentro do contorno da chapa, vira um nó da malha da chapa (projetado na superfície média; a malha passa
  por eles — linhas "linhas_casca" em nucleo/sap/chapas_sap.malhas_areas), ligado ao nó da parede por CORPO RÍGIDO
  (Body do SAP2000; nó comum quando ficam no mesmo lugar). Ligação "rotulada": a malha da chapa liga a esse nó só
  pelas translações (nucleo/sap/areas_sap, a mesma regra das chapas em barras) — gira livre na borda;
- JUNTAS do plano do esboço dentro da chapa que não são de barra convertida em contato (canto sobre pilar/apoio,
  barra que continua barra, carga nodal) ficam presas ao ponto correspondente da superfície média por corpo rígido;
- chapa que não encosta em perfil nenhum fica como antes (no plano do esboço, pelos nós comuns), com aviso;
- chapa "só carga" ou "diafragma": em CASCAS vira casca da espessura e do material dela (padrão, "CascaChapasCarga"
  = "converter"; o peso próprio da chapa entra) ou fica como antes ("manter": a carga vai às barras das bordas e o
  diafragma amarra os cantos). Corpo rígido continua corpo rígido.
Em BARRAS nada disso roda (converter só existe em CASCAS)."""
from __future__ import annotations

import numpy as np

from . import areas as AR
from . import casca_config as CC

K_CARGA = "CascaChapasCarga"
OPCOES_CARGA = {"converter": "Viram casca (espessura e material da chapa)", "manter": "Como em barras"}
CONVERTE = ("carga", "diafragma")


def carga_converte(m) -> bool:
    return str(CC._v(m).get(K_CARGA, "converter") or "converter") != "manter"


def definir_carga(m, op: str) -> None:
    if op not in OPCOES_CARGA:
        raise ValueError(f"opção {op!r}: use {', '.join(OPCOES_CARGA)}")
    if op == "converter":
        CC._v(m).pop(K_CARGA, None)                   # padrão: sem a chave (arquivo igual ao de antes)
    else:
        CC._v(m)[K_CARGA] = op


def _defs(m) -> dict:
    return {c["nome"]: c for c in (getattr(m, "esboco", None) or {}).get("chapas", [])}


def tipos_para_casca(mc) -> list[str]:
    """Antes de _areas_nas_barras: áreas das chapas "carga"/"diafragma" → seção de casca da chapa. [chapas]."""
    if not carga_converte(mc):
        return []
    defs, feitas = _defs(mc), []
    for a in mc.areas.values():
        c = defs.get(a.get("chapa") or "")
        s = mc.secoes_area.get(a.get("secao")) or {}
        if c is None or s.get("tipo") not in CONVERTE or not float(c.get("espessura") or 0) > 0 \
                or c.get("material") not in mc.materiais:
            continue
        nome = f"CH{float(c['espessura']):g}-{c['material']}"
        if (mc.secoes_area.get(nome) or {}).get("tipo") != "casca":
            nome = f"CASCA5_{nome}"
            mc.secoes_area[nome] = AR.secao_area_padrao("casca", c["material"], float(c["espessura"]))
        a["secao"] = nome
        if c["nome"] not in feitas:
            feitas.append(c["nome"])
    return feitas


class _Nos:
    """Juntas novas da cópia, reaproveitadas a menos de tol."""

    def __init__(self, mc, tol):
        self.mc, self.tol, self.pts, self.ids = mc, tol, [], []

    def em(self, p) -> int:
        p = np.asarray(p, float)
        if self.pts:
            d = np.linalg.norm(np.asarray(self.pts) - p, axis=1)
            k = int(np.argmin(d))
            if d[k] <= self.tol:
                return self.ids[k]
        j = max(self.mc.juntas) + 1
        self.mc.juntas[j] = p
        self.pts.append(p)
        self.ids.append(j)
        return j


def _dentro(q2, anel2, furos2, tol) -> np.ndarray:
    from .malha_poligono import _dentro as dentro, _dist_segmentos
    q2 = np.atleast_2d(q2)
    bordas = np.array([[anel2[i], anel2[(i + 1) % len(anel2)]] for i in range(len(anel2))])
    ok = dentro(q2, anel2) | (_dist_segmentos(q2, bordas) <= tol)
    for f in furos2:
        fb = np.array([[f[i], f[(i + 1) % len(f)]] for i in range(len(f))])
        ok &= ~dentro(q2, f) | (_dist_segmentos(q2, fb) <= tol)
    return ok


def _fileira(h: np.ndarray, t: float, tw: float, tol: float):
    """Pontos da seção que encostam na chapa (h = distância à superfície média) ou None se não encosta."""
    eps = 1e-6 * max(float(np.ptp(h)), 1.0)
    lo, hi = float(h.min()), float(h.max())
    if hi < -t / 2:
        sel, folga = h >= hi - eps, -hi - (t + tw) / 2
    elif lo > t / 2:
        sel, folga = h <= lo + eps, lo - (t + tw) / 2
    else:
        sel, folga = np.abs(h) <= np.abs(h).min() + eps, 0.0
    return np.flatnonzero(sel) if folga <= tol + 1e-6 else None


def ligar(mc, m, meio_vao: dict) -> None:
    """Depois das barras convertidas (casca_conversao.converter): chapas na superfície média, ligadas aos perfis."""
    tol = CC.tolerancia(mc)
    cfg = CC._todas(mc)
    for c in _defs(m).values():
        ks = [k for k, a in sorted(mc.areas.items()) if a.get("chapa") == c["nome"]
              and (mc.secoes_area.get(a.get("secao")) or {}).get("tipo") in AR.COM_RIGIDEZ]
        p = _plano(m, c) if ks else None
        if p is None:
            continue
        n = np.asarray(p.normal, float)
        n /= np.linalg.norm(n)
        de, ate = _faixa(c)
        hm, t = (de + ate) / 2, float(c["espessura"])
        o = np.asarray(mc.juntas[mc.areas[ks[0]]["nos"][0]], float)
        polis = {}
        for k in ks:
            a = mc.areas[k]
            P = np.array([mc.juntas[j] for j in a["nos"]], float)
            polis[k] = (P, [np.asarray(f, float) for f in a.get("furos") or []])
        contatos, em_contato = _contatos(mc, n, o, hm, t, tol, polis, p)
        if contatos and _barra_embaixo(mc, polis, o, n, p, tol):     # inteligente: viga que ficou barra sob a chapa
            mc.avisos_casca.append(f"Cascas: a chapa {c['nome']} fica como em barras (há barra sob ela)")
            continue
        if not contatos:
            mc.avisos_casca.append(f"Cascas: a chapa {c['nome']} não encosta em nenhum perfil convertido — fica no "
                                   "plano do esboço, ligada pelos nós comuns")
            continue
        nos = _Nos(mc, min(tol, 0.5))
        desl = n * hm
        prox = max(mc.areas) + 1
        for k in ks:                                       # a chapa vai para a superfície média
            a = mc.areas[k]
            a["nos"] = [nos.em(np.asarray(mc.juntas[j], float) + desl) for j in a["nos"]]
            if a.get("furos"):
                a["furos"] = [(np.asarray(f, float) + desl).tolist() for f in a["furos"]]
        for k, (w, q, linha) in contatos:                  # nó da chapa ↔ nó da parede
            a = mc.areas[k]
            if np.linalg.norm(np.asarray(mc.juntas[w], float) - q) <= tol:
                continue                                   # mesmo lugar: a malha da chapa já usa o nó da parede
            mc.areas[prox] = {"nos": [int(w), nos.em(q)], "secao": "CORPO_CASCA"}
            prox += 1
        for k, linhas in _linhas(contatos).items():
            mc.areas[k]["linhas_casca"] = linhas
        vistos = set()
        for f in em_contato:                               # juntas das barras em contato: ligadas pela barra
            b = m.barras[f]
            vistos |= {b["i"], b["j"], *(j for _, j in meio_vao.get(f, ()))}
        for j in _juntas_no_plano(m, mc, polis, o, n, p, tol) - vistos:
            mc.areas[prox] = {"nos": [int(j), nos.em(np.asarray(mc.juntas[j], float) + desl)],
                              "secao": "CORPO_CASCA"}
            prox += 1
        d = dict(cfg.get(f"chapa:{c['nome']}") or {})
        if d.get("ref", "meio") != "meio" or CC.geral(mc)["ref"] != "meio":
            mc.avisos_casca.append(f"Cascas: a chapa {c['nome']} fica na superfície média (a superfície de "
                                   "referência dela não se aplica)")
        d["ref"] = "meio"
        cfg[f"chapa:{c['nome']}"] = d
    if cfg:
        CC._v(mc)[CC.K_AREAS] = cfg


def _plano(m, c):
    from .chapas import plano_da
    try:
        return plano_da(m, c)
    except (KeyError, ValueError):
        return None


def _faixa(c):
    from .chapas import faixa
    return faixa(c)


def _contatos(mc, n, o, hm, t, tol, polis, p):
    """[(área, (nó da parede, ponto na superfície média, (barra, ponto da seção)))] e as barras em contato."""
    out, barras = [], set()
    p2 = {k: (np.array([p.para_2d(x) for x in P]), [np.array([p.para_2d(x) for x in f]) for f in F])
          for k, (P, F) in polis.items()}
    for f, cm in mc.casca_mapa.items():
        e1 = np.asarray(cm["E"][0], float)
        if abs(e1 @ n) > 1e-3:
            continue
        J = cm["juntas"]
        X = np.array([[mc.juntas[j] for j in fila] for fila in J], float)
        h = (X[0] - o) @ n - hm
        tw = max((tt for _, _, tt in cm.get("linhas", ())), default=0.0)
        sel = _fileira(h, t, tw, tol)
        if sel is None:
            continue
        for i in sel:
            Q = X[:, i] - np.outer((X[:, i] - o) @ n - hm, n)        # projeção na superfície média
            q2 = np.array([p.para_2d(q - n * hm) for q in Q])
            for k, (anel, furos) in p2.items():
                ok = _dentro(q2, anel, furos, tol)
                for e in np.flatnonzero(ok):
                    out.append((k, (int(J[e, i]), Q[e], (f, int(i)))))
                    barras.add(f)
    return out, barras


def _linhas(contatos) -> dict:
    """{área: [[p0, p1]]}: uma linha por fileira (barra, ponto da seção) — a malha da chapa passa por ela."""
    por: dict = {}
    for k, (_, q, linha) in contatos:
        por.setdefault(k, {}).setdefault(linha, []).append(q)
    out = {}
    for k, ls in por.items():
        for qs in ls.values():
            if len(qs) >= 2:
                Q = np.array(qs)
                d = Q - Q[0]
                u = d[np.argmax(np.linalg.norm(d, axis=1))]
                s = d @ u
                out.setdefault(k, []).append([Q[int(np.argmin(s))].tolist(), Q[int(np.argmax(s))].tolist()])
    return out


def _barra_embaixo(mc, polis, o, n, p, tol) -> bool:
    """Alguma barra que ficou barra (modo inteligente, "manter como barra") com o eixo no plano e dentro da chapa?"""
    for b in mc.barras.values():
        X = np.array([mc.juntas[b["i"]], mc.juntas[b["j"]]], float)
        if np.abs((X - o) @ n).max() > tol:
            continue
        q2 = np.array([p.para_2d(x) for x in (X[0] + X[1]) / 2 + np.zeros((1, 3))])
        for P, F in polis.values():
            if _dentro(q2, np.array([p.para_2d(x) for x in P]), [np.array([p.para_2d(x) for x in f]) for f in F],
                       tol)[0]:
                return True
    return False


def _juntas_no_plano(m, mc, polis, o, n, p, tol) -> set:
    """Juntas do modelo (não as da malha dos perfis) no plano do esboço, dentro ou na borda da chapa."""
    ids = [j for j in m.juntas if j in mc.juntas]
    if not ids:
        return set()
    X = np.array([mc.juntas[j] for j in ids], float)
    perto = np.abs((X - o) @ n) <= tol
    out = set()
    for P, F in polis.values():
        anel = np.array([p.para_2d(x) for x in P])
        furos = [np.array([p.para_2d(x) for x in f]) for f in F]
        sel = np.flatnonzero(perto)
        if len(sel):
            ok = _dentro(np.array([p.para_2d(X[i]) for i in sel]), anel, furos, tol)
            out |= {ids[i] for i, s in zip(sel, ok) if s}
    return out
