"""Abraçadeiras do andaime (tubo e braçadeira) pela EN 12811-1:2003 (com a errata do CEN; UNE-EN 12811-1:2005) —
10.3.3.5 e Anexo C.

Cada cruzamento de tubos de um Andaime ou Contraventamento é uma abraçadeira: o tubo que passa pelo nó (o montante,
ou o que atravessa) é o tubo 1; cada outro tubo que chega nele é ligado por uma abraçadeira ortogonal (RA,
travessas e longarinas) ou giratória (SW, diagonais). A força que o tubo 2 passa para o nó (soma das pontas das
barras dele ali) vira: escorregamento ao longo do tubo 1 (Fs1) e do tubo 2 (Fs2), arrancamento na normal comum
(Fp), momento cruciforme em torno da normal comum (MB) e momento de rotação em torno dos tubos (MT) — Figura C.3.

Ed = γF · (efeito das combinações características), γF = 1,5 (10.3.2.1); Rd = Rk / γM, γM = 1,1 (10.3.2.2);
Rk da Tabela C.1. Verifica cada esforço ≤ resistência e, na ortogonal, a interação (10):
(Fs1 + Fs2)/(2·Fs,d) + Fp/Fp,d + MB/(2·MB,d) ≤ 1. Feixe de N tubos: cada tubo com a sua abraçadeira (÷ N).
Errata do CEN (aviso nacional da BS EN; já incorporada na UNE-EN 12811-1:2005): na expressão (10) o divisor do
momento é 2,0·MB,d (o texto de 2003 trazia 2,4) e na Tabela C.1 a luva de atrito (SF) classe B tem MB,k = 1,4 kN·m
(2003 trazia 2,4).

Hipótese padrão (16/dez, nucleo.abracadeira_giro): abraçadeiras que escorregam e GIRAM — o modelo não passa momento
pela abraçadeira e a verificação é só ao escorregamento (Fs ≤ Fs,k/γM); Fp aparece como informação; MB, MT e a (10)
ficam para a abraçadeira rígida (m.abracadeiras_rigidas, fora do padrão) e para a que o modelo mantém rígida porque o
tubo só se prende nela."""
from __future__ import annotations

import numpy as np

from nucleo import trelica3d as T3

NORMA = "EN 12811-1:2003"
GAMA_F, GAMA_M = 1.5, 1.1                       # 10.3.2.1 (ELU, cargas permanentes e variáveis) e 10.3.2.2
TIPOS = {"RA": "Ortogonal (RA)", "SW": "Giratória (SW)", "PA": "Paralela (PA)", "PA_F": "PA (feixe)"}
DIV_MB_10 = 2.0                                  # expressão (10), errata do CEN: 2,0·MB,d (o texto de 2003 trazia 2,4)
# Tabela C.1 — valores característicos (kN, kN·m); "---" da norma = ausente (classe sem esse valor)
TABELA_C1 = {
    "RA": {"A": {"Fs": 10.0, "Fp": 20.0}, "B": {"Fs": 15.0, "MB": 0.8, "Fp": 30.0, "MT": 0.13},
           "AA": {"Fs": 15.0}, "BB": {"Fs": 25.0}},
    "SW": {"A": {"Fs": 10.0}, "B": {"Fs": 15.0}},
    "SF": {"A": {"Fs": 6.0}, "B": {"Fs": 9.0, "MB": 1.4}},           # errata do CEN: 1,4 (não 2,4)
    "PA": {"A": {"Fs": 10.0}, "B": {"Fs": 15.0}},
}
TABELA_C1["PA_F"] = TABELA_C1["PA"]               # PA que prende os tubos do feixe em ação conjunta (feixe_conjunto)
ORIGEM_MT = ("MT = torção do tubo 2 passada pela abraçadeira rígida (excentricidade: tubo afastado do eixo / feixe, "
             "força × braço); verificado pela Tabela C.1")
