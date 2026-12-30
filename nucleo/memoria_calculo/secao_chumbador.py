"""Detalhe dos chumbadores na memória (21/dez): a planta das bases com o chumbador e a razão de cada grupo/apoio, a
tabela das configurações e o croqui de cada uma (24/dez, nucleo/memoria_calculo/secao_chumbador_fig), os dados
adotados (com a profundidade de embutimento), as forças no apoio que governa, as contas de cada verificação e o
fator aplicado às reações. As outras figuras do relatório não levam o rótulo do chumbador."""
from __future__ import annotations

import math

from nucleo.passo.base import _n


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def escrever(doc, proj, res: list[dict], figuras: dict) -> None:
    """Figura, dados adotados, forças e contas do apoio que governa (maior razão)."""
    if not res:
        return
    _figuras(doc, proj, res)
    r = max(res, key=lambda x: (x["razao"], x.get("razao_apoio", x["razao"])))   # no grupo: o apoio mais carregado
    ch = r["ch"]
    _governa(doc, r)
    _adotado(doc, r)
    if r.get("R") is None:
        return
    from nucleo import chumbadores as CH, chumbadores_aci as A
    f = A.forcas(ch, r["R"])
    _forcas(doc, f)
    phi = CH.resistencias(ch, f)
    if not ch.get("produto"):
        _contas_aci(doc, ch, f, phi)
    _quadro(doc, r, phi, CH.rotulos(ch))
    _grupos(doc, res, CH.rotulos(ch))


def _figuras(doc, proj, res: list[dict]) -> None:
    """Planta das bases (um rótulo curto por grupo/apoio, sem sobreposição), a tabela das configurações (texto
    completo de cada letra) e o croqui de cada configuração em planta e corte (24/dez)."""
    import tempfile
    from pathlib import Path
    from nucleo import chumbadores_croqui as CQ
    from nucleo.memoria_calculo import secao_chumbador_fig as F
    cfgs = CQ.configuracoes(res)
    if not cfgs:
        return
    with tempfile.TemporaryDirectory(prefix="openfrim-chumb-") as tmp:
        try:
            png, _ = F.planta(proj.sap, res, cfgs, Path(tmp) / "planta.png", proj)
        except (ValueError, KeyError, IndexError):
            png = None
        doc.figura(png, "Planta das bases — chumbadores: grupo ou apoio (configuração) — razão adotada")
        doc.tabela("Configurações de chumbador (letra do rótulo na planta e do croqui)",
                   ["Config.", "Chumbador especificado", "Apoios", "Razão máxima"],
                   [[c["letra"], c["texto"], _apoios(c), _br(c["razao"], 3)] for c in cfgs], dividir=False)
        for c in cfgs:
            try:
                png = F.croqui(c, Path(tmp) / f"croqui_{c['letra']}.png", proj)
            except (ValueError, KeyError, IndexError):
                continue
            doc.figura(png, f"Configuração {c['letra']} — planta e corte da base (desenho próprio, cotas em mm)",
                       15.5)


def _apoios(c: dict) -> str:
    """'CT1: 9, 11, 13, 15; CT2: …' (grupos) ou '1, 3, 5' (apoios sozinhos)."""
    if c["grupo"] is None:
        return ", ".join(c["apoios"])
    return "; ".join(f"{u['grupo']}: {', '.join(u['apoios'])}" for u in c["unidades"])


def _governa(doc, r: dict) -> None:
    """Quem governa: o grupo (razão e combinação do grupo; depois o apoio sozinho) ou o apoio (24/dez)."""
    from nucleo import chumbadores as CH
    rot = CH.rotulos(r["ch"])
    if r.get("por_grupo"):
        g = r["grupo"]
        doc.par(f"Governa o grupo {g['nome']} (apoios {', '.join(g['juntas'])} no mesmo ressalto): razão "
                f"{_br(g['razao'], 3)} — {rot.get(g['governa'], '–')}; combinação {g['combo']}.")
        doc.par(f"Verificação de cada apoio sozinho — apoio {r['nome']}: {r['texto']}; razão "
                f"{_br(r['razao_apoio'], 3)} ({rot.get(r['governa_apoio'], '–')}); combinação {r['combo']}.")
        return
    doc.par(f"Apoio que governa: {r['nome']} — {r['texto']}; razão {_br(r['razao'], 3)} "
            f"({rot.get(r['governa'], '–')}); combinação {r['combo']}.")


