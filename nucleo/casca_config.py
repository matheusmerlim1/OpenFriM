"""Modelo de análise (pedido de 27/dez): BARRAS (beam — o de sempre) ou CASCAS (shell), e a configuração das cascas
como o estudo estático com cascas do SOLIDWORKS Simulation (só o comportamento):

- definição de cada casca: formulação Fina (Kirchhoff: sem deformação por cortante) ou Espessa (Mindlin MITC4, a de
  sempre), espessura, superfície de referência (meio / topo / fundo / razão especificada — deslocamento da casca em
  relação aos nós), material e inverter as faces (topo ↔ fundo nos resultados);
- malha: tamanho global do elemento (m.malha_area, o mesmo de antes) e por área/chapa (controle de malha local), e a
  tolerância de união (bonded): nós de casca e de barra a menos dela viram o mesmo nó.

Tudo em m.verificacao (tabela OPENSEES INTERFACE - VERIFICACAO do .$2k, já gravada e lida, e na assinatura da
análise): "AnaliseModelo" ("barras" | "cascas"), "CascaForm", "CascaRef", "CascaRazao", "CascaTol" e "CascaAreas"
({chave: {"t", "form", "ref", "razao", "mat", "malha", "inv"}}; chave = "chapa:<nome>" — as áreas da chapa são
refeitas a cada reconstruir — ou "area:<n>"). Em BARRAS nada disso entra: a análise é a de antes, bit a bit.

O que a casca faz em cada motor: só o solver interno tem o elemento de casca (OpenSees, PyNite e Code_Aster recusam
o modelo com casca); análises 1ª ordem, 2ª ordem (P-Δ das barras; a casca entra com a rigidez elástica) e flambagem
(rigidez geométrica só das barras). Elemento de 1ª ordem (quadrilátero de 4 nós; triângulo = nó repetido): a malha
de 2ª ordem (alta qualidade do SOLIDWORKS) e a malha baseada em curvatura não existem (as áreas são planas)."""
from __future__ import annotations

import json

from .sap.chapas_sap import TOL as TOL_PADRAO

MODELOS = {"barras": "Barras (beam)", "cascas": "Cascas (shell)",
           "inteligente": "Inteligente (barras + ligações em casca)"}      # casca-5: nucleo/casca_inteligente
FORMULACOES = {"espessa": "Espessa (Mindlin, com cortante)", "fina": "Fina (Kirchhoff, sem cortante)"}
REFERENCIAS = {"meio": "Plano médio", "topo": "Face de cima (topo)", "fundo": "Face de baixo (fundo)",
               "razao": "Razão especificada"}
MOTORES_CASCA = ("interno",)
ANALISES_CASCA = ("1a", "2a", "flamb")
FATOR_FINA = 1.0e3            # Fina: rigidez ao cortante × 1 000 (MITC4 não trava: tende à solução de Kirchhoff)
K_MODELO, K_FORM, K_REF, K_RAZAO, K_TOL, K_AREAS = ("AnaliseModelo", "CascaForm", "CascaRef", "CascaRazao",
                                                    "CascaTol", "CascaAreas")
CAMPOS_AREA = ("t", "form", "ref", "razao", "mat", "malha", "inv", "forma")


def _v(m) -> dict:
    v = getattr(m, "verificacao", None)
    if v is None:
        v = m.verificacao = {}
    return v


def modelo(m) -> str:
    """"barras" (padrão) ou "cascas"."""
    x = str(_v(m).get(K_MODELO, "") or "").lower()
    return x if x in MODELOS else "barras"


def em_cascas(m) -> bool:
    """CASCAS ou INTELIGENTE (modelo misto), menos o inteligente "tudo barra" (= Barras, os mesmos números)."""
    md = modelo(m)
    if md == "inteligente":
        from .casca_inteligente import so_barras
        return not so_barras(m)
    return md == "cascas"


def definir_modelo(m, nome: str) -> None:
    if nome not in MODELOS:
        raise ValueError(f"modelo de análise {nome!r}: use {', '.join(MODELOS)}")
    if nome == "barras":
        _v(m).pop(K_MODELO, None)                 # sem a chave = barras: o arquivo fica igual ao de antes
    else:
        _v(m)[K_MODELO] = nome


def _num(x, padrao: float) -> float:
    try:
        return float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return padrao


def geral(m) -> dict:
    """Configuração geral: {"form", "ref", "razao", "tol", "malha"} (malha = tamanho global do elemento, mm)."""
    return dict(_geral_guardado(m))


_GERAIS: dict = {}                    # r53: (valores crus) → configuração geral (efetivo é chamado 2× por área)