CLASSES = {"B": "Classe B (EN 74-1; vale para EN 74:1988)", "A": "Classe A", "BB": "Classe BB", "AA": "Classe AA"}
FEATURES = ("andaime", "contrav")
_TOL = 1.0                                       # mm


def resistencias(tipo: str, classe: str, gama_m: float = GAMA_M) -> dict:
    """Rd = Rk/γM da Tabela C.1 (a giratória das classes AA/BB usa a B/A: a tabela só traz A e B para ela)."""
    t = TABELA_C1[tipo]
    rk = t.get(classe) or t.get(classe[:1], {})
    return {k: v / gama_m for k, v in rk.items()}


def eh_tubo(m, f) -> bool:
    """Barra que pode ser tubo de andaime: cabo (nucleo.cabos, só tração, seção redonda "Pipe" maciça) e cinta não são
    — não ganham abraçadeira no olhal nem entram na equação (9) (erro de 16/dez)."""
    b = m.barras.get(f)
    return b is not None and not b.get("cabo") and not b.get("cinta")


def _tubos(m, t: dict) -> list[tuple]:
    """[(a, b, papel)] — tubos inteiros da feature (como desenhados, antes de partir nos cruzamentos)."""
    return [(np.asarray(a, float), np.asarray(b, float), p) for a, b, p, _ in T3.tubos(m, t)]   # afastados: no real


def _tubos_das_barras(m, fs: list, tubos: list, bloco: int = 256) -> list:
    """Tubo (índice em `tubos`) de cada barra de fs — o primeiro cujo eixo contém as duas pontas — ou None. Em blocos
    de barras × todos os tubos (numpy): a busca barra a barra levava ~2 min num andaime de 17 mil barras (16/dez)."""
    if not fs or not tubos:
        return [None] * len(fs)
    A = np.array([a for a, _, _ in tubos], float)
    D = np.array([b for _, b, _ in tubos], float) - A
    L = np.linalg.norm(D, axis=1)
    U = D / L[:, None]
    P = np.array([[m.juntas[m.barras[f][q]] for q in ("i", "j")] for f in fs], float)      # (nb, 2, 3)
    out = []
    for c in range(0, len(fs), bloco):
        ok = np.ones((min(bloco, len(fs) - c), len(tubos)), bool)
        for q in (0, 1):
            d = P[c:c + bloco, q, None, :] - A[None]                                       # (nb, nt, 3)
            s = np.einsum("bkx,kx->bk", d, U)
            perp = np.linalg.norm(np.cross(d, U[None]), axis=2)
            ok &= (perp <= _TOL) & (s >= -_TOL) & (s <= L[None] + _TOL)
        tem = ok.any(axis=1)
        out += [int(k) if t else None for k, t in zip(ok.argmax(axis=1), tem)]
    return out


def _pontas(linhas: list[dict]) -> dict:
    """{frame: (linha da estação 0, linha da última estação)} da tabela de esforços (kN, kN·m)."""
    out: dict = {}
    for r in linhas:
        a = out.setdefault(r["Frame"], [r, r])
        if r["Station"] < a[0]["Station"]:
            a[0] = r
        if r["Station"] > a[1]["Station"]:
            a[1] = r
    return out


def no_da_barra(m, f: int, ponta: str, r: dict) -> tuple[np.ndarray, np.ndarray]:
    """Força (kN) e momento (kN·m) que a barra f faz no nó da ponta "i" ou "j" (eixos globais), a partir dos
    esforços internos na convenção do SAP2000 (P > 0 tração): na ponta i o nó recebe (P, V2, V3) e (T, −M2, M3)
    nos eixos 1, 2, 3; na ponta j, o contrário."""
    e1, e2, e3 = m.eixos(f)
    s = 1.0 if ponta == "i" else -1.0
    F = s * (r["P"] * e1 + r["V2"] * e2 + r["V3"] * e3)
    M = s * (r["T"] * e1 - r["M2"] * e2 + r["M3"] * e3)
    return F, M


