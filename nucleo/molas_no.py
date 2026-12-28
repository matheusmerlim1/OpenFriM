"""Molas de nó (JOINT SPRING ASSIGNMENTS 1 - UNCOUPLED do SAP2000) — erros-15. Antes a leitura do .$2k as
ignorava ("mola(s) de nó ignorada(s)") e o nó ficava sem o apoio elástico: reações e deslocamentos diferentes dos do
SAP2000. Agora m.molas_no = {junta: [U1 U2 U3 R1 R2 R3]} (N/mm, N·mm/rad, eixos globais) entra na malha como as molas
das sapatas (nucleo/sapatas_molas: mod.molas, todos os motores), a reação da mola (−k·d) sai na tabela de reações
(também em nó sem apoio, como no SAP2000) e o .$2k gravado leva a tabela de volta. Num GDL preso a mola não age
(como no SAP2000: o apoio fixa o deslocamento). As linhas das sapatas com molas (tabela própria do programa) não
entram aqui: são refeitas pelos dados da sapata.

Erros-26: mola com CoordSys=Local num nó com eixos locais (m.molas_no_local) vale nos eixos do nó — entra como mola
acoplada do nó a um auxiliar preso (nucleo/apoio_local.aplicar), não aqui. Antes era lida nos eixos globais, com
aviso. Mola GLOBAL num nó com eixos locais continua nos globais (como o SAP2000)."""
from __future__ import annotations

GDL = ("U1", "U2", "U3", "R1", "R2", "R3")
SAP_PARA_MALHA = (0, 2, 1, 3, 5, 4)       # malha: X = U1, Y = U3, Z = −U2 (rigidez da mola não depende do sinal)


def ler(m, T: dict, junta, fF: float = 1.0, fL: float = 1.0, aviso=lambda t: None) -> None:
    """m.molas_no pela tabela do SAP2000 (sem as juntas das sapatas, lidas antes)."""
    from nucleo.sapatas_s2k import T_MOLAS
    m.molas_no, m.molas_no_local = {}, set()
    for r in T.get(T_MOLAS, []) or []:
        try:
            j = junta(r["Joint"])
        except (KeyError, ValueError, TypeError):
            continue
        if j not in m.juntas or j in getattr(m, "sapatas", {}):
            continue
        cs = str(r.get("CoordSys", "GLOBAL")).upper()
        if cs not in ("GLOBAL", "LOCAL"):
            aviso(f"mola do nó {r['Joint']} no sistema {r.get('CoordSys')} lida nos eixos globais")
        k = [float(r.get(g, 0.0) or 0.0) * (fF / fL if n < 3 else fF * fL) for n, g in enumerate(GDL)]
        if any(k):
            m.molas_no[j] = k
            if cs == "LOCAL" and j in (getattr(m, "eixos_no", None) or {}):    # eixos locais do nó (erros-26)
                m.molas_no_local.add(j)


def linhas_s2k(m, nome_junta) -> list[dict]:
    """Linhas da tabela do SAP2000 (N, mm)."""
    loc = getattr(m, "molas_no_local", None) or set()
    return [{"Joint": nome_junta(j), "CoordSys": "Local" if j in loc else "GLOBAL", **dict(zip(GDL, map(float, k)))}
            for j, k in sorted(getattr(m, "molas_no", {}).items()) if j in m.juntas]


def aplicar(m, mod, mapa: dict) -> None:
    """Soma em mod.molas / mapa["molas"] as molas dos GDL livres (depois das sapatas: mesmas listas)."""
    from nucleo.apoio_local import mola_local
    for j, k in sorted(getattr(m, "molas_no", {}).items()):
        if j not in mapa["juntas"] or mola_local(m, j):        # nos eixos do nó: apoio_local.aplicar (erros-26)
            continue
        n = mapa["juntas"][j]
        presos = mod.nos[n - 1].restricao
        for g_sap, kk in enumerate(k):
            g = SAP_PARA_MALHA[g_sap]
            if kk and not presos[g]:
                mod.molas.append((n, g, float(kk)))
                mapa["molas"].setdefault(n, []).append((g, float(kk)))


def juntas_reacao(m) -> list:
    """Juntas da tabela de reações: os apoios e os nós com mola (como no SAP2000), também os das pontas das barras
    com mola de linha (erros-38)."""
    from nucleo.sap.molas_linha import juntas
    return sorted(set(m.restricoes) | {j for j in getattr(m, "molas_no", {}) if j in m.juntas} | juntas(m))


def gdl_com_mola(T: dict, junta) -> set:
    """{(junta, GDL do SAP2000 0..5)} com mola na tabela de molas (nós e sapatas): o recalque nesses GDL vale
    (erros-16)."""
    from nucleo.sapatas_s2k import T_MOLAS
    out = set()
    for r in T.get(T_MOLAS, []) or []:
        try:
            j = junta(r["Joint"])
        except (KeyError, ValueError, TypeError):
            continue
        out |= {(j, g) for g, nome in enumerate(GDL) if float(r.get(nome, 0.0) or 0.0)}
    return out


def recalque_pela_mola(mapa: dict, F, pres, restr) -> None:
    """Recalque num GDL livre com mola (erros-16): como no SAP2000, o deslocamento é imposto na ponta da mola presa
    ao chão — força k·δ no nó (F, pres, restr: (n, 6) da malha; F alterado) e a reação da mola passa a ser
    −k·(d − δ) (mapa["recalque_molas"] = {nó: {GDL: δ}}, sapatas_molas.reacao). Antes era ignorado com aviso."""
    rm = {}
    for n, gk in (mapa.get("molas") or {}).items():
        for g, k in gk:
            dl = float(pres[n - 1][g])
            if dl and not restr[n - 1][g]:
                F[n - 1][g] += k * dl
                rm.setdefault(n, {})[g] = dl
    mapa["recalque_molas"] = rm


def recalque_pela_mola_nos(mapa: dict, mod) -> None:
    """recalque_pela_mola nos objetos No da malha (montagem completa, nucleo/sap/mastan)."""
    nos = {n: mod.nos[n - 1] for n in (mapa.get("molas") or {})}
    F = {n: list(no.carga) for n, no in nos.items()}
    recalque_pela_mola(mapa, _PorNo(F), _PorNo({n: no.recalque for n, no in nos.items()}),
                       _PorNo({n: no.restricao for n, no in nos.items()}))
    for n, c in F.items():
        if mapa["recalque_molas"].get(n):
            nos[n].carga = tuple(c)


class _PorNo(dict):
    """x[n − 1] → valor do nó n (o índice das matrizes (n, 6))."""

    def __getitem__(self, i):
        return dict.__getitem__(self, i + 1)
