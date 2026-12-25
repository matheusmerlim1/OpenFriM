"""Nome do papel de cada tubo de andaime nas frases do diagnóstico (nucleo.diagnostico_andaime e
nucleo.diagnostico_apoios), como frase inteira com o artigo/preposição já certos.

Antes (até 25/dez) a frase era montada concatenando artigo + papel ("d" + "o" + " montante") e saía em português no
en/es ("add a tube to bundle da longarina", "click nesta diagonal"), com os nomes internos crus ("do transv_inf",
"da planta") e "desto montante" no "deste". Agora cada (papel, forma) é uma frase em português com tradução inteira
em nucleo/idioma/{en,es}_nucleo_papeis.json — terminologia da EN 12810/12811 em inglês (standard, ledger, transom,
diagonal brace, toe board, guardrail, base plate) e da UNE-EN em espanhol (montante, larguero, travesaño, diagonal,
rodapié, barandilla, placa base).

Formas: "d" (do/da), "n" (no/na), "nest" (neste/nesta), "dest" (deste/desta), "o" (o/a)."""
from __future__ import annotations

from nucleo.idioma import t

# papel interno → (nome em português, feminino)
NOMES = {"montante": ("montante", False), "longarina": ("longarina", True), "travessa": ("travessa", True),
         "diagonal": ("diagonal", True), "rodape": ("rodapé", False), "corrimao": ("corrimão", False),
         "travessao": ("travessão", False), "guarda_corpo": ("guarda-corpo", False), "poste": ("poste", False),
         "sapata": ("sapata", True), "banzo": ("banzo", False), "coluna": ("coluna", True), "viga": ("viga", True),
         "pendural": ("pendural", False), "transversal": ("transversal", True),
         "transv_inf": ("transversal inferior", True), "planta": ("diagonal de planta", True),
         "planta_inf": ("diagonal de planta inferior", True), "tubo": ("tubo", False)}
FORMAS = {"d": ("do", "da"), "n": ("no", "na"), "nest": ("neste", "nesta"), "dest": ("deste", "desta"),
          "o": ("o", "a")}


def nome(papel: str) -> tuple[str, bool]:
    """(nome em português, feminino); papel desconhecido: o próprio, sem "_", masculino."""
    return NOMES.get(papel, (str(papel).replace("_", " "), False))


def feminino(papel: str) -> bool:
    return nome(papel)[1]


def frase_pt(papel: str, forma: str = "d") -> str:
    """'da longarina', 'neste montante', 'o rodapé'… (sempre em português)."""
    n, fem = nome(papel)
    return f"{FORMAS.get(forma or 'o', FORMAS['o'])[fem]} {n}"


def frase(papel: str, forma: str = "d") -> str:
    """A frase no idioma da tela (tradução inteira; em português, frase_pt)."""
    return t(frase_pt(papel, forma))
