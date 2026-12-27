"""Mesmo modelo do MASTAN2 (malha, eixos locais, ligações, cargas) rodado no OpenSees (binário Tcl, OpenSees.exe).

Análises (mesmos nomes do MASTAN2 / ponte/rodar_lote.py):
- "1a"   elástica de 1ª ordem — ElasticTimoshenkoBeam (deformação por cortante, como o MASTAN2 com Ayy/Azz),
         transformação Linear;
- "2a"   elástica de 2ª ordem — mesma barra, transformação PDelta (P-Δ por elemento; o P-δ vem da malha de 500 mm),
         10 incrementos de 0,1 (Newton); parar antes do 10º = erro (nunca resultado de carga parcial). É o P-Delta
         do SAP2000 (23/dez): com Corotational (grandes deslocamentos) o deslocamento passava até 8,4 % do SAP2000 e
         aparecia torção que o P-Delta não tem; Corotational fica só na inelástica (inel2). A PDelta é só da corda:
         sem o P-δ dentro do elemento, que a KG consistente do solver interno tem (e o SAP2000 confirma: coluna de U
         perto da crítica, interno 2e-6 × OpenSees −0,32 %); a diferença cai com 1/n² ao dividir a barra
         (pórtico de teste 2,4e-5 → 1,1e-6 com 8 trechos; testes/test_erro_opensees_pdelta_malha.py, 24/dez);
- "flamb" flambagem elástica — esforços normais da 1ª ordem do OpenSees; K e KG (consistente, como o SAP2000)
         esparsas do solver interno → nucleo.flambagem_esparsa (23/dez: o printA denso passava de 5 GB no galpão
         e a KG só P-Δ dava λ 0,6–6,3 % acima do SAP2000);
- "inel2" inelástica de 2ª ordem — forceBeamColumn com seção de FIBRAS (aço elastoplástico, Steel01 com b = 0,0005),
         Corotational, incrementos de 0,01 até 10 (como o MASTAN2), passo reduzido na falta de convergência; o
         último fator convergido = carga limite. Plasticidade distribuída (fibras) ≠ rótula plástica do MASTAN2
         (superfície de Orbison) — é justamente a comparação.
Barras com liberação de momento (4 no caso de validação): elasticBeamColumn -releasez/-releasey (cortante pelo
I/(1 + φ/4) e pelo par de opensees_cisalhamento; U: rótula em zeroLength; elásticas na inelástica).
Ligação semirrígida (mola de rigidez finita na ponta): nó auxiliar + zeroLength (nucleo.opensees_molas).
Saída: list[Resultados] (um por passo gravado) na convenção do MASTAN2 → serve a saida_sap, verificar_aisc, relatório.
"""
from __future__ import annotations

import math
import os
import subprocess
from pathlib import Path

import numpy as np

from .modelo import Modelo, Resultados
from . import opensees_cisalhamento as CC, opensees_saida as OS, sapatas_molas as SM
from .opensees_fibras import _fibras
from .opensees_resultados import _flambagem, _ler, _tem_passo, carregar, fator_limite, salvar   # noqa: F401 — reexporta
from .solver import eixos_locais

OPENSEES = Path(os.environ.get("OPENSEES_EXE", Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" /
                               "OpenSees3.8.0" / "bin" / "OpenSees.exe"))
ENDURECIMENTO = 0.0005
TIPO = {"1a": "1a-elastica", "2a": "2a-elastica", "inel2": "2a-inelastica", "flamb": "flambagem-elastica"}


def _num(v: float) -> str:
    return repr(float(v))


def _liberada(b) -> bool:
    """Barra com alguma rótula (k = 0). Mola (k finito) não é rótula: vai no zeroLength de nucleo.opensees_molas — antes
    ela contava aqui e o -release saía 0 (k ≠ 0) → ligação RÍGIDA (18/dez)."""
    return any(x == 0 for x in (b.lig_i.kz, b.lig_i.ky, b.lig_j.kz, b.lig_j.ky))


