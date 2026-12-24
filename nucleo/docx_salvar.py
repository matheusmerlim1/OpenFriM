"""Gravar o .docx sem comprimir de novo as imagens (rodada 28 de tempo).

O python-docx grava todas as partes do pacote com ZIP_DEFLATED. As figuras da memória já são PNG (comprimidas): o zlib
de novo nelas tomava ~0,34 s de 0,44 s do save no galpão de 1 913 barras (300 figuras) e não reduzia nada que
importe (< 1 % do tamanho). Aqui a mesma sequência do PackageWriter do python-docx ([Content_Types].xml, _rels/.rels,
cada parte e as relações dela) com as imagens guardadas (ZIP_STORED) e o resto (XML) comprimido como antes: o
conteúdo de cada parte é o mesmo, byte a byte. Versão do python-docx sem essas peças: doc.save de sempre."""
from __future__ import annotations

from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

JA_COMPRIMIDAS = (".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".wdp")


def salvar(doc, saida) -> None:
    """doc.save(saida) com as imagens sem recompressão."""
    try:
        from docx.opc.packuri import CONTENT_TYPES_URI, PACKAGE_URI
        from docx.opc.pkgwriter import _ContentTypesItem
        pkg = doc.part.package
        parts = list(pkg.parts)
    except (ImportError, AttributeError):
        doc.save(saida)
        return
    for part in parts:
        part.before_marshal()
    with ZipFile(saida, "w", compression=ZIP_DEFLATED) as z:
        def grava(uri, blob):
            nome = uri.membername
            z.writestr(nome, blob, compress_type=ZIP_STORED if nome.lower().endswith(JA_COMPRIMIDAS) else None)
        grava(CONTENT_TYPES_URI, _ContentTypesItem.from_parts(parts).blob)
        grava(PACKAGE_URI.rels_uri, pkg.rels.xml)
        for part in parts:
            grava(part.partname, part.blob)
            if len(part.rels):
                grava(part.partname.rels_uri, part.rels.xml)
