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
- Cb substitui o Cb da eq. F1-1; com XLLTB < 1 o SAP2000 calcula o Cb num trecho de comprimento XLLTB·L CENTRADO no
  meio da barra (medido: vigas biapoiadas de 6 m com XLLTB 0,3/0,4/0,5/0,7 — Cb 1,012146/1,021798/1,034483/1,168328)."""
from __future__ import annotations

PREFIXO = "OVERWRITES - STEEL DESIGN - "
CODIGO = {"AISC 360-16": "AISC 360-16", "AISC 360-22": "AISC 360-22"}     # norma do programa → código do SAP2000
APLICADOS = {"AISC 360-16": ("XLMajor", "XLMinor", "XLLTB", "K2Major", "K2Minor", "KLTB", "Cb"),
             "AISC 360-22": ("XLMajor", "XLMinor", "XLLTB", "K2Major", "K2Minor", "KLTB", "Cb")}
SEM_EFEITO = ("K1Major", "K1Minor", "CmMajor", "CmMinor")   # AISC 360: só no B1 (= 1 no SAP2000), razão igual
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
    for cod, por in out.items():
        ap = set(APLICADOS.get(cod, ())) | (set(SEM_EFEITO) if cod in APLICADOS else set())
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
                  f"verificação por essa norma (comprimentos destravados, K e Cb)")


def da_barra(m, norma: str, f) -> dict:
    """{campo: valor} aplicáveis à barra f na norma do programa ({} sem sobrescrita)."""
    cod = CODIGO.get(norma)
    vals = ((getattr(m, "sobrescritas_aco", None) or {}).get(cod) or {}).get(f) or {}
    return {k: float(v) for k, v in vals.items() if k in APLICADOS.get(norma, ())}


def fatores(ow: dict, k: tuple) -> tuple:
    """(kx, ky, kz) do programa com as sobrescritas: XL* substituem, K2*/KLTB multiplicam."""
    kx, ky, kz = k
    kx, ky, kz = ow.get("XLMajor", kx), ow.get("XLMinor", ky), ow.get("XLLTB", kz)
    return kx * ow.get("K2Major", 1.0), ky * ow.get("K2Minor", 1.0), kz * ow.get("KLTB", 1.0)


def cb_da_secao(sec, momentos, L: float, cb) -> float:
    """Cb da barra: o sobrescrito; com XLLTB < 1, a eq. F1-1 no trecho XLLTB·L centrado no meio da barra (como o
    SAP2000); senão cb(momentos, L)."""
    if getattr(sec, "cb_fixo", 0.0):
        return sec.cb_fixo
    xl = getattr(sec, "xl_cb", 1.0)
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


def linhas_s2k(m, F) -> list[tuple[str, list[dict]]]:
    """[(tabela, [linhas])] para gravar de volta no .$2k (Frame com o nome do SAP2000)."""
    out = []
    for cod, por in sorted((getattr(m, "sobrescritas_aco", None) or {}).items()):
        linhas = [dict(Frame=F(f), **vals) for f, vals in sorted(por.items()) if f in m.barras]
        if linhas:
            out.append((PREFIXO + cod, linhas))
    return out
