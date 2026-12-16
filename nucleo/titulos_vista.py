"""Títulos da vista editados pelo usuário (duplo clique no título, 16/dez) gravados no projeto.

m.titulos_vista = {(vista, combinação): texto} — a chave é a mesma da interface (interface/janela/titulo_vista.py):
o que se mostra na vista e a combinação (vazia quando o título automático não a cita). Gravado no .$2k na tabela
própria OPENSEES INTERFACE - TITULOS DA VISTA (o SAP2000 ignora); arquivo antigo sem a tabela abre sem títulos.

Os textos vão codificados (%XX, com o prefixo "~"): o leitor do .$2k separa campos por espaço e converteria em número
um título só com algarismos."""
from __future__ import annotations

from urllib.parse import quote, unquote

TABELA = "OPENSEES INTERFACE - TITULOS DA VISTA"


def _cod(s) -> str:
    return "~" + quote(str(s), safe="")


def _dec(v) -> str:
    s = str(v if v is not None else "")
    return unquote(s[1:]) if s.startswith("~") else s


def titulos(m) -> dict:
    """Dicionário de títulos do modelo (criado vazio se faltar — modelos antigos)."""
    t = getattr(m, "titulos_vista", None)
    if not isinstance(t, dict):
        t = {}
        m.titulos_vista = t
    return t


def linhas_s2k(m) -> list[dict]:
    t = getattr(m, "titulos_vista", None) or {}
    return [{"Vista": _cod(v), "Combo": _cod(c), "Titulo": _cod(txt)} for (v, c), txt in sorted(t.items()) if txt]


def ler_s2k(linhas) -> dict:
    out = {}
    for r in linhas or []:
        txt = _dec(r.get("Titulo"))
        if txt:
            out[(_dec(r.get("Vista")), _dec(r.get("Combo")))] = txt
    return out
