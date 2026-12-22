"""Pacote de critérios do içamento "DNV-ST-N001 + AISC 360-16 LRFD (completo)": cada verificação roda sozinha ou em
conjunto (como a verificação por várias normas).

| Item | Critério |
| Cargas e fatores | DNV-ST-N001 Seção 16 (DAF Tab. 16-1, SKL 16.2.6, γf = 1,3 de 16.8.2.4) |
| Barras | AISC 360-16 LRFD: E, F, G e H1-1 com B1 (Ap. 8) — nucleo/icamento_barras.py |
| Olhais | DNV-ST-N001 Anexo P: contato, arrancamento, solda do reforço; base pela H1-1 (P.2.10.2) — icamento_olhal.py |
| Soldas | AWS D1.1 (dimensões); AISC 360-16 J2 (filete) e metal-base (penetração total) — icamento_soldas.py |
| γc | 1,00 no corpo das barras; 1,15 até a distância escolhida dos olhais ativos; 1,30 olhais e ligações (Tab. 16-5) |
| Lingas e manilhas | DNV-ST-N001 16.4 e 16.5 — icamento_rigging.py |
| Corrosão | mm por face interna (membros fechados alagáveis), parâmetro |
| Aceitação | UF ≤ 1,00; todas as lingas tracionadas |

As opções ficam no modelo (m.verificacao["IcCriterios"], gravado no .$2k): JSON em base64 — o .$2k não aceita aspas
dentro de um campo. Os dados de cada olhal (CAMPOS_OLHAL) ficam em olhais_geo, pela etiqueta do nó (nome_junta);
"*" vale para os olhais sem dados próprios. Olhal sem dados: a linha sai "sem dados" e a verificação não atende."""
from __future__ import annotations

import base64
import copy
import json
import math
import numbers

from . import icamento as IC
from . import icamento_olhal as OL
from . import lingas as LG

PACOTE = IC.PACOTE
TOPICO = "Içamento — DNV-ST-N001 + AISC 360-16 (completo)"      # tópico da Referência
VERIFICACOES = {"barras": "Barras — AISC 360-16 LRFD (E, F, G, H1-1, B1)",
                "olhais": "Olhais — DNV-ST-N001 Anexo P",
                "soldas": "Soldas — AISC 360-16 J2 / AWS D1.1",
                "lingas": "Lingas e manilhas — DNV-ST-N001 16.4/16.5",
                "tracao": "Lingas sempre tracionadas"}
CAMPOS_OLHAL = [
    ("tpl", "Espessura da chapa principal", "mm", 25.0),
    ("Rpl", "Raio externo da chapa (centro do furo à borda)", "mm", 75.0),
    ("DH", "Diâmetro do furo", "mm", 54.0),
    ("Dpin", "Diâmetro do pino da manilha", "mm", 51.0),
    ("tch", "Espessura de cada chapa de reforço (0 = sem)", "mm", 0.0),
    ("Rch", "Raio das chapas de reforço", "mm", 0.0),
    ("wch", "Perna do filete das chapas de reforço", "mm", 0.0),
    ("h", "Distância do topo do pino à força lateral (h)", "mm", 40.0),
    ("nu", "Ângulo da linga fora do plano do olhal (ν)", "°", 0.0),
    ("beta", "β do contato: 1,0 pino gira; 0,7 vários içamentos; 0,5 único", "", 1.0),
    ("Lb", "Comprimento da chapa na base", "mm", 250.0),
    ("hb", "Altura do centro do furo sobre a base", "mm", 120.0),
    ("solda_base", "Solda da base", "", "penetracao"),
    ("wb", "Perna do filete da base (solda de filete)", "mm", 10.0),
    ("t_apoio", "Espessura do elemento de apoio (0 = a da chapa)", "mm", 0.0),
    ("fy", "Escoamento do aço do olhal (fy)", "MPa", 345.0),
    ("fexx", "Resistência do eletrodo (FEXX)", "MPa", 482.0),
    ("manilha_wll", "WLL da manilha", "t", 0.0),
    ("manilha_mbl", "MBL da manilha (0 = não informada)", "kN", 0.0),
    ("manilha_b", "Largura interna da manilha (0 = não informada)", "mm", 0.0),
    ("linga_mbl", "MBL da linga", "kN", 0.0),
    ("linga_d", "Diâmetro da linga", "mm", 0.0),
    ("linga_D", "Diâmetro de dobra da linga (0 = pino)", "mm", 0.0),
    ("gama_s", "Fator de terminação γs (Tab. 16-3)", "", 1.25),
    ("gama_w", "Fator de desgaste γw (16.4.10)", "", 1.0),
    ("gama_m", "Fator de material γm da linga (16.4.9)", "", 1.5),
]
ESCOLHAS_OLHAL = {"solda_base": ["penetracao", "filete"]}
PADRAO = {"verificacoes": list(VERIFICACOES), "corrosao_mm": 1.0, "corrosao_faces": "internas", "distancia_gc": 500.0,
          "olhais_geo": {}}
