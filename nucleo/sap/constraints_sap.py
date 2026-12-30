"""Constraints Body e Diaphragm de terceiros (erros-31): os do .$2k que não vêm das áreas do programa.

m.constraints: nome → {"tipo": "corpo"|"diafragma", "gdl": [UX UY UZ RX RY RZ] (corpo), "eixo": "Auto"|"X"|"Y"|"Z"
e "multinivel" (diafragma), "nos": [juntas]} — tabelas CONSTRAINT DEFINITIONS - BODY/DIAPHRAGM e JOINT CONSTRAINT
ASSIGNMENTS do SAP2000. Na análise viram equações lineares (mod.restricoes_lin, penalidade como as das áreas).

CSI Analysis Reference Manual, cap. 5:
- Body (eqs. 5-1): u_j = u_i + r_i × Δx e r_j = r_i nos eixos do constraint. GDL omitido: a equação dele sai; giro
  omitido: os termos dele saem também das equações das translações (5.2.3).
- Diaphragm (eqs. 5-2) = Body só com u1, u2 e r3 no plano do constraint. Plano (5.3): eixo dado (X, Y ou Z) ou,
  em Auto, a direção do menor segundo momento das posições dos nós em torno do centroide; sem direção única (nós
  coincidentes, alinhados ou espalhados nas três direções) o plano X-Y (normal Z).
- MultiLevel = Yes: um diafragma para cada nível ao longo do eixo (Auto → Z) — grupos de nós na mesma cota.
Só o sistema GLOBAL; outro sistema e os demais tipos (Plate, Rod, Beam, Equal, Local, Line, Weld) ficam com aviso.
"""
from __future__ import annotations

import numpy as np

GDL = ("UX", "UY", "UZ", "RX", "RY", "RZ")
EIXOS = {"X": 0, "Y": 1, "Z": 2}
TOL_NIVEL = 1.0              # mm: nós na mesma cota de um diafragma de vários níveis
TOL_UNICO = 1e-6             # autovalores (segundo momento) mais próximos que isto: direção não é única


def _sim(v) -> bool:
    return str(v).strip().lower() in ("yes", "true", "1")


def _rot(v) -> str:
    """Rótulo como o exportador o escreve (o leitor devolve 1.0 para "1")."""
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def ler(T: dict, rj, aviso) -> dict:
    """Tabelas do .$2k → m.constraints. Os constraints que o próprio programa grava das áreas (DIAPH<área> e
    BODY<área>, com a tabela OPENSEES INTERFACE - SECOES DE AREA) ficam com as áreas."""
    atrib = T.get("JOINT CONSTRAINT ASSIGNMENTS") or []
    if not atrib:
        return {}
    proprios = set()
    if T.get("OPENSEES INTERFACE - SECOES DE AREA") is not None:
        proprios = {f"{p}{_rot(r['Area'])}" for r in T.get("CONNECTIVITY - AREA", []) for p in ("DIAPH", "BODY")}
    defs = {}
    for r in T.get("CONSTRAINT DEFINITIONS - BODY", []):
        defs[_rot(r["Name"])] = {"tipo": "corpo", "cs": str(r.get("CoordSys", "GLOBAL")),
                                "gdl": [_sim(r.get(g, "Yes")) for g in GDL]}
    for r in T.get("CONSTRAINT DEFINITIONS - DIAPHRAGM", []):
        eixo = str(r.get("Axis", "Auto")).strip()
        defs[_rot(r["Name"])] = {"tipo": "diafragma", "cs": str(r.get("CoordSys", "GLOBAL")),
                                "eixo": eixo.upper() if eixo.upper() in EIXOS else "Auto",
                                "multinivel": _sim(r.get("MultiLevel", "No"))}
    out, outros, sem_def, cs = {}, {}, set(), set()
    for r in atrib:
        nome, tipo = _rot(r["Constraint"]), str(r.get("Type", ""))
        if nome in proprios:
            continue
        if tipo not in ("Body", "Diaphragm"):
            outros[tipo] = outros.get(tipo, 0) + 1
            continue
        d = defs.get(nome)
        if d is None:                          # sem definição: o padrão do SAP2000 (todos os GDL / Auto)
            sem_def.add(nome)
            d = defs[nome] = ({"tipo": "corpo", "cs": "GLOBAL", "gdl": [True] * 6} if tipo == "Body" else
                              {"tipo": "diafragma", "cs": "GLOBAL", "eixo": "Auto", "multinivel": False})
        if d["cs"].upper() != "GLOBAL":
            cs.add(nome)
            continue
        c = out.setdefault(nome, {k: v for k, v in d.items() if k != "cs"} | {"nos": []})
        j = rj(r["Joint"])
        if j not in c["nos"]:
            c["nos"].append(j)
    for tipo, n in sorted(outros.items()):
        aviso(f"{n} nó(s) com constraint {tipo} ignorado(s) (só Body e Diaphragm são representados)")
    if cs:
        aviso(f"constraint(s) {', '.join(sorted(cs))} em sistema de coordenadas próprio ignorado(s) (só GLOBAL)")
    if sem_def:
        aviso(f"constraint(s) {', '.join(sorted(sem_def))} sem definição: todos os GDL / eixo automático")
    return out


