"""Variáveis de projeto da Análise otimizada (pedido de 22/dez): o que o modelo deixa variar sem redesenhar.

- Treliça/Torre (features de nucleo/trelica3d, tipos "linha" e "torre"): o perfil de cada função (banzos, montantes,
  diagonais, travamento em planta — na torre: pilares, horizontais, diagonais do contraventamento, planta) e as cotas
  paramétricas — altura da seção h (a do fim acompanha na mesma proporção), largura b (3+ banzos) e o comprimento do
  painel na treliça; altura total e painel na torre. Aplicar = trelica3d.editar (refaz as barras; cargas, apoios e o
  que está preso vão junto — trelica_cargas / trelica_acompanhar).
- Membro estrutural com grupos (nucleo/esboco_modelo/membro_grupos): o perfil do membro.
- As demais barras: uma variável por seção em uso (todas as barras dessa seção trocam de perfil, no mesmo material).
- Esboço (29/dez, nucleo/otimizacao/esboco_var): largura/profundidade/altura de cada esboço com membros e as cotas
  de comando que tocam membros — refazem o modelo pelo esboço (nós, barras, cargas e apoios vão junto). Entram
  primeiro na lista e são aplicadas antes das outras (a geometria antes dos perfis).

descobrir(m) → [variável]; aplicar(m, variaveis, valores) muda o modelo dado (use numa CÓPIA: copiar(m));
massa(m) → kg (γ do material × área × comprimento). Sem Qt."""
from __future__ import annotations

import copy

import numpy as np

from nucleo import trelica3d as T3
from nucleo import trelica_perfis as TP
from nucleo.esboco import esboco_do_modelo

G = 9.80665
GAMA_ACO = 7.69729e-5                   # N/mm³ (aço sem γ no material)
PAPEIS = {"linha": {"banzo": "banzos", "montante": "montantes", "diagonal": "diagonais",
                    "planta": "travamento em planta"},
          "torre": {"banzo": "pilares", "montante": "horizontais", "diagonal": "diagonais do contraventamento",
                    "planta": "contraventamento em planta"}}
COTAS = {"linha": (("h0", "altura da seção (h)"), ("b0", "largura da seção (b)"),
                   ("painel", "comprimento do painel")),
         "torre": (("altura", "altura da torre"), ("painel", "altura do painel (entre níveis)"))}


def copiar(m):
    """Cópia independente do modelo (a otimização nunca mexe no do usuário)."""
    return copy.deepcopy(m)


def _papeis(t: dict) -> list[str]:
    n = int(t.get("tubos", 3) or 0)
    planta = str(t.get("planta", "nenhum")) != "nenhum"
    if t["tipo"] == "torre":
        return ["banzo", "montante", "diagonal"] + (["planta"] if planta else [])
    if n < 2:
        return ["banzo"]
    return ["banzo", "montante", "diagonal"] + (["planta"] if n >= 4 and planta else [])


def _cotas(t: dict) -> list[tuple[str, str]]:
    n = int(t.get("tubos", 3) or 0)
    out = []
    for k, rot in COTAS.get(t["tipo"], ()):
        if t["tipo"] == "linha" and ((k == "h0" and n < 2) or (k == "b0" and n < 3)):
            continue
        if float(t.get(k, 0) or 0) > 0:
            out.append((k, rot))
    return out


def _perfil_da_secao(m, sec: str) -> str:
    s = m.secoes.get(sec) or {}
    return str(s.get("Perfil") or sec)


def _area(m, sec: str) -> float:
    return float((m.secoes.get(sec) or {}).get("Area", 0) or 0)


def descobrir(m) -> list[dict]:
    """[{"chave", "tipo": "perfil"|"cota", "rotulo", "grupo", "atual", "unidade", "alvo", "barras"}] na ordem:
    treliças/torres, membros, seções soltas."""
    from nucleo.otimizacao.esboco_var import descobrir as do_esboco
    out, usadas = do_esboco(m), set()
    for t in T3.lista(esboco_do_modelo(m)):
        if t.get("tipo") not in PAPEIS:
            continue
        fs = [f for f in t.get("barras", []) if f in m.barras]
        usadas |= set(fs)
        for k, rot in _cotas(t):
            out.append({"chave": f"trelica:{t['nome']}:{k}", "tipo": "cota", "rotulo": f"{t['nome']} — {rot}",
                        "grupo": t["nome"], "atual": float(t[k]), "unidade": "mm", "alvo": ("trelica", t["nome"], k),
                        "barras": fs})
        for papel in _papeis(t):
            k = f"p_{papel}"
            out.append({"chave": f"trelica:{t['nome']}:{k}", "tipo": "perfil",
                        "rotulo": f"{t['nome']} — {PAPEIS[t['tipo']][papel]}", "grupo": t["nome"],
                        "atual": str(t.get(k) or ""), "unidade": "", "alvo": ("trelica", t["nome"], k),
                        "barras": fs})
    try:
        from nucleo.esboco_modelo.membro_grupos import arvore
        membros = arvore(m)
    except (KeyError, ValueError, IndexError):
        membros = []
    for mb in membros:
        fs = sorted(set(mb["barras"]) - usadas)
        if not fs:
            continue
        usadas |= set(fs)
        sec = m.barras[fs[0]]["secao"]
        out.append({"chave": f"membro:{mb['nome']}", "tipo": "perfil", "rotulo": f"{mb['nome']} ({len(fs)} barras)",
                    "grupo": "Membros", "atual": _perfil_da_secao(m, sec), "unidade": "", "area": _area(m, sec),
                    "alvo": ("membro", mb["nome"]), "barras": fs})
    por_secao: dict = {}
    for f, b in m.barras.items():
        if f not in usadas and b.get("secao") in m.secoes and not b.get("cabo") and not b.get("linga"):
            por_secao.setdefault(b["secao"], []).append(f)
    for sec in sorted(por_secao):
        fs = por_secao[sec]
        out.append({"chave": f"secao:{sec}", "tipo": "perfil", "rotulo": f"Seção {sec} ({len(fs)} barra"
                    f"{'s' if len(fs) != 1 else ''})", "grupo": "Seções", "atual": _perfil_da_secao(m, sec),
                    "unidade": "", "alvo": ("secao", sec), "barras": fs, "area": _area(m, sec)})
    return out


