"""Arquivos sintéticos no formato do SOLIDWORKS/Parasolid — para testar a leitura sem arquivos reais.

- xt_prisma(aneis, comprimento, ...): texto binário Parasolid de UM corpo prismático (seção extrudada) com a
  topologia completa (pontos, vértices, arestas, semiarestas, laços, faces, casca, retas, círculos, planos,
  cilindros) nas mesmas convenções que nucleo.sldprt.parasolid/topologia leem;
- secao_particao(xt, ...): a seção Contents/Config-0-Partition (cabeçalho + fluxos zlib em blocos);
- sldprt(...): o arquivo inteiro (contêiner de nucleo.sldprt.container) com partição e lista de corte.

Anéis da seção (mm, sistema local e1/e2): [(x, y), ...] (polígono; externo anti-horário, furos horários) ou
("C", cx, cy, r) (círculo: externo se for o 1º, senão furo)."""
from __future__ import annotations

import struct
import zlib

import numpy as np

from . import container as C

CABECALHO = (b"PS\x00\x00\x00?: TRANSMIT FILE (partition) created by modeller version 3401254\x00\x00\x00\x17"
             b"SCH_3401254_34101_13006\x00")
NULO = 1


class _Escritor:
    """Grava nós no formato binário (big-endian, ponteiro de 2 ou 4 bytes, 0xFF na 1ª ocorrência do tipo)."""

    def __init__(self, base: int):
        self.buf = bytearray(CABECALHO)
        self.prox = base
        self.vistos: set[int] = set()

    def novo(self) -> int:
        self.prox += 1
        return self.prox

    @staticmethod
    def ptr(v: int) -> bytes:
        if v < 0x8000:
            return struct.pack(">H", v)
        return struct.pack(">HH", 0x8000 | (v & 0x7FFF), v >> 15)

    def no(self, tipo: int, campos: str, valores: list):
        self.buf += struct.pack(">H", tipo)
        if tipo not in self.vistos:
            self.vistos.add(tipo)
            self.buf += b"\xff"
        for c, v in zip("p" + campos, valores):
            if c == "p":
                self.buf += self.ptr(int(v))
            elif c == "i":
                self.buf += struct.pack(">i", int(v))
            elif c == "d":
                self.buf += struct.pack(">d", float(v))
            elif c == "v":
                self.buf += struct.pack(">3d", *map(float, v))
            else:
                self.buf += v.encode("ascii")


def _base_local(eixo):
    d = np.asarray(eixo, float)
    d /= np.linalg.norm(d)
    ref = np.eye(3)[int(np.argmin(np.abs(d)))]
    e1 = np.cross(ref, d)
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(d, e1), d