def linhas(m, linha) -> tuple[list, list, list]:
    """(definições de diafragma, de corpo, atribuições) no formato do .$2k (linha = exportar_sap_tabelas._linha)."""
    diaf, corpo, atrib = [], [], []
    for nome, c in (getattr(m, "constraints", None) or {}).items():
        nos = [j for j in c["nos"] if j in m.juntas]
        if not nos:
            continue
        if c["tipo"] == "diafragma":
            diaf.append(linha(Name=nome, CoordSys="GLOBAL", Axis=c.get("eixo", "Auto"),
                              MultiLevel="Yes" if c.get("multinivel") else "No"))
        else:
            corpo.append(linha(Name=nome, CoordSys="GLOBAL",
                               **{g: "Yes" if v else "No" for g, v in zip(GDL, c["gdl"])}))
        atrib += [linha(Joint=m.nome_junta(j), Constraint=nome, Type="Diaphragm" if c["tipo"] == "diafragma"
                        else "Body") for j in nos]
    return diaf, corpo, atrib


def normal_auto(P: np.ndarray) -> np.ndarray | None:
    """Normal do plano pelos segundos momentos (5.3); None = sem direção única (o chamador usa Z)."""
    P = np.asarray(P, float)
    if len(P) < 3:
        return None
    Q = P - P.mean(axis=0)
    w, v = np.linalg.eigh(Q.T @ Q)
    if w[2] <= 0 or w[1] - w[0] <= TOL_UNICO * w[2]:
        return None
    return v[:, 0]


def _base(e3: np.ndarray) -> np.ndarray:
    """Eixos 1, 2, 3 (linhas) com 3 = e3; 1 e 2 quaisquer no plano (só a normal importa, 5.4.2)."""
    e3 = e3 / np.linalg.norm(e3)
    a = np.eye(3)[int(np.argmin(np.abs(e3)))]
    e1 = np.cross(a, e3)
    e1 /= np.linalg.norm(e1)
    return np.array([e1, np.cross(e3, e1), e3])


TETO_RAYLEIGH = 1e7          # penalidade ≤ isto × a rigidez do modelo na direção da equação (cᵀKc/|c|² por |c|²)


def _kp(d: np.ndarray, idx: np.ndarray, c: np.ndarray, fator: float) -> float:
    """Penalidade de uma equação: a regra das áreas (fator × o maior dᵢ/cᵢ², areas.penalizar) com teto em
    TETO_RAYLEIGH × Σdᵢcᵢ²/|c|⁴. Com eixos inclinados (diafragma Auto num andar com degrau: normal com 0,04 em X) um
    cᵢ pequeno num GDL rígido levava a regra das áreas a 1e10 × a diagonal e a solução perdia os dígitos (1,9 % fora
    do SAP2000); com eixos globais o teto não age."""
    ok = np.abs(c) > 1e-12
    termo = fator * max(float(np.max(d[idx[ok]] / c[ok] ** 2)) if ok.any() else 1.0, 1.0)
    return min(termo, TETO_RAYLEIGH * float(np.sum(d[idx] * c ** 2) / np.sum(c ** 2) ** 2)) or termo


class Equacoes(list):
    """Equações de um constraint de terceiros: o solver usa a penalidade daqui (penalizar / esparsa) no lugar da
    das áreas (nucleo/solver._areas, nucleo/solver_montagem._montar_esparsa)."""

    @staticmethod
    def _partes(nos, eqs, d, fator):
        for e in eqs:
            idx = np.array([6 * (nos[i] - 1) + g for i, g, _ in e])
            c = np.array([v for _, _, v in e])
            yield idx, c, _kp(d, idx, c, fator)

    def penalizar(self, K: np.ndarray, nos: list[int], eqs, fator: float = 1e5, diag=None) -> None:
        d = np.maximum(np.abs(np.diag(K) if diag is None else diag), 1.0)
        for idx, c, kp in self._partes(nos, eqs, d, fator):
            K[np.ix_(idx, idx)] += kp * np.outer(c, c)

    def esparsa(self, K, nos: list[int], eqs, fator: float = 1e5, diag=None):
        from scipy.sparse import coo_matrix
        d = np.maximum(np.abs(K.diagonal() if diag is None else diag), 1.0)
        I, J, V = [], [], []
        for idx, c, kp in self._partes(nos, eqs, d, fator):
            I.append(np.repeat(idx, len(idx)))
            J.append(np.tile(idx, len(idx)))
            V.append((kp * np.outer(c, c)).ravel())
        if not V:
            return K
        return K + coo_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), shape=K.shape).tocsr()


