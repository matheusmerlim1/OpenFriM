"""Validação do arquivo de texto do SAP2000 (.$2k / .s2k) aberto pelo usuário (segurança, tempo-64).

O arquivo vem de fora (outro programa, e-mail, cópia corrompida): o que não for um modelo coerente é recusado com
mensagem clara em vez de entrar no modelo — antes um "nan"/"1e999" virava coordenada ou área não finita e o modelo
abria e travava/dava resultado errado só na análise; campo faltando saía como "KeyError: 'Y'"; lixo binário abria
como modelo vazio. Nada é gravado: a abertura falha inteira (ArquivoInvalido) e o modelo aberto fica como estava.

- MAX_BYTES: arquivo maior que isso nem é lido (não trava a máquina tentando carregar gigabytes);
- números não finitos (nan, inf, 1e999) em campo numérico → recusa, com tabela, linha e campo;
- arquivo sem nenhuma tabela "TABLE:" mas com conteúdo → não é arquivo de texto do SAP2000;
- erro de montagem (campo ausente, texto onde se espera número, referência quebrada) → mensagem legível;
- coordenadas dos nós finitas depois da conversão de unidades (1e305 m em mm estoura)."""
from __future__ import annotations

import json
import math

MAX_BYTES = 1 << 30                   # 1 GiB: o maior modelo real conhecido (17 mil barras) tem poucas dezenas de MB

# campos que são RÓTULOS (nº/nome de nó, barra, área, link): "nan"/"inf" aí é nome, não número ("Area" nas tabelas
# de seção é a área da seção — número)
ROTULOS = frozenset(("Joint", "JointI", "JointJ", "Frame", "Area", "Link", "Point", "Label", "Joint1", "Joint2",
                     "Joint3", "Joint4", "Element", "Object", "Obj", "Elem", "Story", "Group"))


class ArquivoInvalido(ValueError):
    """O arquivo não é um modelo do SAP2000 válido (corrompido, truncado ou de outro tipo)."""


def _nao_finito(v) -> bool:
    return type(v) is float and not math.isfinite(v)


def conferir_tamanho(n_bytes: int, nome: str = "") -> None:
    if n_bytes > MAX_BYTES:
        raise ArquivoInvalido(f"arquivo {nome} grande demais ({n_bytes / 2 ** 20:.0f} MB; limite "
                              f"{MAX_BYTES / 2 ** 20:.0f} MB) — não parece um modelo do SAP2000 em texto")


def conferir_tabelas(tabelas: dict, texto: str, memo: dict) -> None:
    """Depois da leitura: há tabelas, e nenhum campo numérico ficou nan/inf. memo = texto cru → valor (os valores
    distintos do arquivo: a conferência só varre as linhas se algum deles não for finito)."""
    if not tabelas and texto.strip():
        raise ArquivoInvalido("o arquivo não tem nenhuma tabela 'TABLE:' — não é um arquivo de texto do SAP2000 "
                              "(.$2k/.s2k) ou está corrompido")
    if not any(_nao_finito(v) for v in memo.values()):
        return
    for nome, regs in tabelas.items():
        for k, reg in enumerate(regs, 1):
            for c, v in reg.items():
                if _nao_finito(v) and (c not in ROTULOS or (c == "Area" and "SECTION" in nome)):
                    raise ArquivoInvalido(f"tabela \"{nome}\", registro {k}: {c}={v} não é um número finito — "
                                          "arquivo corrompido ou editado à mão; corrija o valor e abra de novo")


def erro_de_montagem(e: Exception) -> ArquivoInvalido | None:
    """Erro da montagem do modelo a partir das tabelas → mensagem legível (None = não é erro de dado do arquivo)."""
    if isinstance(e, ArquivoInvalido):
        return e
    if isinstance(e, KeyError):
        return ArquivoInvalido(f"falta o campo '{e.args[0]}' numa linha do arquivo — arquivo incompleto ou "
                               "corrompido")
    if isinstance(e, json.JSONDecodeError):
        return ArquivoInvalido(f"dado do OpenFriM ilegível no arquivo (JSON: {e.msg}) — arquivo corrompido")
    if isinstance(e, (TypeError, IndexError, AttributeError)) or (
            isinstance(e, ValueError) and "convert" in str(e)):
        return ArquivoInvalido(f"valor inválido no arquivo ({type(e).__name__}: {e}) — arquivo corrompido ou "
                               "editado à mão")
    return None


def conferir_modelo(m) -> None:
    """Coordenadas dos nós finitas (já em mm)."""
    for j, p in m.juntas.items():
        if not all(math.isfinite(x) for x in p):
            nome = m.rotulos.get("juntas", {}).get(j, j)
            raise ArquivoInvalido(f"nó {nome}: coordenada não finita depois da conversão de unidades — "
                                  "arquivo corrompido")


def montar(fazer, T: dict, *args):
    """fazer(T, *args) → modelo; erro de dado do arquivo vira ArquivoInvalido (o resto sobe igual); nós conferidos."""
    try:
        m = fazer(T, *args)
    except Exception as e:  # noqa: BLE001 — só erro de dado do arquivo é trocado
        erro = erro_de_montagem(e)
        if erro is None or erro is e:
            raise
        raise erro from e
    conferir_modelo(m)
    return m
