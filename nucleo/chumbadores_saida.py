"""Saída dos chumbadores: resumo de uma linha, tabela "Chumbadores" (Ctrl+T), linhas do registro e rótulo da vista
3D. Saiu de nucleo/chumbadores.py (367 linhas — rodada 25 de organização), que reexporta os mesmos nomes; o módulo
principal é lido na hora (importar esta saída primeiro também vale)."""
from __future__ import annotations

from nucleo import chumbadores_catalogo as K
from nucleo import chumbadores_dados as D
from nucleo import chumbadores_geom as G
from nucleo import chumbadores_vergalhao as VG


def _C():
    from nucleo import chumbadores
    return chumbadores


CHAVES = ("aco_tracao", "cone", "pullout", "lateral", "fendilhamento", "aco_corte", "borda", "pryout", "adm_tracao",
          "adm_corte", "limites", "interacao", "solda")
NOMES = {"aco_tracao": "Aço à tração", "cone": "Ruptura do cone de concreto", "pullout": "Arrancamento / aderência",
         "lateral": "Ruptura lateral", "fendilhamento": "Fendilhamento", "aco_corte": "Aço ao corte",
         "borda": "Ruptura da borda ao corte", "pryout": "Pryout — alavanca",
         "adm_tracao": "Tração ÷ Nadm (fabricante)", "adm_corte": "Corte ÷ Vadm (fabricante)",
         "limites": "Limites do catálogo", "interacao": "Interação tração × corte",
         "solda": "Solda barra–membro"}


def resumo(r: dict) -> str:
    """'4 × M16 ASTM F1554 Gr 36, hef 120 mm (pós-instalado) — razão 0,63 (ruptura do cone de concreto)'."""
    C = _C()
    gov = C.rotulo_governa(r).split(" (")[0]
    return f"{r['texto']} — razão {r['razao']:.2f} ({gov})".replace(".", ",")


COLUNAS = ["Apoio", "Chumbador especificado", "Combinação", "Fator", "Nua (kN)", "Vua (kN)",
           *[NOMES[k] for k in CHAVES], "Razão", "Governa", "Observação"]


def tabela(proj, rodadas: list | None = None):
    """Tabela "Chumbadores" no formato das Tabelas de resultados (Ctrl+T): (nome, colunas, linhas), kN."""
    from nucleo.chumbadores_grupo import governante
    C = _C()
    lin = []
    for r in C.resultados(proj, rodadas):
        g = governante(r)                     # grupo que governa: combinação, forças e razões do grupo (24/dez)
        rz = [round(g["razoes"][k], 3) if g["razoes"].get(k) is not None else "–" for k in CHAVES]
        obs = list(r["avisos"])
        if g["grupo"]:
            rz_ap = f"{r['razao_apoio']:.3f}".replace(".", ",")
            obs.insert(0, f"apoio sozinho: razão {rz_ap} ({r['combo_apoio']})")
        lin.append([r["nome"], r["texto"], g["combo"], g["fator"], g["Nua"] / 1e3, g["Vua"] / 1e3, *rz,
                    round(g["razao"], 3), C.rotulo_governa(r), "; ".join(obs) or "–"])
    return ("Chumbadores", list(COLUNAS), lin)


def linhas_log(proj, rodadas: list | None = None) -> list[str]:
    C = _C()
    out = [f"Chumbador no apoio {r['nome']}: {resumo(r)}; {r['combo']} (reação × {r['fator']:g}): Nua = "
           f"{r['Nua'] / 1e3:.3g} kN, Vua = {r['Vua'] / 1e3:.3g} kN"
           + (f" — atenção: {'; '.join(r['avisos'])}" if r["avisos"] else "") for r in C.resultados(proj, rodadas)]
    if out:
        out += ["Chumbadores: " + t for t in C.notas(C.resultados(proj, rodadas))]
    return out


def _lig_vista(ch: dict) -> str:
    """' ressalto' / ' laje' no rótulo da vista ('' na placa)."""
    return " ressalto" if G.ressalto(ch) else (" laje" if G.laje(ch) else "")


def rotulo_vista(r: dict) -> str:
    """Texto curto do rótulo na vista 3D: '4×M16 F1554 Gr 36 hef 120 — 0,63'."""
    C = _C()
    ch = r["ch"]
    p = ch.get("produto")
    if p:
        hef = ("" if K.admissivel(p) else f" hef {ch['hef']:.0f}") + _lig_vista(ch)
        return (f"{C.n_chumbadores(ch)}×{K.familia(p)['vista']} {K.texto_tamanho(p, ch['d'])}{hef} — "
                f"{r['razao']:.2f}").replace(".", ",")
    if VG.e_vergalhao(ch):
        return f"{VG.vista(ch, C.n_chumbadores(ch))}{_lig_vista(ch)} — {r['razao']:.2f}".replace(".", ",")
    mat = D.MATERIAIS[ch["material"]][0].replace("ASTM ", "").replace("ISO 898-1 classe", "ISO")
    res = _lig_vista(ch)
    return f"{C.n_chumbadores(ch)}×{D.texto_diametro(ch['d'])} {mat} hef {ch['hef']:.0f}{res} — {r['razao']:.2f}".replace(
        ".", ",")
