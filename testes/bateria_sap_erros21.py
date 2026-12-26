"""Bateria OpenFriM × SAP2000 (erros-21): modelos pequenos e genéricos (N, mm) dos casos ainda não comparados.

- caixao(): tubo retangular / caixão em balanço com flexão biaxial, torção e axial juntos;
- perfis(): HP, S, MC e C da biblioteca AISC16M — pilares em balanço (axial + biaxial) e vigas biapoiadas longas
  (flambagem lateral com torção);
- releases_parciais(): liberações numa ponta só e parciais (T, V2, M2 só, M3 só, mola de rigidez parcial);
- inclinada_s2k(pasta): barras inclinadas com cargas em X global (vento), projetadas, nos eixos locais 1/2/3 e
  pontuais locais — escrito à mão no .$2k (o modelo do programa guarda as cargas no global; aqui vale a leitura).
Os valores do SAP2000 ficam em erros21_sap.json (testes/sap_rodar_norma.py, instância própria e oculta)."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from nucleo.conversor_sap import CargaBarra, CargaPonto, Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_box import _balanco, tubo2
from testes.bateria_sap_modelos import BAIXO, FIXO, ROTULA, _base, _combo, _dist, _sec
from testes.bateria_sap_modelos_r25 import tubo_ret

PERFIS = ("HP250X85", "S310X52", "S200X27.4", "MC250X33", "C250X30", "C150X12.2")


def caixao():
    """Balanços horizontais e verticais de tubo retangular e caixão (mesa ≠ alma) com Fx, Fy, Fz e torção."""
    m = _base(0.0)
    m.secoes["R1"] = tubo_ret("R1", 200.0, 100.0, 5.0)
    m.secoes["R2"] = tubo2("R2", 250.0, 150.0, 8.0, 5.0)
    m.secoes["Q1"] = tubo_ret("Q1", 150.0, 150.0, 6.3)
    p = Padrao("P", 0.0)
    _balanco(m, "R1", 0, 2500.0, False, [-60000.0, 2500.0, -6000.0, 4.0e6, 0, 0], p)
    _balanco(m, "R2", 2000, 3000.0, False, [-150000.0, 6000.0, -15000.0, 12.0e6, 0, 0], p)
    _balanco(m, "Q1", 4000, 3000.0, True, [3000.0, -4000.0, -90000.0, 0, 0, 6.0e6], p)
    _balanco(m, "R1", 6000, 3000.0, True, [-2500.0, 1500.0, -50000.0, 0, 0, -3.0e6], p)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def perfis():
    """Para cada perfil: pilar em balanço de 3 m (axial + forças nas duas direções) e viga biapoiada de 6 m (carga
    distribuída no plano da alma + compressão), apoios de garfo nas pontas."""
    m = _base(0.0)
    p = Padrao("P", 0.0)
    for k, nome in enumerate(PERFIS):
        _sec(m, nome, nome)
        esc = m.secoes[nome]["I33"] / 1.0e8                  # cargas proporcionais ao perfil
        _balanco(m, nome, k * 3000.0, 3000.0, True, [1500.0 * esc, 600.0 * esc, -120000.0 * esc ** 0.5, 0, 0, 0],
                 p)
        a, b = NB.adicionar_no(m, k * 3000.0, 5000, 0), NB.adicionar_no(m, k * 3000.0, 11000, 0)
        f = NB.adicionar_barra(m, a, b, nome)
        m.restricoes[a] = (True, True, True, False, True, False)      # garfo: giro em Y (torção) preso
        m.restricoes[b] = (True, False, True, False, True, False)
        p.barras.append(_dist(f, 6.0 * esc, L=6000.0))
        p.nos.append((b, np.array([0, -20000.0 * esc ** 0.5, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def releases_parciais():
    """Grelha de vigas W sobre pilares: liberações numa ponta só (M3I; M2J; TI; V2J) e mola de rigidez parcial em
    M3J; carga distribuída, pontual inclinada e momento torsor nodal."""
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X22.5")
    xs = (0, 3000, 6000, 9000, 12000)
    bs = [NB.adicionar_no(m, x, 0, 0) for x in xs]
    ts = [NB.adicionar_no(m, x, 0, 3000) for x in xs]
    for a, t in zip(bs, ts):
        NB.adicionar_barra(m, a, t, "P")
        m.restricoes[a] = FIXO
    vs = [NB.adicionar_barra(m, ts[k], ts[k + 1], "V") for k in range(4)]
    m.barras[vs[0]]["rel_i"] = ("M3I",)
    m.barras[vs[1]]["rel_j"] = ("M2J", "TJ")
    m.barras[vs[2]]["rel_i"] = ("TI",)
    m.barras[vs[2]]["rel_j"] = ("M3J",)
    m.barras[vs[2]]["mola"] = {"M3J": 2.0e9}
    m.barras[vs[3]]["rel_j"] = ("V2J", "M3J")
    c = NB.adicionar_no(m, 3000, 2500, 3000)                  # viga transversal da 2ª coluna a um apoio rotulado
    fc = NB.adicionar_barra(m, ts[1], c, "V")
    m.restricoes[c] = ROTULA
    m.barras[fc]["rel_i"] = ("M2I",)
    p = Padrao("P", 0.0)
    p.barras += [_dist(f, 5.0, L=3000.0) for f in vs]
    p.pontos.append(CargaPonto(vs[1], np.array([0, 1.0, -1.0]) / 2 ** 0.5, 1000.0, 8000.0))
    p.pontos.append(CargaPonto(fc, BAIXO, 1500.0, 3000.0))
    p.nos.append((ts[3], np.array([0, 0, 0, 2.0e6, 0, 0])))
    p.nos.append((ts[4], np.array([3000.0, 2000.0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


# barras inclinadas: (nó i, nó j, ângulo da seção); base engastada, topo rotulado
INCLINADAS = (((0, 0, 0), (4000, 0, 2309.4), 0.0), ((3000, 0, 0), (6000, 2000, 3000), 30.0),
              ((8000, 0, 0), (8000, 3000, 2000), 0.0), ((12000, 0, 0), (13500, 0, 4000), 90.0))
# (barra, CoordSys, Dir, a, b, qa, qb) — a, b relativos
DIST = ((1, "GLOBAL", "X", 0.0, 1.0, 1.2, 1.2), (1, "GLOBAL", "Gravity Projected", 0.0, 1.0, 3.0, 3.0),
        (2, "GLOBAL", "X Projected", 0.0, 1.0, 1.5, 1.5), (2, "Local", "2", 0.2, 0.7, 2.0, 4.0),
        (3, "Local", "3", 0.0, 0.5, 0.0, 2.5), (3, "GLOBAL", "Y Projected", 0.0, 1.0, 1.0, 1.0),
        (4, "GLOBAL", "Z Projected", 0.0, 1.0, -2.0, -2.0), (4, "Local", "1", 0.0, 1.0, 0.8, 0.8),
        (4, "GLOBAL", "Gravity", 0.3, 1.0, 1.0, 3.0))
PONTO = ((1, "Local", "2", 0.4, 3000.0), (2, "Local", "3", 0.5, -2500.0), (3, "Local", "1", 0.25, -4000.0),
         (4, "GLOBAL", "X", 0.6, 1800.0))


def inclinada_base():
    """As barras inclinadas sem cargas (o .$2k recebe as cargas à mão em inclinada_s2k)."""
    m = _base(0.0)
    _sec(m, "V", "W200X22.5")
    for a, b, ang in INCLINADAS:
        na, nb = NB.adicionar_no(m, *a), NB.adicionar_no(m, *b)
        f = NB.adicionar_barra(m, na, nb, "V")
        m.barras[f]["ang"] = ang
        m.restricoes[na] = FIXO
        m.restricoes[nb] = ROTULA
    p = Padrao("P", 0.0)
    p.barras.append(CargaBarra(1, np.array([1.0, 0, 0]), [(0.0, 1.0, 0.0, 0.0)]))   # placeholder: tabela no arquivo
    p.pontos.append(CargaPonto(1, np.array([1.0, 0, 0]), 1.0, 0.0))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def inclinada_s2k(pasta) -> Path:
    """Grava o .$2k das barras inclinadas com as tabelas de carga de barra escritas como o SAP2000 as grava."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    arq = escrever_s2k(inclinada_base(), pasta / "inclinada.$2k", limpo=True)
    linhas = arq.read_text(encoding="utf-8").splitlines()
    dist = [f"   Frame={f}   LoadPat=P   CoordSys={cs}   Type=Force   Dir=\"{d}\"   DistType=RelDist   RelDistA={a}   "
            f"RelDistB={b}   FOverLA={qa}   FOverLB={qb}" for f, cs, d, a, b, qa, qb in DIST]
    pont = [f"   Frame={f}   LoadPat=P   CoordSys={cs}   Type=Force   Dir=\"{d}\"   DistType=RelDist   RelDist={r}   "
            f"Force={P}" for f, cs, d, r, P in PONTO]
    out, pular = [], False
    for ln in linhas:
        if ln.startswith("TABLE:"):
            pular = False
            if "FRAME LOADS - DISTRIBUTED" in ln:
                out += [ln] + dist
                pular = True
                continue
            if "FRAME LOADS - POINT" in ln:
                out += [ln] + pont
                pular = True
                continue
        if pular and ln.strip():
            continue
        out.append(ln)
    arq.write_text("\n".join(out) + "\n", encoding="utf-8")
    return arq
