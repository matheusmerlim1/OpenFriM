"""Propriedades que o SAP2000 RECALCULA pelas dimensões da seção (forma + t3, t2, tf, tw), sem raio de concordância,
e os modificadores (AMod, A2Mod, A3Mod, JMod, I2Mod, I3Mod, MMod, WMod) que levam a análise do SAP2000 às
propriedades guardadas no OpenFriM (22/dez: comparação SAP2000 × OpenFriM num modelo real — tubo retangular com
A +1,4 % e I +2,5 a 3,2 % no SAP2000, chapa com área quase nula virando 360 mm², cantoneira com I +4,7 % e J +2,8 %,
área de cortante do círculo 0,9·A no SAP2000 × 0,75·A aqui; com os modificadores, OF e SAP batem em 0,1–0,4 %).

Fórmulas (eixo 2 = altura t3, eixo 3 = largura t2), conferidas contra o GetSectProps do SAP2000 26:
- Rectangular: A = b·d, I33 = b·d³/12, I22 = d·b³/12, AS2 = AS3 = 5/6·A,
  J = a·c³·[1/3 − 0,21·(c/a)·(1 − c⁴/(12a⁴))] (a = lado maior, c = menor);
- Circle: A = π·D²/4, I = π·D⁴/64, J = 2I, AS = 0,9·A;
- Pipe: nucleo.edicao.secoes.tubo_exato (AS = I·2t/Q);
- Box/Tube (canto vivo): A = b·d − (b − 2tw)(d − 2tf), I pela diferença dos retângulos, AS2 = 2·d·tw,
  AS3 = 2·b·tf, J = 2·tf·tw·(b − tw)²·(d − tf)² / (b·tw + d·tf − tw² − tf²);
- Angle (canto vivo; aba horizontal b × tf, aba vertical d × tw): A, I33, I22 nos eixos paralelos às abas pelo
  centroide, AS2 = d·tw, AS3 = b·tf, J de Roark (seção L): K1 + K2 + 0,07·(t_menor/t_maior)·t_maior⁴, com
  K1 = a·t³·[1/3 − 0,21·(t/a)·(1 − t⁴/(12a⁴))] na aba mais grossa inteira e K2 = c·t³·[1/3 − 0,105·(t/c)·
  (1 − t⁴/(192c⁴))] na outra sem a espessura (conferido na L 50,8 × 4,76; abas de espessura diferente pela mesma
  fórmula, não conferidas);
- I/Wide Flange e Channel: nucleo.edicao.secoes.secao_parametrica (mesas iguais);
- Tee (erros-40; mesa bf × tf em cima, alma tw até a ponta): A, I pelos retângulos, AS2 = d·tw, AS3 = 5/6·bf·tf,
  J = K1 (mesa inteira, 0,21) + K2 (alma de d − tf, 0,105) + 0,15·(t_menor/t_maior)·t_maior⁴ e, no dimensionamento,
  Cw = tf³·bf³/144 + tw³·(d − tf/2)³/36 (conferidos no GetSectProps do SAP2000 26: T 150×150×10×8, 200×100×8×5 e
  120×200×6×8 — antes J = Σb·t³/3 +3 % e Cw = 0, Pc do pilar de T 0,3 % acima do SAP2000).
"""
from __future__ import annotations

import math

CHAVES = (("AMod", "Area"), ("A2Mod", "AS2"), ("A3Mod", "AS3"), ("JMod", "TorsConst"), ("I2Mod", "I22"),
          ("I3Mod", "I33"))


