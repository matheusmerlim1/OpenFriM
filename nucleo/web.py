"""Ponte da versão web (docs/app): o mesmo núcleo do programa, rodando no navegador pelo Pyodide. Recebe e devolve
JSON. Só análise: modelos prontos ou leitura de um .$2k/.s2k, troca de perfil, 1ª e 2ª ordem, flambagem (solver
interno) e verificação pelas normas. Não exporta arquivo nenhum (nem SAP2000, nem SOLIDWORKS): isso é do programa."""
from __future__ import annotations

import copy
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from . import cores_modelo as CM
from . import modelos_prontos as MP
from .arvore_modelo import grupos_membros, texto_membro
from .comparacao import aplicar_combinacoes
from .edicao.constantes import APOIOS
from .memoria_calculo.calculos import resultantes_padrao
from .conversor_sap import ler_sap
from .diagrama import PLANO
from .modelador import catalogo, formula_combinacao, secao_para, validar
from .normas import NORMAS, gerar_combinacoes, parametros_do_modelo
from .projeto import Projeto, Rodada

ANALISES = {"1a": "1ª ordem elástica", "2a": "2ª ordem elástica", "flamb": "Flambagem elástica"}
CORES_PADRAO = ["#d81b60", "#1e88e5", "#43a047", "#fb8c00", "#8e24aa", "#00897b", "#f4511e", "#3949ab", "#7cb342",
                "#6d4c41", "#00acc1", "#5e35b1"]     # as mesmas da árvore do programa (interface/estudo_pm/constantes.py)
LIMITE_NOS = 900                  # matriz cheia no navegador: acima disto a memória e o tempo ficam ruins
_proj: Projeto | None = None


def _limpo(v):
    """numpy → JSON; NaN/inf → None (o JSON.parse do navegador não aceita)."""
    if isinstance(v, dict):
        return {str(k): _limpo(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_limpo(x) for x in v]
    if isinstance(v, np.ndarray):
        return _limpo(v.tolist())
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return float(v) if math.isfinite(v) else None
    return v if v is None or isinstance(v, str) else str(v)


def _br(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def _json(v) -> str:
    return json.dumps(_limpo(v), ensure_ascii=False)


def _atual() -> Projeto:
    if _proj is None:
        raise ValueError("crie ou abra um modelo primeiro")
    return _proj


def _usar(m) -> str:
    global _proj
    erros = validar(m)
    if erros:
        raise ValueError("; ".join(erros[:4]))
    pasta = Path(tempfile.gettempdir())
    _proj = Projeto(pasta / "modelo.$2k", pasta, m)
    return cena()


def inicio() -> str:
    """O que a tela precisa para montar os formulários."""
    return _json({
        "modelos": [{"chave": x.chave, "nome": x.nome, "descricao": x.descricao, "params": [vars(p) for p in x.params]}
                    for x in MP.MODELOS if x.gerar],
        "manual": MP.MANUAL, "perfis": sorted(catalogo()), "analises": ANALISES,
        "normas": {k: {"titulo": n["titulo"], "metodos": n["metodos"], "nota": n["nota"]} for k, n in NORMAS.items()}})


def gerar(chave: str, valores: str) -> str:
    return _usar(MP.gerar(chave, json.loads(valores)))


def abrir(nome: str, dados: bytes) -> str:
    """Lê um .$2k/.s2k escolhido pelo usuário (o arquivo não sai do navegador)."""
    ext = Path(nome).suffix.lower()
    if ext not in (".$2k", ".s2k"):
        raise ValueError("a versão web abre só .$2k e .s2k; .sdb, .sldprt e IGES abrem no programa instalado")
    with tempfile.TemporaryDirectory() as d:
        arq = Path(d) / f"modelo{ext}"
        arq.write_bytes(bytes(dados))
        return _usar(ler_sap(arq))


def cena() -> str:
    """Geometria e cadastro do modelo atual (mm, eixos do SAP2000: Z para cima)."""
    p = _atual()
    m = p.sap
    barras = {}
    for f, b in m.barras.items():
        e1, e2, e3 = m.eixos_sap(f)
        barras[f] = {"i": b["i"], "j": b["j"], "secao": b["secao"], "e1": e1, "e2": e2, "e3": e3,
                     "L": np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]])}
    return _json({"juntas": dict(m.juntas), "barras": barras, "apoios": dict(m.restricoes),
                  "plano": PLANO, "avisos": list(getattr(m, "avisos", []) or []), **_arvore(m, barras),
                  "combos": [{"nome": c, "formula": formula_combinacao(m.combos[c]["casos"]) if c in m.combos else c}
                             for c in p.combos]})


