"""Saída da verificação das abraçadeiras (nucleo.abracadeiras): destaque na vista, textos, resumo, tabela (Ctrl+T e
relatório) e a tabela do .$2k com a excentricidade do tubo 2 no feixe. Separado de nucleo/abracadeiras.py (365 linhas,
organização r23); os mesmos objetos continuam importáveis de nucleo.abracadeiras. TIPOS é lido na hora (o
abracadeiras importa este módulo)."""
from __future__ import annotations


def mais_carregada(res: dict) -> tuple[dict, dict]:
    """(a de maior razão, a de maior força de cálculo — escorregamento ou arrancamento) — destaque na vista."""
    lst = res["abracadeiras"]
    return (max(lst, key=lambda x: x["razao"]),
            max(lst, key=lambda x: max(x["Ed"]["Fs1"], x["Ed"]["Fs2"], x["Ed"]["Fp"])))


def texto_abracadeira(x: dict) -> str:
    from nucleo.abracadeiras import TIPOS
    ed = x["Ed"]
    return (f"nó {x['no']} — {TIPOS[x['tipo']]} do tubo {x['papel2']} ({x['feature']}), {x['combo']}: "
            f"Fs1 = {ed['Fs1']:.2f}, Fs2 = {ed['Fs2']:.2f}, Fp = {ed['Fp']:.2f} kN (cálculo, ×γF); Fs,d = "
            f"{x['Rd']['Fs']:.2f} kN; razão {x['razao']:.3f} ({x['governa']})")


def resumo(res: dict) -> str:
    from nucleo.abracadeiras import TIPOS
    lst = res["abracadeiras"]
    p = max(lst, key=lambda x: x["razao"])
    acima = sum(x["razao"] > 1 for x in lst)
    return (f"Abraçadeiras ({res['norma']}, classe {res['classe']}, γF = {res['gama_f']:g}, γM = {res['gama_m']:g}"
            + ("; abraçadeiras que giram: só escorregamento, Fp informativo" if res.get("giro", True) else "; rígidas")
            + f"): {len(lst)} abraçadeira(s); maior razão {p['razao']:.3f} no nó {p['no']} ({TIPOS[p['tipo']]}, "
            f"{p['papel2']}, governa {p['governa']}, {p['combo']}); {acima} acima de 1,0")


def _num_ou_traco(v):
    return "-" if v is None else v


def tabela(res: dict, rotulo=str) -> tuple:
    """(nome, colunas, linhas) para Tabelas (Ctrl+T) e relatório. Abraçadeiras que giram (padrão): forças, Fs,d e Fp
    com Fp,d só como informação; rígidas: com MB e MT. A razão fica sempre na coluna 11."""
    from nucleo.abracadeiras import TIPOS
    giro = res.get("giro", True)
    meio = ["Fs,d (kN)", "Fp,d (kN)", "Fp/Fp,d (info)"] if giro else ["MB (kN·m)", "MT (kN·m)", "Fs,d (kN)"]
    cols = ["Joint", "Abraçadeira", "Feature", "Tubo 2", "Combo", "Fs1 (kN)", "Fs2 (kN)", "Fp (kN)", *meio,
            "Razão", "Governa", "Aviso"]
    lin = []
    for x in sorted(res["abracadeiras"], key=lambda x: -x["razao"]):
        ed, rd = x["Ed"], x["Rd"]
        if giro:
            fp = (x.get("info") or {}).get("Fp", x["razoes"].get("Fp"))
            v = [rd["Fs"], _num_ou_traco(rd.get("Fp")), _num_ou_traco(fp)]
        else:
            v = [ed["MB"], ed["MT"], rd["Fs"]]
        lin.append([rotulo(x["no"]), TIPOS[x["tipo"]], x["feature"], x["papel2"], x["combo"], ed["Fs1"], ed["Fs2"],
                    ed["Fp"], *v, x["razao"], x["governa"], x["aviso"] or "-"])
    return (f"Couplers - {res['norma']} (design values Ed = γF·E)", cols, lin)


TABELA_EXC = "OPENSEES INTERFACE - EXCENTRICIDADE ABRACADEIRA"


def linhas_s2k(m, nome_barra) -> list[dict]:
    """Barras de abraçadeira com o tubo 2 num feixe: vetor (mm) da ponta j ao eixo real do tubo (ligar_tubos)."""
    return [{"Frame": nome_barra(f), "X": float(b["exc_j"][0]), "Y": float(b["exc_j"][1]), "Z": float(b["exc_j"][2])}
            for f, b in sorted(m.barras.items()) if b.get("exc_j")]


def ler_s2k(linhas: list[dict] | None, barra) -> dict:
    out = {}
    for r in linhas or []:
        try:
            out[barra(r["Frame"])] = [float(str(r[k]).replace(",", ".")) for k in ("X", "Y", "Z")]
        except (KeyError, ValueError):
            continue
    return out
