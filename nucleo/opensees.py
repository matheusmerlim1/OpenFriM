"""Mesmo modelo do MASTAN2 (malha, eixos locais, ligações, cargas) rodado no OpenSees (binário Tcl, OpenSees.exe).

Análises (mesmos nomes do MASTAN2 / ponte/rodar_lote.py):
- "1a"   elástica de 1ª ordem — ElasticTimoshenkoBeam (deformação por cortante, como o MASTAN2 com Ayy/Azz),
         transformação Linear;
- "2a"   elástica de 2ª ordem — mesma barra, transformação Corotational (PDelta nas barras com liberação), 10
         incrementos de 0,1 (Newton); parar antes do 10º = erro (nunca resultado de carga parcial);
- "flamb" flambagem elástica — K (carga zero) e K_T (carga da combinação, transformação PDelta) tirados do OpenSees
         com printA → Kg = K_T − K → autovalores de K·φ = λ·(−Kg)·φ (scipy);
- "inel2" inelástica de 2ª ordem — forceBeamColumn com seção de FIBRAS (aço elastoplástico, Steel01 com b = 0,0005),
         Corotational, incrementos de 0,01 até 10 (como o MASTAN2), passo reduzido na falta de convergência; o
         último fator convergido = carga limite. Plasticidade distribuída (fibras) ≠ rótula plástica do MASTAN2
         (superfície de Orbison) — é justamente a comparação.
Barras com liberação de momento (4 no caso de validação): elasticBeamColumn -releasez/-releasey (sem cortante, elásticas na
inelástica). Ligação semirrígida (mola de rigidez finita na ponta): nó auxiliar + zeroLength (nucleo.opensees_molas).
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


def tcl(mod: Modelo, analise: str, saida: Path, secoes_sap: dict | None = None, passos: tuple = (1.0, 1, 1.0),
        transf: str | None = None) -> str:
    """Script Tcl. passos = (incremento, nº máx. de incrementos, razão máx.)."""
    if getattr(mod, "cascas", None) or getattr(mod, "restricoes_lin", None):
        raise ValueError("áreas de casca / diafragma / corpo rígido: rode com o motor interno")
    transf = transf or {"1a": "Linear", "2a": "Corotational", "flamb": "PDelta", "inel2": "Corotational"}[analise]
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
        if tem_mola(b.lig_i) or tem_mola(b.lig_j):           # a barra termina nos nós auxiliares das molas
            R = eixos_locais(np.array(xyz[b.ni]), np.array(xyz[b.nj]), b.beta)
            b_ni, b_nj, linhas = molas.pontas(mod, b, R, s, m)
            o += linhas
        if b.id in ids_acop:
            o += CC.linhas(b, b_ni, b_nj, s, m, eixos_locais(np.array(xyz[b.ni]), np.array(xyz[b.nj]), b.beta), vz, tb,
                           lib, _num)
            continue
        if sm not in props:
            props[sm] = (f"{_num(s.A)} {_num(m.E)} {_num(m.G)} {_num(s.J)} {_num(s.Iyy)} {_num(s.Izz)}",
                         f"{_num(m.E)} {_num(m.G)} {_num(s.A)} {_num(s.J)} {_num(s.Iyy)} {_num(s.Izz)} {_num(s.Ayy)} "
                         f"{_num(s.Azz)}", bool(np.isfinite(s.Ayy) and np.isfinite(s.Azz)))
        p_ebc, p_tim, timo = props[sm]
        if lib:
            rz = (1 if b.lig_i.kz == 0 else 0) + (2 if b.lig_j.kz == 0 else 0)
            ry = (1 if b.lig_i.ky == 0 else 0) + (2 if b.lig_j.ky == 0 else 0)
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
          for a, c, gdl in getattr(mod, "vinculos", [])] + SM.linhas_opensees(mod, _num)   # + molas das sapatas
    o += ["timeSeries Linear 1", "pattern Plain 1 1 {"]
    from . import carga_linear as CL                   # carga linear: a parte Δw vai nos nós (forças equivalentes)
    Feq = CL.nodais_equivalentes(mod)[0] if CL.tem(mod) else None
    for k, n in enumerate(mod.nos):
        c = n.carga if Feq is None else tuple((np.asarray(n.carga, float) + Feq[k]).tolist())
        if any(c):
            o.append(f"  load {n.id} " + " ".join([repr(float(v)) for v in c]))
    for n in mod.nos:
        for g, (r, v) in enumerate(zip(n.restricao, n.recalque)):
            if r and v:
                o.append(f"  sp {n.id} {g + 1} {_num(v)}")
    if any(b.temperatura[0] * b.temperatura[3] for b in mod.barras):
        raise ValueError("deformação imposta nas barras (Strain do SAP2000): use o solver interno (1ª/2ª ordem)")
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
    elif analise == "flamb":
        o[o.index("system UmfPack")] = "system FullGeneral"
        o[o.index("numberer RCM")] = "numberer Plain"
        o += ["integrator LoadControl 0.0", "algorithm Linear", "analysis Static", "analyze 1",
              "set K0 [printA -ret]", "integrator LoadControl 1.0", "algorithm Newton", "analyze 1",
              "set KT [printA -ret]", "gravar",
              f'set G [open "{arq}.K" w]', 'puts $G "K0 $K0"', 'puts $G "KT $KT"',
              'foreach n $NOS { puts $G "D $n [nodeDOFs $n]" }', "close $G"]
    elif analise == "inel2":
        o += ["algorithm Newton", "test NormDispIncr 1.0e-6 100",
              f"integrator LoadControl {_num(inc)}", "analysis Static",
              "set lam 0.0", f"set du {_num(inc)}", "set k 0",
              f"while {{$lam < {_num(rmax)} - 1e-9 && $k < {nmax * 20}}} {{",
              "  incr k",
              "  if {[analyze 1] == 0} {",
              "    set lam [getTime]",
              f"    if {{abs($lam / {_num(inc)} - round($lam / {_num(inc)})) < 1e-6 || $du < {_num(inc)}}} {{ gravar }}",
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


def _tem_passo(arq: Path) -> bool:
    """A saída (binária da 1ª/2ª ordem ou texto) tem ao menos um passo gravado."""
    if OS.tem(arq):
        return True
    if not Path(arq).exists():
        return False
    with open(arq, encoding="utf-8", errors="replace") as fh:
        return fh.read(4096).lstrip().startswith("PASSO")


def _ler(arq: Path, mod: Modelo, tipo: str) -> list[Resultados]:
    if OS.tem(arq):
        return OS.ler(arq, mod, tipo)
    # lido linha a linha: a inelástica grava ~0,5 GB de texto (C7 do caso de validação); read_text() estourava o teto de RAM
    # de 1/6 (MemoryError, 08/dez)
    idx_no = {n.id: k for k, n in enumerate(mod.nos)}
    acop = CC.acoplados(mod, tipo)
    idx_el = {b.id: k for k, b in enumerate(mod.barras)} | {CC.BASE + b.id: len(mod.barras) + x
                                                            for x, (b, _, _) in enumerate(acop)}
    res, atual = [], None
    fh = open(arq, encoding="utf-8", errors="replace")
    for linha in fh:
        p = linha.split()
        if not p:
            continue
        if p[0] == "PASSO":
            atual = Resultados(tipo=tipo, fator_carga=float(p[1]), desloc=np.zeros((len(mod.nos), 6)),
                               reacoes=np.zeros((len(mod.nos), 6)), esforcos=np.zeros((len(idx_el), 12)))
            res.append(atual)
        elif p[0] == "N":
            v = [float(x) for x in p[2:]]
            atual.desloc[idx_no[int(p[1])]] = v[:6]
            atual.reacoes[idx_no[int(p[1])]] = v[6:12]
        elif p[0] == "E":
            atual.esforcos[idx_el[int(p[1])]] = [float(x) for x in p[2:14]]
        elif p[0] == "P" and len(p) >= 7:
            # forceBeamColumn plasticDeformation = [εp, θz_i, θz_j, θy_i, θy_j, (θx)] → rótula onde |θp| > 1e-4 rad
            v = [abs(float(x)) for x in p[2:]]
            if atual.escoou is None:
                atual.escoou = np.zeros((len(mod.barras), 2), bool)
            atual.escoou[idx_el[int(p[1])]] = [max(v[1], v[3]) > 1e-4, max(v[2], v[4]) > 1e-4]
    fh.close()
    for r in res:
        r.reacoes[[not any(n.restricao) for n in mod.nos]] = 0.0
        r.esforcos = CC.juntar(r.esforcos, mod, acop)
    return res


def rodar(mod: Modelo, analise: str, pasta: Path, nome: str = "modelo", secoes_sap: dict | None = None,
          passos: tuple | None = None, timeout: float = 3600, transf: str | None = None) -> list[Resultados]:
    """Roda no OpenSees.exe; devolve um Resultados por passo gravado (o último = final). Para "flamb", o único
    Resultados traz fator_carga = λ1 e .modos = [(λ, φ(n_nos,6)), …] (5 primeiros)."""
    pasta.mkdir(parents=True, exist_ok=True)
    passos = passos or {"1a": (1.0, 1, 1.0), "2a": (0.1, 10, 1.0), "flamb": (1.0, 1, 1.0),
                        "inel2": (0.01, 1000, 10.0)}[analise]
    saida = pasta / f"{nome} - {analise}.out"
    script = pasta / f"{nome} - {analise}.tcl"
    # saída pelo nome relativo (o OpenSees roda na pasta): o Tcl não abre caminho com acento ("içamento", "Usuários")
    script.write_text(tcl(mod, analise, Path(saida.name), secoes_sap, passos, transf), encoding="utf-8")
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
    if analise == "2a" and len(res) < passos[1]:
        # o laço Tcl para no 1º incremento que não converge: o último passo gravado NÃO é a carga toda
        raise RuntimeError(f"OpenSees: a 2ª ordem não convergiu — parou em {len(res)} de {passos[1]} incrementos "
                           f"(fator {len(res) * passos[0]:.2f} da carga); use o motor interno.\n"
                           + (p.stdout + p.stderr)[-600:])
    if analise == "flamb":
        res[-1].modos = _flambagem(Path(str(saida) + ".K"), mod)
        res[-1].fator_carga = res[-1].modos[0][0]
    return res


def _flambagem(arq: Path, mod: Modelo, nmodos: int = 5) -> list[tuple[float, np.ndarray]]:
    import scipy.linalg as sl
    K0 = KT = None
    dofs = {}
    for linha in arq.read_text().splitlines():
        p = linha.split()
        if p[0] in ("K0", "KT"):
            v = np.array([float(x) for x in p[1:]])
            n = int(round(math.sqrt(len(v))))
            if p[0] == "K0":
                K0 = v.reshape(n, n)
            else:
                KT = v.reshape(n, n)
        elif p[0] == "D":
            dofs[int(p[1])] = [int(x) for x in p[2:]]
    Kg = KT - K0
    K0 = (K0 + K0.T) / 2
    Kg = (Kg + Kg.T) / 2
    mu, phi = sl.eigh(-Kg, K0)                  # −Kg φ = μ K0 φ → λ = 1/μ (μ > 0)
    ordem = [k for k in np.argsort(-mu) if mu[k] > 1e-12][:nmodos]
    idx_no = {n.id: k for k, n in enumerate(mod.nos)}
    modos = []
    for k in ordem:
        d = np.zeros((len(mod.nos), 6))
        for nid, eqs in dofs.items():
            for g, e in enumerate(eqs):
                if e >= 0:
                    d[idx_no[nid], g] = phi[e, k]
        d /= np.abs(d[:, :3]).max() or 1.0
        modos.append((1.0 / mu[k], d))
    return modos


def fator_limite(fatores, desloc_max, perda: float = 0.20) -> float:
    """Carga limite pelo mesmo critério nos dois programas: primeiro fator em que a rigidez tangente da curva
    fator × deslocamento máximo cai abaixo de `perda` (20 %) da rigidez inicial (1º joelho da curva). 5 % e 10 % ficavam em cima da inclinação
    pós-escoamento (C4/S2 do caso de validação: um programa marcava o joelho e o outro não → +86 %/+144 %); com 20 % os 11
    pares OpenSees × MASTAN2 ficam entre +1 % e +13 % (08/dez). Sem queda
    → último fator atingido."""
    f, d = np.asarray(fatores, float), np.asarray(desloc_max, float)
    if len(f) < 3:
        return float(f[-1])
    k0 = f[1] / d[1] if d[1] else np.inf
    for i in range(1, len(f) - 1):
        j = min(i + 5, len(f) - 1)                       # tangente média em 5 passos (evita ruído de 1 passo) E
        # tangente do 1º passo da janela (senão a janela que atravessa o joelho marca o limite cedo demais)
        if (d[j] > d[i] and (f[j] - f[i]) / (d[j] - d[i]) < perda * k0
                and d[i + 1] > d[i] and (f[i + 1] - f[i]) / (d[i + 1] - d[i]) < perda * k0):
            return float(f[i])
    return float(f[-1])


def salvar(res: list[Resultados], arq: Path):
    """Resultados de uma rodada → .npz (passos empilhados; modos de flambagem se houver)."""
    d = {"fatores": np.array([r.fator_carga for r in res]), "tipo": np.array(res[-1].tipo),
         "desloc": np.stack([r.desloc for r in res]), "reacoes": np.stack([r.reacoes for r in res]),
         "esforcos": np.stack([r.esforcos for r in res])}
    if res[-1].escoou is not None:
        d["escoou"] = np.stack([r.escoou if r.escoou is not None else np.zeros_like(res[-1].escoou) for r in res])
    if getattr(res[-1], "modos", None):
        d["lambdas"] = np.array([lam for lam, _ in res[-1].modos])
        d["modos"] = np.stack([phi for _, phi in res[-1].modos])
    np.savez_compressed(arq, **d)


def carregar(arq: Path) -> list[Resultados]:
    # cada z["x"] DESCOMPRIME o arquivo inteiro: ler uma vez só (por passo eram 1000+ cópias → 19 GB, 08/dez)
    with np.load(arq) as z:
        a = {k: z[k] for k in z.files}
    res = []
    esc = a.get("escoou")
    for k in range(len(a["fatores"])):
        res.append(Resultados(tipo=str(a["tipo"]), fator_carga=float(a["fatores"][k]), desloc=a["desloc"][k],
                              reacoes=a["reacoes"][k], esforcos=a["esforcos"][k],
                              escoou=esc[k] if esc is not None else None))
    if "lambdas" in a:
        res[-1].modos = list(zip(a["lambdas"].tolist(), a["modos"]))
    return res
