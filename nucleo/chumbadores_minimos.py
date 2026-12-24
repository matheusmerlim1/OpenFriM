"""Mínimos de espaçamento, borda e embutimento do chumbador genérico (barra roscada e vergalhão; os produtos de
catálogo usam os do ETA / da tabela do fabricante — nucleo/chumbadores_catalogo e chumbadores_adm). Unidades: mm.

Padrão: ACI 318-19 17.9 (a norma da verificação):
- 17.9.2 a): pré-concretado espaçamento s ≥ 4·da; pós-instalado s ≥ 6·da;
- borda: pré-concretado com porca apertada (torqueado — placa de base) ca ≥ 6·da; pré-concretado sem torque
  (soldado no ressalto ou na laje, vergalhão) ca ≥ cobrimento (20.5.1.3; 50 mm, peça exposta ao tempo) + da/2
  (ca vai ao eixo);
  pós-instalado ca ≥ 6·da (Tabela 17.9.2 b: adesivo, undercut e parafuso para concreto; expansão pede 8·da a
  10·da — produto de catálogo);
- 17.9.4: pós-instalado hef ≤ max(2/3·ha; ha − 100 mm).
Opção "n0134" (Petrobras N-0134, desligada por padrão): espaçamento ≥ max(3·d; 100 mm), borda ≥ max(4·d; 100 mm) e
embutimento do pós-instalado ≥ 5·d — vale o mais exigente entre o ACI e a N-0134 (o texto diz qual)."""
from __future__ import annotations

from nucleo import chumbadores_dados as D
from nucleo import chumbadores_geom as G

COBRIMENTO = 50.0          # cobrimento de peça exposta ao tempo (ACI 318-19 20.5.1.3), barras até 16 mm usam 40


def _torqueado(ch: dict) -> bool:
    """Pré-concretado com porca apertada na placa de base (o vergalhão e o soldado no ressalto não levam torque)."""
    from nucleo import chumbadores_vergalhao as VG
    return not G.soldado(ch) and not VG.e_vergalhao(ch)


def limites(ch: dict) -> tuple[tuple[float, str], tuple[float, str]]:
    """((smin, referência), (cmin, referência)) do genérico pelo ACI 318-19 17.9.2 e, com n0134, pela N-0134."""
    d = D.diametro(ch["d"])[0]
    if ch["tipo"] == "pos":
        s = (6 * d, "6d, ACI 318-19 17.9.2")
        c = (6 * d, "6d, ACI 318-19 Tab. 17.9.2 b")
    elif _torqueado(ch):
        s, c = (4 * d, "4d, ACI 318-19 17.9.2"), (6 * d, "6d torqueado, ACI 318-19 17.9.2")
    else:
        s = (4 * d, "4d, ACI 318-19 17.9.2")
        c = (COBRIMENTO + d / 2, f"cobrimento {COBRIMENTO:.0f} mm + d/2, ACI 318-19 17.9.2 e 20.5.1.3")
    if ch.get("n0134"):
        sn, cn = max(3 * d, 100.0), max(4 * d, 100.0)
        if sn > s[0] + 1e-9:
            s = (sn, "3d e 100 mm, N-0134")
        if cn > c[0] + 1e-9:
            c = (cn, "4d e 100 mm, N-0134")
    return s, c


def avisos(ch: dict) -> list[str]:
    """Mínimos do genérico (texto com o valor e a referência) e os limites do cálculo (f'c, Np)."""
    from nucleo import chumbadores_aci as A
    d = D.diametro(ch["d"])[0]
    out = []
    if ch.get("n0134") and ch["tipo"] == "pos" and ch["hef"] < 5 * d - 1e-6:
        out.append(f"embutimento hef = {ch['hef']:.0f} mm < 5d = {5 * d:.0f} mm (N-0134)")
    (smin, sref), (cmin, cref) = limites(ch)
    for k, s in G.espacamentos(ch):
        if s < smin - 1e-6:
            out.append(f"espaçamento {k} = {s:.0f} mm < {smin:.0f} mm ({sref})")
    c = G.c_min(ch)
    if c is not None and c < cmin - 1e-6:
        out.append(f"distância à borda {c:.0f} mm < {cmin:.0f} mm ({cref})")
    if ch["tipo"] == "pos" and ch["ha"] and ch["hef"] > max(2 * ch["ha"] / 3, ch["ha"] - 100) + 1e-6:
        out.append(f"hef = {ch['hef']:.0f} mm grande para a espessura ha = {ch['ha']:.0f} mm (ACI 17.9.4)")
    if ch["fc"] > A.FC_MAX[ch["tipo"]]:
        out.append(f"f'c limitado a {A.FC_MAX[ch['tipo']]:.0f} MPa no cálculo (ACI 17.3.1)")
    if ch["tipo"] == "pos" and not ch["np"]:
        out.append("Np do fabricante (ETA/ESR) — não verificado")
    return out