def _ebc_rotula_cortante(s, m, L: float, rz: int, ry: int) -> str:
    """Números do elasticBeamColumn -release com a deformação por cortante (24/dez). O -release não tem cortante (o
    solver interno e o SAP2000 têm): na plataforma pronta (vigas rotuladas) o deslocamento saía 0,6 % menor. No plano
    com rótula numa ponta só, a barra condensada tem um modo de deformação (o do balanço): com
    I' = I / (1 + φ/4), φ = 12·E·I / (G·Av·L²), a flexibilidade L³/(3·E·I') = L³/(3·E·I) + L/(G·Av) — a mesma da
    barra de Timoshenko, exata. Rótula nas duas pontas: sem rigidez à flexão (I não importa)."""
    izz, iyy = s.Izz, s.Iyy
    if rz in (1, 2):
        izz = s.Izz / (1 + 3 * m.E * s.Izz / (m.G * s.Ayy * L * L))
    if ry in (1, 2):
        iyy = s.Iyy / (1 + 3 * m.E * s.Iyy / (m.G * s.Azz * L * L))
    return f"{_num(s.A)} {_num(m.E)} {_num(m.G)} {_num(s.J)} {_num(iyy)} {_num(izz)}"


def eixos_z(xi: np.ndarray, xj: np.ndarray, beta: np.ndarray) -> np.ndarray:
    """(m, 3) eixo z' de cada barra = solver.eixos_locais(xi, xj, β)[2] em lote, com AS MESMAS operações IEEE na
    mesma ordem (soma, produto, divisão e raiz são exatas por elemento no numpy; cos/sin de β elemento a elemento,
    como lá) — igual bit a bit, inclusive o sinal do zero (testes/test_opensees_saida.py)."""
    d0, d1, d2 = (xj - xi).T
    n = np.sqrt(d0 * d0 + d1 * d1 + d2 * d2)
    x0, x1, x2 = d0 / n, d1 / n, d2 / n
    t = 0.0 * x0 + 1.0 * x1 + 0.0 * x2
    p0, p1, p2 = 0.0 - t * x0, 1.0 - t * x1, 0.0 - t * x2
    npr = np.sqrt(p0 * p0 + p1 * p1 + p2 * p2)
    vert = npr < 1e-9
    with np.errstate(invalid="ignore", divide="ignore"):
        y0 = np.where(vert, -1.0, p0 / npr)
        y1 = np.where(vert, 0.0, p1 / npr)
        y2 = np.where(vert, 0.0, p2 / npr)
    z = np.stack([x1 * y2 - x2 * y1, x2 * y0 - x0 * y2, x0 * y1 - x1 * y0], axis=1)
    for k in np.flatnonzero(beta != 0):                   # z' girado: −s·y' + c·z'
        c, s = float(np.cos(beta[k])), float(np.sin(beta[k]))
        ms = -s
        z[k] = [ms * float(y0[k]) + c * float(z[k, 0]), ms * float(y1[k]) + c * float(z[k, 1]),
                ms * float(y2[k]) + c * float(z[k, 2])]
    return z


