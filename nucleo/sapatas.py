"""Sapatas isoladas sob os apoios (22/dez, "toda estrutura que envolva concreto", com base no SAP2000): como no SAP2000,
a sapata NÃO entra na malha — o nó continua com o apoio que tem (ou, com "molas", apoio elástico pelo coeficiente
de reação kv: nucleo/sapatas_molas, exportado como JOINT SPRINGS) e, depois da análise, cada sapata é verificada
com a reação do apoio em cada combinação (nucleo/sapatas_verif): tensão no solo com excentricidade, base comprimida,
tombamento, escorregamento, rígida/flexível, flexão (CEB-70), punção, ancoragem e arranques.

No modelo: m.sapatas = {junta: dados} (nucleo/sapatas_dados.PADRAO). No .$2k: tabela própria
OPENSEES INTERFACE - SAPATAS (nucleo/sapatas_s2k). Resultados: tabela "Footings - Checks" (Ctrl+T), log, memória."""
from __future__ import annotations

import json
import math

from nucleo import sapatas_dados as D
from nucleo import sapatas_verif as V

TABELA = "OPENSEES INTERFACE - SAPATAS"
PILAR_PADRAO = 400.0
_CACHE: dict = {}


def sapatas(m) -> dict:
    """Sapatas dos nós que ainda são apoio."""
    return {j: s for j, s in sorted(getattr(m, "sapatas", {}).items())
            if j in m.juntas and any(m.restricoes.get(j, ()))}


def definir(m, j: int, dados: dict | None) -> None:
    """Sapata no nó j (que tem de ser apoio); None tira."""
    if not hasattr(m, "sapatas") or m.sapatas is None:
        m.sapatas = {}
    if dados is None:
        m.sapatas.pop(j, None)
        return
    if not any(m.restricoes.get(j, ())):
        raise ValueError(f"o nó {m.nome_junta(j)} não é apoio: fixe o nó antes de pôr a sapata")
    m.sapatas[j] = D.normalizar(dados)


def aplicar_clique(m, sel, par: dict) -> str:
    """Painel de fixação no tipo "sapata": os dados do painel em todos os nós clicados."""
    dados = D.normalizar(par.get("sapata"))
    sem = [j for j in sel if not any(m.restricoes.get(j, ()))]
    if sem:
        raise ValueError(f"Nó(s) sem apoio: {', '.join(m.nome_junta(j) for j in sem)} — fixe antes (Fixação)")
    for j in sel:
        definir(m, j, dados)
    return f"Sapata em {len(sel)} nó(s): {D.texto(dados)}"


def _barra_acima(m, j: int):
    """Barra que chega no nó vindo de cima (o pilar); None se não há."""
    melhor = None
    for f, b in m.barras.items():
        if j in (b["i"], b["j"]):
            o = b["j"] if b["i"] == j else b["i"]
            dz = float(m.juntas[o][2] - m.juntas[j][2])
            if dz > 0 and (melhor is None or dz > melhor[1]):
                melhor = (f, dz)
    return melhor[0] if melhor else None


def concreto(mat: dict | None) -> bool:
    return bool(mat) and ("fck" in mat or "Fc" in mat or str(mat.get("Type", "")).lower() == "concrete")


def fck_material(mat: dict | None) -> float | None:
    """f'ck (MPa) de um material de concreto do modelo (chaves "fck" ou "Fc", N/mm² = MPa); None se não há."""
    for k in ("fck", "Fc"):
        if mat and mat.get(k):
            return float(mat[k])
    return None


def pilar(m, j: int, s: dict) -> tuple[float, float, str]:
    """(a0, b0, origem) em mm: digitados; seção de concreto do pilar; perfil de aço + 100 mm de cada lado (placa de
    base estimada); ou 400 × 400."""
    if s["a0"] > 0 and s["b0"] > 0:
        return s["a0"], s["b0"], "digitado"
    f = _barra_acima(m, j)
    if f is not None:
        sec = m.secoes.get(m.barras[f]["secao"], {}) or {}
        t3, t2 = float(sec.get("t3") or 0.0), float(sec.get("t2") or sec.get("t3") or 0.0)
        if t3 > 0:
            if abs(math.sin(math.radians(m.barras[f].get("ang", 0.0) or 0.0))) > 0.7:
                t3, t2 = t2, t3
            if concreto(m.materiais.get(sec.get("Material"))):
                return t3, t2, f"pilar de concreto {m.barras[f]['secao']}"
            return t3 + 200.0, t2 + 200.0, f"placa de base estimada ({m.barras[f]['secao']} + 100 mm)"
    return PILAR_PADRAO, PILAR_PADRAO, "padrão (sem pilar no nó)"


def fck_pilar(m, j: int) -> float | None:
    f = _barra_acima(m, j)
    if f is None:
        return None
    sec = m.secoes.get(m.barras[f]["secao"], {}) or {}
    return fck_material(m.materiais.get(sec.get("Material")))


def molas(m, j: int) -> tuple[float, float, float] | None:
    """(U3 N/mm, R1 N·mm/rad, R2 N·mm/rad) do apoio elástico da sapata do nó j; None sem molas."""
    s = getattr(m, "sapatas", {}).get(j)
    if not s or not s.get("molas"):
        return None
    kv = s["kv"] * 1e-6                                  # kN/m³ → N/mm³
    A, B = s["A"], s["B"]
    return kv * A * B, kv * A * B ** 3 / 12, kv * B * A ** 3 / 12


def _majorada(m, combo: str) -> bool:
    """Marca "combinação já majorada (ELU)" (a mesma do concreto — nucleo.combos_majoradas): majorada → solo,
    tombamento e escorregamento com a carga ÷ 1,4; de serviço → flexão, punção e ancoragem com a carga × 1,4."""
    from nucleo.combos_majoradas import majorada
    return majorada(m, combo)


