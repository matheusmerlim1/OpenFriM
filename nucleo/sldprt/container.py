"""Contêiner dos arquivos do SOLIDWORKS 2015+ (.SLDPRT, .SLDASM, .SLDLFP) — leitura sem o SOLIDWORKS.

O arquivo não é OLE: é uma sequência de registros, cada um começando pelos bytes ``14 00 06 00 08 00``:

    marcador(6) + 8 bytes + uint32 tamanho comprimido + uint32 tamanho original + uint32 tamanho do nome (LE)
    + nome (cada byte girado à direita de k bits; k é o que dá ASCII legível) + dados (deflate cru)

No fim do arquivo há um diretório com um registro por seção (mesmo marcador, 16 bytes a mais antes do nome e sem
dados): o uint32 logo depois do tamanho do nome + 12 é a posição do registro de dados. Registros que não
descomprimem para o tamanho declarado são blocos livres (restos de versões anteriores) e são ignorados; havendo
diretório, vale a seção que ele aponta.

Seções úteis: ``Contents/Config-0-Partition`` (geometria Parasolid, ver nucleo.sldprt.parasolid),
``docProps/Config-0-Cutlist-Properties.xml`` (lista de corte), ``docProps/custom.xml`` (propriedades do arquivo),
``Contents/DisplayLists`` (malha de exibição)."""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

MARCADOR = b"\x14\x00\x06\x00\x08\x00"


def _girar_dir(b: int, k: int) -> int:
    return ((b >> k) | (b << (8 - k))) & 0xFF


def girar_esq(b: int, k: int) -> int:
    """Gira o byte b à esquerda de k bits (desfaz a ofuscação do nome)."""
    return ((b << k) | (b >> (8 - k))) & 0xFF


def nome_legivel(bruto: bytes) -> str | None:
    """Nome da seção: o primeiro giro (0..7 bits à esquerda) que dá só ASCII imprimível; None se nenhum dá."""
    if not bruto:
        return None
    for k in range(8):
        s = bytes(girar_esq(b, k) for b in bruto)
        if all(32 <= c < 127 for c in s):
            return s.decode("ascii")
    return None


def ofuscar_nome(nome: str, k: int = 4) -> bytes:
    """Inverso de nome_legivel (gira cada byte à direita) — usado para montar arquivos de teste."""
    return bytes(_girar_dir(b, k) for b in nome.encode("ascii"))


def _registros(d: bytes):
    """Gera (posição, tam_comprimido, tam_original, nome, inicio_dados, eh_diretorio) de cada registro."""
    p = d.find(MARCADOR)
    while p >= 0 and p + 26 <= len(d):
        csz, usz, nl = struct.unpack_from("<III", d, p + 14)
        if 0 < nl < 1024:
            nome = nome_legivel(d[p + 26:p + 26 + nl])
            if nome is not None:
                yield p, csz, usz, nome, p + 26 + nl, False
            elif p + 42 + nl <= len(d):
                nome = nome_legivel(d[p + 42:p + 42 + nl])
                if nome is not None:
                    alvo = struct.unpack_from("<I", d, p + 38)[0] + 12
                    yield p, csz, usz, nome, alvo, True
        p = d.find(MARCADOR, p + 6)


def _inflar(d: bytes, ini: int, csz: int, usz: int) -> bytes | None:
    if ini + csz > len(d):
        return None
    if usz == 0:
        return b""
    try:
        u = zlib.decompress(d[ini:ini + csz], -15)
    except zlib.error:
        return None
    return u if len(u) == usz else None


def secoes(dados: bytes) -> list[dict]:
    """Seções do contêiner: [{"nome", "pos", "tam_comprimido", "tam", "dados"}], na ordem do arquivo.

    Nome repetido: fica a seção apontada pelo diretório; sem diretório, a última que descomprime bem."""
    validos, alvos = [], {}
    for p, csz, usz, nome, ini, dire in _registros(dados):
        if dire:
            alvos[nome] = ini          # posição do marcador do registro de dados
            continue
        u = _inflar(dados, ini, csz, usz)
        if u is not None:
            validos.append({"nome": nome, "pos": p, "tam_comprimido": csz, "tam": usz, "dados": u})
    escolha: dict[str, dict] = {}
    for s in validos:
        if s["nome"] not in escolha or alvos.get(s["nome"]) != escolha[s["nome"]]["pos"]:
            escolha[s["nome"]] = s
    return sorted(escolha.values(), key=lambda s: s["pos"])


def ler_secoes(caminho) -> dict[str, bytes]:
    """{nome: dados descomprimidos} das seções do arquivo (somente leitura)."""
    return {s["nome"]: s["dados"] for s in secoes(Path(caminho).read_bytes())}


def montar(itens: dict[str, bytes], k: int = 4, lixo: bool = True) -> bytes:
    """Monta um contêiner sintético {nome: dados} no mesmo formato (com diretório no fim) — para testes.
    lixo=True põe antes um bloco livre (tamanho original não confere) com o nome da primeira seção."""
    out = bytearray(b"\x00" * 18)
    if lixo and itens:
        nome = next(iter(itens))
        nb = ofuscar_nome(nome, k)
        out += MARCADOR + b"\x00" * 8 + struct.pack("<III", 4, 8, len(nb)) + nb + b"\xff\xff\xff\xff"
    pos = {}
    for nome, dado in itens.items():
        c = zlib.compressobj(9, zlib.DEFLATED, -15)
        z = c.compress(dado) + c.flush()
        nb = ofuscar_nome(nome, k)
        pos[nome] = len(out)
        out += MARCADOR + b"\x00" * 8 + struct.pack("<III", len(z), len(dado), len(nb)) + nb + z
    for nome, dado in itens.items():
        nb = ofuscar_nome(nome, k)
        out += (MARCADOR + b"\x00" * 8 + struct.pack("<III", 0, len(dado), len(nb)) + b"\x00" * 12
                + struct.pack("<I", pos[nome] - 12) + nb)
    return bytes(out)
