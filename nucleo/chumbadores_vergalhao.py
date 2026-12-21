"""Vergalhão como chumbador (21/dez, pedido "invés de chumbador pode ser um vergalhão afundado no concreto,
funcionando como chumbador"). Unidades SI: N, mm, MPa.

Barra nervurada CA-50 (NBR 7480; dados em nucleo/chumbadores_dados: série V8…V32, fy = 500 MPa, fu = 540 MPa)
concretada junto com o ressalto/bloco (sempre pré-concretado), com a ponta reta ou com gancho. A verificação é a do
ACI 318-19 Cap. 17 do genérico (nucleo/chumbadores_aci), com estas diferenças:
- aço (17.6.1 / 17.7.1.2 a): Ase = área nominal da barra, futa = 540 MPa; CA-50 tem alongamento mínimo de 8 %
  (< 14 %) → elemento de aço FRÁGIL (ACI 318-19 2.3): φ = 0,65 tração / 0,60 corte;
- cone (17.6.2) e pryout (17.7.3) com hef = embutimento; Nb = kc·√f'c·hef^1,5 (kc = 10) — a fórmula 3,9·hef^(5/3)
  (17.6.2.2.3) é só de pino/parafuso com cabeça e não se aplica;
- ruptura lateral (17.6.4) é de chumbador com cabeça: não se aplica;
- arrancamento (pullout):
  - com gancho: Np = 0,9·f'c·eh·da (17.6.3.2.2 b), eh limitado a 4,5·da (abaixo de 3·da o gancho não vale e a
    barra é calculada como reta), Npn = ψc,P·Np (1,4 não fissurado), φ = 0,70 (17.5.3, condição B);
  - reta: o ACI Cap. 17 não tem arrancamento de barra reta concretada → aderência pelo comprimento de ancoragem
    ld do ACI 318-19 25.4.2.4: ld = fy/(1,1·λ·√f'c)·ψt·ψe·ψs·ψg/((cb + Ktr)/db)·db ≥ 300 mm, com √f'c ≤ 8,3 MPa
    (25.4.1.4), ψt = 1,0 (barra vertical), ψe = 1,0 (sem pintura), ψs = 0,8 (db ≤ 19 mm) / 1,0, ψg = 1,15
    (fy = 500 MPa > 420 MPa, linha do Grau 550, a favor da segurança), Ktr = 0 (sem armadura transversal, condição
    B), cb = menor de (distância do centro da barra à face mais próxima; metade do menor espaçamento), (cb + Ktr)/db
    ≤ 2,5. A força que a barra ancora no embutimento hef é proporcional ao comprimento: φNp = φ·As·fy·min(1; hef/ld)
    com φ = 0,75 (o da armadura de ancoragem desenvolvida pelo Cap. 25, ACI 318-19 17.5.2.1). Com hef ≥ ld a
    barra está ancorada e o limite é o escoamento (As·fy).
A solda barra–tubo (ou barra–chapa) não é verificada; CA-50 só é soldável se especificado (CA-50 S)."""
from __future__ import annotations

import math

from nucleo import chumbadores_dados as D
from nucleo import chumbadores_geom as G

PHI_ADERENCIA, PHI_GANCHO = 0.75, 0.70
AVISO_SOLDA = "usar vergalhão soldável (CA-50 S) — solda barra–tubo não verificada"
ROTULOS = {"reto": "arrancamento por aderência (ACI 25.4.2.4)", "gancho": "arrancamento do gancho (17.6.3.2.2 b)"}
NOTA = ("Vergalhão CA-50 como chumbador (pré-concretado): ACI 318-19 Cap. 17 com Ase = área nominal, aço frágil "
        "(alongamento 8 % < 14 %), cone e pryout com hef = embutimento (kc = 10), sem ruptura lateral (barra sem "
        "cabeça). Arrancamento: gancho Np = 0,9·f'c·eh·da (17.6.3.2.2 b, 3·da ≤ eh ≤ 4,5·da, φ 0,70); barra reta "
        "pela aderência φ·As·fy·min(1; hef/ld), ld do ACI 318-19 25.4.2.4 (Ktr = 0, ψg 1,15, ≥ 300 mm; φ 0,75 "
        "como armadura de ancoragem, 17.5.2.1). Usar vergalhão soldável (CA-50 S); solda não verificada.")


def e_vergalhao(ch: dict) -> bool:
    """O chumbador é vergalhão (material CA-50, genérico)?"""
    return ch.get("material") == D.VERGALHAO and ch.get("produto") in (None, D.TODOS)


