"""Leitura de arquivos do SOLIDWORKS (.SLDPRT/.SLDASM/.SLDLFP) sem o SOLIDWORKS instalado.

- container: seções do arquivo (nomes ofuscados, deflate cru);
- propriedades: propriedades do arquivo e itens da lista de corte (XML de docProps);
- parasolid: geometria (Parasolid binário) da partição; membros: eixo e seção de cada corpo prismático;
- topologia: corpos (vértices, arestas, faces em mm); montagem: componentes e posições de um .SLDASM;
- leitor: ler_sldprt(caminho) → dicionário com tudo; sintetico: arquivos de teste."""
from .leitor import dados_leitor_sw, ler_sldprt

__all__ = ["dados_leitor_sw", "ler_sldprt"]