def xt_prisma(aneis: list, comprimento: float, origem=(0.0, 0.0, 0.0), eixo=(1.0, 0.0, 0.0),
              base_indice: int = 10, corpo: int = 3) -> bytes:
    """Parasolid binário de um prisma reto: seção `aneis` (mm) extrudada `comprimento` mm ao longo de `eixo`
    a partir de `origem` (mm). base_indice ≥ 0x8000 exercita os ponteiros de 4 bytes."""
    w = _Escritor(base_indice)
    e1, e2, d = _base_local(eixo)
    o = np.asarray(origem, float) / 1000.0
    L = comprimento / 1000.0

    def P(x, y, t):
        return o + (x * e1 + y * e2) / 1000.0 + d * t

    casca = w.novo()
    faces, nos_fin = [], {}              # nos_fin: id → dados (gravados no fim, depois de saber os laços)
    arestas = []                         # (idx, curva, fin+, fin−)
    pontos_vert = []

    def vertice(p):
        iv, ip = w.novo(), w.novo()
        pontos_vert.append((iv, ip, p))
        return iv

    def aresta(curva, va, vb):
        ia, fp, fn = w.novo(), w.novo(), w.novo()
        nos_fin[fp] = {"vertice": vb, "outro": fn, "aresta": ia, "sentido": "+"}
        nos_fin[fn] = {"vertice": va, "outro": fp, "aresta": ia, "sentido": "-"}
        arestas.append((ia, curva, fp))
        return fp, fn

    def face(sup, lacos_fins, sentido="+"):
        faces.append((w.novo(), sup, lacos_fins, sentido))

    caps_ini, caps_fim = [], []          # laços (listas de fins) das tampas
    for anel in aneis:
        if isinstance(anel, tuple) and anel and anel[0] == "C":
            _, cx, cy, r = anel
            c0, c1 = P(cx, cy, 0.0), P(cx, cy, L)
            fp0, fn0 = aresta(("circulo", c0, d, e1, r / 1000.0), NULO, NULO)
            fp1, fn1 = aresta(("circulo", c1, d, e1, r / 1000.0), NULO, NULO)
            externo = anel is aneis[0]
            face(("cilindro", c0, d, r / 1000.0, e1), [[fp0], [fn1]], "+" if externo else "-")
            caps_ini.append([fn0])
            caps_fim.append([fp1])
            continue
        pts = [np.asarray(p, float) for p in anel]
        n = len(pts)
        vb = [vertice(P(*p, 0.0)) for p in pts]
        vt = [vertice(P(*p, L)) for p in pts]
        coords = {vb[i]: P(*pts[i], 0.0) for i in range(n)} | {vt[i]: P(*pts[i], L) for i in range(n)}
        B = [aresta(("reta", coords[vb[i]], coords[vb[(i + 1) % n]] - coords[vb[i]]), vb[i], vb[(i + 1) % n])
             for i in range(n)]
        T = [aresta(("reta", coords[vt[i]], coords[vt[(i + 1) % n]] - coords[vt[i]]), vt[i], vt[(i + 1) % n])
             for i in range(n)]
        Lt = [aresta(("reta", coords[vb[i]], d), vb[i], vt[i]) for i in range(n)]
        for i in range(n):
            j = (i + 1) % n
            t = coords[vb[j]] - coords[vb[i]]
            nrm = np.cross(t, d)
            face(("plano", coords[vb[i]], nrm / np.linalg.norm(nrm), t / np.linalg.norm(t)),
                 [[B[i][0], Lt[j][0], T[i][1], Lt[i][1]]])
        caps_ini.append([B[i][1] for i in reversed(range(n))])
        caps_fim.append([T[i][0] for i in range(n)])
    face(("plano", o, -d, e1), caps_ini)
    face(("plano", o + d * L, d, e1), caps_fim)

    # superfícies, curvas, laços e então os nós na ordem do arquivo
    lacos_nos = []
    for fi, sup, lacos_fins, _s in faces:
        for seq in lacos_fins:
            il = w.novo()
            lacos_nos.append((il, seq[0], fi))
            for k, f in enumerate(seq):
                nos_fin[f].update(laco=il, frente=seq[(k + 1) % len(seq)], tras=seq[k - 1])
    sup_idx = {fi: w.novo() for fi, *_ in faces}
    cur_idx = {ia: w.novo() for ia, *_ in arestas}
    nid = iter(range(1, 1 << 30))
    primeiro_laco = {}
    for il, _f0, fi in lacos_nos:
        primeiro_laco.setdefault(fi, il)
    w.no(13, "ipppp", [casca, next(nid), NULO, corpo, NULO, faces[0][0]])
    for k, (fi, sup, _l, sent) in enumerate(faces):
        prox = faces[k + 1][0] if k + 1 < len(faces) else NULO
        w.no(14, "ipdpppppcppppp", [fi, next(nid), NULO, -3.14158e13, prox, NULO, primeiro_laco[fi], casca,
                                    sup_idx[fi], sent, NULO, NULO, NULO, NULO, NULO])
        cab = [sup_idx[fi], next(nid), NULO, fi, NULO, NULO, NULO, "+"]
        if sup[0] == "plano":
            w.no(50, "ipppppcvvv", cab + [sup[1], sup[2], sup[3]])
        else:
            w.no(51, "ipppppcvvdv", cab + [sup[1], sup[2], sup[3], sup[4]])
    for il, f0, fi in lacos_nos:
        w.no(15, "ipppp", [il, next(nid), NULO, f0, fi, NULO])
    for f, dd in nos_fin.items():
        w.no(17, "pppppppppc", [f, NULO, dd["laco"], dd["frente"], dd["tras"], dd["vertice"], dd["outro"],
                                dd["aresta"], NULO, NULO, dd["sentido"]])
    for ia, curva, fp in arestas:
        w.no(16, "ipdppppppp", [ia, next(nid), NULO, -3.14158e13, fp, NULO, NULO, cur_idx[ia], NULO, NULO, corpo])
        cab = [cur_idx[ia], next(nid), NULO, ia, NULO, NULO, NULO, "+"]
        if curva[0] == "reta":
            dv = curva[2] / np.linalg.norm(curva[2])
            w.no(30, "ipppppcvv", cab + [curva[1], dv])
        else:
            w.no(31, "ipppppcvvvd", cab + [curva[1], curva[2], curva[3], curva[4]])
    for iv, ip, p in pontos_vert:
        fin = next(f for f, dd in nos_fin.items() if dd["vertice"] == iv)
        w.no(18, "ipppppdp", [iv, next(nid), NULO, fin, NULO, NULO, ip, -3.14158e13, corpo])
        w.no(29, "ippppv", [ip, next(nid), NULO, iv, NULO, NULO, p])
    w.buf += b"\x00\x01"                                 # terminador (qualquer coisa que não seja nó)
    return bytes(w.buf)