def eixos_lote(mod: Modelo) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(x', y', z', L) de todas as barras, (m, 3) e (m,): x' = corda, z' = eixos_z, y' = z' × x'."""
    xyz = {n.id: (n.x, n.y, n.z) for n in mod.nos}
    xi = np.array([xyz[b.ni] for b in mod.barras], float).reshape(-1, 3)
    xj = np.array([xyz[b.nj] for b in mod.barras], float).reshape(-1, 3)
    d = xj - xi
    L = np.sqrt((d * d).sum(axis=1))
    x = d / np.where(L > 0, L, 1.0)[:, None]
    z = eixos_z(xi, xj, np.array([b.beta for b in mod.barras], float))
    return x, np.cross(z, x), z, L


def cortante_pdelta(res: list[Resultados], mod: Modelo) -> None:
    """Transformação PDelta: o OpenSees dá V = (Mi + Mj)/L (equilíbrio na corda), que inclui N·Δ/L; o SAP2000 (e o
    solver interno) dão a força transversal sem essa parcela. V_i −= N·Δ/L, V_j += N·Δ/L (Δ = deslocamento
    relativo das pontas nos eixos y', z' do elemento). Balanço de 3 m com 100 kN de compressão e 1 kN lateral: V3 =
    1,089 → 1,591 kN ao longo da barra contra 1,000 constante do SAP2000 (23/dez)."""
    if not mod.barras:
        return
    _, y, z, L = eixos_lote(mod)
    idx = {n.id: k for k, n in enumerate(mod.nos)}
    ii = np.array([idx[b.ni] for b in mod.barras])
    jj = np.array([idx[b.nj] for b in mod.barras])
    for r in res:
        du = r.desloc[jj, :3] - r.desloc[ii, :3]
        m = min(len(mod.barras), len(r.esforcos))
        N = r.esforcos[:m, 6]
        for col, eixo in ((1, y), (2, z)):
            c = N * (du[:m] * eixo[:m]).sum(axis=1) / L[:m]
            r.esforcos[:m, col] -= c
            r.esforcos[:m, col + 6] += c


def tcl(mod: Modelo, analise: str, saida: Path, secoes_sap: dict | None = None, passos: tuple = (1.0, 1, 1.0),
        transf: str | None = None, rotula=False, info: dict | None = None) -> str:
    """Script Tcl. passos = (incremento, nº máx. de incrementos, razão máx.). rotula = opensees_rotula.correcao(mod,
    analise) já feita (r34: _rodar a usa de novo nos esforços; False = fazer aqui). info (dict): recebe "aux" =
    {(id da barra, 0/1): nó auxiliar da mola} (opensees_lote monta o padrão de cada combinação com ele)."""
    if getattr(mod, "cascas", None) or getattr(mod, "restricoes_lin", None):
        raise ValueError("áreas de casca / diafragma / corpo rígido: rode com o motor interno")
    transf = transf or {"1a": "Linear", "2a": "PDelta", "flamb": "PDelta", "inel2": "Corotational"}[analise]
    sec = {s.id: s for s in mod.secoes}
    mat = {m.id: m for m in mod.materiais}
    o = ["wipe", "model BasicBuilder -ndm 3 -ndf 6"]
    for n in mod.nos:
        o.append(f"node {n.id} {_num(n.x)} {_num(n.y)} {_num(n.z)}")
        if any(n.restricao):
            o.append(f"fix {n.id} " + " ".join("1" if r and not n.recalque[g] else "0"
                                               for g, r in enumerate(n.restricao)))   # recalque: sp no padrão
    fibra = {}
    if analise == "inel2":
        nome_sec = {s.id: s.nome for s in mod.secoes}
        for (sid, mid) in sorted({(b.secao, b.material) for b in mod.barras}):
            s, m = sec[sid], mat[mid]
            if nome_sec[sid] == "RIGIDO" or not m.Fy or not secoes_sap or nome_sec[sid] not in secoes_sap:
                continue
            tag = 100 * sid + mid
            # elastoplástico com endurecimento quase nulo (b = 0,0005): ElasticPP puro deixa a flexibilidade da seção
            # singular quando ela plastifica inteira ("could not invert flexibility", parada falsa em 3,04 no C7)
            o.append(f"uniaxialMaterial Steel01 {tag} {_num(m.Fy)} {_num(m.E)} {ENDURECIMENTO}")
            o += _fibras(tag, tag, secoes_sap[nome_sec[sid]], m.G * s.J)
            o.append(f"beamIntegration Lobatto {tag} {tag} 5")
            fibra[(sid, mid)] = tag
    # ElasticTimoshenkoBeam IGNORA a transformação geométrica (2ª ordem = 1ª ordem, Kg = 0 na flambagem — balanço de
    # Euler: amplificação 1,00 × 2,00 teórica, 08/dez). Fora da 1ª ordem, barra elástica com cortante vira
    # forceBeamColumn com seção elástica com cisalhamento (alphaY/alphaZ = Av/A), que respeita PDelta/Corotational.
    elastica_cortante = {}
    if analise != "1a":
        for (sid, mid) in sorted({(b.secao, b.material) for b in mod.barras}):
            s, m = sec[sid], mat[mid]
            if (sid, mid) in fibra or not (np.isfinite(s.Ayy) and np.isfinite(s.Azz)):
                continue
            tag = 100000 + 100 * sid + mid
            o.append(f"section Elastic {tag} {_num(m.E)} {_num(s.A)} {_num(s.Izz)} {_num(s.Iyy)} {_num(m.G)} "
                     f"{_num(s.J)} {_num(s.Ayy / s.A)} {_num(s.Azz / s.A)}")
            o.append(f"beamIntegration Lobatto {tag} {tag} 3")
            elastica_cortante[(sid, mid)] = tag
    from .opensees_molas import Molas, tem_mola
    molas = Molas(_num)
    xyz = {n.id: (n.x, n.y, n.z) for n in mod.nos}
    vzs = eixos_z(np.array([xyz[b.ni] for b in mod.barras], float).reshape(-1, 3),
                  np.array([xyz[b.nj] for b in mod.barras], float).reshape(-1, 3),
                  np.array([b.beta for b in mod.barras], float)).tolist()
    props: dict = {}                                       # (seção, material) → números do elemento, já formatados
    acop = CC.acoplados(mod, analise)                      # U: centro de cisalhamento (nucleo/opensees_cisalhamento)
    ids_acop = {b.id for b, _, _ in acop}
    for b, vz in zip(mod.barras, vzs):
        # barra com liberação na 2ª ordem: PDelta (Corotational + elasticBeamColumn -release não atualiza o modelo
        # e o laço parava no 1º incremento, ~10 % da carga, sem aviso — abraçadeiras que giram, 16/dez)
        lib = _liberada(b)
        tb = "PDelta" if analise == "2a" and transf == "Corotational" and lib else transf
        o.append(f"geomTransf {tb} {b.id} {vz[0]!r} {vz[1]!r} {vz[2]!r}")
        sm = (b.secao, b.material)
        s, m = sec[b.secao], mat[b.material]
        b_ni, b_nj = b.ni, b.nj
        u_rot = lib and b.id in ids_acop and bool(s.ysc or s.zsc)   # U rotulado: rótula no zeroLength (sem -release)
        if u_rot or tem_mola(b.lig_i) or tem_mola(b.lig_j):  # a barra termina nos nós auxiliares das molas
            R = eixos_locais(np.array(xyz[b.ni]), np.array(xyz[b.nj]), b.beta)
            b_ni, b_nj, linhas = molas.pontas(mod, b, R, s, m, rotulas=u_rot)
            o += linhas
        if b.id in ids_acop and not (s.ysc or s.zsc):     # rótula num plano só: par com o Timoshenko (cortante)
            o += CC.linhas_plano(b, b_ni, b_nj, s, m, math.dist(xyz[b.ni], xyz[b.nj]), _num)
            continue
        if b.id in ids_acop:
            o += CC.linhas(b, b_ni, b_nj, s, m, eixos_locais(np.array(xyz[b.ni]), np.array(xyz[b.nj]), b.beta), vz, tb,
                           lib and not u_rot, _num, math.dist(xyz[b.ni], xyz[b.nj]))
            continue
        if sm not in props:
            props[sm] = (f"{_num(s.A)} {_num(m.E)} {_num(m.G)} {_num(s.J)} {_num(s.Iyy)} {_num(s.Izz)}",
                         f"{_num(m.E)} {_num(m.G)} {_num(s.A)} {_num(s.J)} {_num(s.Iyy)} {_num(s.Izz)} {_num(s.Ayy)} "
                         f"{_num(s.Azz)}", bool(np.isfinite(s.Ayy) and np.isfinite(s.Azz)))
        p_ebc, p_tim, timo = props[sm]
        if lib:
            rz = (1 if b.lig_i.kz == 0 else 0) + (2 if b.lig_j.kz == 0 else 0)
            ry = (1 if b.lig_i.ky == 0 else 0) + (2 if b.lig_j.ky == 0 else 0)
            if timo and (rz in (1, 2) or ry in (1, 2)):
                p_ebc = _ebc_rotula_cortante(s, m, math.dist(xyz[b.ni], xyz[b.nj]), rz, ry)
            o.append(f"element elasticBeamColumn {b.id} {b_ni} {b_nj} {p_ebc} {b.id} -releasez {rz} -releasey {ry}")
        elif sm in fibra:
            o.append(f"element forceBeamColumn {b.id} {b_ni} {b_nj} {b.id} {fibra[sm]}")
        elif sm in elastica_cortante:
            o.append(f"element forceBeamColumn {b.id} {b_ni} {b_nj} {b.id} {elastica_cortante[sm]}")
        elif timo:
            o.append(f"element ElasticTimoshenkoBeam {b.id} {b_ni} {b_nj} {p_tim} {b.id}")
        else:
            o.append(f"element elasticBeamColumn {b.id} {b_ni} {b_nj} {p_ebc} {b.id}")
    o += [f"equalDOF {a} {c} " + " ".join(str(g + 1) for g, v in enumerate(gdl) if v)   # link nulo: GDL iguais
          for a, c, gdl in OS.pares_vinculo(mod)] + SM.linhas_opensees(mod, _num)   # + molas das sapatas
    o += ["timeSeries Linear 1", "pattern Plain 1 1 {"]
    from . import carga_linear as CL                   # carga linear: a parte Δw vai nos nós (forças equivalentes)
    paux: dict = {}                                    # ponta com mola: a parte dela no nó auxiliar (erros-17)
    Feq = CL.nodais_equivalentes(mod, aux=paux)[0] if CL.tem(mod) else None
    from . import temperatura_barra as TB              # deformação imposta: forças equivalentes (erros-16)
    if TB.tem(mod):
        Feq = TB.nodais_equivalentes(mod, aux=paux)[0] + (0.0 if Feq is None else Feq)
    if info is not None:
        info["aux"] = molas.aux
    from .opensees_rotula import correcao              # carga uniforme em barra rotulada com cortante
    cr = correcao(mod, analise=analise) if rotula is False else rotula
    if cr is not None:
        Feq = cr[0] if Feq is None else Feq + cr[0]
    for k, n in enumerate(mod.nos):
        c = n.carga if Feq is None else tuple((np.asarray(n.carga, float) + Feq[k]).tolist())
        if any(c):
            o.append(f"  load {n.id} " + " ".join([repr(float(v)) for v in c]))
    o += linhas_aux(paux, molas.aux)
    for n in mod.nos:
        for g, (r, v) in enumerate(zip(n.restricao, n.recalque)):
            if r and v:
                o.append(f"  sp {n.id} {g + 1} {_num(v)}")
    for b in mod.barras:
        wx, wy, wz = b.carga_unif
        if wx or wy or wz:
            o.append(f"  eleLoad -ele {b.id} -type -beamUniform {float(wy)!r} {float(wz)!r} {float(wx)!r}")
    o.append("}")
    fib = " ".join(str(b.id) for b in mod.barras if not _liberada(b) and (b.secao, b.material) in fibra)
    nos = " ".join(str(n.id) for n in mod.nos)
    els = " ".join([str(b.id) for b in mod.barras] + ([CC.ids_extras(acop)] if acop else []))
    arq = str(saida).replace("\\", "/")
    binario = analise in OS.ANALISES                   # 1ª/2ª ordem: recorders binários (nucleo/opensees_saida)
    o += [f"set NOS {{{nos}}}", f"set ELS {{{els}}}", f"set FIB {{{fib}}}"]
    if binario:
        o += OS.recorders(arq, bool(mod.barras))
    else:
        o += [f'set F [open "{arq}" w]',
              "proc gravar {} {",
              "  global F NOS ELS FIB",
              "  reactions",
              '  puts $F "PASSO [getTime]"',
              '  foreach n $NOS { puts $F "N $n [nodeDisp $n] [nodeReaction $n]" }',
              '  foreach e $ELS { puts $F "E $e [eleResponse $e localForce]" }',
              '  foreach e $FIB { puts $F "P $e [eleResponse $e plasticDeformation]" }',
              "}"]
    o += ["system UmfPack", "numberer RCM", "constraints " + ("Transformation" if getattr(mod, "vinculos", None) or any(
                                                   r and v for n in mod.nos for r, v in zip(n.restricao, n.recalque))
                                                   else "Plain"),
          "test NormDispIncr 1.0e-8 50"]
    inc, nmax, rmax = passos
    if analise == "1a":
        o += ["integrator LoadControl 1.0", "algorithm Linear", "analysis Static", "analyze 1"] + ([] if binario else
                                                                                                   ["gravar"])
    elif analise == "2a":                              # os recorders gravam cada incremento convergido
        g = "" if binario else "; gravar"
        o += [f"integrator LoadControl {_num(inc)}", "algorithm Newton", "analysis Static",
              f"for {{set k 0}} {{$k < {nmax}}} {{incr k}} {{ if {{[analyze 1] != 0}} {{ break }}{g} }}"]
    elif analise == "inel2":
        o += ["algorithm Newton", "test NormDispIncr 1.0e-6 100",
              f"integrator LoadControl {_num(inc)}", "analysis Static",
              "set lam 0.0", f"set du {_num(inc)}", "set k 0",
              f"while {{$lam < {_num(rmax)} - 1e-9 && $k < {nmax * 20}}} {{",
              "  incr k",
              "  if {[analyze 1] == 0} {",
              "    set lam [getTime]",
              f"    if {{abs($lam / {_num(inc)} - round($lam / {_num(inc)})) < 1e-6 || $du < {_num(inc)}}} "
              "{ gravar }",
              "  } else {",
              "    set du [expr $du / 2.0]",
              f"    if {{$du < {_num(inc)} / 64.0}} {{ break }}",
              "    integrator LoadControl $du",
              "    algorithm ModifiedNewton -initial",
              "    if {[analyze 1] == 0} { set lam [getTime]; gravar }",
              "    algorithm Newton",
              "  }",
              "}",
              'puts $F "FIM $lam"']
    o.append("remove recorders" if binario else "close $F")
    return "\n".join(o) + "\n"


def linhas_aux(paux: dict, nos_aux: dict) -> list[str]:
    """Linhas "load" das cargas equivalentes das pontas com mola, no nó auxiliar (ordem das pontas)."""
    return [f"  load {nos_aux[k]} " + " ".join(repr(float(v)) for v in g) for k, g in sorted(paux.items())
            if np.any(g)]


def rodar(mod: Modelo, analise: str, pasta: Path, nome: str = "modelo", secoes_sap: dict | None = None,
          passos: tuple | None = None, timeout: float = 3600, transf: str | None = None) -> list[Resultados]:
    """Roda no OpenSees.exe; devolve um Resultados por passo gravado (o último = final). Para "flamb", o único
    Resultados traz fator_carga = λ1 e .modos = [(λ, φ(n_nos,6)), …] (5 primeiros). Sistema singular por mecanismo
    sem carga (1a, 2a, flamb): os GDL do mecanismo são presos e o OpenSees roda de novo (nucleo/opensees_mecanismo;
    os Resultados ganham .travados, para o aviso)."""
    args = (pasta, nome, secoes_sap, passos, timeout, transf)
    try:
        return _rodar(mod, analise, *args)
    except RuntimeError as erro:
        if analise not in ("1a", "2a", "flamb") or ("singular" not in str(erro) and "convergiu" not in str(erro)):
            raise
        from . import opensees_mecanismo as OM
        trav = OM.gdl(mod)
        if not trav:
            raise
        mod2 = OM.preso(mod, trav)
        try:
            res = _rodar(mod2, analise, *args)
        except RuntimeError:
            raise erro from None
        if not OM.reacao_ok(mod2, res, trav):
            raise erro from None
        for r in res:
            r.travados = trav
        return res


def _rodar(mod: Modelo, analise: str, pasta: Path, nome: str, secoes_sap: dict | None, passos: tuple | None,
           timeout: float, transf: str | None) -> list[Resultados]:
    pasta.mkdir(parents=True, exist_ok=True)
    passos = passos or {"1a": (1.0, 1, 1.0), "2a": (0.1, 10, 1.0), "flamb": (1.0, 1, 1.0),
                        "inel2": (0.01, 1000, 10.0)}[analise]
    saida = pasta / f"{nome} - {analise}.out"
    script = pasta / f"{nome} - {analise}.tcl"
    # saída pelo nome relativo (o OpenSees roda na pasta): o Tcl não abre caminho com acento ("içamento", "Usuários")
    an_tcl = "1a" if analise == "flamb" else analise     # flambagem: só os esforços normais da 1ª ordem
    from .opensees_rotula import correcao
    cr = correcao(mod, analise=an_tcl)                 # 1× para o script e os esforços (r34; o modelo não muda)
    script.write_text(tcl(mod, an_tcl, Path(saida.name), secoes_sap, passos, transf, rotula=cr), encoding="utf-8")
    OS.apagar(saida)                                   # resto de uma rodada interrompida não passa por resultado
    p = subprocess.run([str(OPENSEES), script.name], cwd=pasta, capture_output=True, text=True, timeout=timeout)
    (pasta / f"{nome} - {analise}.log").write_text(p.stdout + p.stderr, encoding="utf-8", errors="replace")
    falhou = analise in ("1a", "flamb") and "analyze failed" in (p.stdout + p.stderr)
    if not falhou and not _tem_passo(saida):           # (o recorder binário não grava o passo que falhou)
        raise RuntimeError(f"OpenSees não gravou resultados ({script.name}):\n{p.stderr[-2000:]}")
    if falhou:
        # passo único que falhou: o arquivo de saída tem só zeros (14/dez: reações nulas mostradas como resultado)
        raise RuntimeError("OpenSees: a análise linear falhou (sistema singular) — a estrutura é instável: falta "
                           "apoio ou ligação em algum grau de liberdade (ex.: torção de uma viga só com rótulas).\n"
                           + (p.stdout + p.stderr)[-600:])
    res = _ler(saida, mod, TIPO[analise])
    from . import carga_linear as CL
    if CL.tem(mod):                                    # esforços de ponta + engaste da parte Δw (nucleo.carga_linear)
        CL.corrigir_esforcos(res, CL.nodais_equivalentes(mod)[1])
    from . import temperatura_barra as TB
    if TB.tem(mod):                                    # + engaste da deformação imposta (erros-16)
        CL.corrigir_esforcos(res, TB.nodais_equivalentes(mod, aux={})[1])
    if cr is not None:
        CL.corrigir_esforcos(res, cr[1])
    if analise == "2a" and len(res) < passos[1]:
        # o laço Tcl para no 1º incremento que não converge: o último passo gravado NÃO é a carga toda
        raise RuntimeError(f"OpenSees: a 2ª ordem não convergiu — parou em {len(res)} de {passos[1]} incrementos "
                           f"(fator {len(res) * passos[0]:.2f} da carga); use o motor interno.\n"
                           + (p.stdout + p.stderr)[-600:])
    if analise == "2a" and (transf or "PDelta") == "PDelta":
        cortante_pdelta(res, mod)
    if analise == "flamb":
        from .flambagem_esparsa import flambagem_normais, modos_por_no, normais
        # desloc da 1ª ordem: P-Δ dos links de mola (nucleo/links_pdelta) como no solver interno (erros-28)
        lam = flambagem_normais(mod, normais(res[-1].esforcos[:len(mod.barras)]), desloc=res[-1].desloc)
        res[-1].modos = modos_por_no(*lam, len(mod.nos))
        if not res[-1].modos:
            raise RuntimeError("OpenSees: flambagem sem nenhum modo com fator de carga positivo")
        res[-1].fator_carga = res[-1].modos[0][0]
    return res
