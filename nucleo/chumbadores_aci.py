"""Resistência de um grupo de chumbadores em concreto pelo ACI 318-19 Capítulo 17 (unidades SI: N, mm, MPa).

Concreto de peso normal (λa = 1,0), condição B (sem armadura suplementar). Ligação (nucleo/chumbadores_geom):
placa de base — uma borda livre só (do lado +X do grupo, paralela a Y), na distância ca,min do chumbador mais
próximo, sem borda = longe de bordas; ressalto — barra soldada nos chumbadores em circunferência, as 4 faces do
ressalto cortam as áreas projetadas (ANc, AVc), ha = ressalto + laje; laje — a mesma circunferência direto na
laje, ha = laje, só a borda +X se informada; três ou mais bordas a menos de 1,5·hef →
hef' = max(ca,max/1,5; s/3) (17.6.2.1.2). Grupo rígido (placa ou barra soldada).
Ressalto e laje: ruptura lateral por chumbador (ca1 = menor distância às faces, × (1 + ca2/ca1)/4 com
ca2 < 3·ca1); borda ao corte em cada face, fila perto e fila longe, todo o corte, ψed,V pela face lateral e ca1
limitado em peça estreita (17.7.2.1.2).

Verificações (cada uma: força solicitante de cálculo ÷ φ·resistência nominal):
- aço à tração, 17.6.1: Nsa = Ase,N·futa, com futa ≤ 1,9·fya e ≤ 860 MPa (17.6.1.2);
- ruptura do cone de concreto à tração, 17.6.2: Ncbg = ANc/ANco·ψec,N·ψed,N·ψc,N·ψcp,N·Nb, ANco = 9·hef²,
  Nb = kc·λa·√f'c·hef^1,5 (kc = 10 pré-concretado, 7 pós-instalado; pré-concretado com 280 ≤ hef ≤ 635 mm:
  3,9·λa·√f'c·hef^(5/3)); ANc = retângulo dos chumbadores tracionados afastado 1,5·hef (limitado pela borda);
  ψec,N = 1/(1 + e'N/(1,5·hef)) em cada direção; ψed,N = 0,7 + 0,3·ca,min/(1,5·hef) ≤ 1; ψc,N = 1,0 fissurado,
  1,25 (pré) / 1,4 (pós) não fissurado; ψcp,N (pós não fissurado) = max(ca,min; 1,5·hef)/cac, cac = 4·hef;
- arrancamento (pullout), 17.6.3: pré-concretado Np = 8·Abrg·f'c, Npn = ψc,P·Np (ψc,P = 1,4 não fissurado);
  pós-instalado: Np do fabricante (ETA/ESR) na condição de fissuração escolhida — sem ele, não verificado;
- ruptura lateral (side-face blowout), 17.6.4: pré-concretado com hef > 2,5·ca1: Nsb = 13·ca1·√Abrg·λa·√f'c,
  grupo ao longo da borda (s < 6·ca1) × (1 + s/(6·ca1));
- aço ao corte, 17.7.1: Vsa = 0,6·Ase,V·futa (× 0,8 com graute sob a placa, 17.7.1.2.1);
- ruptura da borda ao corte, 17.7.2 (só com borda): Vb = min(0,6·(le/da)^0,2·√da; 3,7)·λa·√f'c·ca1^1,5,
  le = hef ≤ 8·da; AVco = 4,5·ca1²; AVc com profundidade min(1,5·ca1; ha); ψc,V = 1,0 fissurado / 1,4;
  ψh,V = √(1,5·ca1/ha) ≥ 1; a pior entre a fila perto da borda e a fila longe, cada uma com todo o corte;
- pryout, 17.7.3: Vcpg = kcp·Ncpg (kcp = 1 se hef < 65 mm, senão 2; Ncpg = Ncbg de todo o grupo, ψec = 1);
- interação, 17.8: razões de tração e de corte; se uma ≤ 0,2 vale a outra, senão (N + V)/1,2 ≤ 1 (17.8.3).
Vergalhão CA-50 (material D.VERGALHAO): arrancamento, kc e ruptura lateral em nucleo/chumbadores_vergalhao.
φ (17.5.3): aço dúctil 0,75 tração / 0,65 corte, frágil 0,65 / 0,60; concreto à tração pré 0,70, pós categoria 1
0,65; concreto ao corte e pryout 0,70. f'c limitado a 70 MPa (pré) e 55 MPa (pós), 17.3.1."""
from __future__ import annotations

import math

import numpy as np

