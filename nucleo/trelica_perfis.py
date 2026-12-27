"""Perfis da Treliça por função (banzo, montante, diagonal, planta): além dos tubos, qualquer perfil do catálogo
(U, cantoneira, W, caixão…) ou um perfil PARAMÉTRICO digitado pelas dimensões — para fazer, por exemplo, a treliça
plana de banzos em U de chapa dobrada 3" × 1/8" e montantes/diagonais em cantoneira 1 1/2" × 1/8" (17/dez), mesmo
que o tamanho não esteja no catálogo.

Nomes paramétricos (mm ou polegadas: 76.2, 76,2, 3", 1.1/2", 1-1/2", 1/8"; separador x ou ×):
- "U d x b x t"   U de chapa dobrada (abas b, espessura t em tudo; sem raio de dobra); "U d x t" → b = d/2
- "L b x t" (abas iguais) ou "L d x b x t"   cantoneira (sem raio de concordância)
- "2L b x t + g" ou "2L d x b x t + g"   dupla cantoneira costas com costas, afastadas g (padrão 0)
- "2LU b x t" ou "2LU d x b x t"   2 cantoneiras soldadas pelas pontas formando um U (18/dez): as abas b ficam lado a
  lado e viram a alma (2·b), as abas d viram as mesas — o U de alma 2b, abas d e espessura t
- "RHS d x b x t", "SHS b x t" (tubo retangular/quadrado), "TUBO D x t", "CHATA b x t", "BARRA D"
O nome guardado na feature e o nome da seção no modelo são o nome canônico em mm (ex.: "U 76.2x38.1x3.175")."""
from __future__ import annotations

import copy
import re

import numpy as np

POL = 25.4
FAMILIAS = {"U": "U de chapa dobrada", "L": "Cantoneira", "2L": "Dupla cantoneira",
            "2LU": "2 cantoneiras soldadas em U", "RHS": "Tubo retangular",
            "SHS": "Tubo quadrado", "TUBO": "Tubo redondo", "CHATA": "Barra chata", "BARRA": "Barra redonda"}
EXEMPLOS = ['U 3"x1.1/2"x1/8"', 'L 1.1/2"x1/8"', 'L 2"x3/16"', '2L 1.1/2"x1/8"+8', '2LU 1.1/2"x1/8"', "SHS 50x3", "CHATA 50x6"]
ABERTAS = ("Channel", "Angle", "Double Angle", "Tee", "Rectangular", "I/Wide Flange", "Box/Tube")  # giro conta
COM_VERTICE = ("Channel", "Angle", "Double Angle")                    # ponto de inserção no vértice/dorso
REDONDAS = ("Pipe", "Circle")
_NUM = r"\d+(?:[.,]\d+)?"


def comprimento(txt: str) -> float:
    """'76.2' / '76,2' (mm), '3"', '1.1/2"', '1-1/2"', '1 1/2"', '1/8"' (polegadas; fração sem aspas também)."""
    s = str(txt).strip().replace("''", '"').replace("”", '"').replace("″", '"')
    pol = s.endswith('"')
    s = s.rstrip('"').strip()
    m = re.fullmatch(r"(\d+)[.\- ](\d+)/(\d+)", s) or re.fullmatch(r"()(\d+)/(\d+)", s)
    if m:
        inteiro = float(m.group(1) or 0)
        return (inteiro + float(m.group(2)) / float(m.group(3))) * POL
    if not re.fullmatch(_NUM, s):
        raise ValueError(f"medida inválida: '{txt}'")
    v = float(s.replace(",", "."))
    return v * POL if pol else v


def _fmt(v: float) -> str:
    return f"{round(v, 3):g}"


