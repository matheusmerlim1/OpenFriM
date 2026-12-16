"""Propriedades personalizadas e lista de corte de um arquivo do SOLIDWORKS, sem o SOLIDWORKS.

Fonte principal: os XML de ``docProps/`` que o SOLIDWORKS grava junto (desde 2015):
- ``docProps/custom.xml``: propriedades do arquivo (``<property name="Material"><vt:lpstr>ASTM A36``);
- ``docProps/Config-N-Properties.xml``: propriedades da configuração N;
- ``docProps/Config-N-Cutlist-Properties.xml``: itens da lista de corte (``<Feature Type="Cut-List-Item">`` com
  ``<CustomProperty Name="LENGTH">2690</CustomProperty>``, ``<Quantity>``, ``<ExcludeFromCutlist>``);
- ``docProps/app.xml`` / ``core.xml``: versão do SOLIDWORKS, autor e datas.
Os XML dizem UTF-8 mas às vezes vêm em cp1252 (acentos) — decodifica com o que der certo.

Reserva: textos UTF-16 dos objetos serializados (``Contents/CusProps`` etc.), prefixados por ``FF FE FF`` +
tamanho (1 byte, em caracteres) — textos_utf16()."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

_NS_VT = "{http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes}"


def _texto(dados: bytes) -> str:
    for cod in ("utf-8", "cp1252"):
        try:
            return dados.decode(cod)
        except UnicodeDecodeError:
            continue
    return dados.decode("latin-1")


def _xml(dados: bytes | None):
    if not dados:
        return None
    t = re.sub(r"^\s*<\?xml[^>]*\?>", "", _texto(dados))
    try:
        return ET.fromstring(t)
    except ET.ParseError:
        return None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _props_secao(raiz) -> dict[str, str]:
    """<property name="X"><vt:...>valor</vt:...></property> com nome → {nome: valor}."""
    out = {}
    if raiz is None:
        return out
    for p in raiz.iter():
        if _local(p.tag) != "property" or not p.get("name"):
            continue
        val = next((c.text or "" for c in p if c.tag.startswith(_NS_VT)), "")
        out[p.get("name")] = val
    return out


def propriedades_arquivo(secoes: dict[str, bytes]) -> dict[str, str]:
    """Propriedades personalizadas do arquivo (aba "Personalizar")."""
    return _props_secao(_xml(secoes.get("docProps/custom.xml")))


def propriedades_configuracoes(secoes: dict[str, bytes]) -> dict[int, dict[str, str]]:
    """{nº da configuração: {nome: valor}} (aba "Específico da configuração")."""
    out = {}
    for nome, dados in secoes.items():
        m = re.fullmatch(r"docProps/Config-(\d+)-Properties\.xml", nome)
        if m:
            out[int(m.group(1))] = _props_secao(_xml(dados))
    return out


def numero(txt) -> float | None:
    """Primeiro número de um texto ("2690", "2.690,5 mm", "57.665 kg") → float; None se não houver."""
    if txt is None:
        return None
    m = re.search(r"-?\d[\d.,]*", str(txt))
    if not m:
        return None
    s = m.group(0).rstrip(".,")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


_DESCRICAO = ("Denominação", "DESCRIPTION", "Description", "Descrição", "Title", "TitlePT")
_MATERIAL = ("MATERIAL", "Material", "MaterialPT")


def _primeiro(props: dict, nomes) -> str:
    for n in nomes:
        if props.get(n):
            return props[n]
    return ""


def lista_corte(secoes: dict[str, bytes]) -> list[dict]:
    """Itens da lista de corte de todas as configurações: [{"config", "config_nome", "nome", "id", "tipo",
    "quantidade", "comprimento" (mm, de LENGTH), "descricao", "material", "excluido", "propriedades"}]."""
    out = []
    for nome in sorted(secoes):
        m = re.fullmatch(r"docProps/Config-(\d+)-Cutlist-Properties\.xml", nome)
        if not m:
            continue
        raiz = _xml(secoes[nome])
        if raiz is None:
            continue
        cfg = raiz if _local(raiz.tag) == "Configuration" else raiz.find(".//Configuration")
        for f in raiz.iter("Feature"):
            props = {c.get("Name"): (c.text or "") for c in f.findall("CustomProperty") if c.get("Name")}
            q = f.find("Quantity")
            exc = f.find("ExcludeFromCutlist")
            tipo = f.find("CutlistType")
            out.append({
                "config": int(m.group(1)), "config_nome": cfg.get("Name", "") if cfg is not None else "",
                "nome": f.get("Name", ""), "id": f.get("id", ""), "tipo": f.get("Type", ""),
                "tipo_lista": int(numero(tipo.text) or 0) if tipo is not None else None,
                "quantidade": int(numero(q.text if q is not None else props.get("QUANTITY")) or 0),
                "comprimento": numero(props.get("LENGTH")),
                "descricao": _primeiro(props, _DESCRICAO), "material": _primeiro(props, _MATERIAL),
                "excluido": (exc is not None and (exc.text or "").strip().upper() == "TRUE"),
                "propriedades": props})
    return out


def documento(secoes: dict[str, bytes]) -> dict:
    """Versão do SOLIDWORKS e dados do documento (app.xml/core.xml)."""
    out = {}
    app = _xml(secoes.get("docProps/app.xml"))
    if app is not None:
        for c in app:
            if _local(c.tag) in ("Application", "AppVersion", "Company"):
                out[_local(c.tag)] = c.text or ""
    core = _xml(secoes.get("docProps/core.xml"))
    if core is not None:
        for c in core:
            if _local(c.tag) in ("creator", "lastModifiedBy", "created", "modified", "title"):
                out[_local(c.tag)] = c.text or ""
    return out


def textos_utf16(dados: bytes, minimo: int = 2) -> list[str]:
    """Textos UTF-16 dos objetos serializados do SOLIDWORKS: FF FE FF + nº de caracteres (1 byte) + texto."""
    out, p = [], dados.find(b"\xff\xfe\xff")
    while p >= 0 and p + 4 <= len(dados):
        n = dados[p + 3]
        b = dados[p + 4:p + 4 + 2 * n]
        if n >= minimo and len(b) == 2 * n:
            try:
                s = b.decode("utf-16-le")
                if s.isprintable():
                    out.append(s)
            except UnicodeDecodeError:
                pass
        p = dados.find(b"\xff\xfe\xff", p + 3)
    return out
