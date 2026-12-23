"""Cabos do pau de carga (estais, cabo de içamento): barras que só trabalham à tração.

A barra marcada (m.barras[f]["cabo"] = True) é rotulada nas pontas (só força axial) e, na análise, o estado de cada
cabo é iterado por fora do motor, como o atrito: roda; cabo comprimido fica FROUXO (rigidez ~0) e roda de novo; cabo
frouxo cujas pontas se afastaram volta a ESTICAR. Para quando nenhum muda. Cabo frouxo sai com esforço zero.
Flambagem e análise inelástica rodam com os estados da 1ª ordem."""
from __future__ import annotations

import copy

import numpy as np

TABELA = "OPENSEES INTERFACE - CABOS"
MAX_ITER = 30
FATOR_FROUXO = 1e-6
# textos do log e do erro (o link-cinta, nucleo/cintas.py, usa a mesma iteração com os seus)
TEXTOS = {"titulo": "Cabos (só tração)", "itens": "cabo(s)", "frouxos": "frouxo(s)", "todos": "todos esticados",
          "sem": "Sem os cabos frouxos", "teriam": "os cabos", "nome": str}


def cabos(m) -> list[int]:
    """Barras marcadas como cabo (lembradas enquanto o modelo está congelado: nucleo/varredura_congelada)."""
    from nucleo.varredura_congelada import lembrar
    return lembrar(m, "cabos", lambda: [f for f, b in m.barras.items() if b.get("cabo")])


def definir(m, f: int, sim: bool = True):
    """Marca/desmarca a barra como cabo; cabo fica rotulado nas pontas (M2, M3)."""
    from nucleo.modelador import definir_rotulas
    b = m.barras[f]
    if sim:
        b["cabo"] = True
        definir_rotulas(m, f, ("M2I", "M3I"), ("M2J", "M3J"))
    else:
        b.pop("cabo", None)
        definir_rotulas(m, f, (), ())


def secao_cabo(m, d: float, E: float | None = None) -> str:
    """Seção redonda maciça Ø d (mm) para o cabo; E (MPa) próprio do cabo cria o material "CABO-E<E>" (aço do modelo
    com o módulo trocado — cabo de aço tem E menor que a barra maciça; o valor é do fabricante)."""
    from nucleo.modelador import garantir_material, material_padrao, secao_parametrica
    mat = material_padrao(m)
    if E:
        nome_mat = f"CABO-E{E:g}"
        if nome_mat not in m.materiais:
            garantir_material(m, mat)
            m.materiais[nome_mat] = {**copy.deepcopy(m.materiais[mat]), "E": float(E)}
        mat = nome_mat
    nome = f"CABO-D{d:g}" + (f"-E{E:g}" if E else "")
    if nome not in m.secoes:
        m.secoes[nome] = secao_parametrica(nome, "Pipe", mat, d, tw=d / 2)
    return nome


def elementos(m, mapa: dict) -> dict[int, list[int]]:
    """Cabo → elementos da malha (1-based)."""
    return {f: list(mapa["barras"][f]["elementos"]) for f in cabos(m) if f in mapa.get("barras", {})}


def _axial(res, els) -> float:
    """Força normal média dos elementos (tração positiva)."""
    E = res.esforcos
    return float(np.mean([(E[e - 1, 6] - E[e - 1, 0]) / 2 for e in els]))


def _alongamento(mod, res, els) -> float:
    """Variação de comprimento da corda do cabo (ponta do 1º elemento à ponta do último)."""
    mod = mod.geometria() if hasattr(mod, "geometria") else mod      # malha leve: a geometria do molde
    i, j = mod.barras[els[0] - 1].ni, mod.barras[els[-1] - 1].nj
    a, b = mod.no(i), mod.no(j)
    d = np.array([b.x - a.x, b.y - a.y, b.z - a.z])
    L = float(np.linalg.norm(d))
    du = res.desloc[j - 1, :3] - res.desloc[i - 1, :3]
    return float(du @ d) / L if L > 0 else 0.0


