"""Meus perfis: perfis criados pelo usuário e guardados no catálogo, para usar em qualquer modelo como os do catálogo
(09/dez: "permita criar perfis no catálogo já existente e depois utilizar eles igual o SAP" — no SAP2000, Define ›
Section Properties › Frame Sections › Add New Property, e a seção fica disponível para atribuir).

Arquivo meus_perfis.json na pasta local do programa (com OPENFRIM_CONFIG, ao lado do .ini — os testes ficam
isolados). Cada perfil = entrada no formato do catálogo (perfil_editavel.entrada) + família "<tipo> (Meus perfis)" +
"Editado" (forma e dimensões, para reabrir a edição). Perfil COMPOSTO (várias partes soldadas, nucleo.perfil_composto):
família "Composto (Meus perfis)" + "Composto" (as partes). Perfil DESENHADO (nucleo.perfil_desenho): família
"Desenhado (Meus perfis)", forma "G" com a seção pronta em "secao" (com "Contorno" e "Desenho", para reabrir).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

NORMA = "Meus perfis"
TIPO = {"I": "I", "C": "U", "Pipe": "Tubo", "O": "Barra redonda", "R": "Barra retangular", "L": "Cantoneira",
        "T": "Tê", "Box": "Caixão", "RHS": "Tubo retangular"}


def arquivo() -> Path:
    if os.environ.get("OPENFRIM_CONFIG"):
        return Path(os.environ["OPENFRIM_CONFIG"]).parent / "meus_perfis.json"
    from .perfis_sw import pasta_local
    return pasta_local() / "meus_perfis.json"


def carregar() -> dict:
    try:
        return json.loads(arquivo().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _gravar(d: dict) -> None:
    a = arquivo()
    a.parent.mkdir(parents=True, exist_ok=True)
    a.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    from .modelador import catalogo
    catalogo.cache_clear()


def salvar(nome: str, forma: str, v: dict) -> dict:
    """Cria/atualiza o perfil nome (forma + dimensões em mm). Devolve a entrada do catálogo."""
    from . import perfil_editavel as E
    nome = nome.strip()
    if not nome:
        raise ValueError("Dê um nome ao perfil.")
    E.validar(forma, v)
    e = E.entrada(forma, v)
    e["familia"] = f"{TIPO.get(forma, forma)} ({NORMA})"
    e["Editado"] = {"forma": forma, **{k: float(x) for k, x in v.items()}}
    e["origem"] = NORMA
    d = carregar()
    d[nome] = e
    _gravar(d)
    return e


def salvar_composto(nome: str, partes: list[dict], opcoes: dict | None = None) -> dict:
    """Cria/atualiza o perfil composto nome (partes de nucleo.perfil_composto). Devolve a entrada do catálogo."""
    from . import perfil_composto as PC
    nome = nome.strip()
    if not nome:
        raise ValueError("Dê um nome ao perfil.")
    e = PC.entrada(partes, f"Composto ({NORMA})", opcoes)
    e["origem"] = NORMA
    d = carregar()
    d[nome] = e
    _gravar(d)
    return e


def salvar_desenho(nome: str, esboco: dict) -> dict:
    """Cria/atualiza o perfil DESENHADO nome (esboço de nucleo.perfil_desenho, com as regiões escolhidas)."""
    from . import perfil_desenho_secao as PDS
    nome = nome.strip()
    if not nome:
        raise ValueError("Dê um nome ao perfil.")
    e = PDS.entrada_catalogo(nome, esboco, f"Desenhado ({NORMA})")
    e["origem"] = NORMA
    d = carregar()
    d[nome] = e
    _gravar(d)
    return e


def remover(nome: str) -> bool:
    d = carregar()
    if nome not in d:
        return False
    del d[nome]
    _gravar(d)
    return True


def nomes() -> list[str]:
    return sorted(carregar())