def _n_tubos(m, f: int) -> int:
    return max(1, int(m.secoes.get(m.barras[f]["secao"], {}).get("Tubos", 1) or 1))


def _tubos_soltos(m, usadas: set) -> list[tuple]:
    """Tubos (seção Pipe) fora das features — ex.: importados do SOLIDWORKS: barras colineares encadeadas viram um
    tubo; papel pela direção (vertical = montante, horizontal = travessa, inclinado = diagonal)."""
    fs = [f for f, b in m.barras.items() if f not in usadas and eh_tubo(m, f)
          and str(m.secoes.get(b["secao"], {}).get("Shape", "")) == "Pipe"]
    pai = {f: f for f in fs}

    def raiz(f):
        while pai[f] != f:
            pai[f] = pai[pai[f]]
            f = pai[f]
        return f

    def direcao(f):
        a, b = (np.asarray(m.juntas[m.barras[f][k]], float) for k in ("i", "j"))
        return a, (b - a) / np.linalg.norm(b - a)
    por_no: dict = {}
    for f in fs:
        for q in ("i", "j"):
            por_no.setdefault(m.barras[f][q], []).append(f)
    for lst in por_no.values():
        for x in range(len(lst)):
            for y in range(x + 1, len(lst)):
                if np.linalg.norm(np.cross(direcao(lst[x])[1], direcao(lst[y])[1])) < 1e-3:   # nó a ±0,5 mm
                    pai[raiz(lst[x])] = raiz(lst[y])
    grupos: dict = {}
    for f in fs:
        grupos.setdefault(raiz(f), []).append(f)
    out = []
    for g in grupos.values():
        a0, u = direcao(g[0])
        pts = [np.asarray(m.juntas[m.barras[f][k]], float) for f in g for k in ("i", "j")]
        s_ = [float((p - a0) @ u) for p in pts]
        a, b = a0 + min(s_) * u, a0 + max(s_) * u
        uz = abs(float(u[2]))
        papel = "montante" if uz > 0.99 else "travessa" if uz < 0.01 else "diagonal"
        out.append(((a, b, papel), g))
    return out


def _do_conjunto(m, nome: str, tubos: list, barras, cont) -> list[dict]:
    out, por_no = [], {}
    fs = [f for f in barras if eh_tubo(m, f)]
    for f, k in zip(fs, _tubos_das_barras(m, fs, tubos)):
        if k is None:
            continue
        for q in ("i", "j"):
            por_no.setdefault(m.barras[f][q], {}).setdefault(k, []).append((f, q))
    for n, grupos in por_no.items():
        if len(grupos) < 2:
            continue
        c = np.asarray(m.juntas[n], float)

        def passa(k):                           # o tubo atravessa o nó (não acaba nele)
            a, b, _ = tubos[k]
            return min(np.linalg.norm(c - a), np.linalg.norm(c - b)) > _TOL
        ref = sorted(grupos, key=lambda k: (tubos[k][2] not in cont, not passa(k), k))[0]
        a1, b1, _ = tubos[ref]
        u1 = (b1 - a1) / np.linalg.norm(b1 - a1)
        for k, pontas in grupos.items():
            if k == ref:
                continue
            a2, b2, p2 = tubos[k]
            u2 = (b2 - a2) / np.linalg.norm(b2 - a2)
            if np.linalg.norm(np.cross(u1, u2)) < 1e-2:      # quase colinear (nó a ±0,5 mm do eixo — andaime real)
                continue                        # paralelos: emenda, não abraçadeira de cruzamento
            out.append({"no": n, "tipo": "SW" if p2 == "diagonal" else "RA", "feature": nome,
                        "tubo1": [f for f, _ in grupos[ref]], "tubo2": pontas, "u1": u1, "u2": u2, "papel2": p2})
    return out