FACES = ("internas", "todas", "nenhuma")
CHAVE = "IcCriterios"


def padrao_olhal() -> dict:
    return {k: v for k, _, _, v in CAMPOS_OLHAL}


# ---- opções no modelo -------------------------------------------------------------------------------------------
def _decodificar(v) -> dict:
    if isinstance(v, dict):
        return v
    s = str(v or "").strip()
    if not s:
        return {}
    if not s.startswith("{"):
        try:
            s = base64.b64decode(s.encode("ascii"), validate=True).decode("utf-8")
        except (ValueError, UnicodeError):
            return {}
    try:
        d = json.loads(s)
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def completar(op: dict | None) -> dict:
    """op misturado com PADRAO (verificações desconhecidas saem; ordem de VERIFICACOES)."""
    out = copy.deepcopy(PADRAO)
    out.update({k: copy.deepcopy(v) for k, v in (op or {}).items() if k in PADRAO})
    out["verificacoes"] = [k for k in VERIFICACOES if k in (out.get("verificacoes") or [])]
    out["corrosao_mm"] = max(0.0, float(out["corrosao_mm"]))
    out["distancia_gc"] = max(0.0, float(out["distancia_gc"]))
    if out["corrosao_faces"] not in FACES:
        out["corrosao_faces"] = "internas"
    out["olhais_geo"] = {str(k): dict(v) for k, v in (out.get("olhais_geo") or {}).items() if isinstance(v, dict)}
    return out


def opcoes(m) -> dict:
    """Opções gravadas no modelo (m.verificacao["IcCriterios"]) completadas com PADRAO."""
    return completar(_decodificar((getattr(m, "verificacao", None) or {}).get(CHAVE)))


def definir_opcoes(m, op: dict) -> None:
    """Grava as opções no modelo (JSON em base64: sem aspas nem espaço, o .$2k lê de volta igual)."""
    txt = json.dumps(completar(op), ensure_ascii=False, separators=(",", ":"))
    m.verificacao[CHAVE] = base64.b64encode(txt.encode("utf-8")).decode("ascii")


# ---- critérios --------------------------------------------------------------------------------------------------
def _n(v, casas=2) -> str:
    return f"{float(v):.{casas}f}".replace(".", ",")


def criterios_tabela(op: dict | None = None) -> list[list[str]]:
    op = completar(op)
    c, faces = op["corrosao_mm"], op["corrosao_faces"]
    corr = ("sem desconto de corrosão" if c <= 0 or faces == "nenhuma" else
            f"{_n(c, 1)} mm por face interna dos membros fechados alagáveis (parede dos tubos)" if faces == "internas"
            else f"{_n(c, 1)} mm por face, em todas as faces (tubos, perfis I e U e chapas dos olhais)")
    feitas = ", ".join(VERIFICACOES[k].split(" — ")[0] for k in op["verificacoes"]) or "nenhuma"
    return [
        ["Cargas e fatores", "DNV-ST-N001 Seção 16: peso × contingência, DAF (Tab. 16-1), SKL (16.2.6) e fator de "
                             f"carga LRFD γf = {_n(IC.GAMA_F)} (16.8.2.4)"],
        ["Resistência das barras", "AISC 360-16 LRFD: capítulos E, F, G e H1-1, com amplificação B1 (Apêndice 8)"],
        ["Olhais", "DNV-ST-N001 Anexo P: contato no furo (P.2.7), arrancamento (P.2.8) e solda das chapas de "
                   f"reforço (P.2.9), γm = {_n(OL.GAMA_M)} (5.9.8.4); base pela AISC 360-16 H1-1 (P.2.10.2); "
                   "força lateral ≥ 3 % da força da linga (16.9.3.1)"],
        ["Soldas", "AWS D1.1 (filete mínimo, Tab. 7.7); resistência pela AISC 360-16 J2 (filetes, φ = 0,75, "
                   "0,60·FEXX) e pelo metal-base (penetração total, Tab. J2.5)"],
        ["Fator de consequência γc", "1,00 no corpo das barras; 1,15 até "
                                     f"{_n(op['distancia_gc'] / 1000, 2)} m dos olhais ativos; 1,30 nos olhais e "
                                     "ligações (Tab. 16-5)"],
        ["Lingas e manilhas", "requisitos mínimos da DNV-ST-N001 16.4 (γsf = máx(γh·γc·γr·γw·γm; 2,3·γr·γw), "
                              "γh = γc = 1,30) e 16.5 (WLL; WLL·DAF e MBL/3); ângulo ≥ 45° (16.3.4.2)"],
        ["Corrosão", corr],
        ["Aceitação", "fator de utilização UF ≤ 1,00; todas as lingas sempre tracionadas"],
        ["Verificações executadas", feitas],
    ]


