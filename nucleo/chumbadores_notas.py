"""Notas dos chumbadores no log e no memorial (21/dez, pedido "nota concisa, só com o que se aplica"): cada parte entra
só se algum resultado usa aquilo — ACI 318-19 (genérico), placa de base rígida (ligação placa), pós-instalado
genérico (φ categoria 1 e Np), vergalhão, produto com ETA (EN 1992-4), carga admissível do fabricante, ressalto com
a solda barra–membro, direto na laje (nucleo/chumbadores_solda) e o automático entre todos os produtos. Reexportado por
nucleo/chumbadores (notas, nota_relatorio)."""
from __future__ import annotations

from nucleo import chumbadores_adm as ADM
from nucleo import chumbadores_catalogo as K
from nucleo import chumbadores_dados as D
from nucleo import chumbadores_en1992 as E
from nucleo import chumbadores_geom as G
from nucleo import chumbadores_solda as S
from nucleo import chumbadores_vergalhao as VG

BASE = ("Nua, Vua = tração e corte de cálculo do grupo (reação × fator: 1,6 nas combinações de serviço, 1,0 nas "
        "majoradas); razão = solicitação ÷ resistência de cálculo.")
INTERACAO_EN = "Interação EN 1992-4 (7.2.3) = maior de (N/NRd,s)² + (V/VRd,s)² e βN^1,5 + βV^1,5."


def _gen(ch: dict) -> bool:
    return not ch.get("produto")


def notas(res: list[dict]) -> list[str]:
    """Partes da nota que se aplicam aos resultados (sem repetir texto)."""
    chs = [r["ch"] for r in res]
    out = []
    if any(_gen(c) for c in chs):
        out.append(D.NOTA_ACI)
    if any(not G.soldado(c) for c in chs):
        out.append(D.NOTA_PLACA)
    if any(_gen(c) and c.get("tipo") == "pos" for c in chs):
        out.append(D.NOTA_POS)
    if any(VG.e_vergalhao(c) for c in chs):
        out.append(VG.NOTA)
    prods = sorted({c.get("produto") for c in chs if c.get("produto") and c["produto"] != D.TODOS})
    if any(not K.admissivel(p) for p in prods):
        out.append(INTERACAO_EN)
    for p in prods:
        f = K.familia(p)
        if K.admissivel(p):
            out.append(f"{ADM.NOTA} {f['nome']} ({f['tipo']}): {f['fonte']}; Fs: {f['fs_fonte']}.")
        else:
            out.append(f"{E.NOTA} {f['nome']} ({f['tipo']}): {f['fonte']}.")
    if any(G.ressalto(c) for c in chs):
        out.append(G.NOTA)
    if any(G.laje(c) for c in chs):
        out.append(G.NOTA_LAJE)
    if any(G.soldado(c) for c in chs):
        for t in dict.fromkeys(S.nota(c) for c in chs if G.soldado(c)):
            out.append(t)
    if any(c.get("origem") == D.TODOS for c in chs):
        from nucleo.chumbadores_auto import NOTA as NOTA_AUTO
        out.append(NOTA_AUTO)
    return out


def nota_relatorio(res: list[dict]) -> str:
    """Nota do quadro de chumbadores (memorial e Word): definições + as partes que se aplicam."""
    return " ".join([BASE, *notas(res)])
