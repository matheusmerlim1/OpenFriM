"""Cobertura da tradução: textos em português do código (interface/ e nucleo/) que ainda não têm tradução nos
dicionários nucleo/idioma/<cod>_*.json.

uso: python -P ferramentas/idioma_cobertura.py [en|es] [--json faltando.json] [--listar]
  --json: grava os que faltam no formato dos dicionários ({"exato": {pt: ""}, "modelos": {pt: ""}}) — preencha
          os valores e salve como nucleo/idioma/<cod>_<bloco>.json (modelos: {} no português → {0}, {1}… na tradução).
Fluxo para texto novo: escrever o texto em português no código → rodar esta ferramenta → acrescentar ao dicionário.

Textos fixos (constantes) e modelos de f-string ("Barra {}" para f"Barra {n}") são extraídos pela árvore sintática;
docstrings, identificadores, chaves e unidades soltas ficam de fora; os textos internos (formatos de arquivo, comandos
de outros programas, fórmulas do SMath, nomes de norma, atalhos…) são ignorados pelas regras de
ferramentas/idioma_ignorar.json (interno())."""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
PASTAS = ("interface", "nucleo")
_PAL = re.compile(r"[a-zA-ZÀ-ÿ]{3,}")
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-/\\]*$")
_ACENTO = re.compile(r"[À-ÿ]")
_PT = re.compile(r"(^|\s)(de|da|do|das|dos|sem|com|para|no|na|nos|nas|um|uma|ou|ao|se|em|por|que|foi|deu|tem)(\s|$)",
                 re.IGNORECASE)


def _regras() -> tuple[list, set, set, dict]:
    try:
        d = json.loads((Path(__file__).resolve().parent / "idioma_ignorar.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [], set(), set(), {}
    return ([re.compile(p) for p in d.get("padroes") or []], set(d.get("formatos") or []), set(d.get("exato") or []),
            {a: re.compile(p) for a, p in (d.get("por_arquivo") or {}).items()})


_IGN = _regras()


def interno(s: str, arquivo: str = "") -> bool:
    """Texto interno (idioma_ignorar.json): nunca é mostrado traduzido — fica fora da cobertura. arquivo = caminho
    relativo à raiz com "/" (nos arquivos de formato, texto sem acento e sem palavra portuguesa comum é do formato)."""
    pad, formatos, exato, por_arq = _IGN
    s2 = s.replace("{}", "").strip()
    if s in exato or any(p.search(s2) or p.search(s) for p in pad):
        return True
    if arquivo in por_arq and por_arq[arquivo].search(s):
        return True
    return arquivo in formatos and not _ACENTO.search(s2) and not _PT.search(s2)


def util(s: str) -> bool:
    """Parece texto exibido (palavra de 3+ letras; não identificador/chave/formato)."""
    s2 = s.strip()
    if not _PAL.search(s2):
        return False
    if _IDENT.match(s2) and not (s2[:1].isupper() and re.search(r"[a-zà-ÿ]", s2[1:])) and not _ACENTO.search(s2):
        return False
    if re.match(r"^[%{]?[\w.:<>^+-]*[}%]?$", s2) and not _ACENTO.search(s2) and not s2[:1].isupper():
        return False
    return True


def textos(raiz: Path = RAIZ, pastas: tuple = PASTAS) -> tuple[list[str], list[str]]:
    """(exatos, modelos) do código, sem repetição, na ordem dos arquivos."""
    visto, ex, mo = set(), [], []
    for pasta in pastas:
        for p in sorted((raiz / pasta).rglob("*.py")):
            if "idioma" in p.parts or "__pycache__" in p.parts:
                continue
            rel = p.relative_to(raiz).as_posix()
            try:
                arv = ast.parse(p.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                continue
            docs = {id(n.body[0].value) for n in ast.walk(arv)
                    if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n.body
                    and isinstance(n.body[0], ast.Expr)}
            dentro = set()
            for n in ast.walk(arv):
                if isinstance(n, ast.JoinedStr):
                    for v in n.values:
                        dentro.add(id(v))
                    k = "".join(v.value.replace("{", "{{").replace("}", "}}") if isinstance(v, ast.Constant)
                                else "{}" for v in n.values)
                    if util(k.replace("{}", "")) and k not in visto and not interno(k, rel):
                        visto.add(k)
                        mo.append(k)
            for n in ast.walk(arv):
                if (isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs
                        and id(n) not in dentro and util(n.value) and n.value not in visto
                        and not interno(n.value, rel)):
                    visto.add(n.value)
                    ex.append(n.value)
    return ex, mo


def faltando(cod: str, raiz: Path = RAIZ) -> dict:
    """{"exato": [...], "modelos": [...]} sem tradução no idioma cod."""
    from nucleo import idioma as I
    tr = I._ler(cod)
    ex, mo = textos(raiz)
    modelos = set()
    for p in I.PASTA.glob(f"{cod}_*.json"):
        try:
            modelos.update((json.loads(p.read_text(encoding="utf-8")).get("modelos") or {}).keys())
        except (OSError, ValueError, AttributeError):
            continue
    sem_ex = [s for s in ex if s not in tr.exato and tr.t(s) == tr.numeros(s)]
    sem_mo = [s for s in mo if s not in modelos]
    return {"exato": sem_ex, "modelos": sem_mo, "total": len(ex) + len(mo)}


def main(argv: list[str]) -> int:
    cod = next((a for a in argv if a in ("en", "es")), "en")
    f = faltando(cod)
    n = len(f["exato"]) + len(f["modelos"])
    print(f"{cod}: {f['total'] - n} de {f['total']} textos com tradução; faltam {len(f['exato'])} fixos e "
          f"{len(f['modelos'])} modelos de f-string")
    if "--listar" in argv:
        for s in f["exato"] + f["modelos"]:
            print("  ", s.replace("\n", "\\n")[:150])
    if "--json" in argv:
        i = argv.index("--json")
        saida = Path(argv[i + 1]) if i + 1 < len(argv) else Path(f"{cod}_faltando.json")
        bloco = {"exato": dict.fromkeys(f["exato"], ""), "modelos": dict.fromkeys(f["modelos"], "")}
        saida.write_text(json.dumps(bloco, ensure_ascii=False, indent=1), encoding="utf-8")
        print("gravado:", saida)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
