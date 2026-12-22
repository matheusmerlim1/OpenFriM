"""Comandos do SOLIDWORKS que têm equivalente no OpenFriM (para importar os atalhos do SW).

Cada comando do OpenFriM (chave "Categoria/Nome" do diálogo de atalhos) aponta os NOMES curtos em inglês que o
SOLIDWORKS dá ao comando (tabela de strings de lang/english/sldresu.dll) e os IDs internos conferidos no SOLIDWORKS
2023 — o ID vale quando a DLL de nomes não existe ou está noutro idioma. Só entra o que tem equivalente real.
"Delete" do SW fica de fora de propósito: no OpenFriM a tecla Del já age conforme o foco (árvore, vista, esboço);
um atalho de janela para "Ferramentas/Apagar" tomaria a tecla de todos esses lugares."""
from __future__ import annotations

from dataclasses import dataclass

ORIENT = "Vista › Orientação (como no SOLIDWORKS)/"

# chave do OpenFriM: (nomes no SOLIDWORKS, IDs de comando do SOLIDWORKS)
MAPA: dict[str, tuple[tuple[str, ...], tuple[int, ...]]] = {
    "Arquivo/Novo modelo": (("New",), (57600,)),
    "Arquivo/Abrir modelo (.$2k, .s2k ou .sdb do SAP2000)": (("Open",), (57601,)),
    "Arquivo/Salvar": (("Save",), (57603,)),
    "Arquivo/Salvar como": (("Save As",), (57604,)),
    "Imagens/Imagem da vista 3D (alta resolução)": (("Screen Capture",), (38311,)),
    "Ajuda/Personalizar atalhos de teclado": (("Customize",), ()),
    "Editar/Desfazer": (("Undo",), (57643,)),
    "Editar/Refazer": (("Redo",), (57644,)),
    "Editar/Recarregar (aplica o painel aberto sem fechar)": (("Rebuild",), (32805,)),
    ORIENT + "Frontal": (("Front",), (33579,)),
    ORIENT + "Posterior": (("Back",), (33580,)),
    ORIENT + "Superior": (("Top",), (33581,)),
    ORIENT + "Esquerda": (("Left",), (33582,)),
    ORIENT + "Direita": (("Right",), (33583,)),
    ORIENT + "Inferior": (("Bottom",), (33584,)),
    ORIENT + "Isométrica": (("Isometric",), (33585,)),
    ORIENT + "Normal a": (("Normal To",), (33594,)),
    ORIENT + "Enquadrar (F na vista)": (("Zoom to Fit",), (34100,)),
    "Ferramentas/Esboço": (("Sketch",), (32884,)),
    "Ferramentas/Esboço 3D": (("3D Sketch",), (33060,)),
    "Ferramentas/Plano": (("Plane",), (32817,)),
    "Ferramentas/Linha": (("Line",), (32873,)),
    "Ferramentas/Linha de centro": (("Centerline",), (32889,)),
    "Ferramentas/Linha pelo ponto médio": (("Midpoint Line",), (52013,)),
    "Ferramentas/Retângulo": (("Corner Rectangle",), (32978,)),
    "Ferramentas/Retângulo pelo centro": (("Center Rectangle",), (43658,)),
    "Ferramentas/Retângulo por 3 pontos": (("3 Point Corner Rectangle",), (33805,)),
    "Ferramentas/Círculo": (("Circle",), (32885,)),
    "Ferramentas/Arco pelo centro": (("Centerpoint Arc",), (32877,)),
    "Ferramentas/Arco por 3 pontos": (("3 Point Arc",), (32980,)),
    "Ferramentas/Arco tangente": (("Tangent Arc",), (32883,)),
    "Ferramentas/Ponto": (("Point",), (32823,)),
    "Ferramentas/Dividir linha": (("Split Entities",), (33796,)),
    "Ferramentas/Aparar": (("Trim Entities",), (32926,)),
    "Ferramentas/Estender": (("Extend Entities",), (32931,)),
    "Ferramentas/Deslocar": (("Offset Entities",), (32964,)),
    "Ferramentas/Espelhar": (("Mirror Entities", "Mirror"), (32928, 33008)),
    "Ferramentas/Padrão linear": (("Linear Sketch Pattern", "Linear Pattern"), (33633, 32807)),
    "Ferramentas/Padrão circular": (("Circular Sketch Pattern", "Circular Pattern"), (33634, 32952)),
    "Ferramentas/Converter": (("Convert Entities",), (32923,)),
    "Ferramentas/Construção": (("Construction Geometry",), (33094,)),
    "Ferramentas/Cota inteligente": (("Smart Dimension",), (32862,)),
    "Ferramentas/Relações": (("Add Relation",), (32945,)),
    "Ferramentas/Selecionar": (("Select",), ()),
    "Ferramentas/Membro estrutural": (("Structural Member",), (38263,)),
    "Ferramentas/Aparar/Estender": (("Trim/Extend",), (38264,)),
    "Ferramentas/Tampa": (("End Cap",), (41382,)),
    "Ferramentas/Reforço": (("Gusset",), (38231,)),
    "Ferramentas/Solda": (("Weld Bead", "Fillet Bead"), (38329,)),
    "Ferramentas/Corte": (("Extruded Cut",), (32775,)),
    "Ferramentas/Furo": (("Hole Wizard", "Simple Hole"), (32863, 32778)),
    "Ferramentas/Chanfro": (("Chamfer",), (32777,)),
    "Ferramentas/Lista de soldas": (("Weld Table",), ()),
    "Ferramentas/Materiais": (("Edit Material",), (59526,)),
}