def abracadeiras(m, so_barras: bool = False) -> list[dict]:
    """Abraçadeiras do modelo: {no, tipo, feature, tubo1 [barras], tubo2 [barras], u1, u2, papel2} — das features
    Andaime/Contraventamento e dos tubos soltos (seção Pipe fora de feature, ex. importados do SOLIDWORKS).
    so_barras: só as modeladas como barra curta entre os eixos (malha da abraçadeira que gira; sem a busca dos
    cruzamentos no mesmo nó, que é a parte cara)."""
    from nucleo.esboco import esboco_do_modelo
    out, usadas = [], set()
    for t in T3.lista(esboco_do_modelo(m)):
        usadas |= set(t.get("barras", []))
        if t["tipo"] in FEATURES:
            tub = _tubos(m, t)
            if not so_barras:
                out += _do_conjunto(m, t["nome"], tub, t.get("barras", []), T3.CONTINUOS[t["tipo"]])
            if T3.afastado(t):                  # tubos afastados: a barra de abraçadeira entre os eixos (16/dez)
                from nucleo.andaime_exc import barras_por_tubo
                out += _das_ligacoes(m, list(zip(tub, barras_por_tubo(m, tub, t.get("barras", [])))), t["nome"])
    soltos = _tubos_soltos(m, usadas)
    if soltos and not so_barras:
        out += _do_conjunto(m, "tubos", [t for t, _ in soltos], [f for _, g in soltos for f in g], ("montante",))
    if soltos:
        out += _das_ligacoes(m, soltos)
    return out


def _das_ligacoes(m, soltos: list, nome: str = "tubos") -> list[dict]:
    """Abraçadeiras modeladas como barra curta entre os eixos (nucleo.ligar_tubos): a força da barra na ponta i (no
    tubo 1) é a força da abraçadeira."""
    from nucleo.ligar_tubos import eh_ligacao
    do_no: dict = {}
    for (a, b, papel), g in soltos:
        u = (b - a) / np.linalg.norm(b - a)
        for f in g:
            for q in ("i", "j"):
                do_no.setdefault(m.barras[f][q], (u, papel, f))
    out = []
    for f, b in m.barras.items():
        if not eh_ligacao(m, f) or not eh_tubo(m, f) or b["i"] not in do_no or b["j"] not in do_no:
            continue
        u1, _, f1 = do_no[b["i"]]
        u2, p2, f2 = do_no[b["j"]]
        tipo = "PA" if abs(float(u1 @ u2)) > 0.999 else "SW" if p2 == "diagonal" else "RA"    # PA: tubos coligados
        out.append({"no": b["i"], "tipo": tipo, "feature": nome, "tubo1": [f1], "ligacao": f, "n_tubos": max(_n_tubos(m, f1), _n_tubos(m, f2)),
                    "tubo2": [(f, "i")], "u1": u1, "u2": u2, "papel2": p2})
    return out


