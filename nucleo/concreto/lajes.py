"""Lajes maciças de concreto (pedido de 22/dez: "pode colocar lajes tb"), sobre a Chapa / Área do programa
(nucleo.chapas): a laje é uma chapa de material concreto, tipo casca (Shell-Thick do SAP2000, ou Shell-Thin com
"fina"), com a malha e o desenho 3D das chapas, peso próprio pelo γ do concreto e, em chapa["laje"], a armadura:

    {"armadura": {"1_inf": [Ø, s], "2_inf": [Ø, s], "1_sup": [Ø, s], "2_sup": [Ø, s]} (Ø e s em mm; Ø 0 = sem),
     "cobrimento": 25, "uso": "Piso (sem balanço)" (espessura mínima), "fina": False, "aco": "CA-50"}

Direções 1 e 2 = eixos locais da ÁREA como no SAP2000 (erros-38: laje horizontal → 1 = X, girado do ângulo da área;
inclinada → 1 horizontal, 2 para cima; antes os do elemento da malha); a armadura da direção 1 fica por fora
(mais perto da face). Verificação à flexão por direção com os momentos da casca pelo método de Wood–Armer
simplificado (momentos de cálculo m1 ± |m12| e m2 ± |m12| em cada face, só os que tracionam a face), contra o
momento resistente por metro da norma de concreto (laje_mrd); mais a espessura mínima e as taxas/espaçamentos
(detalhar_laje). Flecha: estimativa não feita aqui (a análise é elástica, sem fissuração/fluência)."""
from __future__ import annotations

import numpy as np

from . import armadura as AR
from .normas import norma as obter_norma, norma_do_modelo

CHAVES = (("1_inf", "Direção 1 — inferior", "inf"), ("2_inf", "Direção 2 — inferior", "inf"),
          ("1_sup", "Direção 1 — superior", "sup"), ("2_sup", "Direção 2 — superior", "sup"))


def padrao() -> dict:
    return {"armadura": {"1_inf": [8.0, 150.0], "2_inf": [8.0, 150.0], "1_sup": [0.0, 200.0],
                         "2_sup": [0.0, 200.0]}, "cobrimento": 25.0, "uso": "Piso (sem balanço)", "fina": False,
            "aco": "CA-50"}


def lista(m) -> list[dict]:
    return [c for c in (getattr(m, "esboco", None) or {}).get("chapas", []) if c.get("laje")]


def alturas_uteis(laje: dict, h: float) -> dict:
    """d de cada camada (mm): a direção 1 por fora, a 2 por dentro, nas duas faces."""
    a = laje.get("armadura") or {}
    c = float(laje.get("cobrimento", 25.0))
    out = {}
    for face in ("inf", "sup"):
        d1, d2 = float(a.get(f"1_{face}", [0, 0])[0] or 0), float(a.get(f"2_{face}", [0, 0])[0] or 0)
        out[f"1_{face}"] = h - c - d1 / 2
        out[f"2_{face}"] = h - c - d1 - d2 / 2
    return out


def as_por_mm(laje: dict, chave: str) -> float:
    d, s = (laje.get("armadura") or {}).get(chave, [0, 0])
    return AR.area(float(d)) / float(s) if d and s else 0.0


def legenda(laje: dict) -> str:
    out = []
    for k, rot, _ in CHAVES:
        d, s = (laje.get("armadura") or {}).get(k, [0, 0])
        if d and s:
            face = "inf." if k.endswith("inf") else "sup."
            out.append(f"{k[0]} {face} Ø{AR.fmt(float(d))} c/{AR.fmt(float(s) / 10)}")
    return " · ".join(out) or "sem armadura"


def criar(m, espessura: float, material: str, laje: dict | None = None, barras=None, esboco: str | None = None,
          malha: float = 0.0) -> dict:
    """Laje nova sobre as barras clicadas (contornos fechados) ou sobre um esboço; devolve a chapa."""
    from nucleo import chapas as CH
    from nucleo.esboco import esboco_do_modelo
    from .materiais import e_concreto
    if not e_concreto(m.materiais.get(material)):
        raise ValueError(f"material '{material}' não é concreto")
    e = esboco_do_modelo(m)
    c = CH.nova(e, esboco, espessura, material, tipo="casca", malha=malha, barras=barras)
    c["laje"] = dict(laje or padrao())
    CH.reconstruir(m, c["nome"])
    marcar_tipo(m, c)
    return c


def marcar_tipo(m, c: dict) -> None:
    """Shell-Thin / Shell-Thick na seção de área (tabela AREA SECTION PROPERTIES do SAP2000)."""
    from nucleo.chapas import secao
    s = m.secoes_area.get(secao(m, c))
    if s is not None:
        s["sap_tipo"] = "Shell-Thin" if (c.get("laje") or {}).get("fina") else "Shell-Thick"


