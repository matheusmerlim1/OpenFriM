"""Geometria Parasolid (formato de transmissão binário, "XT") guardada na peça do SOLIDWORKS.

A seção ``Contents/Config-0-Partition`` traz, depois de 28 bytes de cabeçalho, uma sequência de fluxos zlib (o
primeiro de até 1 MiB, os demais de 4 KiB), cada um seguido de 8 bytes (uint32 tamanho original e comprimido do
próximo; 0/0 = fim). O resultado começa por ``PS\\0\\0\\0?: TRANSMIT FILE (partition)``; depois do fim pode vir um
segundo bloco do mesmo tipo com as "deltas" (histórico) — ignorado.

No arquivo binário (big-endian) cada nó é: tipo (uint16) + [0xFF só na 1ª ocorrência de um tipo cujo esquema não
mudou] + índice + campos do esquema. Ponteiros/índices: uint16; com o bit alto ligado, mais um uint16 (valor =
(a & 0x7FFF) | (b << 15)). Ponteiro nulo = 1 (o 0 não aparece). Reais: double; vetores: 3 doubles; unidade: metro.

Aqui não se percorre o arquivo inteiro (o esquema completo de cada versão não vem no arquivo): cada tipo de nó
que interessa é procurado pelo seu código e validado pelo conteúdo (sentido '+'/'-', vetores unitários, ponteiros
cruzados: o vértice aponta o ponto e o ponto tem o vértice como dono, a aresta aponta a semiaresta que aponta a
aresta, a face aponta a superfície que tem a face como dona). Campos usados (manual "Parasolid XT Format
Reference"): POINT, VERTEX, EDGE, FIN, LOOP, FACE, SHELL, LINE, CIRCLE, ELLIPSE, PLANE, CYLINDER, CONE, SPHERE,
TORUS."""
from __future__ import annotations

import math
import re
import struct
import zlib

NULO = 1
_D = struct.Struct(">d")

# código do tipo → (nome, campos depois do índice). p = ponteiro, i = int32, d = double, v = vetor, c = caractere
NOS = {
    29: ("ponto", "ipppp" "v", ("id", "attr", "dono", "prox", "ant", "pos")),
    18: ("vertice", "ippppp" "d" "p", ("id", "attr", "fin", "ant", "prox", "ponto", "tol", "dono")),
    16: ("aresta", "ip" "d" "ppppppp", ("id", "attr", "tol", "fin", "ant", "prox", "curva", "x1", "x2", "dono")),
    17: ("fin", "pppppppppc", ("attr", "laco", "frente", "tras", "vertice", "outro", "aresta", "curva", "prox_vx",
                              "sentido")),
    15: ("laco", "ipppp", ("id", "attr", "fin", "face", "prox")),
    14: ("face", "ip" "d" "pppppc" "ppppp", ("id", "attr", "tol", "prox", "ant", "laco", "casca", "superficie",
                                            "sentido", "x1", "x2", "x3", "x4", "x5")),
    13: ("casca", "ipppp", ("id", "attr", "corpo", "prox", "face")),
    30: ("reta", "ipppppc" "vv", ("id", "attr", "dono", "prox", "ant", "g", "sentido", "pos", "dir")),
    31: ("circulo", "ipppppc" "vvvd", ("id", "attr", "dono", "prox", "ant", "g", "sentido", "centro", "normal",
                                        "eixo_x", "raio")),
    32: ("elipse", "ipppppc" "vvvdd", ("id", "attr", "dono", "prox", "ant", "g", "sentido", "centro", "normal",
                                        "eixo_x", "raio", "raio2")),
    50: ("plano", "ipppppc" "vvv", ("id", "attr", "dono", "prox", "ant", "g", "sentido", "pos", "normal",
                                    "eixo_x")),
    51: ("cilindro", "ipppppc" "vvdv", ("id", "attr", "dono", "prox", "ant", "g", "sentido", "pos", "eixo", "raio",
                                        "eixo_x")),
    52: ("cone", "ipppppc" "vvdddv", ("id", "attr", "dono", "prox", "ant", "g", "sentido", "pos", "eixo", "raio",
                                      "sen", "cos", "eixo_x")),
    53: ("esfera", "ipppppc" "vdvv", ("id", "attr", "dono", "prox", "ant", "g", "sentido", "centro", "raio", "eixo",
                                      "eixo_x")),
    54: ("toro", "ipppppc" "vvddv", ("id", "attr", "dono", "prox", "ant", "g", "sentido", "centro", "eixo", "raio",
                                     "raio2", "eixo_x")),
}
SUPERFICIES = ("plano", "cilindro", "cone", "esfera", "toro")
CURVAS = ("reta", "circulo", "elipse")
_UNITARIOS = {"dir", "normal", "eixo", "eixo_x"}


def particao(secao: bytes) -> bytes:
    """Texto binário Parasolid (só a partição, sem as deltas) a partir da seção Config-N-Partition."""
    pos, partes = 28, []
    while pos < len(secao):
        d = zlib.decompressobj()
        try:
            partes.append(d.decompress(secao[pos:]))
        except zlib.error:
            break
        if not d.eof:
            break
        prox = len(secao) - len(d.unused_data)
        if prox + 8 > len(secao):
            break
        usz = struct.unpack_from("<I", secao, prox)[0]
        if usz == 0:
            break
        pos = prox + 8
    return b"".join(partes)


