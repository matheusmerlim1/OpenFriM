"""Verificação AISC 360-16 (ASD/LRFD) reproduzindo o Steel Frame Design do SAP2000 (manual SFD-AISC-360-16).

Padrões do SAP2000 sem sobrescritas (Direct Analysis): K = 1, comprimentos destravados = comprimento da barra (objeto
frame, entre juntas), Cb pela eq. F1-1 com os momentos M3 a 1/4, 1/2 e 3/4 da barra (≤ 3,0), interação H1-1;
seção circular: SRSS de M2 e M3 antes da interação. Esforços de entrada na convenção do SAP2000 (P > 0 tração),
unidades N e mm.

Seções: "I/Wide Flange", "Channel", "Pipe", "Angle" (cantoneira simples: nucleo/normas/aisc_cantoneira.py),
"Double Angle" (dupla cantoneira: nucleo/normas/aisc_dupla_cantoneira.py) e "Box/Tube" (tubo retangular:
nucleo/normas/aisc_tubo_ret.py). Classes: compacta/não compacta/esbelta (Tab. B4.1a/b); E7 para alma esbelta
em compressão; F2/F3 (I e U, eixo forte), F6 (eixo fraco), F8 (tubo circular).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import aisc_h1 as H1
from .aisc_esbeltez import _area_efetiva_alma, _largura_efetiva, _laminado, lr_mesa, perfil_s
from .aisc_f4 import alma_nao_compacta, flexao_f4_f5
from .g_torcao import G_AISC                        # G da torção (11 200 ksi) como o SAP2000 (erros-29/30)
from .sobrescritas import cb_da_secao

REEXPORTADOS = (_largura_efetiva,)                  # passo a passo (nucleo.passo.aisc) lê por aqui
# "tr": ruptura da tração (D2-2) — o SAP2000 26 divide o Pnt SOBRESCRITO por 2,00 (erros-29/30, medido)
OMEGA = {"t": 1.67, "c": 1.67, "b": 1.67, "v": 1.67, "v_laminado_I": 1.50, "tr": 2.00}
PHI = {"t": 0.90, "c": 0.90, "b": 0.90, "v": 0.90, "v_laminado_I": 1.00, "tr": 0.75}


@dataclass
class Secao:
    nome: str
    forma: str                 # "I/Wide Flange" | "Channel" | "Pipe"
    d: float                   # altura (t3) ou Ø externo
    bf: float = 0.0            # largura da mesa (t2)
    tf: float = 0.0
    tw: float = 0.0            # alma; no tubo, parede
    A: float = 0.0
    Ix: float = 0.0            # eixo forte (I33)
    Iy: float = 0.0            # eixo fraco (I22)
    J: float = 0.0
    Cw: float = 0.0
    Sx: float = 0.0
    Sy: float = 0.0
    Zx: float = 0.0
    Zy: float = 0.0
    # U: distância centroide–centro de cisalhamento (perpendicular ao eixo de simetria)
    xo: float = 0.0
    Aw2: float = 0.0           # área de cisalhamento (eixo 2)
    Aw3: float = 0.0
    I23: float = 0.0           # produto de inércia nos eixos 2-3 (cantoneira: eixos principais girados)
    conjunto: bool = False     # feixe de tubos em ação conjunta (nucleo.feixe_conjunto): I33 ≠ I22, flexão por eixo
    # comprimento destravado ÷ comprimento da barra (como XLMajor, XLMinor e XLLTB do SAP2000;
    # nucleo.normas.destravado):
    kx: float = 1.0            # flambagem em torno do eixo forte (x = 33)
    ky: float = 1.0            # flambagem em torno do eixo fraco (y = 22)
    kz: float = 1.0            # torção / flexo-torção e flambagem lateral com torção (FLT)
    composto: dict | None = None   # perfil composto (General com as partes): CompostoDados (nucleo.normas.composto)
    dis: float = 0.0           # dupla cantoneira: afastamento entre as costas (mm)
    soldado: bool = False      # I/U fora da biblioteca do SAP2000: mesa como perfil SOLDADO (Tab. B4.1b caso 11)
    cw_mesas: bool = False     # perfil S da AISC16M: Cw do r_ts pelas mesas retangulares (cw_flt, erros-21)
    cb_fixo: float = 0.0       # Cb sobrescrito no SAP2000; xl_cb: XLLTB < 1 sobrescrito (nucleo/normas/sobrescritas)
    xl_cb: float = 1.0
    cm_fixo: tuple = (0.0, 0.0)  # (Cm33, Cm22) sobrescritos (ASD 89 / API; 0 = do programa)
    cap_fixo: tuple = (0.0, 0.0, 0.0, 0.0)  # capacidades sobrescritas (sobrescritas.cap; 0 = do programa)
    r33: float = 0.0           # raios de giração fixos (seção não prismática: R33/R22 lineares, como o SAP2000)
    r22: float = 0.0

    @property
    def rx(self):
        return self.r33 or math.sqrt(self.Ix / self.A)

    @property
    def ry(self):
        return self.r22 or math.sqrt(self.Iy / self.A)

    @classmethod
    def do_sap(cls, s: dict) -> "Secao":
        forma = s["Shape"]
        sy = min(s.get("S22Left") or 0, s.get("S22Right") or 0) or s.get("S22Left") or s.get("S22") or 0
        sx = min(s["S33Top"], s["S33Bot"]) if "S33Top" in s else s["S33"]     # versões do SAP sem Top/Bot
        sec = cls(nome=s["SectionName"], forma=forma, d=s["t3"], bf=s.get("t2", 0.0), tf=s.get("tf", 0.0),
                  tw=s.get("tw", 0.0), A=s["Area"], Ix=s["I33"], Iy=s["I22"], J=s["TorsConst"],
                  Cw=s.get("Cw", 0.0) or 0.0,
                  Sx=sx, Sy=sy, Zx=s["Z33"], Zy=s["Z22"],
                  Aw2=s.get("AS2", 0.0), Aw3=s.get("AS3", 0.0), I23=float(s.get("I23", 0.0) or 0.0),
                  dis=float(s.get("dis", 0.0) or 0.0),
                  conjunto=str(s.get("Conjunto", "")).lower() in ("sim", "yes", "true", "1"))
        if forma == "Circle":                     # barra redonda maciça = tubo de parede d/2 (F11-1, E3; erros-33)
            sec.forma, sec.tw, sec.bf = "Pipe", sec.d / 2, sec.d
        elif forma == "Double Channel":            # bf = largura de UMA U (SngChnWid do SAP2000)
            sec.bf = float(s.get("SngChnWid") or (sec.bf - sec.dis) / 2)
        if forma == "General" and s.get("Composto"):
            from .composto import dados
            sec.composto = dados(s)
        if not sec.Cw and forma == "I/Wide Flange":
            sec.Cw = sec.Iy * (sec.d - sec.tf) ** 2 / 4          # .$2k sem Cw: perfil I duplamente simétrico
        if forma == "I/Wide Flange":                              # I fora da biblioteca: SOLDADO (erros-14)
            sec.soldado = not _laminado(s)
            sec.cw_mesas = perfil_s(s)
        if forma == "Channel":
            # x̄ (centroide a partir das costas da alma) e eo (centro de cisalhamento a partir do eixo da alma)
            b, tf, tw, d = sec.bf, sec.tf, sec.tw, sec.d
            h = d - tf
            bp = b - tw / 2
            eo = 3 * bp**2 * tf / (6 * bp * tf + h * tw)
            xbar = (2 * b * tf * b / 2 + (d - 2 * tf) * tw * tw / 2) / (2 * b * tf + (d - 2 * tf) * tw)
            sec.xo = eo + (xbar - tw / 2)
            sec.soldado = not _laminado(s)
        return sec


@dataclass
class Resultado:
    razao: float = 0.0
    tipo: str = ""            # equação que governou
    estacao: float = 0.0
    combo: str = ""
    detalhes: dict = field(default_factory=dict)


def _fcr_flexao(Fy, Fe):
    return Fy * 0.658 ** (Fy / Fe) if Fy / Fe <= 2.25 else 0.877 * Fe


def compressao(sec: Secao, E, G, Fy, L) -> tuple[float, dict]:
    """Pn (cap. E), K = 1; Lcx = kx·L, Lcy = ky·L, Lcz = kz·L (comprimentos destravados por eixo, como o SAP2000)."""
    Lx, Ly, L = sec.kx * L, sec.ky * L, sec.kz * L
    Fex = math.pi**2 * E / (Lx / sec.rx) ** 2
    Fey = math.pi**2 * E / (Ly / sec.ry) ** 2
    Fe = min(Fex, Fey)
    modo = "E3"
    if sec.forma in ("I/Wide Flange", "Double Channel") and sec.Cw > 0:
        Fet = (math.pi**2 * E * sec.Cw / L**2 + G * sec.J) / (sec.Ix + sec.Iy)
        if Fet < Fe:
            Fe, modo = Fet, "E4 (torção)"
    elif sec.forma == "Channel":
        ro2 = sec.xo**2 + (sec.Ix + sec.Iy) / sec.A
        H = 1 - sec.xo**2 / ro2
        Fez = (math.pi**2 * E * sec.Cw / L**2 + G * sec.J) / (sec.A * ro2)
        # U: eixo de simetria = eixo forte (x) → acoplamento flexão em x + torção (E4-3 com x no lugar de y)
        Fexz = (Fex + Fez) / (2 * H) * (1 - math.sqrt(1 - 4 * Fex * Fez * H / (Fex + Fez) ** 2))
        if Fexz < Fe:
            Fe, modo = Fexz, "E4 (flexo-torção)"
    Fcr = _fcr_flexao(Fy, Fe)
    if sec.forma == "Pipe":
        dt = sec.d / sec.tw
        if dt > 0.11 * E / Fy:      # E7.2: tubo esbelto
            Ae = sec.A * (0.038 * E / (Fy * dt) + 2 / 3)
        else:
            Ae = sec.A
    else:
        Ae = _area_efetiva_alma(sec, E, Fy, Fcr)
    return Fcr * Ae, {"Fe": Fe, "Fcr": Fcr, "Ae": Ae, "modo": modo}


def flexao_forte(sec: Secao, E, G, Fy, Lb, Cb) -> tuple[float, dict]:
    """Mnx: F2 (I e U compactos), F3 (mesa não compacta), F4/F5 (I com alma não compacta/esbelta), F8 (tubo)."""
    Mp = Fy * sec.Zx
    if sec.forma == "Pipe":
        dt = sec.d / sec.tw
        if dt <= 2.0 + 1e-9:        # barra redonda MACIÇA: F11-1, Mn = Mp ≤ 1,6·My (o SAP2000 a dimensiona como
            return min(Mp, 1.6 * Fy * sec.Sx), {"eq": "F11-1"}       # Circle; Z/S = 1,70 → −6 %; erros-10)
        if dt <= 0.07 * E / Fy:
            return Mp, {"eq": "F8-1"}
        if dt <= 0.31 * E / Fy:
            return (0.021 * E / dt + Fy) * sec.Sx, {"eq": "F8-2"}
        return 0.33 * E / dt * sec.Sx, {"eq": "F8-3"}
    if sec.forma == "Rectangular":                     # barra retangular maciça: F11 (erros-33)
        return _f11(sec, E, Fy, Lb, Cb, Mp)
    if alma_nao_compacta(sec, E, Fy):                  # I com alma não compacta/esbelta: F4/F5 (erros-14)
        return flexao_f4_f5(sec, E, Fy, Lb, Cb, 0.38 * math.sqrt(E / Fy), lr_mesa(sec, E, Fy))
    h0 = sec.d - sec.tf
    if sec.forma == "Channel":
        c = h0 / 2 * math.sqrt(sec.Iy / sec.Cw)
        lam_f = sec.bf / sec.tf
    elif sec.forma == "Double Channel":                # duplamente simétrica (c = 1), mesa = a de uma U
        c, lam_f = 1.0, sec.bf / sec.tf
    else:
        c = 1.0
        lam_f = sec.bf / (2 * sec.tf)
    rts = math.sqrt(math.sqrt(sec.Iy * cw_flt(sec, h0)) / sec.Sx)
    Lp = 1.76 * sec.ry * math.sqrt(E / Fy)
    jc = sec.J * c / (sec.Sx * h0)
    Lr = 1.95 * rts * E / (0.7 * Fy) * math.sqrt(jc + math.sqrt(jc**2 + 6.76 * (0.7 * Fy / E) ** 2))
    if Lb <= Lp:
        Mltb1, eq = Mp, "F2-1"
    elif Lb <= Lr:
        Mltb1, eq = Mp - (Mp - 0.7 * Fy * sec.Sx) * (Lb - Lp) / (Lr - Lp), "F2-2"
    else:
        Mltb1, eq = math.pi**2 * E / (Lb / rts) ** 2 * math.sqrt(1 + 0.078 * jc * (Lb / rts) ** 2) * sec.Sx, "F2-3"
    Mltb = Mp if eq == "F2-1" else min(Mp, Cb * Mltb1)      # FLT com Cb = 1 (Mltb1) × Cb, limitada a Mp
    # flambagem local da mesa (F3)
    lp, lr = 0.38 * math.sqrt(E / Fy), lr_mesa(sec, E, Fy)
    Mflb = Mp
    if lam_f > lp:
        if lam_f <= lr:
            Mflb = Mp - (Mp - 0.7 * Fy * sec.Sx) * (lam_f - lp) / (lr - lp)
        else:
            h = sec.d - 2 * sec.tf
            kc = min(max(4 / math.sqrt(h / sec.tw), 0.35), 0.76)
            Mflb = 0.9 * E * kc * sec.Sx / lam_f**2
    Mn = min(Mltb, Mflb)
    return Mn, {"eq": eq if Mltb <= Mflb else "F3", "Lp": Lp, "Lr": Lr, "Cb": Cb, "Mp": Mp, "Mltb1": Mltb1,
                "Mflb": Mflb}


def _f11(sec: Secao, E, Fy, Lb, Cb, Mp) -> tuple[float, dict]:
    """Barra retangular maciça em torno do eixo forte (F11, d = altura t3, t = largura t2): Mp ≤ 1,6·My até
    Lb·d/t² = 0,08·E/Fy, F11-2 até 1,9·E/Fy, F11-3 acima — Cb × a FLT, limitada a Mp (como o SAP2000 26)."""
    My = Fy * sec.Sx
    Mp = min(Mp, 1.6 * My)
    lam = Lb * sec.d / sec.bf ** 2 if sec.d > sec.bf else 0.0     # em torno do eixo menor: sem FLT
    if lam <= 0.08 * E / Fy:
        Mltb1, eq = Mp, "F11-1"
    elif lam <= 1.9 * E / Fy:
        Mltb1, eq = (1.52 - 0.274 * lam * Fy / E) * My, "F11-2"
    else:
        Mltb1, eq = 1.9 * E / lam * sec.Sx, "F11-3"
    Mn = Mp if eq == "F11-1" else min(Mp, Cb * Mltb1)
    return Mn, {"eq": eq, "Cb": Cb, "Mp": Mp, "Mltb1": Mltb1, "Mflb": Mp}


def eixo_fraco(sec: Secao) -> Secao:
    """Feixe em ação conjunta: a mesma seção com as propriedades do eixo 2 no lugar das do eixo 3."""
    from dataclasses import replace
    return replace(sec, Ix=sec.Iy, Sx=sec.Sy, Zx=sec.Zy) if sec.conjunto else sec


def flexao_fraca(sec: Secao, E, Fy, edicao: int = 16) -> tuple[float, dict]:
    """Mny pela F6; mesa esbelta Fcr = 0,69·E/λ² (360-16, F6-4) ou 0,70·E/λ² (360-22, como o SAP2000: erros-14)."""
    if sec.forma == "Pipe":
        return flexao_forte(eixo_fraco(sec), E, 0, Fy, 0, 1)
    if sec.forma == "Rectangular":                     # F11-1 (eixo menor: sem flambagem lateral)
        return min(Fy * sec.Zy, 1.6 * Fy * sec.Sy), {"eq": "F11-1"}
    lam = sec.bf / sec.tf if sec.forma in ("Channel", "Double Channel") else sec.bf / (2 * sec.tf)
    lp, lr = 0.38 * math.sqrt(E / Fy), lr_mesa(sec, E, Fy)
    Mp = min(Fy * sec.Zy, 1.6 * Fy * sec.Sy)
    if lam <= lp:
        return Mp, {"eq": "F6-1"}
    if lam <= lr:
        return Mp - (Mp - 0.7 * Fy * sec.Sy) * (lam - lp) / (lr - lp), {"eq": "F6-2"}
    return (0.69 if edicao < 22 else 0.70) * E / lam**2 * sec.Sy, {"eq": "F6-3"}


def faixa_momento(lam, lp, lr, Mpl, Mr, Mcr_fn, Cb=1.0):
    """Momento resistente pela esbeltez: Mpl até lp, reta Mpl → Mr (× Cb) até lr, Mcr_fn(lam) acima — sempre ≤ Mpl
    (NBR 8800 Anexo G e caixão de nucleo/normas/composto)."""
    if lam <= lp:
        return Mpl
    if lam <= lr:
        return min(Cb * (Mpl - (Mpl - Mr) * (lam - lp) / (lr - lp)), Mpl)
    return min(Mcr_fn(lam), Mpl)


def cw_flt(sec, h0: float) -> float:
    """Cw do r_ts da F2. Perfil S da AISC16M: pelas mesas retangulares, tf·bf³·h0²/24, como o SAP2000 26 (erros-21:
    com o Cw tabelado — mesas inclinadas, 21–24 % maior — o Mc da FLT elástica saía 5–6 % abaixo). W, HP, U e
    perfis fora da biblioteca: o Cw da seção (o SAP2000 usa o tabelado / o das dimensões; test_razoes_sap)."""
    if sec.cw_mesas and sec.tf > 0 and sec.bf > 0:
        return sec.tf * sec.bf ** 3 * h0 ** 2 / 24
    return sec.Cw


def cb(momentos: list[tuple[float, float]], L: float) -> float:
    """Eq. F1-1 com M3 interpolado a 1/4, 1/2, 3/4 de [0, L]; momentos = [(x, M)]. Mmax = o maior entre as pontas e
    MA, MB, MC, como o SAP2000 (24/dez, medido no SAP2000 26: viga com o pico entre os quartos — Cb 1,1824 no SAP2000,
    1,1998 com o pico das estações)."""
    ms = [m for _, m in momentos]
    if max(map(abs, ms)) < 1e-9:
        return 1.0
    xs = [x for x, _ in momentos]
    n1 = len(xs) - 1
    MA, MB, MC = abs(_m_em(xs, ms, n1, L * 0.25)), abs(_m_em(xs, ms, n1, L * 0.5)), abs(_m_em(xs, ms, n1, L * 0.75))
    Mmax = max(abs(ms[0]), abs(ms[-1]), MA, MB, MC)
    if Mmax < 1e-9:
        return 1.0
    return min(12.5 * Mmax / (2.5 * Mmax + 3 * MA + 4 * MB + 3 * MC), 3.0)


def pares(xs, m3s) -> list:
    """[(x, M3)] do cb com floats do Python (r42 de tempo): as fatias numpy do lote viravam np.float64 um a um e cada
    conta do cb saía ~3× mais lenta. float64 do numpy e float do Python fazem as mesmas contas (o mesmo Cb)."""
    return list(zip(xs.tolist() if hasattr(xs, "tolist") else xs, m3s.tolist() if hasattr(m3s, "tolist") else m3s))


def _m_em(xs: list, ms: list, n1: int, x: float):
    """M3 interpolado em x: o 1º trecho [xs[k], xs[k+1]] que contém x (fora de todos: o último valor). Função fora
    do cb (18/dez: era recriada em cada chamada — 265 mil por verificação no modelo grande); a mesma conta."""
    for k in range(n1):
        a, b = xs[k], xs[k + 1]
        if a <= x <= b:
            t = 0 if b == a else (x - a) / (b - a)
            return ms[k] + t * (ms[k + 1] - ms[k])
    return ms[-1]


def _fator(metodo: str, gama_m: float | None):
    """Multiplicador da resistência nominal por estado-limite: 1/γm (DNV), 1/Ω (ASD) ou φ (LRFD)."""
    if gama_m:
        return lambda k: 1 / gama_m
    return (lambda k: 1 / OMEGA[k]) if metodo == "ASD" else (lambda k: PHI[k])


def verificar_barra(sec: Secao, E: float, nu: float, Fy: float, L: float, estacoes: dict[str, list[dict]],
                    metodo: str = "ASD", gama_m: float | None = None, edicao: int = 16, **_) -> Resultado:
    """estacoes = {combo: [{"x", "P", "V2", "V3", "T", "M2", "M3"} em N, N·mm]} → razão PMM máxima (H1-1).
    gama_m: resistência nominal ÷ γm em todos os estados-limites (DNV-OS-C101 Tab. 2), no lugar de φ/Ω."""
    G = E / (2 * (1 + nu)) if gama_m else G_AISC    # AISC: 11 200 ksi como o SAP2000 (erros-29); DNV: do material
    fator = _fator(metodo, gama_m)
    if sec.forma == "Angle":                         # cantoneira simples: eixos principais (aisc_cantoneira)
        from nucleo.normas.aisc_cantoneira import verificar
        return verificar(sec, E, nu, Fy, L * max(sec.kx, sec.ky, sec.kz), estacoes, fator, Resultado, cb, edicao)
    if sec.forma == "Double Angle":                  # dupla cantoneira: E3/E4/E6/E7, F9 (aisc_dupla_cantoneira)
        from nucleo.normas.aisc_dupla_cantoneira import verificar as verificar_2l
        return verificar_2l(sec, E, nu, Fy, L * max(sec.kx, sec.ky, sec.kz), estacoes, fator, Resultado,
                            _.get("a_conector"), edicao)
    if sec.forma == "Tee":                           # T: E3/E4/E7, F9, H2-1 (aisc_tee, erros-33)
        from nucleo.normas.aisc_tee import verificar as verificar_t
        return verificar_t(sec, E, nu, Fy, L, estacoes, fator, Resultado, edicao)
    if sec.forma == "Box/Tube":                      # tubo retangular: E3/E7, F7, G4, H3 (aisc_tubo_ret)
        from nucleo.normas.aisc_tubo_ret import verificar as verificar_box
        return verificar_box(sec, E, nu, Fy, L, estacoes, fator, Resultado, edicao, cb)
    (Pnc, dc), (Mny, dy) = compressao(sec, E, G, Fy, L), flexao_fraca(sec, E, Fy, edicao)
    cc, ct, c3, c2 = sec.cap_fixo                    # capacidades sobrescritas no SAP2000 (erros-30)
    Pc_c, Pc_t = fator("c") * (cc or Pnc), (fator("tr") * ct if ct else fator("t") * Fy * sec.A)
    Mcy = fator("b") * (c2 or Mny)
    melhor = Resultado()
    for combo, pts in estacoes.items():
        Cb = cb_da_secao(sec, [(p["x"], p["M3"]) for p in pts], L, cb)
        Mnx, dx = flexao_forte(sec, E, G, Fy, sec.kz * L, Cb)
        Mcx = fator("b") * (c3 or Mnx)
        h1 = None if c3 else H1.constantes(sec, E, G, Fy, L, Cb, fator, metodo, gama_m, edicao)    # I: H1.2/H1.3
        for p in pts:
            P = p["P"]
            Pr, Pc = (-P, Pc_c) if P < 0 else (P, Pc_t)
            if sec.forma == "Pipe" and not sec.conjunto:
                Mrx, Mry = math.hypot(p["M2"], p["M3"]), 0.0
            else:
                Mrx, Mry = abs(p["M3"]), abs(p["M2"])
            if h1 is not None:
                r, eq, Mce, Cbe = H1.razao(P, Mrx, Mry, Pc_c, Pc_t, Mcx, Mcy, h1, Cb)
            else:
                a, Mce, Cbe = Pr / Pc, Mcx, Cb
                mx, my = Mrx / Mcx, (Mry / Mcy if Mcy else 0.0)
                if a >= 0.2:
                    r, eq = a + 8 / 9 * (mx + my), "H1-1a"
                else:
                    r, eq = a / 2 + mx + my, "H1-1b"
            if r > melhor.razao:
                melhor = Resultado(r, eq, p["x"], combo, {
                    "Pr": P, "Pc": Pc * (-1 if P < 0 else 1), "Mrx": Mrx, "Mcx": Mce, "Mry": Mry, "Mcy": Mcy,
                    "Cb": Cbe, "compressao": dc, "flexao_x": dx, "flexao_y": dy})
    return melhor


# r50 (organização): o lote (nucleo.normas.lote) em nucleo/normas/aisc360_lote.py — os nomes continuam aqui
from .aisc360_lote import SEM_TORCAO, preparar_lote, razoes_lote, razoes_lote_22  # noqa: E402
LOTE = (SEM_TORCAO, preparar_lote, razoes_lote, razoes_lote_22)