def resultados(proj, rodadas: list | None = None) -> list[dict]:
    """Por sapata: a sapata especificada (a digitada ou a do automático), a envoltória das verificações e avisos."""
    m = proj.sap
    sps = sapatas(m)
    if not sps:
        return []
    rods = list(proj.rodadas.values()) if rodadas is None else list(rodadas)
    rods = [r for r in rods if r.analise != "flamb" and r.final.reacoes is not None]
    if not rods:
        return []
    chave = (id(proj), tuple((id(r), r.combo, r.segundos) for r in rods), json.dumps(sps, sort_keys=True))
    if chave in _CACHE:
        return _CACHE[chave]
    reac = [(rod.combo, {r["Joint"]: r for r in proj.reacoes(rod)}) for rod in rods]
    out = []
    for j, s in sps.items():
        s = D.normalizar(s)
        a0, b0, origem = pilar(m, j, s)
        cargas = [(c, [rs[j][k] for k in ("F1", "F2", "F3", "M1", "M2", "M3")], _majorada(m, c))
                  for c, rs in reac if j in rs]
        esp = V.dimensionar(s, a0, b0, cargas)
        res = V.verificar(esp, a0, b0, cargas)
        av = V.avisos(esp, a0, b0)
        fp = fck_pilar(m, j)
        if fp and fp > esp["fck"]:
            av.append(f"f'ck do pilar ({fp:g} MPa) maior que o da sapata ({esp['fck']:g} MPa)")
        out.append({"junta": j, "nome": m.nome_junta(j), "s": esp, "a0": a0, "b0": b0, "origem": origem,
                    "texto": D.texto(esp), "rigida": _rig(esp, a0, b0), **res, "avisos": av})
    _CACHE.clear()
    _CACHE[chave] = out
    return out


def _rig(s, a0, b0) -> bool:
    from nucleo.sapatas_calc import rigida
    return rigida(s, a0, b0)


def _r(v):
    return "–" if v is None else (round(v, 3) if math.isfinite(v) else "∞")


COLUNAS = ["Joint", "Sapata", "Pilar a0 × b0 (mm)", "Rígida", "OutputCase", "σmax (kPa)", "σadm (kPa)",
           "As,nec A (mm²)", "As,ef A (mm²)", "As,nec B (mm²)", "As,ef B (mm²)",
           *[f"Razão {V.NOMES[k]}" for k in V.CHAVES], "Razão", "Governa", "Observação"]


def tabela(proj, rodadas: list | None = None):
    """Tabela "Footings - Checks" (Ctrl+T): uma linha por sapata, envoltória das combinações."""
    lin = []
    for r in resultados(proj, rodadas):
        s, c = r["s"], r["caso"] or {}
        pr = c.get("pr", {})
        asn, aef = c.get("as_nec", {}), c.get("as_ef", {})
        lin.append([r["nome"], r["texto"], f"{r['a0']:.0f} × {r['b0']:.0f}", "sim" if r["rigida"] else "não",
                    r["combo"], _r(pr.get("smax")), s["sigma"], _r(asn.get("a")), _r(aef.get("a")),
                    _r(asn.get("b")), _r(aef.get("b")), *[_r(r["razoes"].get(k)) for k in V.CHAVES],
                    _r(r["razao"]), V.NOMES.get(r["governa"], "–"), "; ".join(r["avisos"]) or "–"])
    return ("Footings - Checks", list(COLUNAS), lin)


def linhas_log(proj, rodadas: list | None = None) -> list[str]:
    out = []
    for r in resultados(proj, rodadas):
        ok = "ATENDE" if r["razao"] <= 1.0 else "NÃO ATENDE"
        rz = f"{r['razao']:.2f}".replace(".", ",")
        out.append(f"Sapata no apoio {r['nome']}: {r['texto']} — razão {rz} "
                   f"({V.NOMES.get(r['governa'], '–')}, {r['combo']}) {ok}"
                   + (f" — atenção: {'; '.join(r['avisos'])}" if r["avisos"] else ""))
    return out


def avisos_modelo(m) -> list[tuple[str, int]]:
    """Avisos do Verificar modelo: sapata em nó que deixou de ser apoio, pilar sem dimensão (usa 400 × 400) e
    molas com A × B automático (as molas usam o A × B digitado)."""
    out = []
    for j, s in sorted(getattr(m, "sapatas", {}).items()):
        if j not in m.juntas or not any(m.restricoes.get(j, ())):
            out.append((f"sapata no nó {m.nome_junta(j)}, que não é apoio: ela não é verificada", j))
            continue
        a0, b0, origem = pilar(m, j, D.normalizar(s))
        if origem.startswith("padrão"):
            out.append((f"sapata do nó {m.nome_junta(j)}: sem pilar no nó e sem a0 × b0 — usado "
                        f"{a0:.0f} × {b0:.0f} mm", j))
        if s.get("molas") and s.get("auto_dim"):
            out.append((f"sapata do nó {m.nome_junta(j)}: molas calculadas com o A × B digitado (o automático só "
                        "sai depois da análise)", j))
    return out


# ---- .$2k: nucleo/sapatas_s2k --------------------------------------------------------------------------------
def linhas_s2k(m, nome_junta) -> list[dict]:
    from nucleo.sapatas_s2k import linhas_s2k as f
    return f(m, nome_junta)


def ler_s2k(linhas: list[dict] | None, junta) -> dict:
    from nucleo.sapatas_s2k import ler_s2k as f
    return f(linhas, junta)
