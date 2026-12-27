"""Centro de cisalhamento do U no OpenSees (20/dez) — o mesmo Tᵀ·k·T do solver interno (solver_lote.centro_cisalhamento),
como o SAP2000 26: com deformação por cortante na direção 2, o cortante passa pelo centro de cisalhamento e a carga
no centroide torce o perfil.

Cada barra com centro de cisalhamento fora do centroide (Secao.ysc/zsc ≠ 0) vira DOIS elementos entre os mesmos nós:
- o da barra (mesmo número): no centroide, só com o axial (A, E) — inércias e torção × EPS; recebe as cargas
  distribuídas (no centroide, como no SAP2000) e dá a rigidez geométrica P-Δ;
- o da flexão (BASE + número): no eixo do centro de cisalhamento (geomTransf -jntOffset, trecho rígido), com a flexão,
  o cortante e a torção — axial × EPS. v_cc = v − zsc·θx, w_cc = w + ysc·θx: exatamente o T do interno.
Os esforços voltam somados no centroide: f = f_axial + Tᵀ·f_flexão (juntar). A análise inelástica (fibras) fica como
antes, sem o acoplamento.

Barra com rótula num plano só e deformação por cortante (24/dez; sem centro de cisalhamento fora): o -release do
elasticBeamColumn não tem cortante e o plano SEM rótula ficava sem ela (o interno e o SAP2000 têm). Também vira par
(linhas_plano), com ysc = zsc = 0 em acoplados: o elasticBeamColumn -release (número da barra) leva axial, torção e o
plano rotulado (I/(1 + φ/4)), com I = 0 no outro plano; o ElasticTimoshenkoBeam (BASE + número) leva SÓ a flexão do
plano sem rótula, com cortante (A = J = 0 e I = 0 no plano rotulado: nada a mais nos outros GDL, exato). A P-Δ vem
do elemento da barra (o axial está todo nele; a flambagem usa a K e a KG do interno).
U rotulado (24/dez): a rótula sai do elemento de flexão (o -release com -jntOffset ficava 0,2–0,3 % fora do interno,
mesmo sem cortante) e vai num zeroLength de rigidez nula (opensees_molas, rotulas=True); o par fica sem -release
(ramo lib de linhas só para quem chamar com lib=True).
U com JMod ≠ 1 (Secao.acop, erros-10): o interno multiplica a flexibilidade cruzada cortante–torção do balanço por
acop (solver_lote.acoplamento_sap, como o SAP2000 26). Aqui o mesmo, exato e para qualquer comprimento, com o par de
sempre (equivalente): centro de cisalhamento a acop·e e área de cortante 1/A' = 1/A + (1 − acop²)·e²/J — a
flexibilidade cruzada e·L/GJ vira acop·e·L/GJ e a direta (L³/3EI + L/GA + e²L/GJ) fica a mesma. Com JMod > 1, A' é
NEGATIVA quando e²·(acop² − 1)/J > 1/A (o elemento do SAP2000 também fica não definido em trecho curto)."""
from __future__ import annotations

import numpy as np

BASE = 800_000_000                # números dos elementos/transformações/seções de flexão (longe dos da malha)
EPS = 1e-6                        # rigidez que sobra no elemento que não a carrega (axial na flexão e vice-versa)
GRANDE = 1e12                     # αz da seção elástica quando a área de cortante é infinita


def acoplados(mod, analise: str) -> list:
    """Barras com centro de cisalhamento fora do centroide, na ordem de mod.barras: [(barra, ysc, zsc)]."""
    if analise in ("inel2", "2a-inelastica"):
        return []
    sec = {s.id: equivalente(s) for s in mod.secoes}
    return [(b, sec[b.secao].ysc, sec[b.secao].zsc) for b in mod.barras
            if sec[b.secao].ysc or sec[b.secao].zsc or rotula_um_plano(b, sec[b.secao])]


def equivalente(s):
    """Seção com o acoplamento do SAP2000 (acop ≠ 1) no centro de cisalhamento e na área de cortante (cabeçalho);
    acop = 1: a própria seção."""
    a = float(getattr(s, "acop", 1.0) or 1.0)
    if a == 1.0 or not (s.ysc or s.zsc) or not s.J:
        return s
    from dataclasses import replace
    k = (1 - a * a) / s.J

    def area(A, e):
        inv = (1 / A if np.isfinite(A) and A else 0.0) + k * e * e
        return np.inf if abs(inv) < 1e-300 else 1 / inv
    return replace(s, ysc=a * s.ysc, zsc=a * s.zsc, Ayy=area(s.Ayy, s.zsc) if s.zsc else s.Ayy,
                   Azz=area(s.Azz, s.ysc) if s.ysc else s.Azz, acop=1.0)


def _codigos(b) -> tuple[int, int]:
    """(-releasez, -releasey) do elasticBeamColumn: 1 = ponta i, 2 = ponta j, 3 = as duas."""
    return ((1 if b.lig_i.kz == 0 else 0) + (2 if b.lig_j.kz == 0 else 0),
            (1 if b.lig_i.ky == 0 else 0) + (2 if b.lig_j.ky == 0 else 0))


def rotula_um_plano(b, s) -> bool:
    """Rótula num plano só, com cortante (o par de linhas_plano). Com mola no outro plano também (24/dez: o plano da
    mola ficava sem cortante, 2,2 % no deslocamento) — a barra vai entre os nós auxiliares do zeroLength."""
    rz, ry = _codigos(b)
    return (rz == 0) != (ry == 0) and bool(np.isfinite(s.Ayy) and np.isfinite(s.Azz))