def normalizar(c: dict) -> None:
    """Confere ponta/eh e mantém material ⇔ diâmetro (no lugar): CA-50 → série do vergalhão e pré-concretado;
    outro material com diâmetro de vergalhão → o diâmetro padrão."""
    if c.get("ponta") not in D.PONTAS:
        raise ValueError(f"ponta do vergalhão desconhecida: {c.get('ponta')} (use {', '.join(D.PONTAS)})")
    c["eh"] = float(c["eh"]) if c.get("eh") not in (None, "") and float(c["eh"]) > 0 else None
    if c.get("produto") not in (None, D.TODOS):
        return
    if c["material"] == D.VERGALHAO:
        if not D.vergalhao(c["d"]):
            c["d"] = "V16"
        c["tipo"] = "pre"
    elif D.vergalhao(c["d"]):
        c["d"] = D.PADRAO["d"]


def eh_calculo(ch: dict) -> float | None:
    """eh do cálculo (mm): o digitado (None = 4,5·da) limitado a 4,5·da; None = gancho que não vale (eh < 3·da) ou
    barra reta."""
    if ch.get("ponta") != "gancho":
        return None
    da = D.diametro(ch["d"])[0]
    eh = 4.5 * da if not ch.get("eh") else float(ch["eh"])
    return None if eh < 3.0 * da - 1e-9 else min(eh, 4.5 * da)


def cb(ch: dict) -> float:
    """cb (mm) de 25.4.2.4: a menor de (centro da barra à face mais próxima; metade do menor espaçamento)."""
    c = G.c_min(ch)
    s = [v for _, v in G.espacamentos(ch) if v > 0]
    return min(math.inf if c is None else max(c, 0.0), min(s) / 2.0 if s else math.inf)


def ld(ch: dict) -> float:
    """Comprimento de ancoragem ld (mm) da barra reta tracionada, ACI 318-19 25.4.2.4 (λ = 1, Ktr = 0)."""
    db = D.diametro(ch["d"])[0]
    fy = D.material(D.VERGALHAO)[1]
    raiz = min(math.sqrt(float(ch["fc"])), 8.3)
    psi_s = 0.8 if db <= 19.0 else 1.0
    psi_g = 1.15 if fy > 420.0 else 1.0
    conf = min(cb(ch) / db, 2.5)
    return max(fy / (1.1 * raiz) * psi_s * psi_g / conf * db, 300.0)


def pullout(ch: dict, fc: float) -> float:
    """φ·Npn (N) de UMA barra: gancho (17.6.3.2.2 b) ou aderência da barra reta (25.4.2.4); fc = f'c do cálculo."""
    da, As, _ = D.diametro(ch["d"])
    eh = eh_calculo(ch)
    if eh is not None:
        return PHI_GANCHO * (1.0 if ch["fissurado"] else 1.4) * 0.9 * fc * eh * da
    fy = D.material(D.VERGALHAO)[1]
    return PHI_ADERENCIA * As * fy * min(1.0, float(ch["hef"]) / ld(ch))


def rotulos(base: dict, ch: dict) -> dict:
    """Rótulos do ACI com o arrancamento do vergalhão (aderência ou gancho)."""
    return {**base, "pullout": ROTULOS["gancho" if eh_calculo(ch) is not None else "reto"]}


def texto(ch: dict, n: int) -> str:
    """'4 × vergalhão Ø16 CA-50 com gancho, embutimento 250 mm (pré-concretado)'."""
    ponta = "com gancho" if ch.get("ponta") == "gancho" else "reto"
    return (f"{n} × vergalhão {D.texto_diametro(ch['d'])} CA-50 {ponta}, embutimento {float(ch['hef']):.0f} mm "
            f"({D.TIPOS_CURTO['pre']})")


def vista(ch: dict, n: int) -> str:
    """Começo do rótulo da vista 3D: '4×Ø16 CA-50 gancho hef 250'."""
    ponta = " gancho" if ch.get("ponta") == "gancho" else ""
    return f"{n}×{D.texto_diametro(ch['d'])} CA-50{ponta} hef {float(ch['hef']):.0f}"


def avisos(ch: dict) -> list[str]:
    """Gancho curto (eh < 3·da), barra reta sem o comprimento de ancoragem e a solda (CA-50 S)."""
    da = D.diametro(ch["d"])[0]
    out = []
    if ch.get("ponta") == "gancho" and eh_calculo(ch) is None:
        out.append(f"gancho eh = {float(ch['eh']):.0f} mm < 3·d = {3 * da:.0f} mm (ACI 17.6.3.2.2 b): calculado "
                   "como barra reta")
    if eh_calculo(ch) is None and float(ch["hef"]) < ld(ch) - 1e-6:
        out.append(f"embutimento {float(ch['hef']):.0f} mm < ld = {ld(ch):.0f} mm: barra reta ancorada só em parte "
                   "(aderência proporcional, ACI 318-19 25.4.2.4)")
    out.append(AVISO_SOLDA)
    return out
