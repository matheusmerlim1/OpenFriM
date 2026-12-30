"""Motor de tradução dos textos exibidos (o código fica em português; ver nucleo/idioma/__init__.py).

Dicionário = {"exato": {pt: tr}, "modelos": {pt_com_{}: tr_com_{0}}}. Ordem de tentativa de Tradutor.t():
  1. exato;  2. o mesmo sem espaço/pontuação nas pontas ("…", ":", "&" de atalho, "• "…);
  3. modelo de f-string (regex ancorada, indexada pelos 4 primeiros caracteres fixos — não testa milhares de regex;
     os valores capturados passam de novo pelo exato / pelo glossário de nomes);
  4. texto composto: por linha e por pedaços separados por " — ", " – ", "; ", ": ", " | ";
  5. sem tradução: o original. Por último, a vírgula decimal vira o separador do idioma (tabela DECIMAL)."""
from __future__ import annotations

import heapq
import re

DECIMAL = {"pt": ",", "en": ".", "es": ","}        # separador decimal exibido em cada idioma
_LETRA = re.compile(r"[A-Za-zÀ-ÿ]")
# vírgula decimal: número isolado (não "1,2,3", não "x1,5"); listas do programa usam ", " (com espaço)
# (seguido de ", " também: "(F1 -0,1, F2 0,0, F3 …)" ficava com vírgula no en — 25/dez)
_VIRGULA = re.compile(r"(?<![\w.,])(-?\d+),(\d+)(?!\w|,\S|\.\d)")
_PONTAS = re.compile(r"^([\s&•·\-–—>→⇒*(\[]*)(.*?)([\s…:.;,!?)\]*]*)$", re.S)
# "1.2. Título" / "5 Análise" / "[4] Livro" (referência da memória)
_NUMERACAO = re.compile(r"^((?:\d+(?:\.\d+)*\.?|\[\d+\])\s+)(\S.*)$", re.S)
# "1,841 NÃO ATENDE" / "  → NÃO ATENDE" / "0,95 → ATENDE" (status da verificação): número decimal e/ou seta antes
_NUM_SETA = re.compile(r"^(\s*(?:[-−]?\d+(?:[.,]\d+)+\s*)?(?:[→⇒]\s*)?)(\S.*)$", re.S)
# "significado (unidade);" / "área efetiva (alma esbelta) (mm²)": o texto antes do último parêntese e o de dentro
# à parte
_ENVOLTO = re.compile(r"^(\s*)\((.*)\)([\s;:.,]*)$", re.S)


def _equilibrado(t: str) -> bool:
    n = 0
    for c in t:
        n += (c == "(") - (c == ")")
        if n < 0:
            return False
    return n == 0


_PARENTESE_FIM = re.compile(r"^(.*?\S)(\s*)\(((?:[^()]|\([^()]*\))*)\)([\s;:.,]*)$", re.S)
_SEPARADORES = ("\n", " — ", " – ", " › ", "; ", ": ", " | ", " · ", " / ", "   ")
_TAG = re.compile(r"(<[A-Za-z/!][^>]*>)")          # texto rico do Qt (<b>…</b>, <br>): traduz entre as marcas
_PREFIXO = 4                                       # caracteres fixos do início que indexam os modelos


_CAMPO = re.compile(r"(?<!\{)\{(?:\d*)(?::[^{}]*)?\}(?!\})")   # {} / {:g} / {0:.2f} (não {{ }})


def _numerar(v: str) -> str:
    """Campos do texto traduzido → {0}, {1}… na ordem (os já numerados ficam)."""
    n = iter(range(100))
    return _CAMPO.sub(lambda m: m.group(0) if re.match(r"\{\d", m.group(0)) else "{%d}" % next(n), v)


def _regex_modelo(pt: str):
    """'Barra {} ({{x}})' → (regex ancorada, parte fixa inicial, partes fixas)."""
    partes, buf, i = [], "", 0
    while i < len(pt):
        dois = pt[i:i + 2]
        if dois in ("{{", "}}"):
            buf += dois[0]
            i += 2
        elif dois == "{}":
            partes.append(buf)
            buf = ""
            i += 2
        else:
            buf += pt[i]
            i += 1
    partes.append(buf)
    rx = "(.+?)".join(re.escape(p) for p in partes)
    if len(partes) > 1 and partes[-1] == "" and partes[-2].strip():   # r50: campo no fim pode vir vazio ("…1,0.{extra}"
        rx = rx[:-5] + "(.*?)"                                         # sem extra saía meio em português)
    return re.compile(rx + r"\Z", re.S), partes[0], [p for p in partes if p.strip()]