def esforcos(m, ab: dict, pontas: dict, momentos: bool = True) -> dict:
    """Esforços característicos na abraçadeira (kN, kN·m) para uma combinação: soma das pontas do tubo 2 no nó.
    momentos=False (abraçadeira que gira): só as forças — MB e MT não existem nessa hipótese."""
    F, M = np.zeros(3), np.zeros(3)
    ntub = 1
    lig = ab.get("ligacao")
    if lig is not None and lig in pontas:      # barra de abraçadeira entre os eixos: momento no EIXO DO TUBO 2 — o
        F, _ = no_da_barra(m, lig, "i", pontas[lig][0])       # braço da força (F·e) já está no ensaio de
        Fj, Mj = no_da_barra(m, lig, "j", pontas[lig][1])     # escorregamento (EN 74: força no eixo do tubo 2, tubo 1
        r = np.asarray(m.barras[lig].get("exc_j") or (0, 0, 0), float) / 1000.0   # preso ao lado), não é momento a
        M = -(Mj - np.cross(r, Fj))             # mais. Tubo 2 de um feixe: a ponta j está no centro do feixe e o eixo
        #                                         real do tubo fica a r dela (ligar_tubos) — momento lá, não no centro
        ntub = int(ab.get("n_tubos", 1))
    for f, q in ([] if lig is not None else ab["tubo2"]):
        if f not in pontas:
            continue
        Fi, Mi = no_da_barra(m, f, q, pontas[f][0 if q == "i" else 1])
        F, M = F + Fi, M + Mi
        ntub = max(ntub, _n_tubos(m, f))
    u1, u2 = ab["u1"], ab["u2"]
    nrm = np.cross(u1, u2)
    nn = np.linalg.norm(nrm)
    nrm = nrm / nn if nn > 1e-9 else np.zeros(3)          # paralelos (PA): só o deslizamento conta
    F, M = F / ntub, M / ntub
    out = {"Fs1": abs(float(F @ u1)), "Fs2": abs(float(F @ u2)), "Fp": abs(float(F @ nrm)), "tubos": ntub}
    if momentos:
        out.update(MB=abs(float(M @ nrm)), MT=max(abs(float(M @ u1)), abs(float(M @ u2))))
    return out


def avaliar(tipo: str, e: dict, classe: str = "B", gama_f: float = GAMA_F, gama_m: float = GAMA_M,
            giro: bool = True) -> dict:
    """Razões (Ed/Rd) de uma abraçadeira; razao = a maior. giro (padrão): só escorregamento, Fp informativo
    (nucleo.abracadeira_giro.avaliar). giro=False (rígida): Fs, Fp, MB, MT e (10); valor sem resistência na
    Tabela C.1 → aviso."""
    rd = resistencias(tipo, classe, gama_m)
    if giro:
        from nucleo.abracadeira_giro import avaliar as _giro
        return _giro(tipo, e, rd, gama_f)
    ed = {k: gama_f * v for k, v in e.items() if k != "tubos"}
    r, aviso = {}, ""
    if tipo == "RA":
        r["Fs1"], r["Fs2"] = ed["Fs1"] / rd["Fs"], ed["Fs2"] / rd["Fs"]
        r["Fp"] = ed["Fp"] / rd["Fp"] if "Fp" in rd else 0.0
        mb = ed["MB"] / rd["MB"] if "MB" in rd else 0.0
        if "MB" in rd:
            r["MB"] = mb
        if "MT" in rd:
            r["MT"] = ed["MT"] / rd["MT"]
        if ("MB" not in rd and ed["MB"] > 1e-3) or ("MT" not in rd and ed["MT"] > 1e-3):
            aviso = f"classe {classe} sem momento na Tabela C.1 (ligação rígida no modelo)"
        r["(10)"] = (ed["Fs1"] + ed["Fs2"]) / (2 * rd["Fs"]) + r["Fp"] + (ed["MB"] / (DIV_MB_10 * rd["MB"])
                                                                          if "MB" in rd else 0.0)
    else:
        r["Fs"] = max(ed["Fs1"], ed["Fs2"]) / rd["Fs"]
    gov = max(r, key=r.get)
    if gov == "MT" and not aviso:
        aviso = ORIGEM_MT
    return {"razao": r[gov], "governa": gov, "razoes": r, "Ed": ed, "Rd": rd, "aviso": aviso, "giro": False}