from nucleo import chumbadores_dados as D
from nucleo import chumbadores_geom as G
from nucleo import chumbadores_vergalhao as VG

ROTULOS = {"aco_tracao": "aço à tração (17.6.1)", "cone": "ruptura do cone de concreto (17.6.2)",
           "pullout": "arrancamento (pullout, 17.6.3)", "lateral": "ruptura lateral (17.6.4)",
           "aco_corte": "aço ao corte (17.7.1)", "borda": "ruptura da borda ao corte (17.7.2)",
           "pryout": "pryout — alavanca (17.7.3)", "interacao": "interação tração × corte (17.8.3)"}
TRACAO, CORTE = ("aco_tracao", "cone", "pullout", "lateral"), ("aco_corte", "borda", "pryout")
FC_MAX = {"pre": 70.0, "pos": 55.0}


def posicoes(ch: dict) -> np.ndarray:
    """(n, 2) coordenadas (mm) dos chumbadores em relação ao centro do grupo (nucleo/chumbadores_geom: placa =
    colunas em X, linhas em Y; ressalto = circunferência)."""
    return G.posicoes(ch)


def forcas(ch: dict, R) -> dict:
    """Forças nos chumbadores (N) pela reação do apoio R = [F1 F2 F3 M1 M2 M3] (N, N·mm; força do apoio na
    estrutura, eixos globais). A placa recebe −R: arrancamento N = −F3; momentos repartidos linearmente pelos
    chumbadores em torno do centro do grupo (lado comprimido desprezado: tração < 0 vira 0); corte = (−F1, −F2)/n
    mais a torção −M3 repartida por r/Σr²."""
    P = posicoes(ch)
    n = len(P)
    R = np.asarray(R, float)
    N, Mx, My, Mz = -R[2], -R[3], -R[4], -R[5]
    sx2, sy2 = float((P[:, 0] ** 2).sum()), float((P[:, 1] ** 2).sum())
    T = np.full(n, N / n)
    sem_braco = []
    if sy2 > 1e-9:
        T += Mx * P[:, 1] / sy2
    elif abs(Mx) > 1.0:
        sem_braco.append("Mx")
    if sx2 > 1e-9:
        T -= My * P[:, 0] / sx2
    elif abs(My) > 1.0:
        sem_braco.append("My")
    T = np.maximum(T, 0.0)
    r2 = sx2 + sy2
    v = np.tile(-R[:2] / n, (n, 1))
    if r2 > 1e-9:
        v += (Mz / r2) * np.column_stack([-P[:, 1], P[:, 0]])
    elif abs(Mz) > 1.0:
        sem_braco.append("Mz")
    V = np.hypot(v[:, 0], v[:, 1])
    return {"P": P, "T": T, "V": V, "Nua": float(T.sum()), "Vua": float(V.sum()), "sem_braco": sem_braco}


def _fc(ch) -> float:
    return min(float(ch["fc"]), FC_MAX[ch["tipo"]])


def _nb(ch, hef) -> float:
    lam_fc = math.sqrt(_fc(ch))
    if ch["tipo"] == "pre" and 280.0 <= hef <= 635.0 and not VG.e_vergalhao(ch):      # só pino/parafuso com cabeça
        return 3.9 * lam_fc * hef ** (5 / 3)
    return (10.0 if ch["tipo"] == "pre" else 7.0) * lam_fc * hef ** 1.5


def hef_efetiva(ch: dict, P: np.ndarray, c: dict) -> float:
    """hef do cálculo: com três ou mais bordas a menos de 1,5·hef, hef' = max(ca,max/1,5; s/3) (17.6.2.1.2; ca,max =
    a maior dessas distâncias, s = maior espaçamento do grupo)."""
    hef = float(ch["hef"])
    perto = [v for v in c.values() if v is not None and v < 1.5 * hef]
    if len(perto) < 3:
        return hef
    return min(hef, max(max(perto) / 1.5, G.s_max(P) / 3.0))


def cone(ch: dict, P: np.ndarray, T: np.ndarray | None = None, kc=False) -> float:
    """Ncbg (N) dos chumbadores P (os tracionados); T = trações deles (excentricidade e'N) ou None = centrada.
    ANc = retângulo dos chumbadores P afastado 1,5·hef de cada lado, cortado pelas bordas (nucleo/chumbadores_geom.
    bordas: placa = só a do lado +X; ressalto = as 4 faces); ca,min = a menor delas; peça estreita: hef'.
    kc = _chave_ch(ch) já feita (resistencias: uma vez para as duas contas); False = fazer aqui."""
    hef, a, psi_ed, psi_c, psi_cp, nb = _cone_fixo(ch, P, kc)
    psi_ec = 1.0
    if T is not None and T.sum() > 0:
        for k in (0, 1):
            e = abs(float((T * P[:, k]).sum() / T.sum() - P[:, k].mean()))
            psi_ec *= min(1.0, 1.0 / (1.0 + e / (1.5 * hef)))
    return a * psi_ec * psi_ed * psi_c * psi_cp * nb


