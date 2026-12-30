"""Ver malha (pedido de 27/dez, como o "Mostrar malha" do SOLIDWORKS Simulation): arestas dos elementos de casca da
malha de análise (cinza; vermelho = elemento ruim pela razão de aspecto/jacobiano), nós das cascas, e a malha das
barras (elementos em azul, nós de junta em preto e intermediários em azul; em CASCAS a malha das barras do modelo
— beam — em roxo pelo eixo, para comparar), com a legenda das contagens e da qualidade
(nucleo/casca_malha). Liga/desliga pelo botão; só na tela (as figuras do relatório não levam: so_tela)."""
from __future__ import annotations

import numpy as np

COR_CASCA, COR_RUIM, COR_BARRA, COR_JUNTA = "#37474f", "#d32f2f", "#1565c0", "#000000"
COR_BEAM = "#8e24aa"                     # malha das barras (beam) em CASCAS: roxo, pelo eixo
COR_CONTROLE = "#ef6c00"                 # controle de malha (casca-4): laranja


def ligado(j) -> bool:
    a = getattr(j, "ac_ver_malha", None)
    return bool(a is not None and a.isChecked())


def dados(j):
    """Dados da malha da combinação da vista (None sem projeto/combinação ou se a malha não monta)."""
    if not getattr(j, "proj", None) or not j.proj.combos:
        return None
    from nucleo import casca_malha as CM
    combo = j.cb_combo.currentText() if j.cb_combo.currentText() in j.proj.combos else j.proj.combos[0]
    from nucleo.casca_conversao import MalhaNaoCabe
    try:
        return CM.dados(j.proj, combo)
    except MalhaNaoCabe as e:           # casca-4: malha grande demais — dizer no log (1 vez), não sumir calado
        if getattr(j, "_ver_malha_aviso", None) != str(e):
            j._ver_malha_aviso = str(e)
            j.log(str(e))
        return None
    except Exception:  # noqa: BLE001 — modelo incompleto: a vista continua; o log diz
        from nucleo import registro_erros as R
        R.anotar("ver malha")
        return None


def desenhar(j, pl) -> str | None:
    """Desenha a malha na vista (pl) quando ligado; devolve o texto da legenda (None = nada desenhado)."""
    if not ligado(j) or j.so_tela(pl):
        return None
    import pyvista as pv
    d = dados(j)
    if d is None:
        return None
    from nucleo import casca_malha as CM
    P = np.asarray(d["pontos"], float)
    q = np.asarray(d["quads"], int)
    if len(q):
        faces = np.hstack([np.full((len(q), 1), 4), q]).ravel()
        malha = pv.PolyData(P, faces=faces)
        pl.add_mesh(malha, style="wireframe", color=COR_CASCA, line_width=1, pickable=False, name="ver_malha_casca")
        ruins = (d["ar"] > CM.AR_RUIM) | (d["jac"] < CM.JAC_RUIM)
        if ruins.any():
            r = q[ruins]
            pl.add_mesh(pv.PolyData(P, faces=np.hstack([np.full((len(r), 1), 4), r]).ravel()), color=COR_RUIM,
                        opacity=0.6, pickable=False, name="ver_malha_ruins")
        nos = np.unique(q.reshape(-1))
        pl.add_mesh(pv.PolyData(P[nos]), color=COR_CASCA, point_size=4, render_points_as_spheres=True,
                    pickable=False, name="ver_malha_nos_casca")
    E = np.asarray(d["barras"], int)
    if len(E):
        pl.add_mesh(j._linhas(P, E), color=COR_BARRA, line_width=3, pickable=False, name="ver_malha_barras")
        inter = np.setdiff1d(d["nos_barra"], d["juntas"])
        if len(inter):
            pl.add_mesh(pv.PolyData(P[inter]), color=COR_BARRA, point_size=7, render_points_as_spheres=True,
                        pickable=False, name="ver_malha_nos_barra")
        if d["juntas"]:
            pl.add_mesh(pv.PolyData(P[list(d["juntas"])]), color=COR_JUNTA, point_size=9,
                        render_points_as_spheres=True, pickable=False, name="ver_malha_juntas")
    bm = d.get("beam")
    if bm is not None and len(bm["barras"]):                    # CASCAS: a malha das barras (beam) pelo eixo
        Pb = np.asarray(bm["pontos"], float)
        pl.add_mesh(j._linhas(Pb, np.asarray(bm["barras"], int)), color=COR_BEAM, line_width=2, pickable=False,
                    name="ver_malha_beam")
        inter = np.setdiff1d(bm["nos"], bm["juntas"])
        for nome, idx, cor, tam in (("ver_malha_beam_nos", inter, COR_BEAM, 6),
                                    ("ver_malha_beam_juntas", bm["juntas"], COR_JUNTA, 8)):
            if len(idx):
                pl.add_mesh(pv.PolyData(Pb[np.asarray(idx, int)]), color=cor, point_size=tam,
                            render_points_as_spheres=True, pickable=False, name=nome)
    txt = CM.resumo(d)
    n = _controles(j, pl)
    if n:
        txt += f"\nControles de malha: {n} (em laranja)"
    # um bloco só no canto de baixo à direita (12/27 casca-2): em cima à direita ficam a legenda dos perfis e os
    # botões da câmera, que cobriam a 2ª linha; vtkCornerAnnotation alinha as linhas sem sobrepor
    pl.add_text(txt, position="lower_right", font_size=max(8, j._fonte() - 4), color=_cor_texto(j),
                name="ver_malha_legenda")
    return txt


def _controles(j, pl) -> int:
    """Casca-4: regiões do controle de malha (nucleo.casca_controle) — nós e eixos/furos em laranja e o alcance
    (onde a malha afina) translúcido."""
    import pyvista as pv
    from nucleo import casca_config as CC
    from nucleo.casca_controle import regioes
    m = j.proj.sap
    rs = regioes(m, CC.geral(m)["malha"])
    for k, r in enumerate(rs):
        P, S = np.asarray(r["pontos"], float), np.asarray(r["segmentos"], float)
        if len(P):
            pl.add_mesh(pv.PolyData(P), color=COR_CONTROLE, point_size=12, render_points_as_spheres=True,
                        pickable=False, name=f"ver_malha_ctrl_nos_{k}")
            for i, p in enumerate(P[:40]):                     # alcance: até 40 esferas (vista leve)
                pl.add_mesh(pv.Sphere(radius=max(r["alcance"], r["tam"]), center=p), color=COR_CONTROLE,
                            opacity=0.12, pickable=False, name=f"ver_malha_ctrl_alc_{k}_{i}")
        if len(S):
            pts = S.reshape(-1, 3)
            linhas = np.hstack([np.full((len(S), 1), 2), np.arange(len(pts)).reshape(-1, 2)]).ravel()
            pl.add_mesh(pv.PolyData(pts, lines=linhas), color=COR_CONTROLE, line_width=5, pickable=False,
                        name=f"ver_malha_ctrl_seg_{k}")
    return len(rs)


def _cor_texto(j) -> str:
    try:
        return j._cores()["texto"]
    except Exception:  # noqa: BLE001 — janela sem tema (testes): cinza escuro
        return "#263238"


def alternar(j, on: bool) -> None:
    """Botão Ver malha: liga/desliga e registra no log a contagem."""
    j.cfg.setValue("vista/ver_malha", "1" if on else "0")
    if on:
        d = dados(j)
        if d is not None:
            from nucleo import casca_malha as CM
            j.log(CM.resumo(d).replace("\n", " · "))
    j.desenhar()
