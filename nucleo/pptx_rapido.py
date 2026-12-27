"""Imagens no PowerPoint sem custo quadrático (rodada 34 de tempo, 25/dez).

O python-pptx, a cada add_picture, percorre TODAS as relações do pacote duas vezes: para achar uma imagem igual
(SHA1) e para achar o próximo número livre (/ppt/media/imageN). No relatório do andaime (160 slides × 4 imagens) isso
eram ~5 milhões de acessos e vários segundos só para pôr as fotos. `acelerar(apresentacao)` troca as duas buscas por
um dicionário SHA1 → parte e pelo conjunto de números usados, montados uma vez — o mesmo resultado (mesma parte
reaproveitada, mesmo nome /ppt/media/imageN, mesmo arquivo) enquanto só se acrescentam imagens, que é o que o
relatório faz."""
from __future__ import annotations

PREFIXO = "/ppt/media/image"


class _ImagensRapidas:
    """Faz o papel de pptx.package._ImageParts (o lazyproperty `_image_parts` do pacote) com o índice em memória."""

    def __init__(self, pacote):
        from pptx.package import _ImageParts
        self._pacote, self._lenta = pacote, _ImageParts(pacote)
        self._por_sha1: dict = {}
        for parte in self._lenta:                    # as já existentes (modelo vazio: nenhuma), 1ª de cada SHA1
            if hasattr(parte, "sha1"):               # SVG e tipos desconhecidos: ignorados, como no original
                self._por_sha1.setdefault(parte.sha1, parte)
        self._usados = {p.partname.idx for p in pacote.iter_parts()
                        if p.partname.startswith(PREFIXO) and p.partname.idx is not None}
        self._prox = 1

    def __iter__(self):
        return iter(self._lenta)

    def get_or_add_image_part(self, image_file):
        """A parte da imagem: a já existente com o mesmo SHA1 ou uma nova (como _ImageParts)."""
        import os
        from pptx.parts.image import Image, ImagePart
        from .png_fundo import tomar
        dados = tomar(image_file) if isinstance(image_file, str) else None    # r37: PNG recém-gravado, da memória
        imagem = Image.from_file(image_file) if dados is None else Image.from_blob(dados, os.path.basename(image_file))
        parte = self._por_sha1.get(imagem.sha1)
        if parte is None:
            parte = ImagePart.new(self._pacote, imagem)
            self._por_sha1[imagem.sha1] = parte
        return parte

    def proximo_nome(self, ext: str):
        """O 1º número livre (como Package.next_image_partname, que reaproveita buracos)."""
        from pptx.opc.packuri import PackURI
        while self._prox in self._usados:
            self._prox += 1
        self._usados.add(self._prox)
        return PackURI("%s%d.%s" % (PREFIXO, self._prox, ext))


def acelerar(apresentacao):
    """Liga o índice de imagens no pacote da apresentação (python-pptx). Devolve a própria apresentação."""
    from nucleo import xpath_rapido
    xpath_rapido.instalar()                           # r49: XPath do python-pptx compilado 1× por expressão
    pacote = apresentacao.part.package
    if not isinstance(pacote.__dict__.get("_image_parts"), _ImagensRapidas):
        rapidas = _ImagensRapidas(pacote)
        pacote.__dict__["_image_parts"] = rapidas     # lazyproperty: lido do __dict__ da instância
        pacote.next_image_partname = rapidas.proximo_nome
    return apresentacao
