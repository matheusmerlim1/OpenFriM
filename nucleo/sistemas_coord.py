"""Sistemas de coordenadas nomeados do SAP2000 (tabela COORDINATE SYSTEMS) — erros-26. Antes a carga nodal com
CoordSys=<nome> era lida como global, com aviso. Agora a força e o momento giram do sistema para os eixos globais
(a origem não muda uma carga nodal).

Ângulos como o SAP2000 (CoordSys.SetCoordSys: RZ, RY, RX em graus): o sistema sai do global girando RZ em torno de Z,
depois RY em torno do novo Y e RX em torno do novo X — matriz = Rz·Ry·Rx (colunas = eixos do sistema nos globais),
a mesma regra dos eixos locais de nó (nucleo/apoio_local.matriz); conferida com CoordSys.GetTransformationMatrix do
SAP2000 26 (testes/erros26_sap.json "carga_sistema")."""
from __future__ import annotations

import numpy as np

TABELA = "COORDINATE SYSTEMS"


def matriz(rz: float, ry: float, rx: float) -> np.ndarray:
    from nucleo.apoio_local import matriz as _m
    return _m(rz, ry, rx)


def ler(T: dict) -> dict:
    """{NOME (maiúsculas): 3×3} dos sistemas cartesianos com algum giro (GLOBAL e os sem giro ficam fora)."""
    out = {}
    for r in T.get(TABELA, []) or []:
        nome = str(r.get("Name", "")).upper()
        if not nome or nome == "GLOBAL" or str(r.get("Type", "Cartesian")).lower() != "cartesian":
            continue
        ang = [float(r.get(k, 0.0) or 0.0) for k in ("AboutZ", "AboutY", "AboutX")]
        out[nome] = matriz(*ang) if any(ang) else np.eye(3)
    return out


def para_global(sistemas: dict, nome: str, F6) -> np.ndarray | None:
    """[F1 F2 F3 M1 M2 M3] no sistema nome → globais; None se o sistema não existe."""
    M = sistemas.get(str(nome).upper())
    if M is None:
        return None
    F6 = np.asarray(F6, float)
    return np.concatenate([M @ F6[:3], M @ F6[3:]])


def linhas_s2k(sistemas: dict) -> list[dict]:
    """Linhas da tabela (para gravar/testar): {nome: [X, Y, Z, RZ, RY, RX]}."""
    return [{"Name": n, "Type": "Cartesian", "X": v[0], "Y": v[1], "Z": v[2], "AboutZ": v[3], "AboutY": v[4],
             "AboutX": v[5]} for n, v in sistemas.items()]