def parametrico(nome: str) -> tuple[str, dict] | None:
    """(família, dimensões em mm) do nome paramétrico; None se o nome não segue o padrão."""
    m = re.fullmatch(r"\s*(2LU|2L|U|L|RHS|SHS|TUBO|CHATA|BARRA)\s+(.+?)\s*", str(nome or ""), re.I)
    if not m:
        return None
    fam, resto = m.group(1).upper(), m.group(2)
    gap = 0.0
    if fam == "2L" and "+" in resto:
        resto, g = resto.rsplit("+", 1)
        try:
            gap = comprimento(g)
        except ValueError:
            return None
    try:
        ds = [comprimento(x) for x in re.split(r"\s*[x×X]\s*", resto.strip())]
    except ValueError:
        return None
    n = len(ds)
    if fam == "U" and n in (2, 3):
        d, b, t = (ds[0], ds[0] / 2, ds[1]) if n == 2 else ds
        return fam, {"d": d, "bf": b, "t": t}
    if fam in ("L", "2L", "2LU") and n in (2, 3):
        d, b, t = (ds[0], ds[0], ds[1]) if n == 2 else ds
        return fam, {"d": d, "bf": b, "t": t, **({"g": gap} if fam == "2L" else {})}
    if fam == "RHS" and n == 3:
        return fam, {"d": ds[0], "bf": ds[1], "t": ds[2]}
    if fam in ("SHS", "TUBO", "CHATA") and n == 2:
        return fam, {"d": ds[0], "bf": ds[0] if fam != "CHATA" else ds[1], "t": ds[1]}
    if fam == "BARRA" and n == 1:
        return fam, {"d": ds[0]}
    return None


def canonico(nome: str) -> str:
    """Nome paramétrico em mm (o mesmo perfil digitado de outro jeito dá o mesmo nome); outro nome: igual."""
    p = parametrico(nome)
    if p is None:
        return str(nome).strip()
    fam, v = p
    if fam == "BARRA":
        return f"BARRA {_fmt(v['d'])}"
    if fam in ("SHS", "TUBO"):
        return f"{fam} {_fmt(v['d'])}x{_fmt(v['t'])}"
    if fam == "CHATA":
        return f"CHATA {_fmt(v['d'])}x{_fmt(v['bf'])}"
    txt = f"{fam} {_fmt(v['d'])}x{_fmt(v['bf'])}x{_fmt(v['t'])}"
    return txt + (f"+{_fmt(v['g'])}" if fam == "2L" and v.get("g") else "")


def _dupla_cantoneira(nome: str, material: str, d: float, b: float, t: float, g: float) -> dict:
    """2L costas com costas (abas verticais afastadas g, abas horizontais para fora, EM CIMA — em +2, como o
    SAP2000 desenha a Double Angle: CGOffset2 > 0), com o contorno real para a vista 3D e as propriedades pelo
    contorno (nucleo.perfis_sw). J e Cw como o SAP2000 26 (GetSectProps, erros-10): 2 × o J de Roark da cantoneira
    (props_sap._cantoneira) e 2 × t³/36·(b'³ + d'³), b' = b − t/2, d' = d − t/2 (2L 2"×3/16" + 8: J 6 721,5,
    Cw 1,36·10⁶). Até 25/dez as abas horizontais ficavam embaixo: a F9 saía trocada (razão até 35 % abaixo da do
    SAP2000) — arquivos antigos são virados na leitura (migrar_2l)."""
    from nucleo import perfis_sw as PS
    from nucleo.sap.props_sap import _cantoneira
    if not (0 < t < min(d, b)) or g < 0:
        raise ValueError("2L: dimensões inválidas")
    h, x0 = d / 2, g / 2
    dir_ = np.array([[x0, h], [x0, -h], [x0 + t, -h], [x0 + t, h - t], [x0 + b, h - t], [x0 + b, h]])
    esq = (dir_ * [-1, 1])[::-1]                                  # espelho, mantendo o sentido anti-horário
    rs = [esq, dir_]
    p = PS.propriedades(rs)
    B, cy = 2 * b + g, p["cy"]
    J = 2 * _cantoneira(d, b, t, t)["TorsConst"]
    Cw = 2 * t ** 3 / 36 * ((b - t / 2) ** 3 + (d - t / 2) ** 3)
    return {"SectionName": nome, "Material": material, "Shape": "Double Angle", "t3": d, "t2": B, "tf": t, "tw": t,
            "dis": g, "Area": p["A"], "I33": p["I33"], "I22": p["I22"], "I23": 0.0, "TorsConst": J,
            "S33Top": p["I33"] / (h - cy), "S33Bot": p["I33"] / (cy + h), "S22Left": 2 * p["I22"] / B,
            "S22Right": 2 * p["I22"] / B, "Z33": p["Z33"], "Z22": p["Z22"], "AS2": 2 * d * t, "AS3": 2 * b * t,
            "Cw": Cw, "CGOffset2": cy, "CGOffset3": 0.0, "Contorno": [np.round(a, 3).tolist() for a in rs]}


