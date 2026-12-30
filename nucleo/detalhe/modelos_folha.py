"""Modelos de folha (formato da folha: moldura + carimbo) — o padrão do OpenFriM, os salvos pelo usuário (JSON) e os
do SOLIDWORKS: formato de folha exportado em DXF (Arquivo › Salvar como DXF no SOLIDWORKS, ou o botão que converte
.slddrt/.drwdot com o SOLIDWORKS próprio do OpenFriM — nucleo/detalhe/sw_formato).

Modelo = {"nome", "formato" ("A3"…, "A3R"), "linhas": [[x1, y1, x2, y2]], "textos": [[x, y, h, texto, alinh]],
          "campos": {chave: [x, y, w, h]}, "carimbo": [x, y, w, h], "moldura": [x, y, w, h]} — mm, origem embaixo à
esquerda. Os campos são os do carimbo do OpenFriM (formatos.CAMPOS): o texto do campo vai no retângulo dele e é
editável na folha (duplo clique), como as notas ligadas a propriedades ($PRP) do SOLIDWORKS.

Reconhecimento dos campos no DXF: (1) texto de propriedade do SOLIDWORKS $PRP:"Nome"/$PRPSHEET:"Nome" ou atributo
(ATTDEF/ATTRIB) com a etiqueta → o campo fica no lugar do texto; (2) rótulo do carimbo ("SCALE :", "SHEET",
"WEIGHT", "TITLE", "DWG NO.", "REV.", "MATERIAL", "DRAWN", "CHECKED", "APPROVED", "DATE", e em português) → o campo
fica à direita do rótulo (rótulo com ":") ou embaixo dele, na mesma célula."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from nucleo import idioma as I
from nucleo.detalhe import formatos as F

VERSAO = 1
# nome da propriedade / rótulo (maiúsculas, sem espaços nem pontuação) → campo do carimbo
PROPRIEDADES = {
    "TITLE": "titulo", "TITULO": "titulo", "DESCRIPTION": "titulo", "DESCRICAO": "titulo",
    "PROJECT": "projeto", "PROJETO": "projeto",
    "DWGNO": "desenho", "DRAWINGNO": "desenho", "DRAWINGNUMBER": "desenho", "NUMBER": "desenho",
    "PARTNO": "desenho", "DESENHO": "desenho", "DESENHONO": "desenho", "DESENHON": "desenho", "DOCNO": "desenho",
    "REV": "rev", "REVISION": "rev", "REVISAO": "rev",
    "SCALE": "escala", "ESCALA": "escala", "SHEET": "folha", "FOLHA": "folha", "SHEETSCALE": "escala",
    "WEIGHT": "peso", "MASS": "peso", "PESO": "peso", "PESOTOTAL": "peso", "MASSA": "peso",
    "MATERIAL": "material",
    "DRAWN": "desenhado", "DRAWNBY": "desenhado", "DESENHADO": "desenhado", "DRAWNDATE": "desenhado_data",
    "CHECKED": "verificado", "CHECKEDBY": "verificado", "VERIFICADO": "verificado", "CHECKEDDATE": "verificado_data",
    "APPROVED": "aprovado", "APPROVEDBY": "aprovado", "APROVADO": "aprovado", "ENGAPPR": "aprovado",
    "APPROVEDDATE": "aprovado_data", "ENGAPPRDATE": "aprovado_data",
    "SIGNATURE": "responsavel", "ASSINATURA": "responsavel", "RESPONSAVELTECNICO": "responsavel",
}
PESSOAS = ("desenhado", "verificado", "aprovado")
_PRP = re.compile(r'\$PRP(?:SHEET)?:\s*"([^"]+)"', re.IGNORECASE)
_ACENTOS = str.maketrans("ÁÀÂÃÉÊÍÓÔÕÚÇáàâãéêíóôõúç", "AAAAEEIOOOUCaaaaeeiooouc")


def _chave(t: str) -> str:
    return re.sub(r"[^A-Z]", "", str(t).translate(_ACENTOS).upper())


def campo_do_texto(t: str) -> str | None:
    """Campo do carimbo de um texto do DXF ($PRP:"Description" → titulo; "SCALE :" → escala); None = texto fixo."""
    m = _PRP.search(str(t))
    return PROPRIEDADES.get(_chave(m.group(1) if m else t))


def padrao(formato: str) -> dict:
    """O formato do OpenFriM como modelo (moldura com zonas e o carimbo genérico) — base dos modelos salvos."""
    return {"v": VERSAO, "nome": "OpenFriM", "formato": formato, "padrao": True}


def e_padrao(mod) -> bool:
    return not isinstance(mod, dict) or bool(mod.get("padrao"))


def normalizar(mod: dict) -> dict:
    fmt = mod.get("formato")
    out = {"v": VERSAO, "nome": str(mod.get("nome") or "Modelo"), "formato": fmt if isinstance(fmt, str) and fmt
           else F.PADRAO}
    if mod.get("padrao"):
        out["padrao"] = True
        return out
    out["linhas"] = [[float(v) for v in ln[:4]] for ln in mod.get("linhas") or [] if len(ln) >= 4]
    out["textos"] = [[float(t[0]), float(t[1]), float(t[2]), str(t[3]), str(t[4] if len(t) > 4 else "eb")]
                     for t in mod.get("textos") or [] if len(t) >= 4]
    out["campos"] = {k: [float(v) for v in r[:4]] for k, r in (mod.get("campos") or {}).items()
                     if k in F.CAMPOS and len(r) >= 4}
    W, H = F.tamanho(out["formato"])
    out["moldura"] = [float(v) for v in (mod.get("moldura") or [0, 0, W, H])[:4]]
    out["carimbo"] = [float(v) for v in (mod.get("carimbo") or _caixa_campos(out["campos"]) or [W, 0, 0, 0])[:4]]
    return out


def _caixa_campos(campos: dict):
    if not campos:
        return None
    xs = [r[0] for r in campos.values()] + [r[0] + r[2] for r in campos.values()]
    ys = [r[1] for r in campos.values()] + [r[1] + r[3] for r in campos.values()]
    return [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)]


def ret(lista) -> F.Ret:
    return F.Ret(*[float(v) for v in lista[:4]])


# ---- arquivo JSON do OpenFriM ------------------------------------------------------------------------------------
def salvar(mod: dict, arquivo) -> Path:
    p = Path(arquivo)
    p.write_text(json.dumps({"openfrim_modelo_folha": VERSAO, **normalizar(mod)}, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    return p


MAX_JSON = 20 << 20                    # bytes: um modelo de folha real tem poucos kB


def _finitos(x) -> bool:
    if isinstance(x, float):
        return math.isfinite(x)
    if isinstance(x, dict):
        return all(_finitos(v) for v in x.values())
    if isinstance(x, list):
        return all(_finitos(v) for v in x)
    return True


def abrir(arquivo) -> dict:
    """Arquivo escolhido pelo usuário (segurança, tempo-64): grande demais, com tipo errado (lista no lugar de
    dicionário…) ou número nan/inf → ValueError com mensagem clara; nada chega ao detalhamento nem ao .$2k."""
    p = Path(arquivo)
    if p.stat().st_size > MAX_JSON:
        raise ValueError(I.t("arquivo grande demais para um modelo de folha"))
    d = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or "openfrim_modelo_folha" not in d:
        raise ValueError(I.t("não é um modelo de folha do OpenFriM"))
    try:
        out = normalizar(d)
    except (TypeError, AttributeError, KeyError, IndexError) as e:
        raise ValueError(I.t("modelo de folha corrompido (dado com tipo errado)")) from e
    if not _finitos(out):
        raise ValueError(I.t("modelo de folha com número não finito (nan/inf)"))
    return out


# ---- DXF (formato de folha do SOLIDWORKS ou de outro CAD) -----------------------------------------------------------
def _textos_dxf(msp) -> list:
    out = []
    for e in msp:
        tp = e.dxftype()
        try:
            if tp in ("TEXT", "ATTDEF", "ATTRIB"):
                p = e.dxf.insert
                t = e.dxf.tag if tp == "ATTDEF" and not str(e.dxf.text).strip() else e.dxf.text
                out.append((float(p[0]), float(p[1]), float(e.dxf.height), str(t), tp))
            elif tp == "MTEXT":
                p = e.dxf.insert
                out.append((float(p[0]), float(p[1]) - float(e.dxf.char_height), float(e.dxf.char_height),
                            e.plain_text(), tp))
        except (AttributeError, ValueError, TypeError):
            continue
    return out


def _linhas_dxf(msp) -> list:
    out = []
    for e in msp:
        tp = e.dxftype()
        if tp == "LINE":
            out.append([e.dxf.start[0], e.dxf.start[1], e.dxf.end[0], e.dxf.end[1]])
        elif tp in ("LWPOLYLINE", "POLYLINE"):
            pts = [(p[0], p[1]) for p in (e.get_points("xy") if tp == "LWPOLYLINE" else e.points())]
            if getattr(e, "closed", False) or (tp == "LWPOLYLINE" and e.closed):
                pts.append(pts[0])
            out += [[a[0], a[1], b[0], b[1]] for a, b in zip(pts[:-1], pts[1:])]
        elif tp == "CIRCLE":
            import math
            c, r = e.dxf.center, e.dxf.radius
            k = 24
            pts = [(c[0] + r * math.cos(2 * math.pi * i / k), c[1] + r * math.sin(2 * math.pi * i / k))
                   for i in range(k + 1)]
            out += [[a[0], a[1], b[0], b[1]] for a, b in zip(pts[:-1], pts[1:])]
    return [[float(v) for v in ln] for ln in out]


def _formato_do_tamanho(W: float, H: float) -> str:
    """A0–A4 (paisagem ou retrato) mais perto do tamanho do desenho."""
    return min(F.FORMATOS, key=lambda f: abs(F.FORMATOS[f][0] - W) + abs(F.FORMATOS[f][1] - H))


def _celula(x, y, h, linhas, larg=40.0) -> list:
    """Retângulo do campo que começa em (x, y): até a próxima linha vertical à direita (ou larg)."""
    dir_ = [min(a[0], a[2]) for a in linhas if abs(a[0] - a[2]) < 0.01 and min(a[1], a[3]) <= y + h / 2 <= max(
        a[1], a[3]) and min(a[0], a[2]) > x + 1]
    x2 = min(dir_, default=x + larg)
    return [x, y - 0.8, max(x2 - x - 1.0, 8.0), h + 2.0]


def importar_dxf(arquivo, nome: str | None = None) -> dict:
    """Modelo de folha de um DXF (formato de folha do SOLIDWORKS: Salvar como DXF). Unidades: mm."""
    import ezdxf
    doc = ezdxf.readfile(str(arquivo))
    msp = doc.modelspace()
    linhas, textos = _linhas_dxf(msp), _textos_dxf(msp)
    if not linhas and not textos:
        raise ValueError(I.t("DXF sem linhas nem textos"))
    xs = [v for ln in linhas for v in (ln[0], ln[2])] + [t[0] for t in textos]
    ys = [v for ln in linhas for v in (ln[1], ln[3])] + [t[1] for t in textos]
    x0, y0 = min(xs), min(ys)
    fmt = _formato_do_tamanho(max(xs) - x0, max(ys) - y0)
    linhas = [[a - x0, b - y0, c - x0, d - y0] for a, b, c, d in linhas]
    textos = [(x - x0, y - y0, h, t, tp) for x, y, h, t, tp in textos]
    campos, fixos, rot = {}, [], {}
    for x, y, h, t, tp in textos:
        k = campo_do_texto(t)
        prp = bool(_PRP.search(t)) or tp in ("ATTDEF", "ATTRIB")
        if k and prp:
            campos.setdefault(k, _celula(x, y, h, linhas))
            continue
        fixos.append([x, y, h, t, "eb"])
        if k:
            rot.setdefault(k, (x, y, h, t))
    cabec = {_chave(t[3]): t for t in fixos if _chave(t[3]) in ("NAME", "NOME", "DATE", "DATA")}
    for k, (x, y, h, t) in rot.items():
        if k in campos:
            continue
        if k in PESSOAS and ("NAME" in cabec or "NOME" in cabec):
            nx = (cabec.get("NAME") or cabec["NOME"])[0]
            campos[k] = _celula(nx, y, h, linhas)
            dx = cabec.get("DATE") or cabec.get("DATA")
            if dx is not None:
                campos.setdefault(k + "_data", _celula(dx[0], y, h, linhas))
        elif k == "responsavel":
            campos[k] = [x - 2, y - 14, 50.0, 14.0]
        elif str(t).strip().endswith(":"):
            from nucleo.detalhe.tabela import largura_texto
            campos[k] = _celula(x + largura_texto(t, h) + 1.5, y, h, linhas)
        else:
            campos[k] = [x, y - h - 2.5, 30.0, h + 2.0]
    W, H = F.tamanho(fmt)
    caixa = _caixa_campos(campos)
    if caixa is not None:
        caixa = [caixa[0] - 2, 0.0, W - caixa[0] + 2, caixa[1] + caixa[3] + 2]
    return normalizar({"nome": nome or Path(arquivo).stem, "formato": fmt, "linhas": linhas, "textos": fixos,
                       "campos": campos, "carimbo": caixa, "moldura": _moldura(linhas, W, H)})


def _moldura(linhas, W, H) -> list:
    """Retângulo das linhas mais compridas (a moldura; com a borda da folha também desenhada, a de dentro); sem
    elas, a folha toda."""
    ys = sorted({round(ln[1], 2) for ln in linhas if abs(ln[1] - ln[3]) < 0.01 and abs(ln[2] - ln[0]) > 0.6 * W})
    xs = sorted({round(ln[0], 2) for ln in linhas if abs(ln[0] - ln[2]) < 0.01 and abs(ln[3] - ln[1]) > 0.6 * H})
    if len(ys) >= 2 and len(xs) >= 2:
        x0, x1 = (xs[1], xs[-2]) if len(xs) >= 4 else (xs[0], xs[-1])
        y0, y1 = (ys[1], ys[-2]) if len(ys) >= 4 else (ys[0], ys[-1])
        if x1 - x0 > 0.5 * W and y1 - y0 > 0.5 * H:
            return [x0, y0, x1 - x0, y1 - y0]
    return [0.0, 0.0, W, H]
