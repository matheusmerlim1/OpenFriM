"""Andaime envolvendo um objeto (pedido de 17/dez): torre de tubo e abraçadeira em volta de um objeto central (pilar,
coluna, tubo vertical ou inclinado) — n montantes num polígono regular em volta do eixo do objeto, anéis de tubos
(um tubo por face, com as pontas sobrando além do canto, como na obra) a cada passo ao longo do eixo e diagonais em
cada face (zigue-zague, X ou no mesmo sentido — diagonal contínua em espiral).

O eixo do objeto vem de uma linha do esboço (início = pé) ou do centro + direção dados (ex.: de uma barra/coluna ou de
um nó escolhidos na vista); pode ser inclinado: os montantes ficam paralelos ao eixo e os anéis no plano perpendicular
a ele. O raio de atuação (eixo → montante) é dado direto ou calculado pela folga entre o objeto e os tubos
(raio_por_folga).

Segmentos (a, b, papel) no eixo, com os papéis do andaime ("montante", "longarina" = tubo do anel, "diagonal"): a
feature (nucleo.trelica3d, tipo "envolve") gera as barras, os tubos afastados e as abraçadeiras pelo mesmo mecanismo
do andaime (nucleo.andaime_exc.ligar: montante–anel ortogonal, montante–diagonal giratória). Afastados
(deslocamentos): montante no lugar; tubo do anel para dentro, ao lado do montante, e as faces vizinhas uma em cima
da outra (alternando a cota, para os tubos que se cruzam no canto não se atravessarem); diagonal para fora da face."""
from __future__ import annotations

import math

import numpy as np

TIPO = "envolve"
NOMES = {TIPO: "Envolvente"}
CONTINUOS = {TIPO: {"montante"}}
DIAGONAIS = {"zigue": "Zigue-zague (alterna por nível)", "espiral": "Mesmo sentido (diagonal contínua em espiral)",
             "x": "X (duas por face)", "nenhum": "Sem diagonais"}
MODOS_RAIO = {"raio": "Raio de atuação (eixo → montante)", "folga": "Folga entre o objeto e os tubos"}
# parâmetros próprios guardados na feature (e no .$2k): centro e direção do eixo quando não há linha do esboço
PADRAO = dict(montantes=4, env_raio=1000.0, env_modo="raio", env_obj_d=600.0, env_folga=150.0, env_prolong=300.0,
              env_giro=45.0, env_base=0.0, env_cx=0.0, env_cy=0.0, env_cz=0.0, env_ux=0.0, env_uy=0.0, env_uz=1.0)
NUM = ("montantes", "env_raio", "env_obj_d", "env_folga", "env_prolong", "env_giro", "env_base",
       "env_cx", "env_cy", "env_cz", "env_ux", "env_uy", "env_uz")
TXT = ("env_modo",)


def unitario(u) -> np.ndarray:
    """Direção do eixo normalizada (erro se nula)."""
    u = np.asarray(u, float)
    n = float(np.linalg.norm(u))
    if n < 1e-9:
        raise ValueError("a direção do eixo do objeto é nula")
    return u / n


