"""Gravar o .pptx sem comprimir de novo as imagens (rodada 39 de tempo), como nucleo/docx_salvar faz no Word (r28).

O python-pptx grava todas as partes com ZIP_DEFLATED. As fotos das análises já são PNG: no relatório do andaime
(640 fotos, ~33 MB) o zlib de novo nelas tomava ~0,6 s de ~0,7 s do save, sem reduzir nada que importe. Aqui o mesmo
PackageWriter do python-pptx ([Content_Types].xml, _rels/.rels, cada parte e as relações dela, na mesma ordem) com
as imagens guardadas (ZIP_STORED) e o resto (XML) comprimido como antes: o conteúdo de cada parte é o mesmo, byte a
byte. Versão do python-pptx sem essas peças: apresentacao.save de sempre."""
from __future__ import annotations

from zipfile import ZIP_STORED

from .docx_salvar import JA_COMPRIMIDAS


def salvar(apresentacao, saida) -> None:
    """apresentacao.save(saida) com as imagens sem recompressão."""
    try:
        from pptx.opc.serialized import PackageWriter, _ZipPkgWriter
        pkg = apresentacao.part.package
        rels, partes = pkg._rels, tuple(pkg.iter_parts())
    except (ImportError, AttributeError):
        apresentacao.save(saida)
        return

    class _Zip(_ZipPkgWriter):
        def write(self, pack_uri, blob) -> None:
            nome = pack_uri.membername
            self._zipf.writestr(nome, blob, compress_type=ZIP_STORED if nome.lower().endswith(JA_COMPRIMIDAS) else None)

    class _Pacote(PackageWriter):
        def _write(self) -> None:
            with _Zip(self._pkg_file) as w:
                self._write_content_types_stream(w)
                self._write_pkg_rels(w)
                self._write_parts(w)

    _Pacote.write(saida, rels, partes)