def _grupos(doc, res: list[dict], rot: dict) -> None:
    """Apoios que dividem o mesmo ressalto (nucleo/chumbadores_grupo): razão de cada apoio, do grupo e a adotada;
    forças e verificações do grupo na combinação que governa."""
    from nucleo import chumbadores_aci as A, chumbadores_grupo as GR
    vistos = {}
    for r in res:
        if r.get("grupo"):
            vistos.setdefault(r["grupo"]["nome"], []).append(r)
    for nome, rs in vistos.items():
        g = rs[0]["grupo"]
        doc.par(f"Grupo {nome}: os apoios {', '.join(g['juntas'])} dividem o mesmo ressalto e são verificados também "
                f"juntos (cones sobrepostos), com as forças de todos na mesma combinação; vale a maior razão.")
        doc.tabela(f"Razão de cada apoio e do grupo {nome}", ["Apoio", "Razão do apoio", "Razão do grupo",
                                                             "Razão adotada"],
                   [[r["nome"], _br(r["razao_apoio"], 3), _br(g["razao"], 3), _br(r["razao"], 3)] for r in rs],
                   dividir=False)
        if not g.get("Rs"):
            continue
        f = GR.forcas_grupo([r["ch"] for r in rs], g["Rs"])
        phi = A.resistencias(g["ch"], f)
        doc.par(f"Grupo {nome}, combinação {g['combo']}: Nua = {_br(f['Nua'] / 1e3)} kN, Vua = "
                f"{_br(f['Vua'] / 1e3)} kN ({len(f['P'])} chumbadores no ressalto comum).")
        lin = []
        for k, rz in g["razoes"].items():
            if rz is None or k == "interacao":
                continue
            res_k = phi.get(k)
            lin.append([rot.get(k, k), _br(rz * res_k / 1e3) if res_k else "–", _br(res_k / 1e3) if res_k else "–",
                        _br(rz, 3), "ATENDE" if rz <= 1.0 else "NÃO ATENDE"])
        ri = g["razoes"].get("interacao")
        if ri is not None:
            lin.append([rot.get("interacao", "interação"), "–", "–", _br(ri, 3), "ATENDE" if ri <= 1.0 else
                        "NÃO ATENDE"])
        doc.tabela(f"Verificações do grupo {nome}", ["Verificação", "Solicitação (kN)",
                                                     "Resistência de cálculo (kN)", "Razão", "Situação"], lin,
                   dividir=False)


def _angulo(ch: dict) -> list[list]:
    """Linha do ângulo do 1º chumbador da circunferência (ressalto/laje com 2 ou mais)."""
    from nucleo import chumbadores_geom as G
    n = G.n(ch)
    if n < 2:
        return []
    return [["Ângulo do 1º chumbador", f"{math.degrees(G.angulo0(ch)):.0f}° (de +X; os demais a cada {360 / n:.0f}°)"]]