def secao_particao(xt: bytes, bloco: int = 1 << 20, resto: int = 4096) -> bytes:
    """Seção Config-N-Partition: 28 bytes + 1º bloco (até `bloco` bytes) + blocos de `resto` bytes, cada fluxo
    zlib seguido de uint32 tamanho original e comprimido do próximo (0, 0 no fim)."""
    partes, pos, tam = [], 0, bloco
    while pos < len(xt):
        partes.append(xt[pos:pos + tam])
        pos += tam
        tam = resto
    corpo = bytearray()
    zs = [zlib.compress(p) for p in partes]
    for k, z in enumerate(zs):
        corpo += z
        nxt = (len(partes[k + 1]), len(zs[k + 1])) if k + 1 < len(zs) else (0, 0)
        corpo += struct.pack("<II", *nxt)
    cab = struct.pack("<I", len(corpo) + 24) + b"\x23\x1d\xd5\x71" + bytes(12) + struct.pack(
        "<II", len(partes[0]) if partes else 0, len(zs[0]) if zs else 0)
    return cab + bytes(corpo)


def xml_lista_corte(itens: list[dict], codificacao: str = "utf-8") -> bytes:
    """docProps/Config-0-Cutlist-Properties.xml com itens {"nome", "comprimento", "descricao", "quantidade",
    "material"} (codificação cp1252 reproduz os arquivos com acento "errado")."""
    xs = ['<Configuration id="0" Name="Default&lt;As Machined&gt;">']
    for k, it in enumerate(itens):
        xs.append(f'<Feature Name="{it["nome"]}" Type="Cut-List-Item" id="{30 + k}">'
                  f'<CustomProperty Name="LENGTH" Type="Text">{it["comprimento"]}</CustomProperty>'
                  f'<CustomProperty Name="Denominação" Type="Text">{it["descricao"]}</CustomProperty>'
                  f'<CustomProperty Name="MATERIAL" Type="Text">{it.get("material", "")}</CustomProperty>'
                  f'<CustomProperty Name="QUANTITY" Type="Text">{it["quantidade"]}</CustomProperty>'
                  f'<Quantity id="">{it["quantidade"]}</Quantity><ExcludeFromCutlist id="">FALSE'
                  f'</ExcludeFromCutlist><CutlistType id="">3</CutlistType></Feature>')
    xs.append("</Configuration>")
    return "".join(xs).encode(codificacao)


def sldprt(xts: list[bytes], itens: list[dict] | None = None, propriedades: dict | None = None) -> bytes:
    """Arquivo .SLDPRT sintético: partição com os corpos de `xts` (concatenados — cada xt_prisma com
    base_indice e corpo próprios, sem índices repetidos), lista de corte e propriedades do arquivo."""
    xt = CABECALHO + b"".join(x[len(CABECALHO):] for x in xts)
    secs = {"Contents/Config-0-Partition": secao_particao(xt, bloco=1024, resto=512)}
    if itens:
        secs["docProps/Config-0-Cutlist-Properties.xml"] = xml_lista_corte(itens, "cp1252")
    if propriedades:
        ps = "".join(f'<property name="{k}" pid="{8 + i}"><vt:lpstr>{v}</vt:lpstr></property>'
                     for i, (k, v) in enumerate(propriedades.items()))
        secs["docProps/custom.xml"] = (
            '<?xml version="1.0" encoding="UTF-8"?><Properties xmlns="http://schemas.openxmlformats.org/'
            'officeDocument/2006/custom-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/'
            f'2006/docPropsVTypes"><propertySection name="UserDefinedProperties">{ps}</propertySection>'
            '</Properties>').encode("utf-8")
    return C.montar(secs)
