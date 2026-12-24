"""Sólido dos perfis guardado pelo conteúdo do modelo (rodada 19 de tempo, 23/dez).

Na vista "Modelo (seções)" o sólido (perfil_ui.solido_pronto(malha_modelo(...))) era refeito a cada desenho — trocar
de combinação levava ~0,5 s no andaime médio só nisto, e a combinação não muda a forma. Agora ele é guardado com uma
chave de conteúdo, sem "detecção de edição":

- hash de todos os atributos públicos do modelo (juntas, barras com seção/cardinal/ângulo/joint offsets, seções,
  esboço com cantos e Aparar/Estender, ocultos …) — o mesmo critério da chave do cache em disco;
- o contorno de cada seção usada (perfil_3d.aneis): o catálogo e os "Meus perfis" vêm de fora do modelo;
- as barras pedidas, na ordem (as ocultas, a seleção e a prévia já ficaram de fora).

Qualquer diferença nisso refaz o sólido; o refeito é o mesmo de antes (mesma função, mesmos dados). Sem hash
possível (NaoHashavel), sempre de novo, como antes. Medido (andaime_grande 12×4×10, 6 combinações): trocar de
combinação 0,27–0,56 s → 0,05 s (o hash custa ~0,026 s). Guardados os últimos MAX_ITENS conjuntos, até MAX_BYTES."""
from __future__ import annotations

from collections import OrderedDict

MAX_ITENS = 32
MAX_BYTES = 128 * 2 ** 20


def chave_base(m) -> str | None:
    """Hash do modelo e dos contornos das seções usadas; None se não houver representação estável."""
    from nucleo import perfil_3d as P3
    from nucleo.hash_estavel import NaoHashavel, hash_conteudo
    est = {k: v for k, v in vars(m).items() if k != "arquivo" and not k.startswith("_")}
    usadas = sorted({str(b.get("secao")) for b in m.barras.values()})
    try:
        contornos = []
        for nome in usadas:
            s = m.secoes.get(nome)
            contornos.append(P3.aneis(s) if isinstance(s, dict) else None)
    except (KeyError, ValueError, TypeError, ZeroDivisionError):
        return None
    try:
        return hash_conteudo(type(m).__qualname__, est, usadas, contornos)
    except NaoHashavel:
        return None


def _bytes(pronto) -> int:
    if pronto is None:
        return 0
    return sum(int(getattr(x, "actual_memory_size", 0) or 0) * 1024 for x in pronto)


def obter(j, m, fs, base: str | None, fazer):
    """fazer() (o sólido das barras fs) guardado por (base, fs) em j._solidos_modelo; base None: sempre fazer()."""
    if base is None:
        return fazer()
    from nucleo.hash_estavel import hash_conteudo
    guardados = j.__dict__.setdefault("_solidos_modelo", OrderedDict())
    chave = hash_conteudo(base, list(fs))
    if chave in guardados:
        guardados.move_to_end(chave)
        return guardados[chave][0]
    v = fazer()
    guardados[chave] = (v, _bytes(v))
    while len(guardados) > 1 and (len(guardados) > MAX_ITENS or sum(b for _, b in guardados.values()) > MAX_BYTES):
        guardados.popitem(last=False)
    return v
