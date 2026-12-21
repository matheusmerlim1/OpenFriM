"""Catálogo de chumbadores de fabricante (21/dez): famílias de produto, cada uma com o tipo (QUÍMICO = aderente,
injeção ou ampola; MECÂNICO = expansão, jaqueta, parafuso para concreto) e o método de verificação:
- "EN 1992-4": dados do ETA (resistências características e γM) → nucleo/chumbadores_en1992.py. Hoje: Hilti
  HIT-HY 200 + HAS-D (ETA-18/0972, M12/M16/M20, químico).
- "admissivel": só cargas últimas por chumbador e fator de segurança do fabricante → carga admissível do fabricante
  (nucleo/chumbadores_adm.py). Hoje: Âncora (Catálogo Técnico 2019) — químicos QEP585, QEP400, AQI380PRO, QPO300,
  AQA; mecânicos PBA (parabolt), CBA (jaqueta) e PCE (parafuso para concreto). Tamanho = rosca + embutimento da
  tabela (chave '1/2h80').
Os dados ficam em nucleo/dados/chumbadores_catalogo.json — acrescentar um fabricante ou uma família é só acrescentar
dados lá (mesmas chaves; cada valor com a fonte). Chumbadores de catálogo só com dimensões (sem carga) não são
verificáveis e ficam de fora."""
from __future__ import annotations

import json
import re
from pathlib import Path

ARQUIVO = Path(__file__).resolve().parent / "dados" / "chumbadores_catalogo.json"
_DADOS: dict = {}


def _dados() -> dict:
    if not _DADOS:
        _DADOS.update(json.loads(ARQUIVO.read_text(encoding="utf-8")))
    return _DADOS


def familias() -> dict[str, dict]:
    """{id: família} na ordem do arquivo."""
    return {f["id"]: f for f in _dados()["familias"]}


def familia(fid: str) -> dict:
    fam = familias().get(fid)
    if fam is None:
        raise ValueError(f"produto de chumbador desconhecido: {fid} (use {', '.join(familias())})")
    return fam


TIPOS = ("químico", "mecânico")
ADM = "admissivel"


def metodo(fid: str) -> str:
    """'EN 1992-4' ou 'admissivel' (carga admissível do fabricante)."""
    return familia(fid).get("metodo", "EN 1992-4")


def admissivel(fid: str | None) -> bool:
    return bool(fid) and fid in familias() and metodo(fid) == ADM


def rotulo(fid: str) -> str:
    """Nome na lista da janela: 'Hilti HIT-HY 200 + HAS-D — químico (ETA-18/0972)' ou
    'Âncora PBA (parabolt, expansão por torque) — mecânico (carga admissível do fabricante)'."""
    f = familia(fid)
    if metodo(fid) == ADM:
        return f"{f['nome']} — {f['tipo']} (carga admissível do fabricante)"
    m = re.match(r"^(.*) \((ETA[^)]*)\)$", f["nome"])
    return f"{m.group(1)} — {f['tipo']} ({m.group(2)})" if m else f"{f['nome']} — {f['tipo']} ({metodo(fid)})"


def por_tipo() -> dict[str, list[str]]:
    """{'químico': [ids], 'mecânico': [ids]} na ordem do arquivo."""
    out: dict[str, list[str]] = {t: [] for t in TIPOS}
    for k, f in familias().items():
        out.setdefault(f["tipo"], []).append(k)
    return out


def tamanhos(fid: str) -> tuple[str, ...]:
    """Tamanhos da família, do menor para o maior: diâmetro e, no mesmo diâmetro, o menor embutimento
    ('M12', 'M16', 'M20'; '1/2h50', '1/2h80', ...)."""
    return tuple(i["d"] for i in sorted(familia(fid)["itens"], key=lambda i: (i["d_mm"], i["hef"])))


def item(fid: str, d: str) -> dict:
    """Dados do ETA de um tamanho."""
    for i in familia(fid)["itens"]:
        if i["d"] == d:
            return i
    raise ValueError(f"{familia(fid)['curto']}: tamanho {d} não existe (use {', '.join(tamanhos(fid))})")


def classe(fid: str, fck: float) -> tuple[str, float]:
    """(classe do concreto, ψc) — a maior classe do ETA com fck ≤ o informado (degrau, a favor da segurança);
    abaixo da menor classe vale a menor (com aviso de fora do ETA em avisos())."""
    cls = sorted(familia(fid)["classes"])
    ok = [c for c in cls if c[0] <= fck + 1e-9] or cls[:1]
    return ok[-1][1], ok[-1][2]


def psi_c(fid: str, d: str, fck: float) -> float:
    return float(item(fid, d)[classe(fid, fck)[1]])


def texto_tamanho(fid: str, d: str) -> str:
    """Tamanho na tela: 'M16' (ETA) ou '1/2" hef 80' / 'Ø8 hef 45' / '1/2" prof. 80' (profundidade da tabela)."""
    if metodo(fid) != ADM:
        return d
    it = item(fid, d)
    r = it["rosca"]
    rosca = f"Ø{r}" if r.isdigit() and int(r) > 1 else r.replace("-", " ") + '"'
    emb = "hef" if familia(fid).get("embutimento", "").startswith("hef") else "prof."   # profundidade da tabela
    return f"{rosca} {emb} {it['hef']:.0f}"


def texto_item(fid: str, d: str) -> str:
    """'Hilti HAS-D M16 (HIT-HY 200)' ou 'Âncora PBA 1/2" hef 80 (parabolt)'."""
    f = familia(fid)
    return f"{f['curto']} {texto_tamanho(fid, d)} ({f['sistema']})"


def avisos(ch: dict) -> list[str]:
    """Mínimos do ETA: espaçamento smin e borda cmin (fissurado/não fissurado), espessura hmin; faixa de fck."""
    fid, d = ch["produto"], ch["d"]
    f, it = familia(fid), item(fid, d)
    suf = "cr" if ch["fissurado"] else "ucr"
    smin, cmin = it[f"smin_{suf}"], it[f"cmin_{suf}"]
    out = []
    for k, n in (("sx", "colunas"), ("sy", "linhas")):
        if ch[n] > 1 and ch[k] < smin - 1e-6:
            out.append(f"espaçamento {k} = {ch[k]:.0f} mm < smin = {smin:.0f} mm ({f['curto']} {d}, ETA)")
    if ch["borda"] is not None and ch["borda"] < cmin - 1e-6:
        out.append(f"distância à borda {ch['borda']:.0f} mm < cmin = {cmin:.0f} mm ({f['curto']} {d}, ETA)")
    if ch["ha"] is None:
        out.append(f"espessura do concreto não informada: o ETA pede h ≥ hmin = {it['hmin']:.0f} mm")
    elif ch["ha"] < it["hmin"] - 1e-6:
        red = f" (reduzida {it['hmin_r']:.0f} mm só sem romper a face oposta)" if it.get("hmin_r") else ""
        out.append(f"espessura ha = {ch['ha']:.0f} mm < hmin = {it['hmin']:.0f} mm{red} (ETA)")
    fck = float(ch["fc"])
    if fck < f["fck_min"] - 1e-6 or fck > f["fck_max"] + 1e-6:
        cls = sorted(f["classes"])
        out.append(f"fck = {fck:.0f} MPa fora do ETA ({cls[0][1]} a {cls[-1][1]}): no cálculo fck ≤ "
                   f"{f['fck_max']:.0f} MPa; abaixo de {cls[0][1]} o produto não tem desempenho avaliado")
    return out
