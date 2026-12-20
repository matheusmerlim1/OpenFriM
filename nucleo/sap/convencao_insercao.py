"""Ponto de inserção e ângulo do perfil: convenção do OpenFriM × convenção do SAP2000 (19/dez).

O OpenFriM (desenho 3D, SOLIDWORKS, cálculo) põe o U com as abas para +3 (dorso em −3), e a "direita" da caixa
envolvente (pontos 3, 6, 9) do lado −3. O SAP2000 26, medido num balanço com força axial na ponta
(U 3" × 1/8", ângulo 270°): o U tem as abas para −3 (dorso em +3), e a direita fica do lado +3.
  CardinalPt 6 → centroide − nó = −10,7 mm·e3 (o nó no dorso);  4 → +27,4 mm·e3;  8 e 2 → +8,35 mm·e3.

Para o SAP2000 ver o MESMO perfil físico, o arquivo .$2k grava na convenção do SAP2000:
- U (Channel): ângulo + 180° (gira o perfil meia volta: as abas voltam para o mesmo lado no espaço); ponto de
  inserção com topo ↔ base (1↔7, 2↔8, 3↔9); deslocamento de nó em eixos locais com −2 e −3.
- demais formas: esquerda ↔ direita (1↔3, 4↔6, 7↔9); ângulo igual.
As duas trocas são involuções: a mesma função vale na leitura e na gravação.

Arquivos: o .$2k gravado a partir desta versão leva a tabela MARCA (convenção do SAP2000). Arquivo do SAP2000
(sem tabelas OPENSEES INTERFACE) também está na convenção do SAP2000. Arquivo antigo do OpenFriM (com tabelas
próprias e sem a MARCA) foi gravado na convenção interna — lido sem tradução, como antes.
"""
from __future__ import annotations

MARCA = "OPENSEES INTERFACE - CONVENCAO"
U_TOPO_BASE = {1: 7, 2: 8, 3: 9, 7: 1, 8: 2, 9: 3}
ESQ_DIR = {1: 3, 3: 1, 4: 6, 6: 4, 7: 9, 9: 7}


def trocar(b: dict, forma: str) -> None:
    """Converte a barra entre a convenção do OpenFriM e a do SAP2000 (nos dois sentidos), no lugar."""
    cp = int(b.get("cardinal", 10) or 10)
    if forma == "Channel":
        b["ang"] = (float(b.get("ang", 0.0) or 0.0) + 180.0) % 360.0
        if b["ang"] == 0.0:                         # como a leitura: sem rotação, sem a chave
            del b["ang"]
        b["cardinal"] = U_TOPO_BASE.get(cp, cp)
        o = b.get("jt_off")
        if o and str(o.get("sis", "")).lower() == "local":
            b["jt_off"] = {**o, "i": [o["i"][0], -o["i"][1], -o["i"][2]], "j": [o["j"][0], -o["j"][1], -o["j"][2]]}
    else:
        b["cardinal"] = ESQ_DIR.get(cp, cp)


def precisa_traduzir(T: dict) -> bool:
    """Tabelas lidas de um .$2k/.sdb: está na convenção do SAP2000? (MARCA ou arquivo sem tabelas do OpenFriM)."""
    if T.get(MARCA):
        return True
    return not any(str(k).startswith("OPENSEES INTERFACE") for k in T)


def para_sap(barras: dict, secoes: dict) -> dict:
    """{barra: cópia na convenção do SAP2000} (para gravar; o modelo em memória não muda)."""
    out = {}
    for f, b in barras.items():
        c = dict(b)
        trocar(c, secoes.get(b.get("secao"), {}).get("Shape", ""))
        out[f] = c
    return out


def de_sap(barras: dict, secoes: dict) -> None:
    """Barras lidas na convenção do SAP2000 → convenção do OpenFriM (no lugar)."""
    for b in barras.values():
        trocar(b, secoes.get(b.get("secao"), {}).get("Shape", ""))
