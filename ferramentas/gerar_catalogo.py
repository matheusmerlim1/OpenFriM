"""Catálogo de perfis do modelador → nucleo/dados/perfis_aisc.json, a partir do Perfilário Metálico
(ENGENHARIA/perfilario-metalico/js/dados: Gerdau, AISC Shapes Database v15.0, DIN 1025, ArcelorMittal 2008).

Entram só as formas que a verificação AISC 360-16 do programa trata: I (duplamente simétrico), U e tubo redondo.
Unidades gravadas em mm (A mm², I mm⁴, S/Z mm³, J mm⁴, Cw mm⁶). Propriedade que o catálogo não traz (ex.: Zx, J e
Cw dos U Gerdau) é calculada pelas dimensões sem raios de concordância, e a família fica marcada "calc".
uso: python -P ferramentas/gerar_catalogo.py [pasta perfilario-metalico]
"""
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from nucleo.modelador import secao_parametrica  # noqa: E402

PERF = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ.parent / "perfilario-metalico"
FONTES = [("perfis-aisc.js", "AISC", "AISC", {"W": "I", "HP": "I", "S": "I", "M": "I", "C": "C", "MC": "C",
                                              "PIPE": "Pipe", "HSSC": "Pipe"}),
          ("perfis-gerdau.js", "DATA", "Gerdau", {"W": "I", "I": "I", "U": "C"}),
          ("perfis-din.js", "DIN", "DIN 1025", {"HEB": "I", "HEA": "I", "I": "I"}),
          ("perfis-arcelor.js", "ARCELOR", "ArcelorMittal", {"IPE": "I", "IPN": "I", "HE": "I", "HL": "I", "HD": "I",
                                                             "HP": "I", "UB": "I", "UC": "I", "J": "I", "JIS": "I",
                                                             "UPE": "C", "UPN": "C", "PFC": "C"})]


def ler_js(arq: Path, var: str) -> dict:
    t = arq.read_text(encoding="utf-8")
    m = re.search(r"const " + var + r"\s*=\s*(\{.*?\});\s*\n", t, re.S)
    return json.loads(m.group(1))


def nome(n: str, familia: str) -> str:
    s = n.replace("×", "x").replace(",", ".")
    s = re.sub(r"\s*x\s*", "X", s)
    s = re.sub(r"\s+", "", s)
    return s if s[:1].isalpha() else f"{familia}{s}"


def main():
    cat, origem = {}, {}
    for arq, var, fonte, fams in FONTES:
        dados = ler_js(PERF / "js" / "dados" / arq, var)
        for fam, forma in fams.items():
            for g in dados.get(fam, []):
                n = nome(g.get("n") or f"{fam} {g.get('b', '')}", fam)
                if fonte == "Gerdau" and fam == "U":
                    n = f"U{g['d']:g}X{g['m']:g}".replace(",", ".")
                c = lambda k, f=1.0: (g[k] * f) if isinstance(g.get(k), (int, float)) else None  # noqa: E731
                if forma == "Pipe":
                    t = c("tdes") or c("t")
                    p = {"forma": "Pipe", "D": c("D"), "t": t, "A": c("A", 100), "I": c("Ix", 1e4),
                         "S": c("Wx", 1e3), "Z": c("Zx", 1e3), "J": c("It", 1e4)}
                else:
                    p = {"forma": forma, "d": c("d"), "bf": c("bf"), "tw": c("tw"), "tf": c("tf"), "A": c("A", 100),
                         "Ix": c("Ix", 1e4), "Sx": c("Wx", 1e3), "Zx": c("Zx", 1e3), "Iy": c("Iy", 1e4),
                         "Sy": c("Wy", 1e3), "Zy": c("Zy", 1e3), "J": c("It", 1e4), "Cw": c("Cw", 1e6)}
                    if forma == "C":
                        p["x"] = c("x", 10)
                if any(p.get(k) is None for k in (("D", "t", "A", "I") if forma == "Pipe" else
                                                  ("d", "bf", "tw", "tf", "A", "Ix", "Iy"))):
                    continue
                calc = []
                if forma != "Pipe":                        # completa o que faltar pelas dimensões
                    par = secao_parametrica("x", forma, "A36", p["d"], p["bf"], p["tf"], p["tw"])
                    for k, kp in (("Sx", "S33Top"), ("Zx", "Z33"), ("Zy", "Z22"), ("J", "TorsConst"), ("Cw", "Cw")):
                        if not p.get(k):
                            p[k], _ = par[kp], calc.append(k)
                    if not p.get("Sy"):
                        p["Sy"], _ = par["S22Right"], calc.append("Sy")
                    if forma == "C" and not p.get("x"):
                        p["x"], _ = p["Iy"] / par["S22Left"], calc.append("x")
                else:
                    D, t = p["D"], p["t"]
                    for k, v in (("S", 2 * p["I"] / D), ("Z", (D ** 3 - (D - 2 * t) ** 3) / 6), ("J", 2 * p["I"])):
                        if not p.get(k):
                            p[k], _ = v, calc.append(k)
                p["familia"] = f"{fam} ({fonte})"
                if calc:
                    p["calc"] = calc
                if fonte == "Gerdau":
                    n += "-GERDAU"
                if n in cat and origem[n] != fonte:
                    n = f"{n}-{fonte.split()[0].upper()}"
                origem[n] = fonte
                cat[n] = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in p.items()}
    saida = RAIZ / "nucleo" / "dados" / "perfis_aisc.json"
    saida.write_text(json.dumps(cat, ensure_ascii=False, indent=0), encoding="utf-8")
    por = {}
    for v in cat.values():
        por[v["familia"]] = por.get(v["familia"], 0) + 1
    print(f"{len(cat)} perfis → {saida}")
    print(por)


if __name__ == "__main__":
    main()