def linhas_plano(b, ni, nj, s, m, L: float, num) -> list[str]:
    """Tcl do par da barra rotulada num plano só (ver o cabeçalho); a transformação b.id já foi escrita."""
    from .opensees import _ebc_rotula_cortante
    rz, ry = _codigos(b)
    _, _, _, _, iyy, izz = map(float, _ebc_rotula_cortante(s, m, L, rz, ry).split())
    if rz == 0:                                         # plano sem rótula: flexão em torno de z' (Izz)
        ia, ib = (iyy, 0.0), (0.0, s.Izz)
    else:
        ia, ib = (0.0, izz), (s.Iyy, 0.0)
    return [f"element elasticBeamColumn {b.id} {ni} {nj} {num(s.A)} {num(m.E)} {num(m.G)} {num(s.J)} {num(ia[0])} "
            f"{num(ia[1])} {b.id} -releasez {rz} -releasey {ry}",
            f"element ElasticTimoshenkoBeam {BASE + b.id} {ni} {nj} {num(m.E)} {num(m.G)} {num(0.0)} {num(0.0)} "
            f"{num(ib[0])} {num(ib[1])} {num(s.Ayy)} {num(s.Azz)} {b.id}"]


def linhas(b, ni, nj, s, m, R, vz, transf: str, lib: bool, num, L: float = 0.0) -> list[str]:
    """Tcl dos dois elementos da barra (a transformação do elemento axial, de número b.id, já foi escrita). L = comprimento
    (barra rotulada: o I do elemento de flexão leva a deformação por cortante, 24/dez)."""
    s = equivalente(s)
    sc = s.ysc * R[1] + s.zsc * R[2]                    # centroide → centro de cisalhamento, eixos globais
    off = " ".join(repr(float(x)) for x in (*sc, *sc))
    t = BASE + b.id
    o = [f"geomTransf {transf} {t} {vz[0]!r} {vz[1]!r} {vz[2]!r} -jntOffset {off}",
         f"element elasticBeamColumn {b.id} {ni} {nj} {num(s.A)} {num(m.E)} {num(m.G)} {num(s.J * EPS)} "
         f"{num(s.Iyy * EPS)} {num(s.Izz * EPS)} {b.id}"]
    a = s.A * EPS
    if lib:
        rz = (1 if b.lig_i.kz == 0 else 0) + (2 if b.lig_j.kz == 0 else 0)
        ry = (1 if b.lig_i.ky == 0 else 0) + (2 if b.lig_j.ky == 0 else 0)
        izz, iyy = s.Izz, s.Iyy
        if L and np.isfinite(s.Ayy) and np.isfinite(s.Azz):  # cortante (I/(1 + φ/4), opensees._ebc_rotula_cortante)
            from .opensees import _ebc_rotula_cortante
            _, _, _, _, iyy, izz = map(float, _ebc_rotula_cortante(s, m, L, rz, ry).split())
        o.append(f"element elasticBeamColumn {t} {ni} {nj} {num(a)} {num(m.E)} {num(m.G)} {num(s.J)} {num(iyy)} "
                 f"{num(izz)} {t} -releasez {rz} -releasey {ry}")
        return o
    ay = s.Ayy / a if np.isfinite(s.Ayy) else GRANDE
    az = s.Azz / a if np.isfinite(s.Azz) else GRANDE
    o += [f"section Elastic {t} {num(m.E)} {num(a)} {num(s.Izz)} {num(s.Iyy)} {num(m.G)} {num(s.J)} {num(ay)} {num(az)}",
          f"beamIntegration Lobatto {t} {t} 3",
          f"element forceBeamColumn {t} {ni} {nj} {t} {t}"]
    return o


def ids_extras(lista: list) -> str:
    return " ".join(str(BASE + b.id) for b, _, _ in lista)


def juntar(esf: np.ndarray, mod, lista: list) -> np.ndarray:
    """(m + nº acoplados, 12) na ordem do recorder (barras, depois as de flexão) → (m, 12) no centroide."""
    m = len(mod.barras)
    if not lista:
        return esf
    out = esf[:m].copy()
    pos = {b.id: k for k, b in enumerate(mod.barras)}
    for x, (b, ys, zs) in enumerate(lista):
        f = esf[m + x]
        k = pos[b.id]
        out[k] += f
        for o in (0, 6):                                # Tᵀ: o momento de torção leva o cortante × braço
            out[k, o + 3] += -zs * f[o + 1] + ys * f[o + 2]
    return out


def motor_para(mod, motor: str) -> tuple[str, list]:
    """PyNite e Code_Aster não têm o centro de cisalhamento: modelo com U (AS2 > 0) roda no solver interno, com aviso.
    Liberação ou mola de P, V2, V3 ou T na ponta da barra (erros-21/22): só o solver interno a representa."""
    if motor != "interno" and any(lg.soltos or lg.molas_ptv for b in mod.barras for lg in (b.lig_i, b.lig_j)):
        return "interno", [f"{motor}: o modelo tem liberação ou mola de rigidez parcial de força axial, cortante ou "
                           "torção na ponta de barra (P, V2, V3, T) — rodado no solver interno"]
    if motor != "interno" and getattr(mod, "molas_par", None):
        return "interno", [f"{motor}: o modelo tem apoio nos eixos locais do nó ou link de comprimento nulo com mola "
                           "entre dois nós — rodado no solver interno"]
    if motor in ("pynite", "code_aster") and getattr(mod, "molas", None):
        return "interno", [f"{motor}: o modelo tem sapata com molas (apoio elástico) — rodado no solver interno"]
    if motor in ("pynite", "code_aster") and any(s.ysc or s.zsc for s in mod.secoes):
        return "interno", [f"{motor}: o modelo tem perfil U com deformação por cortante — a carga no centroide torce o "
                           "perfil pelo centro de cisalhamento (como no SAP2000), o que este motor não representa; "
                           "rodado no solver interno"]
    return motor, []
