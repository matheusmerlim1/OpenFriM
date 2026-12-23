"""Cache em disco da memória de cálculo (20/dez): gerar a memória de novo não refaz o que não mudou.

O caro de uma memória (modelo de ~2 500 barras: ~15 min) é a verificação pela norma (todas as combinações + os
autovalores do KL global), as rodadas das combinações das figuras e as ~200 imagens; o .docx em si leva segundos.
Com o cache ativo (ativar(proj, pasta) — o botão Relatório liga na pasta_padrao(saída)), cada resultado fica em
disco com uma chave de CONTEÚDO:

- rodada = (código do programa, modelo, combinação, análise, motor) → Rodada (deslocamentos, esforços, modos);
- verificação = (código, modelo, análise, motor, norma, método, combinações, opções) → resultado da norma + as
  rodadas que ela usou (voltam para proj.rodadas, como se tivessem rodado agora);
- figura = interface/janela/cache_figuras (modelo, rodada e verificação mostradas, parâmetros e estado da tela).

"modelo" = hash de tudo do ModeloSAP (geometria, seções, materiais, cargas, combinações, liberações, links, opções da
norma…); "código" = hash dos .py do programa, menos os que só escrevem o texto do relatório (mudar a redação da
memória não refaz conta nenhuma; mudar a norma ou o solver refaz). Qualquer mudança → outra chave → recalcula (nunca
reaproveita resultado velho). FORMATO entra em todas as chaves: cache de outro formato é ignorado."""
from __future__ import annotations

import contextlib
import copy
import dataclasses
import hashlib
import os
import pickle
import threading
from pathlib import Path

import numpy as np

FORMATO = 1
LIMITE_MB = 2000                  # acima disso os arquivos mais antigos (último uso) saem, ao ativar
# só escrevem o texto do relatório (Word, SMath, PowerPoint): fora da chave de código
SO_TEXTO = ("memoria_calculo/", "memoria_mc.py", "memoria.py", "passo_a_passo.py", "diagnostico_texto.py",
            "docx_tabela.py", "equacao_word.py", "relatorio_analise.py", "smath_passo.py", "pptx_passo.py")
FICA = ("memoria_calculo/razao_rotulos.py",)      # escolhe os rótulos da figura da razão: entra na chave
_codigo: dict = {}
_trava = threading.Lock()


class NaoHashavel(Exception):
    """Algo no objeto sem representação estável (função, objeto externo): não guarda."""


# ---- hash de conteúdo -------------------------------------------------------------------------------------------
def _alimentar(h, x, pilha: set) -> None:
    if isinstance(x, np.generic):                         # antes de float (np.float64 é float): número puro
        _alimentar(h, x.item(), pilha)
    elif x is None or isinstance(x, (bool, int, float, complex, str, bytes)):
        h.update(f"{type(x).__name__}:{x!r};".encode("utf-8", "surrogatepass"))
    elif isinstance(x, np.ndarray):
        if x.dtype == object:
            _alimentar(h, x.tolist(), pilha)
        else:
            a = np.ascontiguousarray(x)
            h.update(f"nd:{a.dtype.str}:{a.shape};".encode())
            h.update(a.tobytes())
    elif isinstance(x, Path):
        _alimentar(h, str(x), pilha)
    else:
        if id(x) in pilha:
            raise NaoHashavel("referência circular")
        pilha.add(id(x))
        try:
            _composto(h, x, pilha)
        finally:
            pilha.discard(id(x))


_SIMPLES = frozenset((bool, int, float, str, type(None)))   # tipos EXATOS (np.float64 é subclasse de float: fora)