def _cantoneiras_em_u(nome: str, material: str, d: float, b: float, t: float) -> dict:
    """2 cantoneiras d × b × t soldadas pelas pontas das abas b (lado a lado, formando a alma 2·b) — as abas d são as
    mesas: é o U de alma 2b, abas d e espessura t (Shape "Channel", com orientação/inserção/verificação de U). As
    propriedades saem do U de chapa (nucleo.perfil_editavel, sem raio; J = Σ b·t³/3 das placas, Cw de U) e o
    "Contorno" guarda as 2 cantoneiras (a junta soldada no meio da alma) para a vista 3D, na convenção do U de
    nucleo.perfil_3d: dorso (alma) em −3, abas para +3; coordenadas (a3, a2) no centro da caixa."""
    from nucleo.perfil_editavel import secao
    if not (0 < t < min(d, b)):
        raise ValueError("2LU: dimensões inválidas")
    s = secao(nome, material, "C", dict(d=2 * b, bf=d, tf=t, tw=t, r=0.0))
    s.pop("Editado", None)                    # não é U de chapa: a vista 3D usa o contorno das 2 cantoneiras
    w, h = d / 2, b
    baixo = np.array([[-w, -h], [w, -h], [w, -h + t], [-w + t, -h + t], [-w + t, 0.0], [-w, 0.0]])
    cima = (baixo * [1, -1])[::-1]                                # espelho, mantendo o sentido anti-horário
    s["Contorno"] = [(np.round(a, 3) + 0.0).tolist() for a in (baixo, cima)]  # sem −0,0
    s["Perfil"] = nome
    return s


_FEITAS: dict = {}            # (nome, material) → seção paramétrica já calculada (r46); devolvida em cópia
MAX_FEITAS = 256


def secao_parametrica(nome: str, material: str) -> dict | None:
    """Seção (campos do SAP2000) do perfil paramétrico, sem mexer no modelo; None se o nome não é paramétrico.
    Tempo r46: o módulo plástico do contorno (perfis_sw_geometria, por bisseção) custava ~6 ms por chamada e a prévia
    da Treliça pedia a mesma seção ~10× a cada campo mudado — agora 1× por (nome, material) na sessão; cada chamada
    recebe uma cópia profunda (quem a recebe pode mudá-la: secao() põe o SectionName e a guarda no modelo)."""
    ch = (nome, material)
    if ch not in _FEITAS:
        if len(_FEITAS) >= MAX_FEITAS:
            _FEITAS.clear()
        _FEITAS[ch] = _secao_parametrica(nome, material)
    s = _FEITAS[ch]
    return None if s is None else copy.deepcopy(s)


def _secao_parametrica(nome: str, material: str) -> dict | None:
    p = parametrico(nome)
    if p is None:
        return None
    from nucleo.perfil_editavel import secao
    fam, v = p
    nm = canonico(nome)
    if fam == "2LU":
        return _cantoneiras_em_u(nm, material, v["d"], v["bf"], v["t"])
    if fam == "2L":
        return _dupla_cantoneira(nm, material, v["d"], v["bf"], v["t"], v["g"])
    forma, dims = {"U": ("C", dict(d=v["d"], bf=v.get("bf"), tf=v.get("t"), tw=v.get("t"))),
                   "L": ("L", dict(d=v["d"], bf=v.get("bf"), tf=v.get("t"), tw=v.get("t"))),
                   "RHS": ("Box", dict(d=v["d"], bf=v.get("bf"), tf=v.get("t"), tw=v.get("t"), r=0.0)),
                   "SHS": ("Box", dict(d=v["d"], bf=v.get("bf"), tf=v.get("t"), tw=v.get("t"), r=0.0)),
                   "TUBO": ("Pipe", dict(d=v["d"], tw=v.get("t"))),
                   "CHATA": ("R", dict(d=v["d"], bf=v.get("bf"))),
                   "BARRA": ("O", dict(d=v["d"]))}[fam]
    if fam in ("U", "L"):
        dims["r"] = 0.0
    s = secao(nm, material, forma, dims)
    s["Perfil"] = nm
    return s