def verificar(proj, combos: list[str] | None = None, classe: str = "B", gama_f: float = GAMA_F,
              gama_m: float = GAMA_M, motor: str = "interno", analise: str = "1a", progresso=None,
              tubos: bool = True) -> dict:
    """{'abracadeiras': [ {no, tipo, feature, papel2, combo, razao, governa, razoes, Ed, Rd, aviso, tubos} ],
    'classe', 'gama_f', 'gama_m', 'combos', 'tubos_en'} — a pior combinação de cada abraçadeira; tubos: também os
    tubos pela equação (9) (nucleo.tubos_en12811), com os mesmos esforços, em 'tubos_en' (None se não pedido).
    Abraçadeira que gira (padrão, nucleo.abracadeira_giro): só escorregamento; a mantida rígida no modelo (tubo preso
    só por ela) e o caminho rígido (m.abracadeiras_rigidas): verificação completa."""
    from nucleo import abracadeira_giro as AG, feixe_conjunto as FC, tubos_en12811 as TE
    m = proj.sap
    giro = AG.giram(m)
    rig = AG.rigidas(m) if giro else set()
    abs_ = abracadeiras(m)
    if not abs_ and not any(FC.eh_conjunto(s) for s in m.secoes.values()):       # feixe sozinho: só as PA
        raise ValueError("nenhuma abraçadeira: o modelo não tem Andaime, Contraventamento nem tubos (seção Pipe) cruzados")
    combos = list(combos or proj.combos)
    if not combos:
        raise ValueError("defina ao menos uma combinação (cargas características)")
    pior, pior_t, pior_pa, btub = {}, {}, {}, (TE.barras_tubo(m) if tubos else {})
    for k, c in enumerate(combos):
        rod = proj.rodadas.get((c, analise)) or proj.rodar(c, analise, motor)
        if progresso:
            progresso(k + 1, len(combos), c)
        linhas = proj.esforcos(rod)
        pontas = _pontas(linhas)
        TE.acumular(pior_t, m, linhas, c, btub, gama_f, gama_m)
        FC.acumular_pa(pior_pa, m, linhas, c, btub, classe, gama_f, gama_m)       # PA do feixe: V·Q/I × 250 mm
        for i, ab in enumerate(abs_):
            gira = giro and ab.get("ligacao") not in rig
            e = esforcos(m, ab, pontas, momentos=not gira)
            r = avaliar(ab["tipo"], e, classe, gama_f, gama_m, giro=gira)
            if giro and not gira:
                mom = f"{AG.AVISO_RIGIDA} (MB = {r['Ed']['MB']:.3f}, MT = {r['Ed']['MT']:.3f} kN·m)"
                r["aviso"] = "; ".join(x for x in (mom, r["aviso"]) if x)
            if i not in pior or r["razao"] > pior[i]["razao"]:
                pior[i] = {**{x: ab[x] for x in ("no", "tipo", "feature", "papel2")},
                           "tubo2": [f for f, _ in ab["tubo2"]], "combo": c, "tubos": e["tubos"], **r}
    return {"abracadeiras": [pior[i] for i in range(len(abs_))] + [pior_pa[f] for f in sorted(pior_pa)], "classe": classe, "gama_f": gama_f,
            "gama_m": gama_m, "combos": combos, "norma": NORMA, "giro": giro,
            "tubos_en": TE.resultado(pior_t, combos, gama_f, gama_m) if pior_t else None}


def mais_carregada(res: dict) -> tuple[dict, dict]:
    """(a de maior razão, a de maior força de cálculo — escorregamento ou arrancamento) — destaque na vista."""
    lst = res["abracadeiras"]
    return (max(lst, key=lambda x: x["razao"]),
            max(lst, key=lambda x: max(x["Ed"]["Fs1"], x["Ed"]["Fs2"], x["Ed"]["Fp"])))


def texto_abracadeira(x: dict) -> str:
    ed = x["Ed"]
    return (f"nó {x['no']} — {TIPOS[x['tipo']]} do tubo {x['papel2']} ({x['feature']}), {x['combo']}: "
            f"Fs1 = {ed['Fs1']:.2f}, Fs2 = {ed['Fs2']:.2f}, Fp = {ed['Fp']:.2f} kN (cálculo, ×γF); Fs,d = "
            f"{x['Rd']['Fs']:.2f} kN; razão {x['razao']:.3f} ({x['governa']})")


def resumo(res: dict) -> str:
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