def avisos(m, c: dict, nome_norma: str | None = None) -> list:
    from .materiais import fck_de
    nm = obter_norma(nome_norma or norma_do_modelo(m))
    lj = c["laje"]
    ctx = {"h": float(c["espessura"]), "fck": fck_de(m, c["material"]), "uso": lj.get("uso"),
           "camadas": [(rot, tuple(float(x) for x in (lj.get("armadura") or {}).get(k, [0, 0])), f)
                       for k, rot, f in CHAVES]}
    return nm.detalhar_laje(ctx)


def mrd(m, c: dict, nome_norma: str | None = None) -> dict:
    """Momento resistente (N·mm/mm) de cada camada."""
    from .materiais import fck_de, fyk_de
    nm = obter_norma(nome_norma or norma_do_modelo(m))
    lj, h = c["laje"], float(c["espessura"])
    ds = alturas_uteis(lj, h)
    fck, fyk = fck_de(m, c["material"]), fyk_de(m, lj.get("aco"))
    return {k: nm.laje_mrd(as_por_mm(lj, k), ds[k], fck, fyk) for k, _, _ in CHAVES}


def momentos_projeto(m11, m22, m12) -> dict:
    """Wood–Armer simplificado: momento de cálculo de cada camada (≥ 0; + traciona a face)."""
    a = np.abs(m12)
    return {"1_sup": np.maximum(m11 + a, 0), "2_sup": np.maximum(m22 + a, 0),
            "1_inf": np.maximum(-m11 + a, 0), "2_inf": np.maximum(-m22 + a, 0)}


def verificar(proj, combos: list[str] | None = None, analise: str = "1a", gama_f: float | None = None) -> dict:
    """{chapa: {"razao", "camada", "combo", "elemento", "Md", "MRd", "avisos"}} com as rodadas já feitas."""
    from nucleo import areas as ARE
    m = proj.sap
    lajes = lista(m)
    if not lajes:
        return {}
    nm = obter_norma(norma_do_modelo(m))
    combos = combos if combos is not None else proj.combos_aco()
    if gama_f is None:                                          # γf por combinação (marca "já majorada (ELU)")
        from .verificacao import gamas_f
        from nucleo.normas import metodo_do_modelo, norma_do_modelo as norma_aco
        gfs = gamas_f(m, combos, nm, norma_aco(m), metodo_do_modelo(m))
    else:
        gfs = {c: float(gama_f) for c in combos}
    out = {c["nome"]: {"razao": 0.0, "camada": "", "combo": "", "elemento": None, "Md": 0.0, "MRd": 0.0,
                       "avisos": avisos(m, c), "mrd": mrd(m, c), "norma": nm.NOME} for c in lajes}
    from nucleo.casca_tensoes import cascas as cascas_lote
    de_area = {k: a.get("chapa") for k, a in m.areas.items()}
    for combo in combos:
        rod = proj.rodadas.get((combo, analise))
        if rod is None:
            continue
        cs = cascas_lote(proj, combo, rod)      # = proj.cascas, em lote (r54)
        if not cs or "m11" not in cs:
            continue
        for k, area in enumerate(cs["area"]):
            nome = de_area.get(int(area))
            if nome not in out:
                continue
            m11, m22, m12 = (float(cs[x][k]) * gfs[combo] for x in ("m11", "m22", "m12"))
            if ARE.plano(ARE.cantos(m, int(area)))[3][2] < 0:     # normal para baixo: topo e fundo trocam
                m11, m22, m12 = -m11, -m22, -m12
            md = momentos_projeto(np.array(m11), np.array(m22), np.array(m12))
            o = out[nome]
            for cam, v in md.items():
                v = float(v)
                r = v / o["mrd"][cam] if o["mrd"][cam] > 0 else (np.inf if v > 1e-9 else 0.0)
                if r > o["razao"]:
                    o.update(razao=r, camada=cam, combo=combo, elemento=k, Md=v, MRd=o["mrd"][cam],
                             gama_f=gfs[combo])
    from .normas.comum import aviso
    rot = {k: r for k, r, _ in CHAVES}
    for o in out.values():                                      # razão infinita: dizer por quê (22/dez)
        if np.isinf(o["razao"]):
            o["avisos"].append(aviso("erro", "Wood–Armer", f"{rot[o['camada']]} sem armadura e Md = "
                                     f"{o['Md'] / 1e3:.2f} kN·m/m nessa face: ponha barras nessa camada"))
    return out