def cabecalho(xt: bytes) -> dict:
    """{"tipo": "partition"/"deltas"/..., "versao": modelador, "esquema": "SCH_..."} do início do arquivo."""
    m = re.match(rb"PS\x00\x00\x00.: TRANSMIT FILE \(([a-z]+)\) created by modeller version (\d+)", xt)
    e = re.search(rb"SCH_\d+_\d+_\d+", xt[:200])
    return {"tipo": m.group(1).decode() if m else "", "versao": int(m.group(2)) if m else 0,
            "esquema": e.group(0).decode() if e else ""}


def _ler(xt: bytes, o: int, campos: str):
    """Lê o índice + campos a partir de o; devolve (lista, fim) ou None se passar do fim/valor impossível."""
    n = len(xt)
    out = []
    for c in "p" + campos:
        if c == "p":
            if o + 2 > n:
                return None
            a = (xt[o] << 8) | xt[o + 1]
            o += 2
            if a & 0x8000:
                if o + 2 > n:
                    return None
                a = (a & 0x7FFF) | (((xt[o] << 8) | xt[o + 1]) << 15)
                o += 2
            out.append(a)
        elif c == "i":
            if o + 4 > n:
                return None
            out.append(struct.unpack_from(">i", xt, o)[0])
            o += 4
        elif c == "d":
            if o + 8 > n:
                return None
            out.append(_D.unpack_from(xt, o)[0])
            o += 8
        elif c == "v":
            if o + 24 > n:
                return None
            out.append(struct.unpack_from(">3d", xt, o))
            o += 24
        else:
            if o + 1 > n:
                return None
            out.append(chr(xt[o]))
            o += 1
    return out, o


def _valido(no: dict) -> bool:
    for k, v in no.items():
        if k == "sentido" and v not in "+-":
            return False
        if isinstance(v, tuple):
            if not all(math.isfinite(a) and abs(a) < 1e5 for a in v):
                return False
            if k in _UNITARIOS and abs(math.sqrt(sum(a * a for a in v)) - 1.0) > 1e-6:
                return False
        elif isinstance(v, float) and k in ("raio", "raio2") and not (0 < v < 1e5):
            return False
    if "id" in no and not (0 <= no["id"] < 1 << 30):
        return False
    return no.get("indice", 0) > 1


def _candidatos(xt: bytes, tipo: int):
    nome, campos, chaves = NOS[tipo]
    for m in re.finditer(re.escape(bytes([0, tipo])), xt):
        o = m.start() + 2
        for ini in ((o, o + 1) if o < len(xt) and xt[o] == 0xFF else (o,)):
            r = _ler(xt, ini, campos)
            if r is None:
                continue
            vals, fim = r
            no = dict(zip(("indice",) + chaves, vals))
            if _valido(no):
                no["_pos"] = m.start()
                yield no


def nos(xt: bytes) -> dict[str, dict[int, dict]]:
    """{nome do tipo: {índice: nó}} com os nós validados por ponteiros cruzados."""
    brutos = {NOS[t][0]: {} for t in NOS}
    for t in NOS:
        alvo = brutos[NOS[t][0]]
        for no in _candidatos(xt, t):
            alvo.setdefault(no["indice"], []).append(no)

    def escolher(nome, ok):
        out = {}
        for i, lst in brutos[nome].items():
            boas = [n for n in lst if ok(n)]
            if boas:
                out[i] = boas[-1]
        return out

    pontos = escolher("ponto", lambda n: True)
    vertices = escolher("vertice", lambda n: n["ponto"] in pontos and any(
        p["dono"] == n["indice"] for p in brutos["ponto"].get(n["ponto"], ())))
    for v in vertices.values():
        pontos[v["ponto"]] = next(p for p in brutos["ponto"][v["ponto"]] if p["dono"] == v["indice"])
    pontos = {i: p for i, p in pontos.items() if p["dono"] in vertices}
    fins = escolher("fin", lambda n: n["vertice"] == NULO or n["vertice"] in vertices)
    arestas = escolher("aresta", lambda n: n["fin"] in fins and fins[n["fin"]]["aresta"] == n["indice"])
    fins = {i: f for i, f in fins.items() if f["aresta"] in arestas}
    curvas = {}
    for nome in CURVAS:
        for i, c in escolher(nome, lambda n: True).items():
            curvas[i] = dict(c, tipo=nome)
    arestas = {i: dict(a, curva=a["curva"] if a["curva"] in curvas else NULO) for i, a in arestas.items()}
    supers = {}
    for nome in SUPERFICIES:
        for i, s in escolher(nome, lambda n: True).items():
            supers[i] = dict(s, tipo=nome)
    faces = escolher("face", lambda n: n["superficie"] in supers and supers[n["superficie"]]["dono"] == n["indice"])
    cascas = escolher("casca", lambda n: n["face"] in faces and faces[n["face"]]["casca"] == n["indice"])
    lacos = escolher("laco", lambda n: n["face"] in faces)
    usadas_c = {a["curva"] for a in arestas.values()}
    usadas_s = {f["superficie"] for f in faces.values()}
    return {"pontos": pontos, "vertices": vertices, "fins": fins, "arestas": arestas, "lacos": lacos,
            "faces": faces, "cascas": cascas,
            "curvas": {i: c for i, c in curvas.items() if i in usadas_c},
            "superficies": {i: s for i, s in supers.items() if i in usadas_s}}