def _apoio(r) -> str:
    """Mesmo nome da árvore do programa: Engaste, Rótula (fixo)… ou 'Restrito: U2 R1'."""
    r = tuple(bool(x) for x in r)
    return next((k for k, v in APOIOS.items() if v == r), None) or \
        "Restrito: " + " ".join(g for g, x in zip(("U1", "U2", "U3", "R1", "R2", "R3"), r) if x)


def _fmt(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",") if abs(v) >= 0.005 else "0"


def _resultante(F) -> str:
    t = [f"Σ{e} = {_fmt(v)}" for e, v in zip(("Fx", "Fy", "Fz"), F) if abs(v) > 1e-6]
    return ("; ".join(t) + " kN") if t else "resultante nula"


def _padroes(m) -> list[dict]:
    out = []
    for k, (p, pad) in enumerate(m.padroes.items()):
        try:
            res = _resultante(resultantes_padrao(m, p))
        except Exception:  # noqa: BLE001 — só texto
            res = ""
        conta = f"{len(pad.nos)} nodal(is), {len(pad.barras)} distribuída(s)" + \
            (f", {len(pad.pontos)} pontual(is)" if pad.pontos else "") + (f", {len(pad.areas)} de área" if pad.areas else "")
        out.append({"nome": p, "tipo": pad.tipo or "–", "peso_proprio": pad.peso_proprio, "nos": len(pad.nos),
                    "barras": len(pad.barras), "pontos": len(pad.pontos), "resultante": res,
                    "cor": CORES_PADRAO[k % len(CORES_PADRAO)], "texto": f"{p}  ({conta})" + (f" — {res}" if res else "")})
    return out


def _arvore(m, barras: dict) -> dict:
    """O que a árvore e as tabelas do programa mostram: membros por perfil (material, comprimento, inserção),
    materiais, fixações, padrões de carga (cor e resultante) e seções; cada barra com a cor da vista do programa."""
    cor = CM.mapa(m)
    for f, b in barras.items():
        b["cor"] = cor.get(CM.grupo_da_barra(m, f), CM.COR_UNICA)
    usadas: dict = {}
    for b in m.barras.values():
        usadas[b["secao"]] = usadas.get(b["secao"], 0) + 1
    return {
        "membros": [{"texto": texto_membro(m, ch, fs), "barras": [str(f) for f in fs]}
                    for ch, fs in grupos_membros(m).items()],
        "materiais": list(m.materiais),
        "materiais_dados": [{"nome": k, "E": v.get("E"), "fy": v.get("Fy"), "fu": v.get("Fu")}
                            for k, v in m.materiais.items()],
        "secoes": [{"nome": s, "material": d.get("Material", ""), "area": d.get("Area"), "barras": usadas[s]}
                   for s, d in m.secoes.items() if s in usadas],
        "fixacoes": [[j, _apoio(r)] for j, r in sorted(m.restricoes.items()) if any(r)],
        "padroes": _padroes(m),
        "modo_cor": {"perfil": "cor por perfil", "material": "cor por material"}.get(CM.modo(m), "cor única"),
        "cores": cor,
    }


def trocar_perfil(barras: str, perfil: str) -> str:
    p = _atual()
    nome = {k.upper(): k for k in catalogo()}.get(perfil.strip().upper())
    if nome is None:
        raise ValueError(f"perfil '{perfil}' não está no catálogo")
    for f in json.loads(barras):
        b = p.sap.barras[int(f)]
        b["secao"] = secao_para(p.sap, nome, p.sap.secoes[b["secao"]].get("Material"))
    p.atualizar()
    return cena()


