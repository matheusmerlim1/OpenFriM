"""Lê a biblioteca de perfis de soldagem do SOLIDWORKS (pasta padrão e as "Weldment Profile Folders" das opções do SW) e grava o catálogo
LOCAL de perfis do OpenFriM (nucleo.perfis_sw.ARQ_CATALOGO). Os dados são do SOLIDWORKS: ficam só nesta máquina, fora
do repositório.

Cada arquivo .sldlfp é uma peça com uma configuração por tamanho; o esboço do perfil (ProfileFeature) é lido em cada
configuração (linhas e arcos, sem geometria de construção) e gravado em bruto (ARQ_BRUTO); depois
nucleo.perfis_sw.catalogo_de_brutos calcula as propriedades exatas pelo contorno.

uso: python -P ferramentas/importar_perfis_sw.py [filtro]   (abre um SOLIDWORKS só do OpenFriM na área de trabalho
     virtual 4 — nucleo/sw_proprio.py — e o fecha no fim; o SOLIDWORKS do usuário não é tocado)
     python -P ferramentas/importar_perfis_sw.py --refazer        (recalcula o catálogo a partir do bruto, sem SW)
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from nucleo import importar_perfis as IP  # noqa: E402


def main():
    refazer = sys.argv[1:2] == ["--refazer"]
    filtro = "" if refazer or len(sys.argv) < 2 else sys.argv[1]
    print("pastas:", *IP.pastas(), sep="\n  ")
    r = IP.importar(filtro, log=lambda t: print(t, flush=True), refazer=refazer)
    print(f"{r['perfis']} perfis no catálogo ({r['arquivos_novos']} arquivo(s) novos)")
    for a in r["avisos"][:40]:
        print("  aviso:", a)


if __name__ == "__main__":
    main()