def _norm(nome: str) -> str:
    return nome.replace("&", "").strip().lower()


POR_NOME = {_norm(n): ch for ch, (nomes, _) in MAPA.items() for n in nomes}
POR_ID = {i: ch for ch, (_, ids) in MAPA.items() for i in ids}


def equivalente(id_sw: int, nome_sw: str, chaves=None) -> str | None:
    """Chave do comando do OpenFriM equivalente ao comando do SW (pelo nome; sem nome conhecido, pelo ID).
    `chaves` (opcional) = comandos que existem na janela; o que não estiver lá fica sem equivalente."""
    ch = POR_NOME.get(_norm(nome_sw or "")) or POR_ID.get(int(id_sw))
    if ch is None or (chaves is not None and ch not in chaves):
        return None
    return ch


@dataclass
class LinhaPrevia:
    tipo: str               # "teclado" | "busca" | "removido"
    id_sw: int
    nome_sw: str
    atalho: str
    chave: str | None       # comando do OpenFriM (None = sem equivalente)
    situacao: str
    acao: str | None        # "definir" | "limpar" | "busca" | None (nada a aplicar)
    marcado: bool = False


def previa(atalhos, mapa: dict[str, str], busca: dict[str, str], nomes: dict[str, str] | None = None):
    """Prévia da importação. `mapa` = {chave: atalho atual} dos comandos do OpenFriM, `busca` = {texto: chave} dos
    atalhos de busca já salvos, `nomes` = {chave: nome para mostrar}. Atalho que já é de outro comando fica
    desmarcado (marcar = passar para o comando do SW); sem equivalente/sem efeito não tem o que aplicar."""
    nomes = nomes or {}

    def nm(ch):
        return f"“{nomes.get(ch, ch)}”"
    out, alvos = [], set()
    for a in atalhos:
        ch = equivalente(a.id, a.nome, set(mapa))
        seq, base = a.atalho, dict(tipo=a.tipo, id_sw=a.id, nome_sw=a.nome, atalho=a.atalho, chave=ch)
        if a.tipo == "busca":
            atual = busca.get(seq.lower())
            if ch is None:
                ln = LinhaPrevia(**base, situacao="sem equivalente no OpenFriM", acao=None)
            elif atual == ch:
                ln = LinhaPrevia(**base, situacao="já é este atalho de busca", acao=None)
            elif atual:
                ln = LinhaPrevia(**base, situacao=f"troca: hoje chama {nm(atual)}", acao="busca")
            else:
                ln = LinhaPrevia(**base, situacao="entra", acao="busca", marcado=True)
        elif a.tipo == "teclado":
            donos = [c for c, s in mapa.items() if s and c != ch and s.lower() == seq.lower()]
            if ch is None:
                ln = LinhaPrevia(**base, situacao="sem equivalente no OpenFriM", acao=None)
            elif mapa.get(ch, "").lower() == seq.lower():
                ln = LinhaPrevia(**base, situacao="já é este atalho", acao=None)
            elif donos:
                ln = LinhaPrevia(**base, situacao="conflito: já é de " + ", ".join(nm(d) for d in donos)
                                 + " — marcado, passa para este", acao="definir")
            else:
                ln = LinhaPrevia(**base, situacao="entra", acao="definir", marcado=True)
            if ch:
                alvos.add(ch)
        else:
            ln = LinhaPrevia(**base, situacao="", acao=None)
        out.append(ln)
    for ln in out:                                          # removidos: só depois de saber quem recebe atalho novo
        if ln.tipo != "removido":
            continue
        if ln.chave is None:
            ln.situacao = "removido no SOLIDWORKS (sem equivalente)"
        elif ln.chave in alvos:
            ln.situacao = "removido no SOLIDWORKS (o comando recebe o atalho novo)"
        elif mapa.get(ln.chave, "").lower() == ln.atalho.lower():
            ln.situacao, ln.acao = f"removido no SOLIDWORKS — tirar de {nm(ln.chave)}", "limpar"
        else:
            ln.situacao = "removido no SOLIDWORKS (o OpenFriM não usa)"
    return out