def _adotado(doc, r: dict) -> None:
    from nucleo import chumbadores as CH, chumbadores_dados as D, chumbadores_geom as G
    ch = r["ch"]
    lin = [["Chumbador", r["texto"]], ["Quantidade no apoio", str(CH.n_chumbadores(ch))]]
    if not ch.get("produto"):
        da, ase, abrg = D.diametro(ch["d"])
        nome, fya, futa, _ = D.material(ch["material"])
        lin += [["Diâmetro da", f"{_br(da, 1)} mm"], ["Área efetiva Ase", f"{_br(ase, 1)} mm²"]]
        if abrg > 0:
            lin.append(["Área de apoio da cabeça Abrg", f"{_br(abrg, 1)} mm²"])
        lin.append(["Aço", f"{nome}: fya = {_br(fya or 0, 0)} MPa, futa = {_br(futa, 0)} MPa"])
    lin.append(["Profundidade de embutimento adotada hef", f"{float(ch['hef']):.0f} mm"])
    lin.append(["Concreto", f"f'c = {_br(float(ch['fc']), 0)} MPa, "
                            f"{'fissurado' if ch.get('fissurado', True) else 'não fissurado'}"])
    if G.ressalto(ch):
        lin += [["Ressalto", f"{float(ch['bx']):.0f} × {float(ch['by']):.0f} × {float(ch['hp']):.0f} mm"],
                ["Laje sob o ressalto",
                 f"{float(ch.get('laje') or 0):.0f} mm (espessura ha = {float(ch['ha']):.0f} mm)"],
                ["Raio dos chumbadores", f"{G.raio(ch):.0f} mm"], *_angulo(ch)]
        ex, ey = G.excentricidade(ch)
        if ex or ey:                                       # barra fora do centro do ressalto (ex. na quina)
            c = G.bordas(ch)
            lin += [["Posição da barra no ressalto (ex; ey)", f"{ex:.0f}; {ey:.0f} mm"],
                    ["Distância dos chumbadores às faces (−X; +X; −Y; +Y)",
                     "; ".join(f"{c[k]:.0f}" for k in G.FACES) + " mm"]]
    elif G.laje(ch):
        lin += [["Ligação", "direto na laje, barra soldada nos chumbadores (sem chapa nem ressalto)"],
                ["Laje", f"{float(ch['laje']):.0f} mm (espessura ha = {float(ch['ha']):.0f} mm)"],
                ["Raio dos chumbadores", f"{G.raio(ch):.0f} mm"], *_angulo(ch)]
    lin.append(["Fator aplicado às reações", _br(float(r["fator"]), 2)])
    doc.tabela("Chumbador adotado", ["Parâmetro", "Valor"], lin, dividir=False)
    if G.ressalto(ch):
        hp, hef = float(ch["hp"]), float(ch["hef"])
        txt = (f"O chumbador atravessa o ressalto de {hp:.0f} mm e entra {hef - hp:.0f} mm na laje, concretada "
               f"junto com o ressalto." if hef > hp else f"O chumbador fica embutido {hef:.0f} mm no ressalto.")
        doc.par(f"Profundidade de embutimento hef = {hef:.0f} mm. {txt}")
    elif G.laje(ch):
        hef, ha = float(ch["hef"]), float(ch["ha"])
        doc.par(f"Profundidade de embutimento hef = {hef:.0f} mm na laje de {ha:.0f} mm (cobrimento de "
                f"{ha - hef:.0f} mm sob a cabeça); a barra apoia direto na laje e é soldada nos chumbadores.")


def _forcas(doc, f: dict) -> None:
    """Forças de cálculo do grupo e do chumbador mais carregado."""
    kn = 1e-3
    doc.par("Forças de cálculo no grupo (reação do apoio × fator; momentos repartidos linearmente pelos "
            "chumbadores, lado comprimido desprezado):")
    doc.eq(f"N.ua = {_n(f['Nua'] * kn, 2)}'kN")
    doc.eq(f"V.ua = {_n(f['Vua'] * kn, 2)}'kN")
    doc.eq(f"T.max = {_n(float(f['T'].max()) * kn, 2)}'kN")
    doc.eq(f"V.max = {_n(float(f['V'].max()) * kn, 2)}'kN")