def _conferir_tamanho(p: Projeto, combo: str):
    n = len(p.malha_geo(combo).nos)
    if n > LIMITE_NOS:
        raise ValueError(f"modelo grande demais para o navegador ({n} nós na malha de cálculo; limite {LIMITE_NOS}). "
                         "Use o programa instalado.")


def _rodar(p: Projeto, combo: str, analise: str) -> Rodada:
    _conferir_tamanho(p, combo)
    rod = p.rodadas.get((combo, analise))
    if rod is None:
        if analise == "2a":                        # acima da carga crítica a 2ª ordem devolve número sem sentido
            try:
                lam = p.rodadas.get((combo, "flamb")) or p.rodar(combo, "flamb", "interno")
            except RuntimeError:                   # nada comprimido
                lam = None
            if lam is not None and lam.final.fator_carga <= 1.0:
                l1 = lam.final.fator_carga
                raise ValueError(f"{combo}: a carga passa da crítica de flambagem elástica (λ1 = {_br(l1)}); a 2ª ordem "
                                 "não tem solução estável. " +
                                 ("A estrutura está solta em alguma direção: engaste as bases ou contravente."
                                  if l1 < 1e-3 else "Aumente os perfis ou trave as barras comprimidas.") +
                                 " O modo 1 da flambagem mostra onde.")
        rod = p.rodar(combo, analise, "interno")
    return rod


def analisar(combo: str, analise: str) -> str:
    if analise not in ANALISES:
        raise ValueError("esta análise só existe no programa instalado, com o OpenSees")
    p = _atual()
    rod = _rodar(p, combo, analise)
    g = p.geometria(combo)
    out = {"combo": combo, "analise": analise, "segundos": rod.segundos, "avisos": rod.avisos,
           "pontos": g["pontos"], "elementos": g["elementos"], "barra": g["barra"]}
    if analise == "flamb":
        from .saida_sap import mastan_para_sap6
        out["modos"] = [{"fator": lam, "desloc": [mastan_para_sap6(v)[:3] for v in d]} for lam, d in rod.modos]
        return _json(out)
    est = {}
    for r in p.esforcos(rod):
        est.setdefault(r["Frame"], []).append([r[k] for k in ("Station", "P", "V2", "V3", "T", "M2", "M3")])
    out.update(desloc=p.deslocamentos_sap(rod)[:, :3], esforcos=est, reacoes=p.reacoes(rod),
               juntas=p.deslocamentos_juntas(rod))
    return _json(out)


def verificar(norma: str, metodo: str, analise: str) -> str:
    """Razão de cada barra. Norma com gerador de combinações (NBR 8800, DNV, API, ASD 89): verifica com as dela, numa
    cópia do modelo; sem gerador (AISC 360): com as combinações do modelo."""
    p = _atual()
    n = NORMAS[norma]
    q = Projeto(p.arquivo, p.pasta_trabalho, copy.deepcopy(p.sap))
    ger = gerar_combinacoes(norma, q.sap.padroes, **parametros_do_modelo(q.sap, norma))
    avisos = list(ger.avisos) if ger.combos else ["Combinações do modelo (esta norma não define as suas)."]
    if ger.combos:
        aplicar_combinacoes(q, ger, marcar=True)
    combos = q.combos_aco()
    if not ger.combos and n["majoradas"](metodo):
        avisos.insert(0, "Este método pede combinações majoradas; as do modelo entram como estão.")
    for c in combos:
        _rodar(q, c, analise)
    r = q.verificar_aisc(analise, motor="interno", norma=norma, metodo=metodo, combos=combos)
    sem = sorted(set(q.sap.barras) - set(r))
    if sem:
        avisos.append(f"{len(sem)} barra(s) sem verificação (forma do perfil não coberta pela norma).")
    return _json({"norma": n["titulo"], "metodo": metodo, "analise": ANALISES[analise], "avisos": avisos,
                  "combos": [{"nome": c, "formula": formula_combinacao(q.sap.combos[c]["casos"])
                              if c in q.sap.combos else c} for c in combos],
                  "barras": {f: {k: v[k] for k in ("secao", "L", "razao", "eq", "combo", "estacao")}
                             for f, v in r.items()}})
