"""Sobrescritas do dimensionamento de aço do SAP2000 (tabelas OVERWRITES - STEEL DESIGN - <código>) — erros-28.

Antes o programa ignorava essas tabelas SEM AVISO ao abrir um .$2k de terceiros: as razões saíam diferentes das do
SAP2000 sem nenhum alerta. Agora a leitura guarda os valores (m.sobrescritas_aco = {código: {barra: {campo: valor}}},
só os não padrão: número ≠ 0, texto ≠ "Program Determined"), o .$2k os grava de volta e a verificação aplica, na
tabela da norma escolhida, os campos de APLICADOS. Os demais campos preenchidos (Fy, capacidades, flecha, tipo de
pórtico…) e as tabelas de normas sem sobrescrita no programa (NBR, DNV) ficam com aviso na leitura.

Conferido no SAP2000 26 (sobrescritas pela OAPI, DesignSteel.AISC360_16.SetOverwrite; testes/bateria_sap_erros28):
- XLMajor/XLMinor/XLLTB substituem o comprimento destravado ÷ comprimento da barra (kx, ky, kz do programa);
- K2Major/K2Minor multiplicam os comprimentos de flambagem por flexão (cap. E); KLTB multiplica o da FLT e torção;
- K1Major/K1Minor e CmMajor/CmMinor só entram no B1, que o SAP2000 deixa = 1 na AISC 360 (análise direta): não mudam
  a razão (o programa também não);
- Fy (erros-29) substitui o Fy do material em todas as contas da barra (também a ASD 89/API);
- capacidades (erros-30): na 360 Pnc/Mn3/Mn2 ÷ Ω (1,67) e Pnt ÷ 2,00; com Mn3 sem as regras H1.2/H1.3 (Mc direto);
  na ASD 89/API Fa/Fb3/Fb2 substituem as admissíveis e Ft o 0,60·Fy do fa na tração (H2-1) — I, U e tubo circular;
- B1/B2 (erros-31; eram só aviso no erros-29): o SAP2000 26 separa M = Mnt + Mlt e P = Pnt + Plt pelo DesignType
  dos padrões e faz Mr = B1·Mnt + B2·Mlt, Pr = Pnt + B2·Plt (nucleo/normas/b1b2, aplicado em Projeto.verificar_aisc);
- Cb substitui o Cb da eq. F1-1; com XLLTB < 1 o SAP2000 calcula o Cb num trecho de comprimento XLLTB·L CENTRADO no
  meio da barra (medido: vigas biapoiadas de 6 m com XLLTB 0,3/0,4/0,5/0,7 — Cb 1,012146/1,021798/1,034483/1,168328)."""
from __future__ import annotations

PREFIXO = "OVERWRITES - STEEL DESIGN - "
CODIGO = {"AISC 360-16": "AISC 360-16", "AISC 360-22": "AISC 360-22",     # norma do programa → código do SAP2000
          "AISC ASD 1989": "AISC-ASD89", "API RP 2A-WSD": "API RP2A-WSD2014"}
# capacidades (erros-30): na 360 as nominais Pnc/Pnt/Mn3/Mn2 (o SAP2000 divide por Ω ou multiplica por φ), na ASD 89/API
# as tensões admissíveis Fa/Ft/Fb3/Fb2 (direto) — na ordem (compressão, tração, flexão 33, flexão 22) de cap()
CAP_360, CAP_ASD = ("Pnc", "Pnt", "Mn3", "Mn2"), ("Fa", "Ft", "Fb3", "Fb2")
_360 = ("XLMajor", "XLMinor", "XLLTB", "K2Major", "K2Minor", "KLTB", "Cb", "Fy") + CAP_360 + \
    ("B1Major", "B1Minor", "B2Major", "B2Minor") + \
    ("AreaRatio",)            # B1/B2 nos esforços (b1b2, erros-31); AreaRatio: ruptura Fu·An (pc_tracao, erros-40)
_ASD = ("XLMajor", "XLMinor", "XKMajor", "XKMinor", "CmMajor", "CmMinor", "Cb", "Fy") + CAP_ASD
APLICADOS = {"AISC 360-16": _360, "AISC 360-22": _360, "AISC-ASD89": _ASD, "API RP2A-WSD2014": _ASD}
# AISC 360: K1/Cm só no B1 (= 1 no SAP2000), razão igual; DCLimit: o SAP2000 26 não muda a razão nem o Status (medido
# no erros-29: DCLimit 0,5 numa viga de razão 0,679 → "No Messages" e DCLimit 0,95 na PMM DETAILS)
SEM_EFEITO = ("K1Major", "K1Minor", "CmMajor", "CmMinor", "DCLimit")
CHAVE = ("Frame", "DesignSect")


def _padrao(v) -> bool:
    if isinstance(v, (int, float)):
        return v == 0
    return str(v).strip() in ("", "Program Determined", "None")