def _itens(h, seq, pilha: set) -> None:
    """_alimentar de cada item, com o caso comum (número, texto, None, vetor numérico) direto aqui: os mesmos bytes
    de _alimentar, sem uma chamada recursiva por item (rodada 7 de tempo: 660 mil chamadas no andaime grande)."""
    up = h.update
    for v in seq:
        t = type(v)
        if t in _SIMPLES:
            up(f"{t.__name__}:{v!r};".encode("utf-8", "surrogatepass"))
        elif t is np.ndarray and v.dtype != object:
            a = np.ascontiguousarray(v)
            up(f"nd:{a.dtype.str}:{a.shape};".encode())
            up(a.tobytes())
        elif t is tuple or t is list or t is dict:     # o mesmo de _alimentar → _composto, sem os isinstance
            if id(v) in pilha:
                raise NaoHashavel("referência circular")
            pilha.add(id(v))
            try:
                if t is dict:
                    up(f"dict{len(v)}{{".encode())
                    _itens(h, (z for kv in v.items() for z in kv), pilha)
                    up(b"}")
                else:
                    up(f"{t.__name__}{len(v)}[".encode())
                    _itens(h, v, pilha)
                    up(b"]")
            finally:
                pilha.discard(id(v))
        else:
            _alimentar(h, v, pilha)


def _composto(h, x, pilha: set) -> None:
    if isinstance(x, dict):
        h.update(f"dict{len(x)}{{".encode())
        _itens(h, (z for kv in x.items() for z in kv), pilha)    # chave, valor, chave, valor… (a mesma ordem)
        h.update(b"}")
    elif isinstance(x, (list, tuple)):
        h.update(f"{type(x).__name__}{len(x)}[".encode())
        _itens(h, x, pilha)
        h.update(b"]")
    elif isinstance(x, (set, frozenset)):                 # ordem de set muda entre execuções: ordena os hashes
        h.update(f"set{len(x)}[".encode() + b"".join(sorted(hash_conteudo(v).encode() for v in x)) + b"]")
    elif dataclasses.is_dataclass(x) or hasattr(x, "__dict__"):
        campos = vars(x) if hasattr(x, "__dict__") else {f.name: getattr(x, f.name) for f in dataclasses.fields(x)}
        if callable(x) and not dataclasses.is_dataclass(x):
            raise NaoHashavel(type(x).__name__)
        h.update(f"obj:{type(x).__module__}.{type(x).__qualname__}".encode())
        _composto(h, {k: v for k, v in campos.items() if not k.startswith("_")}, pilha)   # "_": caches derivados
    else:
        raise NaoHashavel(type(x).__name__)


def hash_conteudo(*partes) -> str:
    """Hash estável (entre execuções) do conteúdo: números byte a byte, dicts na ordem, sets ordenados, objetos
    pelos atributos públicos. NaoHashavel se houver algo sem representação estável."""
    h = hashlib.blake2b(digest_size=20)
    _alimentar(h, partes, set())
    return h.hexdigest()


def chave_codigo(*pastas: str, raiz: Path | None = None) -> str:
    """Hash dos .py do programa nas pastas (relativas à raiz do OpenFriM), sem os que só escrevem texto (SO_TEXTO).
    Sem os fontes (executável congelado), o próprio executável (tamanho e data). Calculado uma vez por execução."""
    raiz = Path(raiz) if raiz else Path(__file__).resolve().parent.parent
    if (raiz, pastas) in _codigo:
        return _codigo[(raiz, pastas)]
    h = hashlib.blake2b(digest_size=20)
    n = 0
    for p in pastas:
        for arq in sorted((raiz / p).rglob("*.py")):
            rel = arq.relative_to(raiz / p).as_posix()
            if p == "nucleo" and rel.startswith(SO_TEXTO) and rel not in FICA:
                continue
            h.update(f"{p}/{rel};".encode() + arq.read_bytes())
            n += 1
    if not n:
        import sys
        st = os.stat(sys.executable)
        h.update(f"{sys.executable}:{st.st_size}:{st.st_mtime_ns}".encode())
    _codigo[(raiz, pastas)] = h.hexdigest()
    return _codigo[(raiz, pastas)]


def _motor(motor: str) -> str:
    """O executável do motor entra na chave da rodada (outra versão do OpenSees = outro resultado)."""
    if motor != "opensees":
        return motor
    from . import opensees as O
    try:
        st = os.stat(O.OPENSEES)
        return f"{O.OPENSEES}:{st.st_size}:{st.st_mtime_ns}"
    except OSError:
        return str(O.OPENSEES)


