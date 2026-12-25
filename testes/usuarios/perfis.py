"""Usuários simulados — perfis (personas). O perfil muda (1) a ORDEM em que a pessoa procura um comando nas abas da
faixa, (2) quantos "erros de caminho" (abas abertas sem achar o comando) ela tolera antes de apelar para a busca de
comando (Ctrl+Shift+P) e (3) a ordem das etapas do projeto que ela segue (ex.: quem vem do SAP2000 define norma e
combinações cedo).

A busca por aba é por PALAVRAS do nome da aba (não pelo número nem pela posição), para valer mesmo que a ordem das
abas mude: cada perfil tem, para cada comando, as palavras das abas onde ele espera achar o comando primeiro."""
from __future__ import annotations

from dataclasses import dataclass, field

FLUXO_ESPERADO = ("geometria", "secoes", "apoios", "cargas", "combinacoes", "analise", "verificacao", "relatorio")


@dataclass
class Perfil:
    chave: str
    nome: str
    descricao: str
    tolerancia: int                    # abas abertas em vão antes de usar "Procurar comando"
    ordem_abas: str                    # "sequencial" (aba por aba, da esquerda) ou "palpite" (palavras-chave)
    palpites: dict = field(default_factory=dict)   # comando (normalizado) → palavras de aba, em ordem de palpite
    etapas: tuple = FLUXO_ESPERADO     # ordem das etapas que este usuário segue
    usa_busca: bool = False            # conhece a busca de comando


INICIANTE = Perfil(
    "iniciante", "Iniciante", "Nunca usou o programa. Lê as abas da esquerda para a direita e abre uma por uma até "
    "achar; não conhece atalhos nem a busca de comando.", tolerancia=8, ordem_abas="sequencial")

SAP2000 = Perfil(
    "sap2000", "Engenheiro acostumado com SAP2000",
    "Pensa em Define/Assign/Analyze/Display: procura norma e combinações cedo (antes das cargas), espera tabelas, "
    "tenta a aba 'Análise' para tudo de norma; tolera 2 abas erradas e então usa a busca de comando.",
    tolerancia=2, ordem_abas="palpite", usa_busca=True,
    palpites={"norma e parametros": ("analise", "cargas", "resultados"),
              "combinacoes": ("analise", "cargas"),
              "fixacao": ("cargas", "perfil"), "membro estrutural": ("perfil", "esboco"),
              "verificar norma": ("analise", "resultados"), "relatorio": ("resultados", "analise"),
              "trelica": ("perfil", "trelica"), "gravidade": ("cargas", "analise")},
    etapas=("geometria", "secoes", "combinacoes", "apoios", "cargas", "analise", "verificacao", "relatorio"))

ANDAIME = Perfil(
    "andaime", "Projetista de andaime",
    "Conhece EN 12811-1 e abraçadeiras; vai direto à aba de andaime/treliça e espera achar lá tudo de andaime "
    "(cargas, verificação, memória). Tolera 3 abas erradas.", tolerancia=3, ordem_abas="palpite",
    palpites={"andaime": ("trelica", "andaime"), "plataforma": ("trelica", "andaime"),
              "cargas en 12811-1": ("trelica", "andaime", "cargas"),
              "analisar abracadeiras": ("trelica", "andaime", "resultados"),
              "verificar abracadeiras": ("trelica", "andaime"),
              "relatorio": ("trelica", "resultados"), "fixacao": ("cargas", "trelica")})

GALPAO = Perfil(
    "galpao", "Projetista de galpão / estrutura metálica",
    "Usa SOLIDWORKS e o SAP2000: desenha o esboço, aplica treliça e membros, apoios com chumbador; procura pela "
    "palavra da aba e tolera 3 abas erradas.", tolerancia=3, ordem_abas="palpite", usa_busca=True,
    palpites={"trelica": ("trelica", "perfil"), "membro estrutural": ("perfil",),
              "fixacao": ("cargas", "fixac"), "norma e parametros": ("analise", "resultados"),
              "verificar norma": ("resultados", "analise"), "relatorio": ("resultados",)})

PERFIS = {p.chave: p for p in (INICIANTE, SAP2000, ANDAIME, GALPAO)}


def ordem_de_busca(perfil: Perfil, comando: str, abas: list[str], atual: str) -> list[str]:
    """Ordem em que este perfil abre as abas procurando 'comando' (nomes reais das abas da faixa, na ordem atual):
    a aba aberta primeiro (quem olha a tela vê o que está aberto), depois os palpites, depois o resto da esquerda
    para a direita."""
    from testes.usuarios.localizar import norm
    ordem = [atual] if atual in abas else []
    if perfil.ordem_abas == "palpite":
        for palavra in perfil.palpites.get(norm(comando), ()):
            ordem += [a for a in abas if palavra in norm(a) and a not in ordem]
    ordem += [a for a in abas if a not in ordem]
    return ordem