def _modelo(base, frouxos: dict[int, list[int]]):
    """Cópia da malha com os elementos dos cabos frouxos numa seção quase sem rigidez."""
    if not frouxos:
        return base
    from nucleo.sap.malha_leve import completo
    mod = completo(base).copia()                               # = deepcopy, objeto a objeto (Modelo.copia)
    nova = {}
    for els in frouxos.values():
        for e in els:
            b = mod.barras[e - 1]
            if b.secao not in nova:
                s = copy.deepcopy(mod.secoes[b.secao - 1])
                s.id = len(mod.secoes) + 1
                s.nome += " (cabo frouxo)"
                for k in ("A", "Izz", "Iyy", "J", "Cw"):
                    setattr(s, k, getattr(s, k) * FATOR_FROUXO)
                mod.secoes.append(s)
                nova[b.secao] = s.id
            b.secao = nova[b.secao]
    return mod


def executar_cabos(base, cab: dict[int, list[int]], rodar, analise: str,
                   textos: dict | None = None) -> tuple[list, list[str]]:
    """rodar(modelo, analise) → passos. Devolve (passos, avisos) com os cabos no estado final."""
    tx = {**TEXTOS, **(textos or {})}
    if not cab:
        return rodar(base, analise), []
    an = "1a" if analise in ("1a", "flamb", "inel") else analise
    escala = (base.escala_cargas() if hasattr(base, "escala_cargas")       # malha leve (nucleo.sap.malha_leve)
              else max([abs(c) for no in base.nos for c in no.carga[:3]] + [1.0]))
    tolN, tolL = 1e-9 * escala, 1e-9
    frouxos: set[int] = set()
    for it in range(1, MAX_ITER + 1):
        try:
            passos = rodar(_modelo(base, {f: cab[f] for f in frouxos}), an)
        except Exception as e:  # noqa: BLE001 — sistema singular: mecanismo sem os cabos frouxos
            if frouxos:
                raise ValueError(f"{tx['sem']} ({', '.join(tx['nome'](f) for f in sorted(frouxos))}) a estrutura "
                                 f"vira mecanismo nesta combinação — {tx['teriam']} teriam de trabalhar à compressão. "
                                 f"({e})") from e
            raise
        res = passos[-1]
        novo = set()
        for f, els in cab.items():
            if f in frouxos:
                if _alongamento(base, res, els) <= tolL:
                    novo.add(f)
            elif _axial(res, els) < -tolN:
                novo.add(f)
        if novo == frouxos:
            break
        frouxos = novo
    else:
        it = MAX_ITER
    if an != analise:
        passos = rodar(_modelo(base, {f: cab[f] for f in frouxos}), analise)
    for res in passos:
        if res.esforcos is not None:
            for f in frouxos:
                for e in cab[f]:
                    res.esforcos[e - 1, :] = 0.0
    txt = f"{tx['titulo']}: {len(cab)} {tx['itens']}, {it} iteração(ões)"
    txt += (f" — {tx['frouxos']}: {', '.join(tx['nome'](f) for f in sorted(frouxos))}" if frouxos
            else f" — {tx['todos']}")
    return passos, [txt]


def envolver(executar, cab: dict[int, list[int]], textos: dict | None = None):
    """executar(modelo, combo, analise, motor) → (passos, log, avisos) do Projeto, agora com os cabos iterados."""
    if not cab:
        return executar

    def com_cabos(md, combo, analise, motor):
        saida = {}

        def um(md2, an2):
            p, saida["log"], saida["avisos"] = executar(md2, combo, an2, motor)
            return p
        passos, av = executar_cabos(md, cab, um, analise, textos)
        return passos, saida.get("log", ""), saida.get("avisos", []) + av
    return com_cabos


def linhas_s2k(m, nome_barra) -> list[dict]:
    return [{"Frame": nome_barra(f)} for f in sorted(cabos(m))]


def ler_s2k(linhas: list[dict] | None, barra) -> list[int]:
    out = []
    for r in linhas or []:
        try:
            out.append(barra(r["Frame"]))
        except (KeyError, ValueError):
            continue
    return out
