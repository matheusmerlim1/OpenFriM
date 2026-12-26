"""Cache em disco da memória de cálculo (20/dez): gerar a memória de novo não refaz o que não mudou.

O caro de uma memória (modelo de ~2 500 barras: ~15 min) é a verificação pela norma (todas as combinações + os
autovalores do KL global), as rodadas das combinações das figuras e as ~200 imagens; o .docx em si leva segundos.
Com o cache ativo (ativar(proj, pasta) — o botão Relatório liga na pasta_padrao(saída)), cada resultado fica em
disco com uma chave de CONTEÚDO:

- rodada = (código do programa, modelo sem as opções da norma, combinação, análise, motor) → Rodada (deslocamentos,
  esforços, modos);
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
import hashlib
import os
import pickle
import threading
from pathlib import Path

from .hash_estavel import NaoHashavel, hash_conteudo  # noqa: F401 (reexportados: CD.hash_conteudo)

FORMATO = 1
LIMITE_MB = 2000                  # acima disso os arquivos mais antigos (último uso) saem, ao ativar
# 1ª ordem do solver interno em modelo pequeno (só barras): refazer (superposição: 20 combinações de 183 barras em
# ~0,03 s) custa menos que a 1ª leitura dos .pkl novos (~5–10 ms por arquivo, antivírus: 20 rodadas 0,21 s) — a
# rodada não vai ao disco; a verificação pela norma continua guardada e as rodadas dela são refeitas
PEQUENO_BARRAS = 500
# só escrevem o texto do relatório (Word, SMath, PowerPoint): fora da chave de código
SO_TEXTO = ("memoria_calculo/", "memoria_mc.py", "memoria.py", "passo_a_passo.py", "diagnostico_texto.py",
            "docx_tabela.py", "docx_salvar.py", "resumo_colunas.py",
            "equacao_word.py", "relatorio_analise.py", "smath_passo.py", "pptx_passo.py")
FICA = ("memoria_calculo/razao_rotulos.py",)      # escolhe os rótulos da figura da razão: entra na chave
_codigo: dict = {}
_trava = threading.Lock()


def chave_codigo(*pastas: str, raiz: Path | None = None) -> str:
    """Hash dos .py do programa nas pastas (relativas à raiz do OpenFriM), sem os que só escrevem texto (SO_TEXTO).
    Sem os fontes (executável congelado), o próprio executável (tamanho e data). Calculado uma vez por execução."""
    if not raiz and pastas in _codigo:            # r42: sem o Path.resolve() a cada consulta (~0,4 ms, 1× por figura)
        return _codigo[pastas]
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
    if raiz == Path(__file__).resolve().parent.parent:
        _codigo[pastas] = _codigo[(raiz, pastas)]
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
    an = chave_analise(proj)            # r41: um hash pesado só — o modelo = (análise, o que só a norma lê)
    if an is None:
        return None
    from .assinatura_analise import parte_norma
    try:
        return hash_conteudo("modelo", an, parte_norma(proj.sap))
    except NaoHashavel:
        return None


def chave_analise(proj) -> str | None:
    """Hash só do que a análise lê (nucleo.assinatura_analise: sem as opções da norma) — a chave das rodadas;
    dentro de congelado() é calculado uma vez só."""
    if "_cache_analise" in proj.__dict__:
        return proj.__dict__["_cache_analise"]
    from .assinatura_analise import assinatura
    return assinatura(proj.sap)


def campos_modelo(m, fora: tuple = ()) -> dict:
    """O que entra no hash do modelo: os campos do ModeloSAP menos o arquivo, os privados e `fora`; no esboço, sem
    as listas vazias e o contador de ids que as ferramentas do esboço criam quando abrem (o mesmo modelo)."""
    est = {k: v for k, v in vars(m).items() if k != "arquivo" and k not in fora and not k.startswith("_")}
    if isinstance(est.get("esboco"), dict):
        est["esboco"] = {k: v for k, v in est["esboco"].items() if k != "prox_id" and v not in ([], {}, None)}
    return est


@contextlib.contextmanager
def congelado(proj):
    """O modelo não muda aqui dentro: a chave do modelo é calculada uma vez (várias rodadas/threads)."""
    if pasta(proj) is None or "_cache_modelo" in proj.__dict__:
        yield
        return
    proj.__dict__["_cache_analise"] = chave_analise(proj)
    proj.__dict__["_cache_modelo"] = chave_modelo(proj)
    try:
        yield
    finally:
        proj.__dict__.pop("_cache_modelo", None)
        proj.__dict__.pop("_cache_analise", None)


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
        contar(proj, tipo)
        return obj
    except (OSError, pickle.PickleError, EOFError, AttributeError, ImportError, TypeError, ValueError):
        return None


def contar(proj, tipo: str) -> None:
    """Mais um item do tipo reaproveitado (uso())."""
    with _trava:
        uso_ = proj.__dict__.setdefault("_cache_uso", {})
        uso_[tipo] = uso_.get(tipo, 0) + 1


def existe(proj, tipo: str, ch: str | None) -> bool:
    """O item ainda está no cache em disco (não foi podado nem apagado)? Marca o último uso (poda)."""
    if ch is None or pasta(proj) is None:
        return False
    try:
        os.utime(_arq(proj, tipo, ch))
        return True
    except OSError:
        return False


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


def _arquivos(pasta_) -> list[tuple[float, int, str]]:
    """[(data, tamanho, caminho)] dos arquivos da pasta e subpastas (menos formato.txt). os.scandir (r28): no
    Windows o tamanho e a data vêm da própria listagem — antes 3 stat por arquivo (cache de ~5 mil arquivos:
    0,75 s a cada memória)."""
    out, pilha = [], [str(pasta_)]
    while pilha:
        try:
            it = os.scandir(pilha.pop())
        except OSError:
            continue
        with it:
            for e in it:
                try:
                    if e.is_dir(follow_symlinks=False):
                        pilha.append(e.path)
                    elif e.is_file() and e.name != "formato.txt":
                        st = e.stat()
                        out.append((st.st_mtime, st.st_size, e.path))
                except OSError:
                    continue
    return out


def _podar(pasta_: Path) -> None:
    """Acima de LIMITE_MB, os arquivos de uso mais antigo saem até caber."""
    arqs = _arquivos(pasta_)
    tam = sum(t for _, t, _ in arqs)
    for _, t, a in sorted(arqs, key=lambda x: x[0]):
        if tam <= LIMITE_MB * 1e6:
            break
        tam -= t
        Path(a).unlink(missing_ok=True)


# ---- rodadas -----------------------------------------------------------------------------------------------------
def barata(proj, analise: str, motor: str) -> bool:
    """Rodada que se refaz mais rápido do que se lê do disco (PEQUENO_BARRAS): fica fora do cache em disco."""
    m = proj.sap
    return (motor, analise) == ("interno", "1a") and len(m.barras) < PEQUENO_BARRAS and not getattr(m, "areas", None)


def chave_rodada(proj, combo: str, analise: str, motor: str) -> str | None:
    if pasta(proj) is None or barata(proj, analise, motor):
        return None
    mod = chave_analise(proj)                           # r41: outra norma, as mesmas rodadas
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
            if guardado is not None and _rodadas_da_verificacao(self, guardado[1]):
                return guardado[0]
            antes = set(self.rodadas)
            res = verificar(self, *args)
            cs = set(self.combos_aco() if combos is None else combos)
            usadas = [(c, a, r.motor) for (c, a), r in self.rodadas.items() if c in cs or (c, a) not in antes]
            for (c, a), r in list(self.rodadas.items()):           # as de antes do cache também
                ch_r = chave_rodada(self, c, a, r.motor)
                if ch_r is not None and not _arq(self, "rodadas", ch_r).exists():
                    gravar_rodada(self, r)
            gravar(self, "verificacao", ch, (res, usadas))
            return res
    envolto.__doc__, envolto.__name__ = verificar.__doc__, verificar.__name__
    return envolto


def _rodadas_da_verificacao(proj, usadas: list) -> bool:
    """Rodadas que a verificação guardada usou de volta em proj.rodadas: as do disco lidas, as baratas (fora do
    disco) refeitas, todas de uma vez por análise. False = alguma faltou (a verificação é refeita)."""
    refazer: dict = {}
    for c, a, m in usadas:
        if (c, a) in proj.rodadas:
            continue
        if barata(proj, a, m):
            refazer.setdefault((a, m), []).append(c)
        elif ler_rodada(proj, c, a, m) is None:
            return False
    for (a, m), cs in refazer.items():
        if any(isinstance(r, Exception) for r in proj.rodar_varias(cs, a, m)):
            return False
    return True