def nota_referencia(op: dict | None = None) -> str:
    """Texto corrido com todos os parâmetros (dica da interface e registro)."""
    linhas = [f"{PACOTE}:"] + [f"- {a}: {b}." for a, b in criterios_tabela(op)]
    return "\n".join(linhas)


# ---- verificação ------------------------------------------------------------------------------------------------
def _daf_skl(m, cfg: dict, W: float) -> tuple[float, float, list[str]]:
    v = m.verificacao
    local = str(v.get("IcLocal") or "Offshore")
    daf = IC.daf_dnv(max(W / 1e3 / IC.G, 3.0), local if local in IC.LOCAIS else "Offshore")
    try:
        gravado = float(v["IcDAF"])
        out = gravado, float(v["IcSKL"]), []
    except (KeyError, TypeError, ValueError):
        out = None
    if out is not None:
        try:
            t = float(v["IcPeso"]) / 1e3 / IC.G          # peso com que o modelo de içamento foi montado
        except (KeyError, TypeError, ValueError):
            t = W / 1e3 / IC.G
        certo = IC.daf_dnv(max(t, 3.0), local if local in IC.LOCAIS else "Offshore")
        if abs(gravado - certo) > 0.005:     # modelo gerado antes de 22/dez (1,15/1,30 fixos até 100 t)
            out[2].append(f"DAF gravado no modelo de içamento ({_n(gravado, 2)}) difere da Tab. 16-1 para "
                          f"{_n(t, 2)} t {local} ({_n(certo, 2)}) — gere o modelo de içamento de novo")
        return out
    skl = 1.0
    if str(cfg["norma"]).startswith("DNV"):
        skl = max(1.0, cfg["ponto"] / 1.30 / daf)
    return daf, skl, [f"Modelo de içamento sem DAF/SKL gravados: DAF {_n(daf, 2)} (Tab. 16-1, {local}) e SKL "
                      f"{_n(skl, 2)} adotados"]


def _uf(x) -> float:
    return math.inf if x is None else float(x)


def _olhal_geo(op: dict, nome: str) -> dict | None:
    geo = op["olhais_geo"]
    g = geo.get(nome) or geo.get("*")
    return None if g is None else {**padrao_olhal(), **g}


def _entrada(chave: str, colunas: list, linhas: list, nota: str) -> dict:
    """UF máximo só das linhas com número; linhas com "sem dados" vão para sem_dados (não atende em silêncio, mas
    também não aparece como ∞ / NÃO ATENDE — 21/dez)."""
    from .icamento_tabelas import SEM
    rz = max((float(x[-1]) for x in linhas if isinstance(x[-1], numbers.Real)), default=0.0)
    sem = [str(x[0]) for x in linhas if any(c == SEM for c in x)]
    return {"titulo": VERIFICACOES[chave], "colunas": colunas, "linhas": linhas, "razao_max": rz,
            "atende": rz <= 1.0 and not sem, "sem_dados": sem, "nota": nota}


def situacao(v: dict) -> str:
    """ATENDE / NÃO ATENDE / SEM DADOS de uma verificação (ou do resultado geral, com "sem_dados")."""
    if float(v.get("razao_max", 0.0)) > 1.0:
        return "NÃO ATENDE"
    return "SEM DADOS" if v.get("sem_dados") else ("ATENDE" if v.get("atende") else "NÃO ATENDE")