def _geral_guardado(m) -> dict:
    """A configuração geral pelos valores crus de que ela depende (os 4 de m.verificacao + m.malha_area) — a mesma
    conta de antes, feita uma vez por combinação de valores. NÃO alterar o dict devolvido (geral() copia)."""
    v = _v(m)
    cru = (v.get(K_FORM, "espessa"), v.get(K_REF, "meio"), v.get(K_RAZAO, 0.5), v.get(K_TOL),
           getattr(m, "malha_area", 0))
    chave = cru + tuple(type(x) for x in cru)          # True == 1 == 1.0 no dict, mas str(True) não vira número
    try:
        return _GERAIS[chave]
    except TypeError:                                  # valor sem hash (lista lida de arquivo): sem guardar
        return _geral_conta(v, cru[4])
    except KeyError:
        if len(_GERAIS) > 64:
            _GERAIS.clear()
        g = _GERAIS[chave] = _geral_conta(v, cru[4])
        return g


def _geral_conta(v: dict, malha_area) -> dict:
    form = str(v.get(K_FORM, "espessa") or "espessa")
    ref = str(v.get(K_REF, "meio") or "meio")
    return {"form": form if form in FORMULACOES else "espessa", "ref": ref if ref in REFERENCIAS else "meio",
            "razao": min(max(_num(v.get(K_RAZAO, 0.5), 0.5), 0.0), 1.0), "tol": max(_num(v.get(K_TOL), TOL_PADRAO),
                                                                                    1e-3),
            "malha": float(malha_area or 500.0)}


def definir_geral(m, form: str | None = None, ref: str | None = None, razao: float | None = None,
                  tol: float | None = None, malha: float | None = None) -> None:
    """Muda o que vier (None = mantém); valida antes de gravar."""
    if form is not None and form not in FORMULACOES:
        raise ValueError(f"formulação {form!r}: use {', '.join(FORMULACOES)}")
    if ref is not None and ref not in REFERENCIAS:
        raise ValueError(f"superfície de referência {ref!r}: use {', '.join(REFERENCIAS)}")
    if razao is not None and not 0.0 <= float(razao) <= 1.0:
        raise ValueError("a razão da superfície de referência vai de 0 (fundo) a 1 (topo)")
    if tol is not None and not float(tol) > 0:
        raise ValueError("a tolerância de união tem de ser maior que zero")
    if malha is not None and not float(malha) > 0:
        raise ValueError("o tamanho do elemento tem de ser maior que zero")
    v = _v(m)
    for k, x in ((K_FORM, form), (K_REF, ref)):
        if x is not None:
            v[k] = x
    for k, x in ((K_RAZAO, razao), (K_TOL, tol)):
        if x is not None:
            v[k] = float(x)
    if malha is not None:
        m.malha_area = float(malha)


def tolerancia(m) -> float:
    """Tolerância de união casca–barra (mm): a de sempre (chapas_sap.TOL) em BARRAS."""
    return _geral_guardado(m)["tol"] if em_cascas(m) else TOL_PADRAO


# ---- por área / chapa ---------------------------------------------------------------------------------------------
def chave_area(m, k: int) -> str:
    a = m.areas.get(k) or {}
    return f"chapa:{a['chapa']}" if a.get("chapa") else f"area:{k}"


def _todas(m) -> dict:
    x = _v(m).get(K_AREAS) or {}
    if isinstance(x, str):
        try:
            x = json.loads(x)
        except ValueError:
            x = {}
    return x if isinstance(x, dict) else {}


def da_area(m, k: int) -> dict:
    """Ajustes próprios da área k (vazios = os gerais / os da seção)."""
    return dict(_todas(m).get(chave_area(m, k)) or {})


def definir_area(m, k: int, **campos) -> None:
    """Ajustes da área (ou da chapa dela): t, form, ref, razao, mat, malha (mm; 0 = o global) e inv. None apaga."""
    errado = set(campos) - set(CAMPOS_AREA)
    if errado:
        raise ValueError(f"campos {sorted(errado)}: use {', '.join(CAMPOS_AREA)}")
    if campos.get("form") not in (None, *FORMULACOES) or campos.get("ref") not in (None, *REFERENCIAS):
        raise ValueError("formulação ou superfície de referência inválida")
    if campos.get("forma") not in (None, "", "quad", "tri", "misto"):
        raise ValueError(f"forma do elemento {campos['forma']!r}: use quad, tri ou misto")
    if campos.get("mat") not in (None, "") and campos["mat"] not in m.materiais:
        raise ValueError(f"material {campos['mat']!r} não existe")
    for c in ("t", "malha"):
        if campos.get(c) is not None and not float(campos[c]) >= 0:
            raise ValueError(f"{c} não pode ser negativo")
    todas = _todas(m)
    d = dict(todas.get(chave_area(m, k)) or {})
    for c, x in campos.items():
        if x is None or x == "" or (c in ("t", "malha") and float(x) == 0):
            d.pop(c, None)
        else:
            d[c] = bool(x) if c == "inv" else (float(x) if c in ("t", "malha", "razao") else x)
    if d:
        todas[chave_area(m, k)] = d
    else:
        todas.pop(chave_area(m, k), None)
    if todas:
        _v(m)[K_AREAS] = todas
    else:
        _v(m).pop(K_AREAS, None)