def equacoes(P: np.ndarray, E: np.ndarray, gdl) -> list[list[tuple[int, int, float]]]:
    """Equações (eqs. 5-1 nos eixos E, linhas = eixos 1, 2, 3 em coordenadas do modelo) entre o 1º nó e cada outro,
    só com os GDL marcados (giro omitido sai também das translações). Formato de nucleo.areas.equacoes."""
    P = np.asarray(P, float)
    tr, rot = list(gdl[:3]), list(gdl[3:])
    eqs = Equacoes()
    for j in range(1, len(P)):
        dx = E @ (P[j] - P[0])                       # Δx nos eixos do constraint
        for a in range(3):
            if not tr[a]:
                continue
            b, c = (a + 1) % 3, (a + 2) % 3          # u_a,j − u_a,i − (r_b Δx_c − r_c Δx_b) = 0
            co: dict = {}
            for g in range(3):
                co[(j, g)] = co.get((j, g), 0.0) + E[a][g]
                co[(0, g)] = co.get((0, g), 0.0) - E[a][g]
                if rot[b]:
                    co[(0, 3 + g)] = co.get((0, 3 + g), 0.0) - dx[c] * E[b][g]
                if rot[c]:
                    co[(0, 3 + g)] = co.get((0, 3 + g), 0.0) + dx[b] * E[c][g]
            eqs.append(_limpa(co))
        for a in range(3):
            if rot[a]:
                eqs.append(_limpa({**{(j, 3 + g): E[a][g] for g in range(3)},
                                   **{(0, 3 + g): -E[a][g] for g in range(3)}}))
    return eqs


def _limpa(co: dict) -> list[tuple[int, int, float]]:
    """Coeficientes ~0 (resto de arredondamento dos eixos) saem: a penalidade (areas.penalizar) usa o maior
    d/c² dos termos e um c de 1e-17 a levava a ~1e30 (resultado sem dígitos; diafragma Auto fora do plano)."""
    cmax = max(abs(v) for v in co.values())
    return [(i, g, v) for (i, g), v in co.items() if abs(v) > 1e-9 * cmax]


def grupos(c: dict, P: np.ndarray, para_mastan: np.ndarray) -> list[tuple[list[int], np.ndarray, tuple]]:
    """[(índices dos nós, eixos E, gdl)] de um constraint; P em coordenadas do modelo de análise."""
    if c["tipo"] == "corpo":
        return [(list(range(len(P))), np.array([para_mastan @ e for e in np.eye(3)]), tuple(c["gdl"]))]
    gdl = (True, True, False, False, False, True)
    eixo = c.get("eixo", "Auto")
    n_fixo = para_mastan @ np.eye(3)[EIXOS.get(eixo, 2)]
    idx = [list(range(len(P)))]
    if c.get("multinivel"):                          # um diafragma por cota ao longo do eixo
        cota = P @ n_fixo
        ordem = np.argsort(cota, kind="stable")
        idx, atual = [], [int(ordem[0])]
        for k in ordem[1:]:
            if cota[k] - cota[atual[-1]] > TOL_NIVEL:
                idx.append(atual)
                atual = []
            atual.append(int(k))
        idx.append(atual)
    out = []
    for g in idx:
        if len(g) < 2:
            continue
        n = n_fixo if eixo in EIXOS or c.get("multinivel") else normal_auto(P[g])
        out.append((sorted(g), _base(n_fixo if n is None else n), gdl))
    return out


def na_malha(m, mod, mapa: dict) -> None:
    """m.constraints → mod.restricoes_lin (depois das áreas)."""
    if getattr(m, "casca_amarras", None):            # casca-5: ponta aparada soldada na parede (casca_ligacoes)
        from nucleo.casca_ligacoes import na_malha as _amarras
        _amarras(m, mod, mapa)
    cons = getattr(m, "constraints", None)
    if not cons:
        return
    from nucleo.sap.constantes import SAP_PARA_MASTAN
    inat = set(mapa.get("inativos", []))
    for c in cons.values():
        nos = list(dict.fromkeys(mapa["juntas"][j] for j in c["nos"] if j in mapa["juntas"] and j not in inat))
        if len(nos) < 2:
            continue
        P = np.array([[mod.no(n).x, mod.no(n).y, mod.no(n).z] for n in nos])
        for g, E, gdl in grupos(c, P, np.asarray(SAP_PARA_MASTAN, float)):
            eqs = equacoes(P[g], E, gdl)
            if eqs:
                mod.restricoes_lin.append(([nos[k] for k in g], eqs))