def secao_dict(m, nome: str, material: str | None = None) -> dict:
    """Propriedades do perfil (modelo, catálogo ou paramétrico) sem criar nada no modelo — para a prévia."""
    from nucleo.edicao.secoes import catalogo, material_padrao, secao_catalogo
    mat = material or (material_padrao(m) if m is not None else "A36")
    if m is not None and nome in m.secoes:
        return m.secoes[nome]
    if nome in catalogo():
        return secao_catalogo(nome, mat)
    s = secao_parametrica(nome, mat)
    if s is None:
        raise ValueError(f"perfil '{nome}' não existe no modelo nem no catálogo")
    return s


def secao(m, nome: str, material: str | None = None) -> str:
    """Seção do perfil no modelo (cria se preciso): do modelo/catálogo como antes (secao_para) ou paramétrica."""
    from nucleo.edicao.secoes import catalogo, garantir_material, material_padrao, secao_para
    nome = nome if nome in m.secoes else canonico(nome)
    if nome in m.secoes or nome in catalogo() or parametrico(nome) is None:
        return secao_para(m, nome, material)
    mat = garantir_material(m, material or material_padrao(m))
    sec = nome if material is None else f"{nome}-{mat}"
    if sec not in m.secoes or m.secoes[sec].get("Material") != mat:
        s = secao_parametrica(nome, mat)
        s["SectionName"] = sec
        m.secoes[sec] = s
    return sec


_BASE = {"C": "Channel", "L": "Angle"}


def forma_orient(s: dict) -> str:
    """Shape que manda na orientação: o do perfil, ou — composto ("General" com "Composto", 22/dez) — o da peça-base
    (1ª peça na origem e sem giro: "U 4 + L 1½" se orienta como o U, abas para dentro)."""
    sh = str(s.get("Shape", ""))
    partes = s.get("Composto")
    if sh == "General" and isinstance(partes, list) and partes:
        p = partes[0]
        if abs(float(p.get("x", 0) or 0)) < 1e-6 and abs(float(p.get("y", 0) or 0)) < 1e-6 \
                and not float(p.get("rot", 0) or 0) and not p.get("espelho"):
            return _BASE.get(str(p.get("forma", "")), sh)
    return sh


def forma(m, nome: str) -> str:
    """Shape (para orientação) do perfil ("" se não existe) — a interface habilita giro/inserção só nos abertos."""
    try:
        return forma_orient(secao_dict(m, nome if m is not None and nome in m.secoes else canonico(nome)))
    except (ValueError, KeyError):
        return ""


def sugestoes(limite: int = 6000) -> list[str]:
    """Lista do campo de perfil: exemplos paramétricos, tubos, U/C/cantoneiras/caixões do catálogo (dá para
    digitar qualquer nome; o campo filtra pelo trecho digitado)."""
    from nucleo.edicao.secoes import catalogo, catalogo_proprio
    prop = catalogo_proprio()
    tubos = [k for k in prop if k.startswith("Pipe")] or ["Pipe100STD", "Pipe50STD"]
    outros = [k for k, v in catalogo().items() if k not in prop and (v.get("forma") in ("L", "C", "Box", "Pipe"))]
    return list(dict.fromkeys(tubos + EXEMPLOS + [k for k in prop if not k.startswith("Pipe")] + outros))[:limite]


def massa_linear(s: dict, gama: float = 7.69729e-5) -> float:
    """kg/m do perfil (γ em N/mm³) — para o resumo no log."""
    return float(s.get("Area", 0) or 0) * gama * 1e3 / 9.80665 if s else 0.0