# ---- ativar / chave do modelo -----------------------------------------------------------------------------------
def pasta_padrao(saida) -> Path:
    """Pasta do cache de uma saída: na pasta local do programa (como as de trabalho, nucleo/pasta_trabalho), nunca
    ao lado do arquivo — pasta de projeto de cliente não ganha pasta nova. Mesma saída = mesma pasta."""
    from . import pasta_trabalho as PT
    loc = PT.local(saida)
    return PT.raiz_local().parent / "cache-memoria" / loc.name


def ativar(proj, pasta) -> Path:
    """Liga o cache do projeto na pasta (cria). Versão de formato diferente: o que havia sai."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    marca = pasta / "formato.txt"
    if not marca.exists() or marca.read_text(encoding="utf-8").strip() != str(FORMATO):
        for sub in ("rodadas", "verificacao", "figuras"):
            for a in (pasta / sub).glob("*") if (pasta / sub).is_dir() else ():
                a.unlink(missing_ok=True)
        marca.write_text(str(FORMATO), encoding="utf-8")
    _podar(pasta)
    proj.__dict__["_cache_pasta"] = pasta
    return pasta


def desativar(proj) -> None:
    proj.__dict__.pop("_cache_pasta", None)


def uso(proj, zerar: bool = False) -> dict:
    """Quantos itens vieram do cache desde o último zerar: {"rodadas", "verificacao", "figuras"}."""
    u = dict(proj.__dict__.get("_cache_uso", {}))
    if zerar:
        proj.__dict__["_cache_uso"] = {}
    return u


def pasta(proj) -> Path | None:
    return proj.__dict__.get("_cache_pasta") if proj is not None else None


def chave_modelo(proj) -> str | None:
    """Hash do modelo (sem o caminho do arquivo); dentro de congelado() é calculado uma vez só."""
    fixo = proj.__dict__.get("_cache_modelo")
    if fixo is not None:
        return fixo
    m = proj.sap
    est = {k: v for k, v in vars(m).items() if k != "arquivo" and not k.startswith("_")}
    if isinstance(est.get("esboco"), dict):            # listas vazias e o contador de ids que as ferramentas do
        est["esboco"] = {k: v for k, v in est["esboco"].items()     # esboço criam quando abrem (mesmo modelo)
                         if k != "prox_id" and v not in ([], {}, None)}
    try:
        return hash_conteudo(est)
    except NaoHashavel:
        return None


@contextlib.contextmanager
def congelado(proj):
    """O modelo não muda aqui dentro: a chave do modelo é calculada uma vez (várias rodadas/threads)."""
    if pasta(proj) is None or "_cache_modelo" in proj.__dict__:
        yield
        return
    proj.__dict__["_cache_modelo"] = chave_modelo(proj)
    try:
        yield
    finally:
        proj.__dict__.pop("_cache_modelo", None)


# ---- arquivos ----------------------------------------------------------------------------------------------------
def _arq(proj, tipo: str, ch: str, ext: str = ".pkl") -> Path:
    return pasta(proj) / tipo / f"{ch}{ext}"


def ler(proj, tipo: str, ch: str | None):
    """Objeto guardado (None = não há / ilegível)."""
    if ch is None or pasta(proj) is None:
        return None
    a = _arq(proj, tipo, ch)
    try:
        with open(a, "rb") as f:
            obj = pickle.load(f)
        os.utime(a)                                       # último uso (poda)
        with _trava:
            uso = proj.__dict__.setdefault("_cache_uso", {})
            uso[tipo] = uso.get(tipo, 0) + 1
        return obj
    except (OSError, pickle.PickleError, EOFError, AttributeError, ImportError, TypeError, ValueError):
        return None


def gravar(proj, tipo: str, ch: str | None, obj) -> None:
    """Grava (atômico: .tmp e troca). Falha de disco não para a memória: só não guarda."""
    if ch is None or pasta(proj) is None:
        return
    a = _arq(proj, tipo, ch)
    tmp = a.with_name(f"{a.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        a.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp, "wb") as f:
            pickle.dump(obj, f, protocol=5)
        os.replace(tmp, a)
    except (OSError, pickle.PicklingError, TypeError, AttributeError):
        tmp.unlink(missing_ok=True)


def _podar(pasta_: Path) -> None:
    arqs = [a for a in pasta_.rglob("*") if a.is_file() and a.name != "formato.txt"]
    tam = sum(a.stat().st_size for a in arqs)
    for a in sorted(arqs, key=lambda a: a.stat().st_mtime):
        if tam <= LIMITE_MB * 1e6:
            break
        tam -= a.stat().st_size
        a.unlink(missing_ok=True)


# ---- rodadas -----------------------------------------------------------------------------------------------------
def chave_rodada(proj, combo: str, analise: str, motor: str) -> str | None:
    if pasta(proj) is None:
        return None
    mod = chave_modelo(proj)
    return None if mod is None else hash_conteudo(FORMATO, "rodada", chave_codigo("nucleo"), mod, combo, analise,
                                                  _motor(motor))


def _limpa(rod):
    """Cópia rasa sem os guardados derivados ("_esforcos" etc., refeitos quando pedidos)."""
    r = copy.copy(rod)
    r.__dict__ = {k: v for k, v in rod.__dict__.items() if not k.startswith("_")}
    return r


def ler_rodada(proj, combo: str, analise: str, motor: str):
    rod = ler(proj, "rodadas", chave_rodada(proj, combo, analise, motor))
    if rod is not None:
        from .projeto_rodadas import ordenar
        proj.rodadas[(combo, analise)] = rod
        ordenar(proj)                                   # na ordem do modelo (fora de um lote de rodar_varias)
    return rod


def gravar_rodada(proj, rod) -> None:
    gravar(proj, "rodadas", chave_rodada(proj, rod.combo, rod.analise, rod.motor), _limpa(rod))


def com_cache_rodada(rodar):
    """Decorador de Projeto.rodar: devolve a rodada guardada (e grava a nova) quando o cache está ativo."""
    def envolto(self, combo, analise, motor="opensees", pronto=None):
        rod = ler_rodada(self, combo, analise, motor)
        if rod is None:
            rod = rodar(self, combo, analise, motor, pronto)
            gravar_rodada(self, rod)
        return rod
    envolto.__doc__, envolto.__name__ = rodar.__doc__, rodar.__name__
    return envolto


def separar_guardadas(proj, combos: list[str], analise: str, motor: str) -> tuple[dict, list[str]]:
    """({combo: rodada guardada}, combinações que faltam rodar) — rodar_varias só manda ao motor as que faltam."""
    feitas = {}
    for c in combos:
        r = ler_rodada(proj, c, analise, motor)
        if r is not None:
            feitas[c] = r
    return feitas, [c for c in combos if c not in feitas]


# ---- verificação -------------------------------------------------------------------------------------------------
def com_cache_verificacao(verificar):
    """Decorador de Projeto.verificar_aisc: com o cache ativo (e rodar_faltantes), o resultado da norma e as rodadas
    que ele usou voltam do disco; senão calcula e grava."""
    def envolto(self, analise="1a", rodar_faltantes=True, motor="opensees", progresso=None, norma=None,
                metodo=None, combos=None, opcoes=None):
        args = (analise, rodar_faltantes, motor, progresso, norma, metodo, combos, opcoes)
        if pasta(self) is None or not rodar_faltantes:
            return verificar(self, *args)
        with congelado(self):
            mod = chave_modelo(self)
            try:
                ch = None if mod is None else hash_conteudo(FORMATO, "verificacao", chave_codigo("nucleo"), mod,
                                                            analise, _motor(motor), norma, metodo, combos, opcoes)
            except NaoHashavel:
                ch = None
            guardado = ler(self, "verificacao", ch)
            if guardado is not None:
                res, usadas = guardado
                faltou = [u for u in usadas if (u[0], u[1]) not in self.rodadas and ler_rodada(self, *u) is None]
                if not faltou:
                    return res
            res = verificar(self, *args)
            usadas = [(c, a, r.motor) for (c, a), r in self.rodadas.items()]
            for (c, a), r in list(self.rodadas.items()):           # as de antes do cache também
                ch_r = chave_rodada(self, c, a, r.motor)
                if ch_r is not None and not _arq(self, "rodadas", ch_r).exists():
                    gravar_rodada(self, r)
            gravar(self, "verificacao", ch, (res, usadas))
            return res
    envolto.__doc__, envolto.__name__ = verificar.__doc__, verificar.__name__
    return envolto
