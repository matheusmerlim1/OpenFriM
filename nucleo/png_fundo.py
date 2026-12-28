"""PNG das figuras gravado em segundo plano (rodada 26 de tempo, 24/dez).

Na memória de cálculo de um galpão de 2 000 barras (760 figuras) a compressão PNG levava ~7 s e a cópia de cada
figura para o cache em disco (nucleo/cache_disco) mais ~3 s — tudo na mesma thread do desenho. Agora, dentro de um
lote (`lote()`), a imagem já desenhada vai para uma thread que a comprime UMA vez e grava os mesmos bytes no
arquivo da figura e no cache (troca atômica: quem procura no cache nunca acha um PNG pela metade), enquanto a
figura seguinte é desenhada. Os bytes são os do Image.save(caminho) de antes (o mesmo PNG). Quem vai ler as
figuras chama `esperar()` antes (fim de imagens_memoria / imagens_pptx). Fora de um lote: grava na hora, como antes.
Fila limitada (MAX_FILA imagens na memória) para não crescer a RAM.
Bytes guardados para o Word (guardar_bytes/tomar) levam o tamanho e a data do arquivo gravado: arquivo regravado
depois por outro caminho (savefig, cópia) não devolve os bytes velhos (25/dez)."""
from __future__ import annotations

import io
import os
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

MAX_FILA = 6                  # imagens esperando compressão (~3–5 MB cada)
THREADS = 2
MAX_BYTES = 300e6             # PNG recém-gravados guardados para o Word não os ler do disco de novo

_trava = threading.Lock()
_estado: dict = {"pool": None, "nivel": 0, "pend": {}, "vagas": None}
class _Guardados(dict):
    """{caminho: (bytes, marca)} com a soma dos bytes em dia (tempo-58: guardar_bytes somava todos a cada PNG —
    O(n²); ~240 mil somas no Word do andaime)."""
    total = 0

    def __setitem__(self, k, v):
        self.pop(k, None)
        super().__setitem__(k, v)
        self.total += len(v[0])

    def pop(self, k, *padrao):
        if k in self:
            v = super().pop(k)
            self.total -= len(v[0])
            return v
        return padrao[0] if padrao else super().pop(k)

    def clear(self):
        super().clear()
        self.total = 0


_bytes: dict = _Guardados()   # caminho → (bytes do PNG gravado, (tamanho, data) do arquivo) (lido 1× por tomar; r26)


_pastas: set = set()          # pastas já criadas por _escrever neste processo


def _chave(p) -> str:
    return os.path.normcase(os.path.abspath(str(p)))