# Tempo r63: tudo do cone menos ψec,N depende só do chumbador e dos chumbadores P (tracionados) — era refeito em cada
# combinação (1ª troca de combinação depois da verificação). Guardado pela chave exata de _chave_fixos.
_CONE: dict = {}


def _cone_fixo(ch: dict, P: np.ndarray, kc=False) -> tuple:
    chave = _chave_fixos(ch, P, None, None, False, kc)
    r = _CONE.get(chave) if chave is not None else None
    if r is None:
        r = _cone_calc(ch, P)
        if chave is not None:
            if len(_CONE) > 1024:
                _CONE.clear()
            _CONE[chave] = r
    return r


def _cone_calc(ch: dict, P: np.ndarray) -> tuple:
    """(hef', ANc/ANco limitado, ψed,N, ψc,N, ψcp,N, Nb) — os fatores na ordem da conta de cone()."""
    c = G.bordas(ch, P)
    hef = hef_efetiva(ch, P, c)
    lado = {f: 1.5 * hef if v is None else min(1.5 * hef, max(v, 0.0)) for f, v in c.items()}
    lx = float(P[:, 0].max() - P[:, 0].min())
    ly = float(P[:, 1].max() - P[:, 1].min())
    ANc = (lx + lado["-x"] + lado["+x"]) * (ly + lado["-y"] + lado["+y"])
    ANco = 9.0 * hef * hef
    ca = G.c_min(ch, P)
    psi_ed = 1.0 if ca is None or ca >= 1.5 * hef else 0.7 + 0.3 * max(ca, 0.0) / (1.5 * hef)
    psi_c = 1.0 if ch["fissurado"] else (1.25 if ch["tipo"] == "pre" else 1.4)
    psi_cp = 1.0
    cmin = G.c_min(ch)
    if ch["tipo"] == "pos" and not ch["fissurado"] and cmin is not None:
        cac = 4.0 * float(ch["hef"])
        psi_cp = 1.0 if cmin >= cac else max(cmin, 1.5 * hef) / cac
    return hef, min(ANc, len(P) * ANco) / ANco, psi_ed, psi_c, psi_cp, _nb(ch, hef)


def _vcb(ch, ca1: float, da: float) -> float:
    """Vcbg (N) de uma fila paralela à borda a ca1 da borda, todo o corte para a borda."""
    fc = _fc(ch)
    le = min(float(ch["hef"]), 8.0 * da)
    Vb = min(0.6 * (le / da) ** 0.2 * math.sqrt(da), 3.7) * math.sqrt(fc) * ca1 ** 1.5
    ny, sy = int(ch["linhas"]), float(ch["sy"])
    ha = ch.get("ha")
    prof = 1.5 * ca1 if not ha else min(1.5 * ca1, float(ha))
    AVc = min((ny - 1) * sy + 3.0 * ca1, ny * 3.0 * ca1) * prof
    psi_c = 1.0 if ch["fissurado"] else 1.4
    psi_h = max(1.0, math.sqrt(1.5 * ca1 / float(ha))) if ha else 1.0
    return AVc / (4.5 * ca1 * ca1) * psi_c * psi_h * Vb