def ler(m, T: dict, rf, aviso) -> None:
    """Guarda em m.sobrescritas_aco as sobrescritas não padrão de todas as tabelas OVERWRITES - STEEL DESIGN e avisa o
    que o programa não aplica (por código: campo e nº de barras)."""
    out: dict = {}
    for nome, linhas in T.items():
        if not nome.startswith(PREFIXO):
            continue
        cod, por = nome[len(PREFIXO):], {}
        for r in linhas:
            vals = {k: v for k, v in r.items() if k not in CHAVE and not _padrao(v)}
            if not _padrao(r.get("DesignSect", "")):
                vals["DesignSect"] = r["DesignSect"]
            if vals and "Frame" in r:
                try:
                    por[rf(r["Frame"])] = vals
                except KeyError:
                    continue
        if por:
            out[cod] = por
    m.sobrescritas_aco = out
    m.codigo_aco_sap = str(((T.get("PROGRAM CONTROL") or [{}])[0]).get("SteelCode", "") or "")
    for cod, por in out.items():
        ap = set(APLICADOS.get(cod, ())) | (set(SEM_EFEITO) if cod.startswith("AISC 360") else set())
        cont: dict = {}
        for vals in por.values():
            for k in vals:
                if k not in ap:
                    cont[k] = cont.get(k, 0) + 1
        if cont:
            lista = ", ".join(f"{k} ({n})" for k, n in sorted(cont.items()))
            aviso(f"sobrescritas do dimensionamento de aço do SAP2000 ({cod}) não aplicadas pelo programa — as razões "
                  f"podem diferir das do SAP2000: {lista}")
        if cod in APLICADOS:
            aviso(f"sobrescritas do dimensionamento de aço do SAP2000 ({cod}) em {len(por)} barra(s) aplicadas na "
                  f"verificação por essa norma: {', '.join(APLICADOS[cod])}")


def da_barra(m, norma: str, f) -> dict:
    """{campo: valor} aplicáveis à barra f na norma do programa ({} sem sobrescrita)."""
    cod = CODIGO.get(norma)
    vals = ((getattr(m, "sobrescritas_aco", None) or {}).get(cod) or {}).get(f) or {}
    return {k: float(v) for k, v in vals.items() if k in APLICADOS.get(cod, ())}


def fatores(ow: dict, k: tuple, kk: tuple = (1.0, 1.0), asd: bool = False) -> tuple:
    """(kx, ky, kz) com as sobrescritas; k = comprimentos destravados ÷ L do programa, kk = (K33, K22) do ábaco (ASD 89
    / API). XL* e XK* substituem; K2*/KLTB (AISC 360) multiplicam. Na ASD 89/API (asd, sem XLLTB) o XLMinor é também
    o da FLT — medido no SAP2000 26: viga com XLMinor 0,5 → Fb33 109,2 → 148,9 MPa."""
    kx, ky, kz = k
    kx, ky = ow.get("XLMajor", kx), ow.get("XLMinor", ky)
    kz = ow.get("XLMinor", kz) if asd else ow.get("XLLTB", kz)
    k33, k22 = ow.get("XKMajor", kk[0]), ow.get("XKMinor", kk[1])
    return kx * k33 * ow.get("K2Major", 1.0), ky * k22 * ow.get("K2Minor", 1.0), kz * ow.get("KLTB", 1.0)


def cb_da_secao(sec, momentos, L: float, cb) -> float:
    """Cb da barra: o sobrescrito; com XLLTB < 1, a eq. F1-1 no trecho XLLTB·L centrado no meio da barra (como o
    SAP2000); senão cb(momentos, L)."""
    if getattr(sec, "cb_fixo", 0.0):
        return sec.cb_fixo
    xl = getattr(sec, "xl_cb", 1.0)
    if momentos and momentos[0][0] > 1e-9:            # end offsets: estações desde o nó I; Cb no livre (erros-37)
        x0 = momentos[0][0]
        momentos = [(x - x0, mm) for x, mm in momentos]
    if 0 < xl < 1 and momentos:
        return cb_trecho(momentos, L * (1 - xl) / 2, L * (1 + xl) / 2)
    return cb(momentos, L)


