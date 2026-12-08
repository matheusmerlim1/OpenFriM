"""Catálogo de perfis AISC (W, HP, S, M, C, MC, Pipe, HSS redondo) para o modelador → nucleo/dados/perfis_aisc.json.

Fonte: tabelas da AISC Shapes Database v15.0 já convertidas para mm/cm no Projeto Uva
(conteudo/fichas/perfis-laminados.json). Grava tudo em mm (A mm², I mm⁴, S/Z mm³, J mm⁴, Cw mm⁶).
uso: python -P ferramentas/gerar_catalogo.py [caminho do perfis-laminados.json]
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FONTE = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    RAIZ.parent / "Projeto Uva" / "conteudo" / "fichas" / "perfis-laminados.json"
FAMILIAS = {"aisc-w": "I", "aisc-hp": "I", "aisc-s": "I", "aisc-m": "I", "aisc-c": "C", "aisc-mc": "C",
            "aisc-pipe": "Pipe", "aisc-hss-red": "Pipe"}


def col(t, linha, inicio):
    for k, c in enumerate(t["colunas"]):
        if c.startswith(inicio):
            v = linha[k]
            return float(v) if isinstance(v, (int, float)) else None
    raise KeyError(inicio)


def main():
    fichas = json.loads(FONTE.read_text(encoding="utf-8"))
    cat = {}
    for t in fichas["tabelas"]:
        forma = FAMILIAS.get(t["id"])
        if not forma:
            continue
        for ln in t["linhas"]:
            g = lambda c: col(t, ln, c)  # noqa: E731
            if forma == "Pipe":
                p = {"forma": "Pipe", "D": g("OD"), "t": g("t — parede de projeto"), "A": g("A —") * 100,
                     "I": g("I (") * 1e4, "S": g("S (") * 1e3, "Z": g("Z (") * 1e3, "J": g("J (") * 1e4}
            else:
                p = {"forma": forma, "d": g("d —"), "bf": g("bf"), "tw": g("tw"), "tf": g("tf"), "A": g("A —") * 100,
                     "Ix": g("Ix") * 1e4, "Sx": g("Sx") * 1e3, "Zx": g("Zx") * 1e3, "Iy": g("Iy") * 1e4,
                     "Sy": g("Sy") * 1e3, "Zy": g("Zy") * 1e3, "J": g("J (") * 1e4,
                     "Cw": (g("Cw") or 0) * 1e6}
                if forma == "C":
                    p["x"] = g("x —")
            if any(v is None for v in p.values()):
                continue
            p["familia"] = t["id"].split("-", 1)[1].upper()
            cat[ln[0]] = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in p.items()}
    saida = RAIZ / "nucleo" / "dados" / "perfis_aisc.json"
    saida.parent.mkdir(exist_ok=True)
    saida.write_text(json.dumps(cat, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(cat)} perfis → {saida}")


if __name__ == "__main__":
    main()