def _vcb_fila(ch, fila: dict, da: float) -> float:
    """Vcbg (N) de uma fila do ressalto (nucleo/chumbadores_geom.linhas_corte), todo o corte para a face: AVc com a
    largura cortada pelas faces laterais (ca2) e profundidade min(1,5·ca1; ha); ψed,V = 0,7 + 0,3·ca2/(1,5·ca1);
    peça estreita (ca2 dos dois lados e ha < 1,5·ca1): ca1 = max(ca2,max/1,5; ha/1,5; s/3) (17.7.2.1.2)."""
    ha = float(ch["ha"])
    ca1, (c2a, c2b), ao = fila["ca1"], fila["c2"], fila["ao_longo"]
    if max(c2a, c2b) < 1.5 * ca1 and ha < 1.5 * ca1:
        s = float(np.diff(np.unique(np.round(ao, 6))).max()) if len(np.unique(np.round(ao, 6))) > 1 else 0.0
        ca1 = min(ca1, max(max(c2a, c2b) / 1.5, ha / 1.5, s / 3.0))
    le = min(float(ch["hef"]), 8.0 * da)
    Vb = min(0.6 * (le / da) ** 0.2 * math.sqrt(da), 3.7) * math.sqrt(_fc(ch)) * ca1 ** 1.5
    larg = float(ao.max() - ao.min()) + min(1.5 * ca1, max(c2a, 0.0)) + min(1.5 * ca1, max(c2b, 0.0))
    AVc = min(larg * min(1.5 * ca1, ha), fila["n"] * 4.5 * ca1 * ca1)
    c2 = min(c2a, c2b)
    psi_ed = 1.0 if c2 >= 1.5 * ca1 else 0.7 + 0.3 * max(c2, 0.0) / (1.5 * ca1)
    psi_c = 1.0 if ch["fissurado"] else 1.4
    psi_h = max(1.0, math.sqrt(1.5 * ca1 / ha))
    return AVc / (4.5 * ca1 * ca1) * psi_ed * psi_c * psi_h * Vb


def lateral_ressalto(ch: dict, P: np.ndarray, abrg: float) -> np.ndarray:
    """φ·Nsb (N) de cada chumbador do ressalto (inf = não se aplica: hef ≤ 2,5·ca1), 17.6.4.1: Nsb = 13·ca1·√Abrg·
    λa·√f'c, × (1 + ca2/ca1)/4 com ca2 < 3·ca1 (sem o acréscimo de grupo — a favor da segurança)."""
    out = np.full(len(P), np.inf)
    for i, p in enumerate(P):
        ca1, ca2 = G.bordas_ponto(ch, p)
        if ca1 is None or float(ch["hef"]) <= 2.5 * ca1 or ca1 <= 0:
            continue
        Nsb = 13.0 * ca1 * math.sqrt(abrg) * math.sqrt(_fc(ch))
        if ca2 is not None and ca2 < 3.0 * ca1:
            Nsb *= (1.0 + max(ca2, ca1) / ca1) / 4.0
        out[i] = 0.70 * Nsb
    return out


def resistencias(ch: dict, f: dict) -> dict:
    """φ·resistência (N) de cada verificação para as forças f (de forcas()): {chave: φRn} — None = não se aplica
    ou não dá para calcular (pullout pós-instalado sem Np do fabricante)."""
    da, ase, abrg = D.diametro(ch["d"])
    _, fya, futa, ductil = D.material(ch["material"])
    futa = min(futa, 860.0, 1.9 * fya if fya else 860.0)
    fc = _fc(ch)
    pre = ch["tipo"] == "pre"
    phi_n_aco, phi_v_aco = (0.75, 0.65) if ductil else (0.65, 0.60)
    phi_n_conc = 0.70 if pre else 0.65
    out = {"aco_tracao": phi_n_aco * ase * futa,
           "aco_corte": phi_v_aco * 0.6 * ase * futa * (0.8 if ch.get("graute") else 1.0)}
    P, T = f["P"], f["T"]
    trac = T > 1e-9
    kc = _chave_ch(ch)
    out["cone"] = phi_n_conc * cone(ch, P[trac], T[trac], kc) if trac.any() else phi_n_conc * cone(ch, P, None, kc)
    if VG.e_vergalhao(ch):
        out["pullout"] = VG.pullout(ch, fc)                         # gancho ou aderência da barra reta
    elif pre:
        out["pullout"] = phi_n_conc * (1.0 if ch["fissurado"] else 1.4) * 8.0 * abrg * fc
    else:
        out["pullout"] = phi_n_conc * float(ch["np"]) * 1e3 if ch.get("np") else None
    if G.soldado(ch):
        return _ressalto(ch, f, out, da, abrg, pre, kc)
    borda = ch.get("borda")
    out["lateral"] = None
    if pre and abrg > 0 and borda is not None and float(ch["hef"]) > 2.5 * float(borda):
        ca1 = float(borda)
        Nsb = 13.0 * ca1 * math.sqrt(abrg) * math.sqrt(fc)
        s = (int(ch["linhas"]) - 1) * float(ch["sy"])
        out["lateral"] = 0.70 * Nsb * ((1.0 + s / (6.0 * ca1)) if 0 < s < 6.0 * ca1 else 1.0)
    out["borda"] = None
    if borda is not None:
        perto = _vcb(ch, float(borda), da)
        longe = _vcb(ch, float(borda) + (int(ch["colunas"]) - 1) * float(ch["sx"]), da)
        out["borda"] = 0.70 * min(perto, longe)
    kcp = 1.0 if float(ch["hef"]) < 65.0 else 2.0
    out["pryout"] = 0.70 * kcp * cone(ch, P, None, kc)
    return out