def base_plano(u, giro: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Dois vetores unitários do plano perpendicular ao eixo u: e1 = X global projetado (Y se o eixo for ~X), girado
    de `giro` graus em volta do eixo; e2 = u × e1."""
    u = unitario(u)
    ref = np.array([1.0, 0, 0]) if abs(u[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = ref - (ref @ u) * u
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(u, e1)
    g = math.radians(giro)
    return math.cos(g) * e1 + math.sin(g) * e2, -math.sin(g) * e1 + math.cos(g) * e2


def raio_por_folga(obj_d: float, folga: float, n: int, d_tubo: float = 48.3, afastados: bool = True) -> float:
    """Raio de atuação (eixo → eixo do montante) para que o tubo do anel fique a `folga` da face do objeto (Ø obj_d):
    o anel passa no apótema R·cos(π/n), recuado para dentro mais um Ø (tubo afastado, ao lado do montante)."""
    n = int(n)
    if n < 3:
        raise ValueError("a torre precisa de pelo menos 3 montantes")
    if obj_d < 0 or folga < 0:
        raise ValueError("diâmetro do objeto e folga não podem ser negativos")
    dentro = d_tubo / 2 + (d_tubo if afastados else 0.0)
    return (obj_d / 2 + folga + dentro) / math.cos(math.pi / n)


def folga_real(raio: float, obj_d: float, n: int, d_tubo: float = 48.3, afastados: bool = True) -> float:
    """Folga entre a face do objeto e o tubo do anel mais perto dele, para um raio de atuação dado (negativa: o
    andaime bate no objeto)."""
    dentro = d_tubo / 2 + (d_tubo if afastados else 0.0)
    return raio * math.cos(math.pi / int(n)) - dentro - obj_d / 2


def torre(centro, eixo, raio: float, n: int, altura: float, passo: float = 1500.0, diagonais: str = "zigue",
          prolong: float = 300.0, giro: float = 45.0, base: bool = True, inicio: float = 0.0) -> list:
    """Segmentos (a, b, papel) da torre envolvente: `n` montantes a `raio` do eixo (centro, direção eixo), do ponto
    `inicio` (mm ao longo do eixo, a partir do centro) até inicio + altura, em níveis de no máximo `passo`; em cada
    nível (e no pé, se base) um anel de n tubos com as pontas `prolong` além dos cantos; diagonais por face."""
    n = int(n)
    if n < 3:
        raise ValueError("a torre precisa de pelo menos 3 montantes")
    if raio <= 0 or altura <= 0 or passo <= 0:
        raise ValueError("raio, altura e passo têm de ser maiores que zero")
    if prolong < 0:
        raise ValueError("o prolongamento das pontas não pode ser negativo")
    if diagonais not in DIAGONAIS:
        raise ValueError(f"diagonais '{diagonais}' desconhecidas")
    c, u = np.asarray(centro, float), unitario(eixo)
    e1, e2 = base_plano(u, giro)
    nk = max(1, math.ceil(altura / passo - 1e-9))
    ang = [2 * math.pi * i / n for i in range(n)]

    def V(i, k):
        i %= n
        return c + u * (inicio + altura * k / nk) + raio * (math.cos(ang[i]) * e1 + math.sin(ang[i]) * e2)
    segs = [(V(i, k), V(i, k + 1), "montante") for i in range(n) for k in range(nk)]
    for k in range(0 if base else 1, nk + 1):
        for i in range(n):
            a, b = V(i, k), V(i + 1, k)
            d = (b - a) / np.linalg.norm(b - a)
            segs.append((a - d * prolong, b + d * prolong, "longarina"))
    if diagonais != "nenhum":
        for i in range(n):
            for k in range(nk):
                sobe = (V(i, k), V(i + 1, k + 1), "diagonal")
                desce = (V(i + 1, k), V(i, k + 1), "diagonal")
                if diagonais == "x":
                    segs += [sobe, desce]
                elif diagonais == "espiral" or (i + k) % 2 == 0:
                    segs.append(sobe)
                else:
                    segs.append(desce)
    return segs


def resumo(segs: list) -> dict:
    """{papel: quantidade de tubos} — para o texto da prévia e os testes."""
    out: dict = {}
    for _, _, p in segs:
        out[p] = out.get(p, 0) + 1
    return out


def eixo_da_feature(t: dict, linha: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(centro, direção) do eixo do objeto: a linha do esboço (início = pé) se houver, senão o centro e a direção
    guardados na feature."""
    if linha is not None:
        a, b = np.asarray(linha["a"], float), np.asarray(linha["b"], float)
        if np.linalg.norm(b - a) < 1.0:
            raise ValueError("a linha do eixo do objeto tem comprimento zero")
        return a, unitario(b - a)
    return (np.array([t.get("env_cx", 0.0), t.get("env_cy", 0.0), t.get("env_cz", 0.0)], float),
            unitario([t.get("env_ux", 0.0), t.get("env_uy", 0.0), t.get("env_uz", 1.0)]))


def raio_da_feature(t: dict) -> float:
    """Raio de atuação da feature: o dado (modo "raio") ou o da folga até o objeto (modo "folga")."""
    n = int(t.get("montantes", PADRAO["montantes"]))
    if t.get("env_modo", "raio") == "folga":
        return raio_por_folga(float(t.get("env_obj_d", 0.0)), float(t.get("env_folga", 0.0)), n,
                              float(t.get("diametro", 48.3)), bool(t.get("afastados", True)))
    return float(t.get("env_raio", PADRAO["env_raio"]))


def segmentos(t: dict, linha: dict | None = None) -> list:
    """Segmentos da feature "envolve" (nucleo.trelica3d.segmentos chama aqui)."""
    c, u = eixo_da_feature(t, linha)
    return torre(c, u, raio_da_feature(t), int(t.get("montantes", 4)), float(t["altura"]), float(t["nivel"]),
                 str(t.get("diagonais", "zigue")), float(t.get("env_prolong", 300.0)), float(t.get("env_giro", 45.0)),
                 bool(t.get("base", True)), float(t.get("env_base", 0.0)))


def _eixo_dos_montantes(lst) -> np.ndarray:
    for a, b, p in lst:
        if p == "montante":
            return unitario(np.asarray(b, float) - np.asarray(a, float))
    return np.array([0.0, 0, 1])


def deslocamentos(tubos: dict, d_ref: float, diametro) -> dict:
    """{chave: vetor (mm)} — tubos afastados da torre envolvente. tubos = {chave: (a, b, papel)} no eixo; d_ref = Ø
    do montante; diametro(chave) = Ø do tubo. Montante no lugar; tubo do anel para dentro (ao lado do montante) e,
    em volta do anel, as faces alternando a cota (0, +e; com nº ímpar de faces a última sobe 2e) — no canto um tubo
    passa em cima do outro (no anel do topo, embaixo); diagonal para fora da face. e = (Ø montante + Ø tubo)/2."""
    lst = list(tubos.values())
    u = _eixo_dos_montantes(lst)
    c = np.mean([np.asarray(q, float) for a, b, _ in lst for q in (a, b)], axis=0) if lst else np.zeros(3)
    e1, e2 = base_plano(u)
    aneis: dict = {}                                  # nível (cota no eixo) → [(ângulo da face, chave)]
    for k, (a, b, p) in tubos.items():
        if p == "longarina":
            m = (np.asarray(a, float) + np.asarray(b, float)) / 2
            r = m - c
            aneis.setdefault(round(float(r @ u)), []).append((math.atan2(float(r @ e2), float(r @ e1)), k))
    nivel_face, topo = {}, max(aneis, default=0)
    for z, faces in aneis.items():
        faces.sort()
        nf, sinal = len(faces), -1 if (z == topo and len(aneis) > 1) else 1     # no topo desce: o montante acaba ali
        for i, (_, k) in enumerate(faces):
            nivel_face[k] = sinal * (2 if (nf % 2 and i == nf - 1 and nf > 1) else i % 2)
    out = {}
    for k, (a, b, p) in tubos.items():
        a, b = np.asarray(a, float), np.asarray(b, float)
        e = (d_ref + float(diametro(k))) / 2
        w = np.cross(u, (b - a) / np.linalg.norm(b - a))
        if p not in ("longarina", "diagonal") or np.linalg.norm(w) < 1e-6:
            out[k] = np.zeros(3)
            continue
        w /= np.linalg.norm(w)
        dentro = 1.0 if float((c - (a + b) / 2) @ w) >= -1e-6 else -1.0
        out[k] = dentro * e * w + nivel_face.get(k, 0) * e * u if p == "longarina" else -dentro * e * w
    return out