def _contas_aci(doc, ch: dict, f: dict, phi: dict) -> None:
    """Contas desenvolvidas do ACI 318-19 Cap. 17 (genérico)."""
    from nucleo import chumbadores_aci as A, chumbadores_dados as D, chumbadores_geom as G
    from nucleo import chumbadores_vergalhao as VG
    da, ase, abrg = D.diametro(ch["d"])
    _, fya, futa, ductil = D.material(ch["material"])
    futa = min(futa, 860.0, 1.9 * fya if fya else 860.0)
    fc = A._fc(ch)
    pn, pv = (0.75, 0.65) if ductil else (0.65, 0.60)
    kn = 1e-3
    doc.par("Resistências de cálculo (ACI 318-19 Capítulo 17):")
    doc.eq(f"phi*N.sa = phi*A.se*f.uta = {_n(pn, 2)}*{_n(ase, 1)}*{_n(futa, 0)}/1000 = "
           f"{_n(phi['aco_tracao'] * kn, 2)}'kN")
    doc.eq(f"phi*V.sa = phi*0.6*A.se*f.uta = {_n(pv, 2)}*0.6*{_n(ase, 1)}*{_n(futa, 0)}/1000 = "
           f"{_n(phi['aco_corte'] * kn, 2)}'kN")
    P = f["P"]
    hef = A.hef_efetiva(ch, P, G.bordas(ch, P))
    nb = A._nb(ch, hef)
    if hef < float(ch["hef"]) - 0.5:                            # três ou mais bordas perto: hef' (17.6.2.1.2)
        doc.par(f"Três ou mais bordas a menos de 1,5·hef: no cone vale hef' = max(ca,max/1,5; s/3) = "
                f"{_br(hef, 1)} mm (ACI 318-19 17.6.2.1.2), no lugar de hef = {float(ch['hef']):.0f} mm.")
    if ch["tipo"] == "pre" and 280.0 <= hef <= 635.0 and not VG.e_vergalhao(ch):
        doc.eq(f"N.b = 3.9*sqrt(f.c)*h.ef^(5/3) = 3.9*sqrt({_n(fc, 0)})*{_n(hef, 0)}^(5/3)/1000 = "
               f"{_n(nb * kn, 2)}'kN")
    else:
        kc = 10 if ch["tipo"] == "pre" else 7
        doc.eq(f"N.b = k.c*sqrt(f.c)*h.ef^1.5 = {kc}*sqrt({_n(fc, 0)})*{_n(hef, 0)}^1.5/1000 = {_n(nb * kn, 2)}'kN")
    if phi.get("cone"):
        doc.eq(f"phi*N.cbg = 0.70*(A.Nc/A.Nco)*psi.ec*psi.ed*psi.c*N.b = {_n(phi['cone'] * kn, 2)}'kN")
    if phi.get("pullout") and not VG.e_vergalhao(ch) and abrg > 0:
        psi = 1.0 if ch.get("fissurado", True) else 1.4
        doc.eq(f"phi*N.pn = 0.70*psi.c*8*A.brg*f.c = 0.70*{_n(psi, 1)}*8*{_n(abrg, 1)}*{_n(fc, 0)}/1000 = "
               f"{_n(phi['pullout'] * kn, 2)}'kN")
    if phi.get("lateral"):
        doc.eq(f"phi*N.sb = 0.70*13*c.a1*sqrt(A.brg)*sqrt(f.c) = {_n(phi['lateral'] * kn, 2)}'kN")
    if phi.get("borda"):
        doc.eq(f"phi*V.cbg = 0.70*(A.Vc/A.Vco)*psi.ed*psi.c*psi.h*V.b = {_n(phi['borda'] * kn, 2)}'kN")
    if phi.get("pryout"):
        kcp = 1 if float(ch["hef"]) < 65.0 else 2
        doc.eq(f"phi*V.cpg = 0.70*k.cp*N.cpg = 0.70*{kcp}*N.cpg = {_n(phi['pryout'] * kn, 2)}'kN")
    if phi.get("solda"):
        doc.eq(f"F.wRd = {_n(phi['solda'] * kn, 2)}'kN")


def _quadro(doc, r: dict, phi: dict, rot: dict) -> None:
    """Solicitação, resistência e razão de cada verificação; interação e razão final."""
    lin = []
    for k, rz in r["razoes"].items():
        if rz is None or k == "interacao":
            continue
        res = phi.get(k)
        sol = rz * res if res else None
        lin.append([rot.get(k, k), _br(sol / 1e3) if sol is not None else "–",
                    _br(res / 1e3) if res else "–", _br(rz, 3), "ATENDE" if rz <= 1.0 else "NÃO ATENDE"])
    ri = r["razoes"].get("interacao")
    if ri is not None:
        lin.append([rot.get("interacao", "interação"), "–", "–", _br(ri, 3),
                    "ATENDE" if ri <= 1.0 else "NÃO ATENDE"])
    doc.tabela(f"Verificações do chumbador do apoio {r['nome']}",
               ["Verificação", "Solicitação (kN)", "Resistência de cálculo (kN)", "Razão", "Situação"], lin,
               dividir=False)
    if ri is not None:
        doc.eq(f"(N.ua/(phi*N.n) + V.ua/(phi*V.n))/1.2 = {_n(ri, 3)} <= 1")
    rz = r.get("razao_apoio", r["razao"])
    gov = rot.get(r.get("governa_apoio", r["governa"]), "–")
    sit = "atende" if rz <= 1.0 else "não atende"
    doc.par(f"Razão máxima = {_br(rz, 3)} ({gov}) — o chumbador {sit}. Fator aplicado às reações da "
            f"combinação {r['combo']}: {_br(float(r['fator']), 2)}.", negrito=True)
    if r.get("por_grupo"):
        g = r["grupo"]
        doc.par(f"A razão do grupo {g['nome']} ({_br(g['razao'], 3)}, combinação {g['combo']}) é maior e é a "
                f"adotada para os apoios do grupo.", negrito=True)
    if not math.isfinite(rz):
        doc.par("Razão não finita: confira os dados do chumbador.")