def _ressalto(ch, f, out, da, abrg, pre, kc=False) -> dict:
    """Lateral (por chumbador, "lateral_vet") e borda ao corte (pior fila de cada face) no ressalto e na laje."""
    P = f["P"]
    chave = _chave_fixos(ch, P, da, abrg, pre, kc)
    fixos = _FIXOS.get(chave) if chave is not None else None
    if fixos is None:
        fixos = _fixos_ressalto(ch, P, da, abrg, pre)
        if chave is not None:
            if len(_FIXOS) > 256:
                _FIXOS.clear()
            _FIXOS[chave] = fixos
    out.update(fixos)
    if "lateral_vet" in fixos:
        out["lateral_vet"] = fixos["lateral_vet"].copy()
    return out


# Lateral, borda ao corte e pryout do ressalto dependem só do chumbador e das posições, não das forças (tempo r62:
# eram refeitos para cada combinação — 24 apoios × 87 combinações = 1,2 s a cada resultado novo dos chumbadores).
_FIXOS: dict = {}


def _chave_ch(ch: dict):
    """Parte do chumbador da chave: (nome, tipo, valor) na ordem do dicionário — float pelo repr (-0.0 ≠ 0.0), listas
    (pontos do grupo de ressalto) como tuplas do mesmo jeito; None = algum valor que não é escalar simples nem lista
    deles (sem guardar). Outra ordem das chaves só deixa de achar (r63: sem sorted nem repr de tudo, ~3× mais
    rápida; o grupo de ressalto, com "pontos", não era guardado)."""
    try:
        return tuple((k, type(v), _valor(v)) for k, v in ch.items())
    except TypeError:
        return None


def _valor(v):
    if isinstance(v, float):
        return repr(v)
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, (list, tuple)):
        return tuple((type(x), _valor(x)) for x in v)
    raise TypeError(type(v).__name__)


def _chave_fixos(ch: dict, P: np.ndarray, da, abrg, pre, kc=False):
    """Chave exata (chumbador por _chave_ch, posições pelos bytes); None = sem guardar. kc = _chave_ch(ch) já feita."""
    kc = _chave_ch(ch) if kc is False else kc
    if kc is None:
        return None
    P = np.ascontiguousarray(P)
    return kc, P.dtype.str, P.shape, P.tobytes(), repr(da), repr(abrg), bool(pre)


def _fixos_ressalto(ch, P, da, abrg, pre) -> dict:
    out = {"lateral": None}
    if pre and abrg > 0:                                            # vergalhão (sem cabeça): não se aplica
        vet = lateral_ressalto(ch, P, abrg)
        if np.isfinite(vet).any():
            out["lateral"], out["lateral_vet"] = float(vet.min()), vet
    filas = G.linhas_corte(ch, P)
    out["borda"] = 0.70 * min(_vcb_fila(ch, x, da) for x in filas) if filas else None
    kcp = 1.0 if float(ch["hef"]) < 65.0 else 2.0
    out["pryout"] = 0.70 * kcp * cone(ch, P)
    return out


def razoes(ch: dict, f: dict) -> dict:
    """{chave: razão} de cada verificação (None = não verificada), com a interação 17.8."""
    phi = resistencias(ch, f)
    T, V, P = f["T"], f["V"], f["P"]
    sol = {"aco_tracao": T.max(), "cone": T.sum(), "pullout": T.max(), "aco_corte": V.max(), "borda": V.sum(),
           "pryout": V.sum()}
    if phi.get("lateral_vet") is not None:
        sol["lateral"] = float((T / phi["lateral_vet"]).max()) * phi["lateral"]   # razão = max(Ti/φNsb,i)
    elif phi["lateral"] is not None:
        borda_col = np.isclose(P[:, 0], P[:, 0].max())
        s = (int(ch["linhas"]) - 1) * float(ch["sy"])
        sol["lateral"] = T[borda_col].sum() if 0 < s < 6.0 * float(ch["borda"]) else T[borda_col].max()
    r = {k: (float(sol[k]) / phi[k] if phi.get(k) else None) for k in ROTULOS if k != "interacao"}
    rN = max([r[k] for k in TRACAO if r[k] is not None], default=0.0)
    rV = max([r[k] for k in CORTE if r[k] is not None], default=0.0)
    r["interacao"] = (rN + rV) / 1.2 if rN > 0.2 and rV > 0.2 else None
    return r