def _escrever(dados: bytes, destino: Path) -> None:
    """Grava atômico (.tmp e troca) — um PNG lido por outro nunca está pela metade."""
    destino = Path(destino)
    pasta = str(destino.parent)
    if pasta not in _pastas:                           # tempo-58: o mkdir de uma pasta que já existe custa ~0,5 ms
        destino.parent.mkdir(parents=True, exist_ok=True)
        _pastas.add(pasta)
    tmp = destino.with_name(f"{destino.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        try:
            f = open(tmp, "wb")
        except FileNotFoundError:                      # a pasta saiu depois: cria de novo
            destino.parent.mkdir(parents=True, exist_ok=True)
            f = open(tmp, "wb")
        with f:
            f.write(dados)
        os.replace(tmp, destino)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise


def codificar(imagem) -> bytes:
    """Bytes do PNG (os mesmos de Image.save("x.png")); imagem = PIL.Image ou array (H, W, 3|4)."""
    from PIL import Image
    im = imagem if isinstance(imagem, Image.Image) else Image.fromarray(imagem)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _marca(caminho):
    """(tamanho, data) do arquivo; None = não existe. Sem abrir o arquivo (r39: nucleo/estado_arquivo — o os.stat do
    Windows abre e fecha o arquivo; ~3 900 consultas no relatório do andaime)."""
    from .estado_arquivo import marca
    return marca(caminho)


def guardar_bytes(caminho, dados: bytes) -> None:
    """Os bytes que acabaram de ir para `caminho`: quem vai lê-lo logo (o Word) pega daqui (tomar), sem abrir o
    arquivo — a 1ª leitura de um arquivo novo passa pelo antivírus (~3 ms; 720 figuras = ~2 s)."""
    k, marca = _chave(caminho), _marca(caminho)
    with _trava:
        _bytes.pop(k, None)
        if marca is not None and marca[0] == len(dados) and \
                _bytes.total + len(dados) <= MAX_BYTES:
            _bytes[k] = (dados, marca)


def tomar(caminho) -> bytes | None:
    """Bytes guardados do arquivo (e os solta, fora de manter()); None = ler do disco (também se o arquivo foi
    regravado depois: outro tamanho ou data). Espera a gravação pendente dele."""
    esperar(caminho)
    with _trava:
        e = (_bytes.get if _estado.get("manter") else _bytes.pop)(_chave(caminho), None)
    return e[0] if e is not None and _marca(caminho) == e[1] else None


def ja_gravado(caminho, dados: bytes) -> bool:
    """O arquivo já tem estes bytes (guardados por guardar_bytes e não regravado depois)? — r37: a escala de cores
    do SMath é a mesma do Word, no mesmo arquivo, e era regravada (160 no andaime)."""
    esperar(caminho)
    with _trava:
        e = _bytes.get(_chave(caminho))
    return e is not None and e[0] == dados and _marca(caminho) == e[1]


@contextmanager
def manter():
    """Bloco em que tomar() não solta os bytes: o Word, o SMath e o PowerPoint do mesmo relatório leem as mesmas
    figuras (r37: o SMath abria do disco as 800 do andaime, ~3 ms cada pelo antivírus: 2,5 s). No fim do bloco de
    fora, todos os guardados saem (como soltar_bytes)."""
    with _trava:
        _estado["manter"] = _estado.get("manter", 0) + 1
    try:
        yield
    finally:
        with _trava:
            _estado["manter"] -= 1
            if not _estado["manter"]:
                _bytes.clear()


def soltar_bytes() -> None:
    with _trava:
        _bytes.clear()


def _tarefa(imagem, destinos: list, extras: list, aviso=None, preparar=None) -> None:
    if preparar is not None:                           # r35: o recorte (aparar) também sai da linha do desenho
        imagem = preparar(imagem)
    dados = codificar(imagem)
    _escrever(dados, destinos[0])
    guardar_bytes(destinos[0], dados)
    if aviso is not None:                              # os bytes para quem os guarda (cache_figuras, sessão)
        aviso(dados)
    for d in extras:                                   # cache: falha de disco não para a memória
        try:
            _escrever(dados, d)
        except OSError:
            pass


def em_lote() -> bool:
    return _estado["nivel"] > 0


def gravar(imagem, destino, extras=(), aviso=None, preparar=None, copiar: bool = True) -> Future | None:
    """Grava a imagem em `destino` (e nos `extras`, ex. o PNG do cache). Num lote: em segundo plano (Future);
    fora: na hora (None). aviso(bytes do PNG), se dado, depois da compressão. preparar(imagem) → imagem a gravar
    (na thread da gravação; r35); copiar=False: a imagem é nova e ninguém mais a usa (sem a cópia de segurança)."""
    destino = Path(destino)
    extras = [Path(x) for x in extras]
    if not em_lote():
        _tarefa(imagem, [destino], extras, aviso, preparar)
        return None
    esperar(destino)                                   # o mesmo arquivo de novo: a gravação anterior termina antes
    if copiar:
        imagem = imagem.copy()                         # o array do VTK (ou a Image sobre ele) é reaproveitado
    _estado["vagas"].acquire()
    try:
        fut = _estado["pool"].submit(_tarefa, imagem, [destino], extras, aviso, preparar)
    except BaseException:
        _estado["vagas"].release()
        raise
    fut.add_done_callback(lambda _f: _estado["vagas"].release())
    with _trava:
        _estado["pend"][_chave(destino)] = fut
        for x in extras:
            _estado["pend"][_chave(x)] = fut
    return fut


def em_fundo(fn, *caminhos) -> None:
    """fn() na thread das gravações (r35: os metadados do cache de figuras); fora de um lote, na hora. esperar(c)
    de um dos `caminhos` espera por ela; erro sobe no esperar."""
    if not em_lote():
        fn()
        return
    for c in caminhos:
        esperar(c)
    _estado["vagas"].acquire()
    try:
        fut = _estado["pool"].submit(fn)
    except BaseException:
        _estado["vagas"].release()
        raise
    fut.add_done_callback(lambda _f: _estado["vagas"].release())
    with _trava:
        for c in caminhos:
            _estado["pend"][_chave(c)] = fut


def esperar(caminho=None) -> None:
    """Espera a gravação do arquivo (None = de todos). Erro de gravação sobe aqui."""
    with _trava:
        if caminho is None:
            futs = list(dict.fromkeys(_estado["pend"].values()))
            _estado["pend"].clear()
        else:
            f = _estado["pend"].pop(_chave(caminho), None)
            futs = [f] if f is not None else []
    for f in futs:
        f.result()


class lote:
    """Bloco em que as figuras são gravadas em segundo plano (aninhável); no fim espera todas."""

    def __enter__(self):
        with _trava:
            if _estado["nivel"] == 0:
                _estado["pool"] = ThreadPoolExecutor(THREADS, thread_name_prefix="png")
                _estado["vagas"] = threading.BoundedSemaphore(MAX_FILA)
            _estado["nivel"] += 1
        return self

    def __exit__(self, *exc):
        try:
            esperar()
        finally:
            with _trava:
                _estado["nivel"] -= 1
                fim = _estado["nivel"] == 0
                pool = _estado["pool"] if fim else None
                if fim:
                    _estado["pool"] = None
            if pool is not None:
                pool.shutdown(wait=True)
        return False
