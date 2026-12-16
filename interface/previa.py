"""Prévia ao vivo dos recursos 3D (como o amarelo do SOLIDWORKS antes do ✓): sólidos semitransparentes na vista com
um nome fixo — mostrar() troca a prévia anterior do mesmo nome, limpar() tira. Qualquer ferramenta pode usar:
monta os prismas (anel 3D da face de baixo + vetor da espessura) e chama mostrar() a cada mudança."""
from __future__ import annotations

import numpy as np
import pyvista as pv

COR_PREVIA = "#ffd600"          # amarelo da prévia
OPACIDADE = 0.55


def malha_prismas(prismas) -> pv.PolyData | None:
    """Sólido (pyvista) dos prismas [(anel, vetor)] — mesma malha das chapas (nucleo.chapas.malha_solido)."""
    from nucleo.chapas import malha_solido
    lst = []
    for anel, vet in prismas:
        vet = np.asarray(vet, float)
        t = float(np.linalg.norm(vet))
        if t > 0 and len(anel) >= 3:
            lst.append({"anel": np.asarray(anel, float), "furos": [], "n": vet / t, "de": 0.0, "ate": t})
    if not lst:
        return None
    P, F = malha_solido(None, prismas=lst)
    return pv.PolyData(P, faces=np.array(F)) if len(P) else None


def mostrar(pl, nome: str, prismas, cor: str = COR_PREVIA, opacidade: float = OPACIDADE) -> bool:
    """Desenha (ou troca) a prévia "nome". Devolve se havia algo para mostrar."""
    malha = malha_prismas(prismas)
    if malha is None:
        limpar(pl, nome)
        return False
    pl.add_mesh(malha, color=cor, opacity=opacidade, show_edges=True, edge_color="#b28900", pickable=False,
                name=nome, reset_camera=False, smooth_shading=False)
    return True


def limpar(pl, nome: str) -> None:
    """Tira a prévia "nome" da vista (se houver)."""
    pl.remove_actor(nome)


def prisma(anel, vet) -> dict:
    """Prisma no formato de nucleo.chapas.solido ({"anel", "furos", "n", "de", "ate"}) de base `anel` e vetor `vet`."""
    vet = np.asarray(vet, float)
    t = float(np.linalg.norm(vet))
    return {"anel": np.asarray(anel, float), "furos": [], "n": vet / t if t else vet, "de": 0.0, "ate": t}


def desenhar_previa(pl, prismas: list[dict], nome: str, opacidade: float = OPACIDADE, cor: str = COR_PREVIA) -> bool:
    """Como mostrar(), mas com prismas no formato de chapas.solido (com furos e faixa de/até): corte, furo, chapa."""
    from nucleo.chapas import malha_solido
    prismas = [p for p in prismas if p.get("ate", 0) != p.get("de", 0)]
    P, F = malha_solido(None, prismas=prismas) if prismas else (np.zeros((0, 3)), [])
    if not len(P):
        limpar(pl, nome)
        return False
    pl.add_mesh(pv.PolyData(P, faces=np.array(F)), color=cor, opacity=opacidade, pickable=False, name=nome,
                reset_camera=False, smooth_shading=False)
    return True