class Tradutor:
    """Tradução de um idioma: exato + modelos indexados + glossário de nomes (nome())."""

    def __init__(self, cod: str, exato: dict, modelos: dict, nomes: dict | None = None):
        self.cod = cod
        self.dec = DECIMAL.get(cod, ".")
        self.exato = {k: v for k, v in exato.items() if isinstance(v, str) and v and not _CAMPO.search(k)}
        modelos = dict(modelos)
        for k, v in exato.items():                     # "exato" com campo de format ("Ponto ({:g}, …)") → modelo
            if isinstance(v, str) and v and _CAMPO.search(k) and "{}" not in k:
                modelos.setdefault(_CAMPO.sub("{}", k), _numerar(v))
        self.reverso: dict = {}                    # texto exibido → original (getters do Qt)
        self._cache: dict = {}
        self._por_prefixo: dict = {}
        self._sem_prefixo: list = []
        for pt, tr in modelos.items():
            if not isinstance(tr, str) or not tr or "{}" not in pt:
                continue
            rx, ini, fixas = _regex_modelo(pt)
            if not fixas:
                continue
            item = (sum(map(len, fixas)), rx, tr, fixas)
            if ini:
                self._por_prefixo.setdefault(ini[:_PREFIXO], []).append(item)
            else:
                self._sem_prefixo.append(item)
        for lista in [*self._por_prefixo.values(), self._sem_prefixo]:
            lista.sort(key=lambda x: -x[0])         # o mais específico (mais texto fixo) primeiro
        self._nomes = None
        if nomes:
            pares = sorted(nomes.items(), key=lambda kv: -len(kv[0]))
            self._nomes = (re.compile("|".join(r"(?<![\w])" + re.escape(k) + (r"(?!\w)" if k[-1:].isalnum() or
                                       k[-1:] == "_" else "") for k, _ in pares)), dict(pares))

    # ---- números e nomes ----------------------------------------------------------------------------------------
    def numeros(self, s: str) -> str:
        if self.dec == "," or "," not in s:
            return s
        return _VIRGULA.sub(lambda m: f"{m.group(1)}{self.dec}{m.group(2)}", s)

    def nome(self, s: str) -> str:
        """Nome vindo do modelo (seção, perfil, material): glossário de palavras + separador decimal."""
        if not s or not isinstance(s, str):
            return s
        if self._nomes is not None:
            rx, tab = self._nomes
            s = rx.sub(lambda m: tab[m.group(0)], s)
        return self.numeros(s)

    # ---- texto ---------------------------------------------------------------------------------------------------
    def t(self, s: str) -> str:
        if not s or not isinstance(s, str):
            return s
        r = self._cache.get(s)
        if r is None:
            r = self._traduzir(s, 0)
            r = self.numeros(s if r is None else r)
            if len(self._cache) > 50000:
                self._cache.clear()
            self._cache[s] = r
            if r != s:
                self.reverso.setdefault(r, s)
        return r

    def texto(self, s: str) -> str:
        """Para exibir: a tradução; sem ela, o glossário de nomes (nome de seção vindo do modelo)."""
        r = self.t(s)
        if r == self.numeros(s) and self._nomes is not None and isinstance(s, str):
            r2 = self.nome(s)
            if r2 != r:
                self.reverso.setdefault(r2, s)
                return r2
        return r

    def original(self, s):
        """Texto exibido → o original em português (o próprio texto quando não foi traduzido)."""
        if not s or not isinstance(s, str):
            return s
        return self.reverso.get(s, s)

    def _exato_ou_nome(self, v: str, prof: int = 3) -> str:
        """Valor capturado por um modelo: exato; senão (texto composto) pedaços; senão o glossário de nomes."""
        r = self.exato.get(v)
        if r is None:
            r = self.exato.get(v.strip())
            if r is not None:
                r = v[:len(v) - len(v.lstrip())] + r + v[len(v.rstrip()):]
        if r is None and prof < 3 and _LETRA.search(v) and (" " in v or "\n" in v):
            r = self._traduzir(v, prof + 1)
        if r is None and self._nomes is not None:
            r = self.nome(v)
        return v if r is None else r

    def _modelo(self, s: str, prof: int = 3):
        cands = []
        for k in range(min(_PREFIXO, len(s)), 0, -1):
            cands.extend(self._por_prefixo.get(s[:k], ()))
        cands.sort(key=lambda x: -x[0])
        # o mais específico primeiro também entre os que começam por campo ("{} — {}: razão {} ({}). Falha por {}."):
        # antes eles vinham depois de todos os de prefixo e "Barra {}" pegava a frase do diagnóstico inteira (25/dez)
        for _, rx, tr, fixas in heapq.merge(cands, self._sem_prefixo, key=lambda x: -x[0]):
            if not all(f in s for f in fixas):
                continue
            m = rx.match(s)
            if m:
                vals = [self._exato_ou_nome(g, prof) for g in m.groups()]
                try:
                    return tr.format(*vals)
                except (IndexError, KeyError, ValueError):
                    continue
        return None

    def _traduzir(self, s: str, prof: int):
        """Tradução ou None. prof limita a recursão dos pedaços."""
        r = self.exato.get(s)
        if r is not None:
            return r
        m = _PONTAS.match(s)
        ini, meio, fim = m.groups() if m else ("", s, "")
        if meio and (ini or fim):
            r = self.exato.get(meio)
            if r is None and "&" in ini:
                r = self.exato.get("&" + meio)
            if r is not None:
                return ini.replace("&", "") + r + fim
        if not _LETRA.search(s):
            return None
        for suf in ("…", ":"):                     # "Salvar como" (sem as reticências do menu) → "Save as"
            r = self.exato.get(meio + suf)
            if r is not None and r.endswith(suf):
                return ini.replace("&", "") + r[:-len(suf)] + fim
        n = _NUMERACAO.match(s)
        if n:
            r = self._modelo(s, prof)              # r49: "3 item(ns): barras …" é o modelo "{} item(ns): …" inteiro,
            if r is not None:                      # não a numeração "5 Análise" (saía meio traduzido)
                return r
            r = self._traduzir(n.group(2), prof)
            if r is not None:
                return n.group(1) + r
        n = _NUM_SETA.match(s)
        if n and n.group(1).strip():
            r = self._traduzir(n.group(2), prof)
            if r is not None:
                return n.group(1) + r
        if "&" in s and "&&" not in s:            # atalho do menu ("&Arquivo"): traduz sem o &
            r = self._traduzir(s.replace("&", "", 1), prof)
            if r is not None:
                return r
        r = self._modelo(s, prof)
        if r is None and meio and (ini or fim):
            r2 = self._modelo(meio, prof)
            r = None if r2 is None else ini.replace("&", "") + r2 + fim
        if r is not None or prof >= 3:
            return r
        if "<" in s and _TAG.search(s):
            partes = _TAG.split(s)
            novos = [None if k % 2 or not p.strip() else self._traduzir(p, prof + 1) for k, p in enumerate(partes)]
            if any(n is not None for n in novos):
                return "".join(p if n is None else n for p, n in zip(partes, novos))
            return None
        for sep in _SEPARADORES:
            if sep in s:
                pedacos = s.split(sep)
                novos = [self._traduzir(p, prof + 1) if p.strip() else None for p in pedacos]
                if any(n is not None for n in novos):
                    return sep.join(p if n is None else n for p, n in zip(pedacos, novos))
        return self._parentese_fim(s, prof)

    def _parentese_fim(self, s: str, prof: int):
        """"tensão crítica (MPa);" → "critical stress (MPa);" — legenda "onde:" da memória (25/dez: saía em
        português no en/es). O de dentro do parêntese só muda se tiver tradução (unidades ficam)."""
        e = _ENVOLTO.match(s)                     # "  (E3 (eixo z))": o texto todo entre parênteses
        if e and _equilibrado(e.group(2)):
            r = self._traduzir(e.group(2), prof + 1)
            return None if r is None else f"{e.group(1)}({r}){e.group(3)}"
        m = _PARENTESE_FIM.match(s)
        if not m:
            return None
        cab, esp, dentro, fim = m.groups()
        r = self._traduzir(cab, prof + 1)
        if r is None:
            return None
        d = self._traduzir(dentro, prof + 1) if _LETRA.search(dentro) else None
        return f"{r}{esp}({dentro if d is None else d}){fim}"


class Identidade:
    """Português: nada muda (custo zero)."""
    cod = "pt"
    reverso: dict = {}

    @staticmethod
    def t(s):
        return s

    texto = nome = numeros = original = t