# ---- aplicar --------------------------------------------------------------------------------------------------------
def _trocar_perfil(m, barras, novo: str) -> str | None:
    """Troca o perfil das barras pelo `novo` no material de cada uma; devolve a 1ª seção nova."""
    primeira = None
    cache: dict = {}
    for f in barras:
        if f not in m.barras:
            continue
        mat = (m.secoes.get(m.barras[f]["secao"]) or {}).get("Material")
        if mat not in cache:
            cache[mat] = TP.secao(m, novo, mat)
        m.barras[f]["secao"] = cache[mat]
        primeira = primeira or cache[mat]
    return primeira


def _linhas_do_esboco(m, velhos: set, novo: str, so_membro: str | None = None):
    """Linhas do esboço com o perfil antigo passam a ter o novo (o modelo continua coerente ao editar depois)."""
    e = esboco_do_modelo(m)
    for ln in e.get("linhas", []):
        if so_membro is not None and ln.get("membro") != so_membro:
            continue
        if so_membro is None and ln.get("membro"):
            continue
        if ln.get("perfil") in velhos:
            ln["perfil"] = novo


def aplicar(m, variaveis: list[dict], valores: dict, forcar: bool = False) -> list[str]:
    """Põe os `valores` ({chave: valor}) das variáveis no modelo `m` (mude uma cópia). Devolve avisos.
    Valor igual ao "atual" da variável não mexe em nada; forcar=True (Aplicar ao modelo, que pode vir depois de
    outra variante aplicada) compara com o valor que o modelo tem agora."""
    avisos = []
    por_chave = {v["chave"]: v for v in variaveis}
    trel: dict = {}
    esb = [k for k in valores if (por_chave.get(k) or {}).get("alvo", ("",))[0].startswith("esboco")]
    for ch in esb + [k for k in valores if k not in esb]:          # a geometria do esboço antes dos perfis
        val, v = valores[ch], por_chave.get(ch)
        if v is None or val is None or (val == v["atual"] and not forcar):
            continue
        alvo = v["alvo"]
        if alvo[0].startswith("esboco"):
            from nucleo.otimizacao import esboco_var as EV
            atual = EV.valor_no_modelo(m, v)
            if atual is not None and abs(atual - float(val)) <= 1e-6:
                continue
            try:
                avisos += EV.aplicar(m, v, val)
            except ValueError as e:
                avisos.append(f"{v['rotulo']}: {e}")
                if not forcar:
                    raise
        elif alvo[0] == "trelica":
            t = next((x for x in T3.lista(esboco_do_modelo(m)) if x["nome"] == alvo[1]), None)
            if not forcar or t is None or t.get(alvo[2]) != val:
                trel.setdefault(alvo[1], {})[alvo[2]] = val
        elif alvo[0] == "membro":
            from nucleo.esboco_modelo.membro_grupos import do_membro
            reg = do_membro(esboco_do_modelo(m), alvo[1])
            velhas = {m.barras[f]["secao"] for f in v["barras"] if f in m.barras}
            nova = _trocar_perfil(m, v["barras"], str(val))
            if reg is not None and nova:
                reg["secao"] = nova
            _linhas_do_esboco(m, velhas | {v["atual"]}, nova or str(val), so_membro=alvo[1])
        else:
            nova = _trocar_perfil(m, v["barras"], str(val))
            _linhas_do_esboco(m, {alvo[1], v["atual"]}, nova or str(val))
    for nome, par in trel.items():
        t = next((x for x in T3.lista(esboco_do_modelo(m)) if x["nome"] == nome), None)
        if t is None:
            avisos.append(f"{nome}: a feature não existe mais")
            continue
        if "h0" in par and float(t.get("h1", 0) or 0) > 0 and float(t.get("h0", 0) or 0) > 0:
            par["h1"] = float(t["h1"]) * float(par["h0"]) / float(t["h0"])     # afunilada: o fim acompanha
        if "b0" in par and float(t.get("b1", 0) or 0) > 0 and float(t.get("b0", 0) or 0) > 0:
            par["b1"] = float(t["b1"]) * float(par["b0"]) / float(t["b0"])
        try:
            T3.editar(m, nome, **par)
        except ValueError as e:
            avisos.append(f"{nome}: {e}")
    return avisos


# ---- resultados do modelo -------------------------------------------------------------------------------------------
def massa(m) -> float:
    """Massa das barras (kg): Σ γ·A·L / g, γ do material de cada seção (aço sem γ: 7 849 kg/m³)."""
    tot = 0.0
    for b in m.barras.values():
        s = m.secoes.get(b.get("secao")) or {}
        gama = float((m.materiais.get(s.get("Material")) or {}).get("gama", 0.0) or 0.0) or GAMA_ACO
        L = float(np.linalg.norm(np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)))
        tot += gama * float(s.get("Area", 0.0) or 0.0) * L
    return tot / G


def massa_linear(m, perfil: str) -> float:
    """kg/m do perfil (catálogo, paramétrico ou seção do modelo); 0 se não acha."""
    try:
        s = TP.secao_dict(m, perfil)
    except (ValueError, KeyError):
        return 0.0
    return TP.massa_linear(s)
