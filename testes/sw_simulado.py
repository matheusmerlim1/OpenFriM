"""Peça soldada do SOLIDWORKS SIMULADA (sem SOLIDWORKS) para os testes: o dicionário que nucleo.sw_com.ler_peca
devolveria para a peça que nucleo.sw_gravar.gravar_sldprt grava — um membro estrutural por perfil/função (nome =
marcador da treliça ou a seção), o esboço do perfil e, por linha do esboço, o corte do sólido no meio (como o
SOLIDWORKS o põe: sw_gravar.vertices_previstos)."""
import numpy as np

from nucleo import leitor_sw as L
from nucleo import sw_gravar as G


def dados_sw(m, marcador: bool = True, partir: bool = False) -> dict:
    """marcador=False: membros com o nome da seção (peça modelada à mão no SOLIDWORKS); partir=True: cada linha do
    esboço maior que 400 mm partida em duas (linhas partidas em vários pedaços)."""
    pl = G.planejar(m)
    membros = []
    for k, (mb, linhas) in enumerate(pl["membros"].items()):
        pk = pl["perfil_de"][mb]
        aneis = pl["perfis"][pk]
        segs = [["L", *map(float, a), *map(float, b)] for r in aneis for a, b in zip(r, np.roll(r, -1, axis=0))
                if np.linalg.norm(b - a) > 1e-9]
        pts = L._reamostrar(aneis, 2.0)
        barras = []
        for p1, p2, ang in linhas:
            p1, p2 = np.asarray(p1, float), np.asarray(p2, float)
            pedacos = [(p1, (p1 + p2) / 2), ((p1 + p2) / 2, p2)] if partir and np.linalg.norm(p2 - p1) > 400 else \
                [(p1, p2)]
            for a, b in pedacos:
                mid = (a + b) / 2
                barras.append({"a": a.tolist(), "b": b.tolist(),
                               "corte": G.vertices_previstos(mid, mid + (p2 - p1), pts, ang).tolist()})
        nome = G.nome_arquivo(mb) if marcador else f"Membro estrutural{k + 1}"
        membros.append({"recurso": nome, "perfil": "", "biblioteca": f"c:/perfis/{G.nome_arquivo(pk)}.sldlfp",
                        "material": "", "segs": segs, "barras": barras})
    return {"arquivo": "trelica.SLDPRT", "material": "ASTM A36 Steel", "membros": membros, "corpos": []}