def verificar(proj, op: dict | None = None, motor: str = "interno", analise: str = "1a", progresso=None) -> dict:
    """Roda só op["verificacoes"] (qualquer subconjunto). Resultado: {"verificacoes": {chave: {titulo, colunas,
    linhas, razao_max, atende, nota}}, "criterios", "avisos", "razao_max", "atende"} + as chaves do resultado de
    icamento.verificar (barras no formato de Projeto.verificar_aisc, lingas, W, residuo, fatores, olhal)."""
    from . import icamento_barras as BR
    from . import icamento_tabelas as TB
    m = proj.sap
    op = completar(opcoes(m) if op is None else op)
    cfg = IC.config(m)
    if cfg is None:
        raise ValueError("este não é um modelo de içamento — gere-o em Análise › Içamento")
    lingas, W, resid = IC.forcas_lingas(proj, cfg, analise, motor)
    daf, skl, avisos = _daf_skl(m, cfg, W)
    k_base = IC.GAMA_F * daf * skl
    dados = []
    for x in lingas:
        nome = m.nome_junta(x["olhal"])
        g = LG.completar_olhal(m, x["linga"], _olhal_geo(op, nome))   # MBL/Ø do elemento linga se o olhal não traz
        if g is not None:
            g = OL.espessuras(g, op["corrosao_mm"], op["corrosao_faces"])
        FSD = x["F"] * daf * skl
        ol = OL.verificar(FSD, x["angulo"], g, IC.GAMA_F) if g is not None and FSD > 0 else None
        dados.append({"x": x, "nome": nome, "linga": m.nome_barra(x["linga"]), "g": g, "FSD": FSD, "ol": ol})
    ver, barras = {}, {}
    sel = op["verificacoes"]
    for i, chave in enumerate(sel):
        if progresso:
            progresso(i, len(sel), VERIFICACOES[chave])
        if chave == "barras":
            ver[chave], barras = BR.verificar(proj, cfg, op, k_base, analise, motor)
        else:
            ver[chave] = _entrada(chave, *getattr(TB, chave)(dados, daf, skl))
    for v in ver.values():                       # números simples (numpy → float), para tabela, JSON e relatório
        v["linhas"] = [[float(c) if isinstance(c, numbers.Real) and not isinstance(c, bool) else c for c in x]
                       for x in v["linhas"]]
        v["razao_max"] = float(v["razao_max"])
        v["atende"] = bool(v["atende"])
    if progresso:
        progresso(len(sel), len(sel), "fim")
    if W and resid > 0.01 * W:
        avisos.append(f"Estabilização com {_n(resid / 1e3, 2)} kN ({_n(100 * resid / W, 1)} % do peso): o gancho não "
                      "está sobre o CG — gere o modelo de novo depois de mudar cargas ou olhais")
    if any(x["angulo"] < 45 for x in lingas):
        avisos.append("DNV-ST-N001 16.3.4.2: linga a menos de 45° da horizontal — o SKL simplificado de 16.2.6 não "
                      "vale; considere as componentes horizontais no objeto e no gancho")
    if any(x["F"] <= 0 for x in lingas):
        avisos.append("Linga comprimida: o arranjo não funciona (gancho baixo demais ou olhais mal posicionados)")
    sem = [d["nome"] for d in dados if d["g"] is None and ({"olhais", "soldas", "lingas"} & set(sel))]
    if sem:
        avisos.append(f"Olhal(is) sem dados de geometria/acessórios: {', '.join(sem)}")
    rz = max((v["razao_max"] for v in ver.values()), default=0.0)
    texto = (f"{PACOTE}: γf {_n(IC.GAMA_F, 2)} × DAF {_n(daf, 2)} × SKL {_n(skl, 2)} = {_n(k_base, 3)}; "
             f"γc 1,00 / 1,15 (até {_n(op['distancia_gc'], 0)} mm do olhal) / 1,30 (olhais e ligações)")
    return {"verificacoes": ver, "criterios": criterios_tabela(op), "avisos": avisos, "razao_max": rz,
            "atende": all(v["atende"] for v in ver.values()), "opcoes": op,
            "sem_dados": sorted({x for v in ver.values() for x in v.get("sem_dados", ())}),
            "daf": daf, "skl": skl, "k": k_base,
            "barras": barras, "lingas": lingas, "W": W, "residuo": resid, "fatores": texto,
            "olhal": sorted(cfg["olhais"])}