def cb_trecho(momentos, a: float, b: float) -> float:
    """Eq. F1-1 no trecho [a, b]: M3 interpolado nas pontas e nos quartos; Mmax = o maior dos cinco (≤ 3,0)."""
    from .aisc360_16 import _m_em
    xs, ms = [x for x, _ in momentos], [mm for _, mm in momentos]
    v = [abs(_m_em(xs, ms, len(xs) - 1, a + (b - a) * t)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
    Mmax = max(v)
    if Mmax < 1e-9:
        return 1.0
    return min(12.5 * Mmax / (2.5 * Mmax + 3 * v[1] + 4 * v[2] + 3 * v[3]), 3.0)


def codigo_s2k(m) -> str:
    """SteelCode do PROGRAM CONTROL ao gravar o .$2k. O SAP2000 26 só lê a tabela de sobrescritas do código corrente
    (medido no erros-29: com SteelCode="AISC 360-16" as tabelas da 360-22, ASD 89 e API abrem sem log e se PERDEM):
    o código lido do arquivo (se as sobrescritas forem dele ou não houver nenhuma); senão o único código das
    sobrescritas; senão o lido ou a 360-16."""
    lido = str(getattr(m, "codigo_aco_sap", "") or "")
    cods = sorted((getattr(m, "sobrescritas_aco", None) or {}).keys())
    if lido and (lido in cods or not cods):
        return lido
    if len(cods) == 1:
        return cods[0]
    return lido or "AISC 360-16"


def cb_asd_trecho(xs, m3s, L: float, xl: float, api: bool = False) -> float:
    """F1.3 no trecho destravado XLMinor·L CENTRADO no meio da barra (sobrescrita XLMinor < 1 do SAP2000; erros-29,
    medido no SAP2000 26: pilar com XLMinor 0,6 → Cb 2,074 → 1,790; viga com XLMinor 0,5 e o máximo dentro → 1,0):
    momentos interpolados nas pontas do trecho e as estações de dentro. API RP 2A: 1,0 (o SAP2000 26 dá Cb = 1 com
    XLMinor < 1 — o mesmo pilar 1,0 na API e 1,790 na ASD 89; a favor da segurança)."""
    if api:
        return 1.0
    import numpy as np
    from .asd89 import _cb_asd
    xs, ms = np.asarray(xs, float), np.asarray(m3s, float)
    o = np.argsort(xs, kind="stable")
    xs, ms = xs[o], ms[o]
    a, b = L * (1 - xl) / 2, L * (1 + xl) / 2
    dentro = (xs > a) & (xs < b)
    pts = [{"x": a, "M3": float(np.interp(a, xs, ms))}] + \
        [{"x": float(x), "M3": float(m)} for x, m in zip(xs[dentro], ms[dentro])] + \
        [{"x": b, "M3": float(np.interp(b, xs, ms))}]
    return _cb_asd(pts)


def cap(ow: dict, asd: bool) -> tuple:
    """(compressão, tração, flexão 33, flexão 22) sobrescritas da barra, 0,0 = do programa (CAP_360 / CAP_ASD)."""
    return tuple(float(ow.get(k, 0.0)) for k in (CAP_ASD if asd else CAP_360))


def xl_cb(ow: dict, asd: bool) -> float:
    """Fração do trecho do Cb sobrescrita (XLLTB na AISC 360; XLMinor na ASD 89/API, sem XLLTB — erros-29); 1,0 sem."""
    v = ow.get("XLMinor" if asd else "XLLTB", 1.0)
    return v if 0 < v < 1 else 1.0


def linhas_s2k(m, F) -> list[tuple[str, list[dict]]]:
    """[(tabela, [linhas])] para gravar de volta no .$2k (Frame com o nome do SAP2000)."""
    out = []
    for cod, por in sorted((getattr(m, "sobrescritas_aco", None) or {}).items()):
        linhas = [dict(Frame=F(f), **vals) for f, vals in sorted(por.items()) if f in m.barras]
        if linhas:
            out.append((PREFIXO + cod, linhas))
    return out


# Ω/φ das PREFERENCES - STEEL DESIGN - AISC 360-16 (Omega… no ASD, Phi… no LRFD; itens 6–12 da SetPreference) →
# chave de aisc360_16.OMEGA/PHI. Erros-40: o programa usava sempre os da norma — com OmegaB 1,80 a razão do SAP2000
# 26 sai 7,2 % acima (balanços de W, U, tubo, L, 2L e T em ASD e LRFD, testes/bateria_sap_erros40 pref_a/pref_l).
PREF_FATORES = {"B": "b", "C": "c", "TY": "t", "TF": "tr", "V": "v", "VRolledI": "v_laminado_I", "VT": "vt"}


def fatores_preferencias(pref: dict) -> tuple:
    """((método, ((chave, valor), …)), …) dos Ω (ASD) e φ (LRFD) das preferências diferentes dos padrão."""
    from .aisc360_16 import OMEGA, PHI
    out = []
    for met, pre, pad in (("ASD", "Omega", OMEGA), ("LRFD", "Phi", PHI)):
        vals = []
        for suf, k in PREF_FATORES.items():
            try:
                v = float(pref.get(pre + suf))
            except (TypeError, ValueError):
                continue
            if v > 0 and abs(v - pad[k]) > 1e-9:
                vals.append((k, v))
        if vals:
            out.append((met, tuple(vals)))
    return tuple(out)