def _f(s: dict, k: str) -> float:
    try:
        return float(s.get(k) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _j_retangulo(a: float, c: float) -> float:
    a, c = max(a, c), min(a, c)
    return a * c ** 3 * (1 / 3 - 0.21 * c / a * (1 - c ** 4 / (12 * a ** 4)))


def _cantoneira(d: float, b: float, tf: float, tw: float) -> dict:
    a1, a2 = b * tf, (d - tf) * tw                           # aba horizontal (embaixo) e o resto da vertical
    A = a1 + a2
    y1, y2 = tf / 2, tf + (d - tf) / 2
    z1, z2 = b / 2, tw / 2
    yc, zc = (a1 * y1 + a2 * y2) / A, (a1 * z1 + a2 * z2) / A
    I33 = b * tf ** 3 / 12 + a1 * (y1 - yc) ** 2 + tw * (d - tf) ** 3 / 12 + a2 * (y2 - yc) ** 2
    I22 = tf * b ** 3 / 12 + a1 * (z1 - zc) ** 2 + (d - tf) * tw ** 3 / 12 + a2 * (z2 - zc) ** 2
    if tf >= tw:                                              # aba mais grossa inteira (K1), a outra sem ela (K2)
        (la, ta), (lc, tc) = (b, tf), (d - tf, tw)
    else:
        (la, ta), (lc, tc) = (d, tw), (b - tw, tf)
    k1 = la * ta ** 3 * (1 / 3 - 0.21 * ta / la * (1 - ta ** 4 / (12 * la ** 4)))
    k2 = lc * tc ** 3 * (1 / 3 - 0.105 * tc / lc * (1 - tc ** 4 / (192 * lc ** 4)))
    J = k1 + k2 + 0.07 * (tc / ta) * ta ** 4
    return dict(Area=A, I33=I33, I22=I22, TorsConst=J, AS2=d * tw, AS3=b * tf)


def _tee(d: float, b: float, tf: float, tw: float) -> dict:
    a1, a2 = b * tf, (d - tf) * tw                           # mesa (em cima) e alma
    A = a1 + a2
    y1, y2 = d - tf / 2, (d - tf) / 2
    yc = (a1 * y1 + a2 * y2) / A
    c = d - tf
    k1 = b * tf ** 3 * (1 / 3 - 0.21 * tf / b * (1 - tf ** 4 / (12 * b ** 4)))
    k2 = c * tw ** 3 * (1 / 3 - 0.105 * tw / c * (1 - tw ** 4 / (192 * c ** 4)))
    t0, t1 = sorted((tf, tw))
    return dict(Area=A, I33=b * tf ** 3 / 12 + a1 * (y1 - yc) ** 2 + tw * c ** 3 / 12 + a2 * (y2 - yc) ** 2,
                I22=(tf * b ** 3 + c * tw ** 3) / 12, TorsConst=k1 + k2 + 0.15 * t0 / t1 * t1 ** 4, AS2=d * tw,
                AS3=5 / 6 * b * tf)


def cw_tee(d: float, b: float, tf: float, tw: float) -> float:
    """Cw do T como o SAP2000 26 (erros-40): tf³·bf³/144 + tw³·(d − tf/2)³/36."""
    return tf ** 3 * b ** 3 / 144 + tw ** 3 * (d - tf / 2) ** 3 / 36


def props_sap(s: dict) -> dict | None:
    """{Area, AS2, AS3, TorsConst, I22, I33} como o SAP2000 calcula pelas dimensões, ou None (forma que o SAP2000
    não recalcula — General, biblioteca, composto — ou dimensões faltando/inválidas)."""
    forma = s.get("Shape")
    d, b, tf, tw = _f(s, "t3"), _f(s, "t2"), _f(s, "tf"), _f(s, "tw")
    if d <= 0:
        return None
    if forma == "Rectangular":
        if b <= 0:
            return None
        A = b * d
        return dict(Area=A, I33=b * d ** 3 / 12, I22=d * b ** 3 / 12, TorsConst=_j_retangulo(b, d),
                    AS2=5 / 6 * A, AS3=5 / 6 * A)
    if forma == "Circle":
        A, i = math.pi * d * d / 4, math.pi * d ** 4 / 64
        return dict(Area=A, I33=i, I22=i, TorsConst=2 * i, AS2=0.9 * A, AS3=0.9 * A)
    if forma == "Pipe":
        if not 0 < tw <= d / 2:
            return None
        from nucleo.edicao.secoes import tubo_exato
        e = tubo_exato(d, tw)
        return dict(Area=e["A"], I33=e["I"], I22=e["I"], TorsConst=e["J"], AS2=e["AS"], AS3=e["AS"])
    if min(b, tf, tw) <= 0:
        return None
    if forma == "Box/Tube":
        if 2 * tf >= d or 2 * tw >= b:
            return None
        bi, di = b - 2 * tw, d - 2 * tf
        J = 2 * tf * tw * (b - tw) ** 2 * (d - tf) ** 2 / (b * tw + d * tf - tw * tw - tf * tf)
        return dict(Area=b * d - bi * di, I33=(b * d ** 3 - bi * di ** 3) / 12, I22=(d * b ** 3 - di * bi ** 3) / 12,
                    TorsConst=J, AS2=2 * d * tw, AS3=2 * b * tf)
    if forma == "Angle":
        return _cantoneira(d, b, tf, tw) if tf < d and tw < b else None
    if forma == "Tee":
        return _tee(d, b, tf, tw) if tf < d and tw < b else None
    if forma in ("I/Wide Flange", "Channel"):
        for k, v in (("t2b", b), ("tfb", tf)):              # mesas diferentes: fora (o SAP2000 tem outra conta)
            if s.get(k) not in (None, "") and abs(_f(s, k) - v) > 1e-9:
                return None
        from nucleo.edicao.secoes import secao_parametrica
        try:
            p = secao_parametrica("x", "I" if forma == "I/Wide Flange" else "C", "-", d, b, tf, tw)
        except ValueError:
            return None
        return {k: p[k] for k in ("Area", "I33", "I22", "TorsConst", "AS2", "AS3")}
    return None


def modificadores(s: dict, sap: dict) -> dict:
    """Modificadores (× os que a seção já tem) que levam as propriedades do SAP2000 (sap) às da seção s:
    mod = s[prop] / sap[prop]; massa e peso acompanham a área. Só os ≠ 1. r50: diferença só do arredondamento do
    .$2k (10 algarismos) não muda o modificador — a cada gravação de um arquivo lido ele caía no último algarismo."""
    def razao(x, y):
        q = x / y
        return 1.0 if abs(q - 1) <= 1e-9 else q
    out = {}
    for mk, k in CHAVES:
        if s.get(k) is None or not sap.get(k):
            continue
        r = float(s.get(mk, 1.0) if s.get(mk) is not None else 1.0) * razao(_f(s, k), sap[k])
        if abs(r - 1) > 1e-6:
            out[mk] = r
    ra = razao(_f(s, "Area"), sap["Area"]) if s.get("Area") is not None and sap.get("Area") else 1.0
    for mk in ("MMod", "WMod"):
        r = float(s.get(mk, 1.0) if s.get(mk) is not None else 1.0) * ra
        if abs(r - 1) > 1e-6:
            out[mk] = r
    return out


def de_projeto(s: dict, nome: str | None = None) -> dict:
    """Seção como o SAP2000 a DIMENSIONA: os modificadores só valem na análise, o dimensionamento usa as propriedades
    da própria seção no SAP2000 — perfil AISC da biblioteca (FromFile) = as tabeladas; os demais (Gerdau, VS, tubo
    retangular, cantoneira, U…) = as recalculadas pelas dimensões, sem raio de concordância (A, I, J, S, Z, Cw).
    24/dez: W200X26.6-GERDAU com Z e J do catálogo dava razão 7 % abaixo da do SAP2000 (contra a segurança).
    Perfil I (conferido contra o SAP2000 26: W Gerdau igual a 0,01 %) e tubo retangular Box/Tube (24/dez: tubo do
    catálogo com raio — A −2,2 %, Z −3,3 % — dava razão 3 % acima da do SAP2000); U fora da biblioteca pelas
    dimensões (u_pelas_dimensoes, erros-10); cantoneira e tubo circular continuam com as do catálogo.
    Decisão do usuário (24/dez): perfil de MESA INCLINADA (I americano, S, IPN, J, RSJ…) e cartola/telha ficam com as
    propriedades do catálogo (o SAP2000 os superestima, a razão do pilar cairia até 57 %) — ver fora_do_sap."""
    if isinstance(s, dict) and s.get("Shape") == "Box/Tube" and not s.get("FromFile"):
        return _box_de_projeto(s)
    if isinstance(s, dict) and s.get("Shape") == "Channel":
        return u_pelas_dimensoes(s, nome)
    if isinstance(s, dict) and s.get("Shape") == "Tee":
        return _tee_de_projeto(s, nome)
    if not isinstance(s, dict) or s.get("Shape") != "I/Wide Flange" or fora_do_sap(s, nome):
        return s
    from nucleo.edicao.exportar_sap import secao_para_sap
    try:
        p = secao_para_sap(nome or str(s.get("SectionName", "")), s)
    except (KeyError, TypeError, ValueError):
        return s
    if p.get("FromFile"):
        return s
    out = dict(s)
    out.update({k: p[k] for k in ("Area", "I33", "I22", "TorsConst", "AS2", "AS3", "S33Top", "S33Bot", "S22Left",
                                  "S22Right", "Z33", "Z22", "Cw", "S33", "S22") if k in p})
    return out


CHAVES_U = ("Area", "I33", "I22", "TorsConst", "AS2", "AS3", "S33Top", "S33Bot", "S22Left", "S22Right", "Z33", "Z22",
            "Cw")


def u_pelas_dimensoes(s: dict, nome: str | None = None) -> dict:
    """U (Channel) como o SAP2000 o tem: fora da biblioteca AISC16M, o SAP2000 calcula TODAS as propriedades pelas
    dimensões (t3, t2, tf, tw; sem raio de concordância, mesas de espessura constante) — na análise e no
    dimensionamento. Decisão do usuário (erros-10, 25/dez): o U de catálogo fora da biblioteca (UPE, UPN, PFC,
    Gerdau, SOLIDWORKS, C150 com outro nome…) fica com essas propriedades, sem modificador (JMod = A2Mod = 1,
    acoplamento cortante–torção de sempre). Antes ficava com as do catálogo e ia para o SAP2000 com modificadores
    (JMod 1,1–1,26; dimensionamento do SAP2000 pelas dimensões: razão 1,7 % fora no pórtico de UPE200, I22 até
    ±50 % nas famílias do SOLIDWORKS). Não mudam: perfil da biblioteca (FromFile), seção própria (Meus perfis,
    editada, composta — e a paramétrica já é a das dimensões), cartola/telha (fora_do_sap). Devolve s ou a cópia."""
    if not elegivel_u(s, nome):
        return s
    from nucleo.edicao.secoes import secao_parametrica
    try:
        p = secao_parametrica("x", "C", "-", _f(s, "t3"), _f(s, "t2"), _f(s, "tf"), _f(s, "tw"))
    except ValueError:
        return s
    if all(abs(_f(s, k) - p[k]) <= 1e-6 * abs(p[k]) for k in CHAVES_U if p[k]):
        return s                                            # já é (U paramétrico, arquivo do SAP2000): intacta
    out = dict(s)
    out.update({k: p[k] for k in CHAVES_U})
    for k, v in (("S33", p["S33Top"]), ("S22", min(p["S22Left"], p["S22Right"]))):
        if k in out:
            out[k] = v
    return out


def elegivel_u(s: dict, nome: str | None = None) -> bool:
    """U que o SAP2000 calcula pelas dimensões e que o programa passa a calcular igual (u_pelas_dimensoes)."""
    if not isinstance(s, dict) or s.get("Shape") != "Channel" or s.get("Composto") or s.get("Editado"):
        return False
    from nucleo.edicao.exportar_sap import da_biblioteca
    nm = str(s.get("Perfil") or nome or s.get("SectionName") or "")
    fam = familia(s, nome)
    if da_biblioteca(nm, s) or fora_do_sap(s, nome) or fam.endswith("(Meus perfis)") or \
            fam.lower().startswith(NAO_U):
        return False
    return props_sap(s) is not None


def nota_u(m) -> str:
    """Linha da memória/relatório: U de catálogo fora da biblioteca calculados pelas dimensões ("" se o modelo não
    tem; o U paramétrico, sem perfil de catálogo, já era o das dimensões e não entra)."""
    nomes = sorted(k for k, s in (getattr(m, "secoes", None) or {}).items() if elegivel_u(s, k) and familia(s, k))
    if not nomes:
        return ""
    return NOTA_U.format(", ".join(nomes[:8]) + (" …" if len(nomes) > 8 else ""))


def nota_dobras(m) -> str:
    """Linha da memória: U do catálogo com dobras de enrijecimento ou contorno especial (U enrijecido, canaleta,
    "square hss" do SOLIDWORKS) calculados como U simples, sem as dobras ("" se o modelo não tem)."""
    nomes = sorted(k for k, s in (getattr(m, "secoes", None) or {}).items()
                   if elegivel_u(s, k) and familia(s, k).lower().startswith(DOBRAS))
    if not nomes:
        return ""
    return NOTA_DOBRAS.format(", ".join(nomes[:8]) + (" …" if len(nomes) > 8 else ""))


# U do catálogo do SOLIDWORKS com contorno que não é o U simples: o SAP2000 só conhece o U simples (t3, t2, tf, tw)
# e o programa calcula igual — decisão do usuário (erros-11, 25/dez). Ue (UDC enrijecido): A 4–13 % e I22 24–50 %
# menores que as do contorno real; canaleta 30×30: A −3 %, I22 −7 %; "square hss" (U de abas grossas): ≤ 4 %.
DOBRAS = ("perfil udc enrijecido", "canaleta", "square hss")
# barra grega (Fiber): como U simples ficaria com tf (18 mm) > aba (13 mm) e A +30 %, I33 +101 % — contra a
# segurança; fica com as propriedades do catálogo (como os de mesa inclinada) e vai com modificadores ao SAP2000.
NAO_U = ("barra grega",)
NOTA_DOBRAS = ("Perfis U enrijecidos e U de contorno especial do catálogo ({}): calculados como U simples — as dobras "
               "de enrijecimento das abas e os demais detalhes do contorno foram desprezados, como no SAP2000 (que "
               "só conhece o U simples).")
NOTA_U = ("Perfis U fora da biblioteca do SAP2000 ({}): propriedades (A, I, J, S, Z, Cw e áreas de cortante) "
          "calculadas pelas dimensões da seção, sem raios de concordância, como no SAP2000 — na análise e na "
          "verificação.")


def _tee_de_projeto(s: dict, nome: str | None) -> dict:
    """T fora da biblioteca como o SAP2000 o dimensiona (erros-40): J de props_sap e Cw de cw_tee quando os da seção
    diferem dos dele (T do programa: Σb·t³/3 e Cw = 0); a seção lida do SAP2000 (os dele, arredondados) fica igual."""
    from nucleo.edicao.exportar_sap import da_biblioteca
    if da_biblioteca(nome or str(s.get("SectionName", "")), s):
        return s
    p = props_sap(s)
    if p is None:
        return s
    d, b, tf, tw = _f(s, "t3"), _f(s, "t2"), _f(s, "tf"), _f(s, "tw")
    out = dict(s)
    for k, v in (("TorsConst", p["TorsConst"]), ("Cw", cw_tee(d, b, tf, tw))):
        if abs(_f(s, k) - v) > 1e-6 * v:
            out[k] = v
    return out


def _box_de_projeto(s: dict) -> dict:
    """Tubo retangular como o SAP2000 o dimensiona: A, I, J, AS de props_sap e S, Z de canto vivo pelas dimensões."""
    p = props_sap(s)
    if p is None:
        return s
    d, b, tf, tw = _f(s, "t3"), _f(s, "t2"), _f(s, "tf"), _f(s, "tw")
    bi, di = b - 2 * tw, d - 2 * tf
    s33, s22 = p["I33"] / (d / 2), p["I22"] / (b / 2)
    return dict(s, **p, S33=s33, S33Top=s33, S33Bot=s33, S22=s22, S22Left=s22, S22Right=s22,
                Z33=(b * d * d - bi * di * di) / 4, Z22=(d * b * b - di * bi * bi) / 4, Cw=0.0)


# Famílias do catálogo (nucleo.edicao.secoes) que o SAP2000 dimensiona como I de mesas paralelas e espessura constante
# sem ser: mesa inclinada (I americano/Gerdau, S, IPN/I DIN 1025, J, RSJ, JIS I, GB double t, alumínio "standard")
# e as chapas dobradas cartola/telha. Ficam com as propriedades do catálogo, com AVISO_SAP no resultado.
FORA_DO_SAP = ("perfil i americano", "i (gerdau)", "s (aisc)", "s section", "s beam", "ipn ", "i (din 1025)",
               "j (arcelormittal)", "rsj ", "i (solidworks jis)", "double t ", "al i beam standard", "perfil cartola",
               "telha ")
AVISO_SAP = ("perfil de mesas inclinadas ou cartola/telha: verificado com as propriedades do catálogo — o SAP2000 o "
             "dimensiona pelas dimensões, como I de mesas paralelas, e a razão dele diverge nesta barra")


def familia(s: dict, nome: str | None = None) -> str:
    """Família do catálogo do perfil de origem da seção ("" se não for de catálogo)."""
    from nucleo.edicao.secoes import entrada
    for k in (s.get("Perfil"), nome, s.get("SectionName")):
        if k:
            try:
                e = entrada(str(k))
            except (KeyError, OSError, ValueError):
                e = None
            if e:
                return str(e.get("familia", ""))
    return ""


def fora_do_sap(s: dict, nome: str | None = None) -> bool:
    """Perfil I de mesa inclinada ou cartola/telha fora da biblioteca do SAP2000 (o S da AISC16M vai FromFile e o
    SAP2000 usa as tabeladas: sem divergência)."""
    if not isinstance(s, dict) or s.get("FromFile") or s.get("Shape") not in ("I/Wide Flange", "Channel"):
        return False
    f = familia(s, nome).lower() + " "
    if f.startswith("s (aisc)"):
        from nucleo.edicao.exportar_sap import biblioteca_sap
        lib = biblioteca_sap()
        if not lib or str(s.get("Perfil") or nome or s.get("SectionName")) in lib:
            return False
    return f.startswith(FORA_DO_SAP)


def resumo_aviso_sap(res: dict) -> str:
    """Linha do registro/diagnóstico/memória ("" se nenhuma barra tem o aviso)."""
    n = sum(1 for r in res.values() if isinstance(r, dict) and r.get("aviso_sap"))
    return (f"Atenção: {n} barra(s) com perfil de mesas inclinadas ou cartola/telha, verificada(s) com as propriedades "
            "do catálogo — o SAP2000 dimensiona esses perfis pelas dimensões, como I de mesas paralelas, e a razão "
            "dele diverge nessas barras.") if n else ""