_POS = {"meio": 0.5, "topo": 1.0, "fundo": 0.0}       # onde ficam os nós, de 0 (fundo) a 1 (topo)


def efetivo(m, k: int) -> dict:
    """Propriedades da área k na análise em CASCAS: {"t", "mat", "form", "ref", "razao", "malha", "inv", "exc"}
    (exc = distância do plano dos nós ao plano médio, ao longo da normal da área, mm). r53: geral guardado pelos
    valores crus e os ajustes da área lidos sem cópia — as mesmas contas (galpão em cascas: 2 chamadas por área)."""
    a = m.areas.get(k) or {}
    s = m.secoes_area.get(a.get("secao")) or {}
    g = _geral_guardado(m)
    d = _todas(m).get(f"chapa:{a['chapa']}" if a.get("chapa") else f"area:{k}") or {}   # = da_area, sem copiar
    t = float(d.get("t") or s.get("espessura") or 0.0)
    ref = d.get("ref", g["ref"])
    razao = float(d.get("razao", g["razao"]))
    pos = _POS.get(ref, razao)
    return {"t": t, "mat": d.get("mat") or s.get("Material", ""), "form": d.get("form", g["form"]), "ref": ref,
            "razao": razao, "malha": float(d.get("malha") or a.get("malha") or 0.0) or g["malha"],
            "inv": bool(d.get("inv", False)), "exc": (0.5 - pos) * t}


def tamanho_area(m, k: int, a: dict, tamanho: float) -> float:
    """Tamanho do elemento da área na malha: o de sempre em BARRAS; em CASCAS o ajuste próprio vence."""
    if not em_cascas(m):
        return float(a.get("malha") or 0.0) or tamanho
    return float(da_area(m, k).get("malha") or 0.0) or float(a.get("malha") or 0.0) or tamanho


def peso_area(m, k: int, s: dict) -> tuple[float, float]:
    """(γ, t) do peso próprio da área: os da seção em BARRAS; com os ajustes em CASCAS."""
    if not em_cascas(m):
        return m.materiais.get(s.get("Material"), {}).get("gama", 0.0), float(s["espessura"])
    a = m.areas.get(k) or {}                          # r53: só "t" e "mat" de efetivo(m, k), as mesmas contas
    se = m.secoes_area.get(a.get("secao")) or {}
    d = _todas(m).get(f"chapa:{a['chapa']}" if a.get("chapa") else f"area:{k}") or {}
    t = float(d.get("t") or se.get("espessura") or 0.0)
    return m.materiais.get(d.get("mat") or se.get("Material", ""), {}).get("gama", 0.0), t


def aplicar(m, mod) -> None:
    """Depois da malha (areas_sap._areas_na_malha): em CASCAS, cada elemento recebe espessura, material, formulação
    e deslocamento da superfície de referência efetivos da sua área. Em BARRAS só o giro normal relativo."""
    if not getattr(mod, "cascas", None):
        return
    if not em_cascas(m):                              # erros-33: a mola do giro normal presa ao chão segurava a
        for c in mod.cascas:                          # estrutura (balanço de tubo −14 % no engaste) — relativa
            if c["tipo"] in ("membrana", "casca"):    # entre os nós do elemento, como na análise em CASCAS
                c["giro"] = True
        return
    cache: dict = {}
    for c in mod.cascas:
        k = c["area"]
        if k not in cache:
            cache[k] = efetivo(m, k)
        e = cache[k]
        mt = m.materiais.get(e["mat"])
        if mt:
            c["E"], c["nu"] = mt["E"], mt["nu"]
        if e["t"] > 0:
            c["t"] = e["t"]
        if e["form"] == "fina" and c["tipo"] in ("placa", "casca"):
            c["fina"] = True
        if abs(e["exc"]) > 1e-9:
            c["exc"] = -e["exc"] if e["inv"] else e["exc"]
        if e["inv"]:
            c["inv"] = True
        if c["tipo"] in ("membrana", "casca"):
            c["giro"] = True                          # giro normal relativo (casca_formulacao._giro_relativo)


# ---- o que a análise em casca faz -----------------------------------------------------------------------------------
def motores(modelo_: str, instalados: dict) -> dict:
    """Motores que o modelo de análise aceita (dos instalados)."""
    if modelo_ not in ("cascas", "inteligente"):
        return dict(instalados)
    return {k: v for k, v in instalados.items() if k in MOTORES_CASCA}


def analises(modelo_: str, todas: dict) -> dict:
    if modelo_ not in ("cascas", "inteligente"):
        return dict(todas)
    return {k: v for k, v in todas.items() if k in ANALISES_CASCA}
