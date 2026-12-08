# opensees-interface

Interface gráfica de código aberto (MIT) para análise de pórticos espaciais de aço com o **OpenSees**, a partir de
modelos do **SAP2000** (`.$2k`/`.s2k` e, com o SAP2000 instalado, `.sdb`), com verificação pela **AISC 360-16** e
memória de cálculo em Word. O modelo volta para o SAP2000 com perfis, cargas e combinações.

## O que faz
- Abre o `.$2k` / `.s2k` do SAP2000 (e o `.sdb`, pelo SAP2000 instalado, numa instância própria e oculta):
  - unidades do arquivo (N, kN, kgf, tf, lb, kip × mm, cm, m, in, ft) convertidas para N, mm;
  - nós e barras com nome de texto ("N1", "CP-1"), mantidos na gravação;
  - seções e materiais;
  - liberações, pontos de inserção, ângulo de eixos locais, modificadores de propriedade;
  - malha automática nos nós intermediários (barra ligada a um nó que cai no meio dela, como no SAP2000);
  - cargas nodais, distribuídas (globais, projetadas e em eixo local) e pontuais;
  - cargas de área One way e Two way (regras conferidas no SAP2000 26);
  - cargas de aceleração (Accel UX/UY/UZ) com a Mass Source;
  - peso próprio das áreas com seção (chapa Shell/Membrane): γ·t × SelfWtMult, distribuído às barras das bordas;
  - casos com vários padrões e combinações de combinações.
  O que o programa não representa (molas, links, constraints, trechos rígidos de extremidade) aparece num aviso.
- Exporta para o SAP2000 (Arquivo › Exportar, Ctrl+E): `.sdb` (gerado pelo SAP2000 instalado) ou `.$2k`. Perfis AISC
  vão como perfis da biblioteca AISC16M; os demais (Gerdau, DIN, ArcelorMittal) levam modificadores que dão as
  propriedades do catálogo. O SAP2000 recalcula I/U/tubo pelas dimensões sem raio de concordância.
- Roda no OpenSees, por combinação:
  - 1ª ordem elástica;
  - 2ª ordem elástica (corrotacional);
  - flambagem elástica (autovalores de K₀ e K_G, tirados do OpenSees);
  - 2ª ordem inelástica com seções de fibras (aço Steel01), com carga limite pelo critério de perda de 80 % da rigidez.
- Vista 3D (PyVista):
  - seções, deformada, esforços P/V2/V3/T/M2/M3;
  - razão AISC por barra;
  - modos de flambagem;
  - seções escoadas, passo a passo.
- Clique numa barra para ver os esforços por estação (padrão SAP2000: eixos 1-2-3, kN, kN·m) e a verificação AISC
  360-16 (ASD ou LRFD, conforme as preferências do modelo): razão, equação, combinação e estação que governam.
- "Gerar memória": .docx com análises, reações, tabela de verificação e as figuras salvas.

Sem o OpenSees, um solver interno faz 1ª e 2ª ordem elástica.

## Instalar e rodar
```
pip install -r requirements.txt
python -m interface.app [modelo.$2k]
```
Na primeira vez, use **Configurar OpenSees** e aponte o `OpenSees.exe`, ou defina a variável `OPENSEES_EXE`.

## OpenSees — licença (importante)
O OpenSees **não é distribuído** com este programa. Cada usuário baixa o executável em
<https://opensees.berkeley.edu> e aceita a licença dele.

O OpenSees é livre para ensino, pesquisa e uso interno. Para uso comercial, a UC Berkeley pede licença própria: isso
inclui revenda e incorporação em produto, e há relatos de que vale também para uso que gere receita. Consulte o Office
of Technology Licensing da UC Berkeley antes de usar em serviço pago.

A licença MIT deste repositório cobre só o código daqui.

## Validação
Caso de teste: passarelas de acesso a baleeiras, 44 barras, 11 combinações, comparadas com SAP2000 e MASTAN2:
- 1ª ordem: deslocamentos iguais a 0,001 mm; razões AISC iguais ao MASTAN2 até a 3ª casa e a até 0,031 das do
  SAP2000;
- flambagem: balanço de Euler a menos de 2 %;
- 2ª ordem: amplificação 1/(1 − P/Pcr) a menos de 3 % (`testes/`).

## Limitações
- Combinações Envelope / Abs / SRSS (e as lineares que as usam) são lidas e gravadas, mas não analisadas.
- Molas, links, constraints, trechos rígidos de extremidade e a rigidez das cascas não entram na análise (aviso ao abrir).
- Cargas automáticas do SAP2000 (vento API 4F, ASCE…, sismo) não são geradas: o padrão fica só com as cargas
  atribuídas à mão (aviso ao abrir). A massa própria das chapas não entra nas cargas de aceleração.
- Só perfis I, U (Channel) e tubo (Pipe) na verificação e nas fibras.
- O comprimento destravado na verificação é o comprimento da barra no SAP2000.
- A verificação é uma ferramenta de apoio: o engenheiro responsável confere os resultados.

## Estrutura
- `nucleo/`: leitura do SAP2000, modelo, geração do script Tcl do OpenSees, leitura dos resultados, AISC 360-16 e
  memória.
- `interface/`: janela PySide6 com a vista PyVista.
- `testes/`: pytest.
