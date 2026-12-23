# OpenFriM

**Página do projeto: <https://matheusmerlim1.github.io/OpenFriM/>**

Interface gráfica de código aberto (MIT) para modelar e analisar pórticos espaciais de aço com o **OpenSees**:
esboço no estilo do SOLIDWORKS (planos, relações, cotas inteligentes, membros estruturais) ou modelos do **SAP2000** (`.$2k`/`.s2k` e, com o SAP2000 instalado, `.sdb`), com verificação pela **AISC 360-16** e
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
- Memória de cálculo automática (Word): texto justificado, critérios e dados em tabelas, legenda "onde:" das
  variáveis de cada equação, folha de dados com autor/verificador/aprovador (a mesma pessoa se só o autor é
  informado), registro profissional e ART opcionais, revisão e índice de revisões só se informados; figuras na
  geometria indeformada (cor = resultado); carregamentos e deformação com figura à esquerda e tabela/contas à
  direita; tabelas longas e estreitas em duas colunas; figura da razão com o número e a razão das barras acima de
  0,80 (as 5 maiores se nenhuma) e a tabela só dessas barras.
- Deslocamentos pela NBR 8800 Anexo C: combinações de serviço (as marcadas "Deflection" no modelo; sem elas, criadas
  com fatores 1,0 — ELS-01…), flecha no vão do elemento (barras colineares entre apoios, não cada trecho) e limite
  da Tabela C.1 por tipo (viga de piso L/350 automático; cobertura, terça, rolamento escolhidos no diálogo; pilar
  H/300; balanço com L = 2 × comprimento). O critério anterior (cada barra, L/limite) continua como opção.
- Normas de verificação: AISC 360-16/22, AISC ASD 89, API RP 2A, DNV-OS-C101, NBR 8800:2008, **NBR 14762:2010**
  (U, cantoneira e perfil composto formados a frio: γ = 1,20 na compressão e 1,10 na flexão, largura efetiva,
  flexo-torção, interação linear; tubos e laminados seguem pela NBR 8800) e "NBR 8800 + NBR 14762" (as duas razões,
  vale a mais desfavorável). Opções: **KL pela flambagem global** (KL = π·√(E·I/(λ·N)), λ do 1º modo positivo da
  mesma combinação; desligada = K = 1) e **Lz fixo** (mm) para torção e FLT, p. ex. torção travada nos nós soldados.
- **Perfil composto** (Meus perfis › Composto): partes de catálogo ou paramétricas com rotação livre em graus e
  espelho; modelo pronto "U + cantoneira por cima (vértice para cima)"; opção "solda contínua (seção fechada)" com
  a torção de Bredt (J = 4·Am²/∮ds/t) e o centro de cisalhamento da célula; verificação pela NBR 8800 (Anexo E
  com Ne da flexo-torção, Q do Anexo F, FLT de seção caixão) ou pela NBR 14762.
- **Análise otimizada** (aba 6, ao lado de Analisar): roda várias versões do modelo para achar o perfil e a altura
  mais leves. Lista as variáveis do modelo (alturas/painel das treliças, perfil de banzo, montante, diagonal e
  contraventamento, membros e seções); cada uma ganha uma barra de faixa com duas alças (como a de volume): N
  valores abaixo e N acima do atual — cotas de passo em passo (50, 100 mm…), perfis N menores/maiores da mesma
  família (por massa ou altura, opção "mesma série"). Escolhe as normas e o fator (ex.: 0,8 em todas); cada
  variante é uma cópia analisada e verificada em segundo plano (progresso, tempo restante, cancelar; limite de 200
  rodadas). Tabela ordenável com a ótima (a mais leve que atende) destacada, gráfico massa × razão, **Aplicar ao
  modelo** (Ctrl+Z desfaz) e **relatório comparativo** (o que aumenta e o que diminui por norma) em Word, SMath
  ou Excel.
- **Relatório** fica na aba 7 Resultados; a seta abre **Salvar como…** para escolher os formatos (Word, SMath,
  PowerPoint, Excel com as tabelas, SAP2000, memória do andaime) — a escolha fica guardada para o próximo clique.
- Relatório (Word, SMath Studio, PowerPoint) com fotos das análises (4 vistas + escala de cores) e o passo a passo
  da verificação da barra mais solicitada de cada seção (pior caso) ou de cada elemento; no SMath as contas ficam
  vivas (recalculáveis).
- **Figura de utilização** (aba 7 Resultados), com **editor**: a figura do relatório na tela como sai no arquivo.
  Arraste os valores das barras (ganham linha de chamada), os títulos e a nota; duplo clique edita o texto; botão
  direito oculta um valor ou volta à posição automática; roda = zoom na vista, arrastar o fundo = mover. Ao lado:
  título da figura, títulos das vistas, nota, legenda das cores, tamanho (cm), dpi, fonte, espessura das barras, casas
  decimais, só U ≥ x. Desfazer (Ctrl+Z), Salvar como (PNG/SVG/PDF) e Usar no relatório — as edições ficam guardadas
  para a próxima figura com as mesmas vistas.
- Tabelas (Ctrl+T), com os nomes e campos do SAP2000 (*Display › Show Tables*): Joint Displacements, Joint Reactions,
  Base Reactions, Element Forces - Frames, Element Joint Forces - Frames, Buckling Factors, Steel Design 1 (Summary),
  2 (PMM Details) e 10 (Deflection Checks); filtro por combinação; exporta para Excel ou CSV. Ainda não há análise
  modal (Modal Periods/Participating Mass) nem Steel Design 3 (cisalhamento).
- Combinações: além de "Gerar combinações pela norma", a **Sugestão** mostra antes como ficaria cada combinação
  (fator de cada padrão, de onde vem, γ e ψ0 de cada carregamento) e cria só as marcadas; no diálogo de combinação,
  "Sugestão da norma…" preenche os fatores com uma delas.
- Carga segundo a norma (painéis de carga distribuída e de força nos nós): escolhe a norma e a carga, com a
  explicação de qual carga é e a memória da conta na barra escolhida — NBR 8800 Anexo B (cobertura, laje em
  construção), Petrobras N-2891 (pontes de tubulação: vigas principal, intermediária, longitudinal e atrito),
  ISO 14122-2/-3 (plataformas, escadas, degraus, guarda-corpo), DNV-OS-C101 Tab. 1 (conveses), NR-18 (periferia),
  ABS Ergonomic Notations Sec. 2/3/6 (passarelas, plataformas, escada vertical, guarda-corpo), Petrobras N-0279
  3.1.1–3.1.2 (plataformas, piso, escadas, peso de piso e tubulação) e ASTM F1166 11.2.2 (escadas).
- Modelos prontos de acesso e cobertura (passarela, plataforma, escada, escada marinheiro, galpão): a sobrecarga lista
  **todos os casos de todas as normas** (com norma e item) para marcar um ou vários; cada caso marcado vira um padrão
  próprio (SC_… área, PC_… pontual) e uma combinação COMBk = DEAD + caso. "Manual" usa o q e o P digitados.
- Esforços como diagrama do SAP2000 (P, V2, V3, T, M2, M3): faixa preenchida ao longo de cada barra, com largura
  proporcional ao valor e o momento do lado tracionado. Para voltar às barras coloridas, use o botão "Esforços: diagrama".
- Valores e legenda independentes (botões "Valores" e "Legenda" na aba 6): mostrar só a legenda, só os números, ou
  nenhum dos dois.
- Botão **⚙ Configurações** no canto da barra de cima, que reúne as opções de exibição, as opções do gráfico, as cores
  das linhas, Meus perfis e os atalhos.
- Cores das linhas (Vista › Cores das linhas): uma cor por perfil, por material ou única, editável; fica salva no
  modelo.
- Apoios desenhados como no SAP2000 (pirâmide verde em arame).
- **Meus perfis** (Editar › Meus perfis): permite criar, editar e remover perfis do seu catálogo (em meus_perfis.json).
  Eles aparecem no seletor de perfis, na norma "Meus perfis", em qualquer modelo. O editor de perfil também pode salvar
  ali com a caixa "Salvar também em Meus perfis". Editar um perfil cria sempre um perfil **novo**: o editor recusa o nome
  do perfil original e qualquer nome que já exista.
- Membro estrutural: ao clicar numa linha, o painel mostra o perfil que ela já tem (d, bf, A, rotação, ponto de
  inserção). O botão "Usar este perfil" copia esse perfil para o membro.
- Áreas (aba de cargas › Áreas): clique nas barras que fecham o contorno, ou clique dentro de um painel fechado.
  Painéis disponíveis ficam realçados. Você escolhe a seção (existente ou nova), o tipo e a espessura, e pode aplicar
  uma carga de área em kN/m². Contornos que já têm área são recusados.
- Carga de **pressão** (carga distribuída): F = p·A, dividida em partes iguais entre as barras selecionadas.
- A árvore de cargas mostra a força aplicada em cada carga e a resultante de cada padrão.
- Vento NBR 6123: as barras atingidas são escolhidas de dois jeitos. No automático, entram todas as barras do plano
  escolhido. Com "Escolher na vista…", você clica nas barras e o ✓ volta ao diálogo. O perfil não é mais pedido.
- Barra de arquivo no estilo do SOLIDWORKS: Início, Novo ▾, Abrir, Salvar ▾ (Salvar como, Exportar SAP2000, Exportar SOLIDWORKS),
  Imprimir ▾ (print, relatório), Desfazer/Refazer (Ctrl+Z/Ctrl+Y; valem para esboço, membros, cargas, vento e
  exclusões na árvore), Selecionar e Analisar (semáforo).
- Membro estrutural substitui o perfil anterior: uma linha ou arco nunca fica com dois perfis (as barras que já
  estão no trecho trocam de perfil; barra repetida é removida).
- Novo modelo: o perfil é escolhido na lista do catálogo (família + perfil) ou digitado.
- Abrir aceita .$2k/.s2k/.sdb, .sldprt (peça soldada) e .igs/.iges (linhas). Não há botões de importar separados.
- **Unidades dos resultados** (barra de status › "Unidades:", ou *Opções do gráfico*): sistemas prontos
  (kN·m·mm·MPa, N·mm·MPa, kN·m, kN·cm, kgf·cm, tf·m, kip·in·ksi, kip·ft·ksi) ou personalizado por grandeza (força,
  momento, tensão, deslocamento, comprimento). Converte o gráfico, o painel de resultados (nós/barras), a tabela de
  estações da barra selecionada e as tabelas do relatório; a escolha fica salva na configuração.
- **Tema** (⚙ Configurações › Tema): Claro, Escuro ou **CAESAR II** — cores do CAESAR II (painéis cinza-claro,
  seleção azul, barra de status verde, vista 3D branca e barras azul-aço como os tubos).
- **Fadiga** (aba 7 Resultados › Fadiga…), pela **AISC 360-16/-22 Apêndice 3**:
  - espectro em blocos: combinação A ↔ combinação B (ou carga que entra e sai), com o nº de ciclos de cada bloco;
  - categoria de detalhe padrão (A a E′, Tabela A-3.1, com exemplos), com outra categoria por barra se precisar;
  - em cada estação, faixa de tensão nos cantos da seção (P/A ± M3/S33 ± M2/S22; no tubo, 16 pontos do contorno);
  - vários blocos viram uma faixa equivalente (média cúbica, regra de Miner);
  - U = Δσ/F_SR, com F_SR = 6 900·(Cf/N)^0,333 ≥ F_TH (eq. A-3-1M);
  - também saem a vida em ciclos e o pico de tensão (≤ 0,66·Fy);
  - avisa quando o nº de ciclos é menor que 20 000 (a verificação não é obrigatória, 3.1);
  - o resultado vai para as Tabelas (Ctrl+T) e o relatório, e o espectro fica gravado no `.$2k`.
- **Içamento** (aba 7 Resultados › Içamento…): gera uma **cópia** do modelo pendurada no gancho; o original não muda.
  - O peso e o CG saem dos padrões escolhidos (estrutura apoiada nos olhais).
  - O gancho fica na vertical do CG; a altura padrão deixa a linga mais aberta a 60°.
  - Cada olhal recebe uma linga sem momento e sem peso.
  - Duas translações dos olhais travam os giros de corpo rígido; o resíduo nelas é conferido (≈ 0).
  - As combinações ICAM_ESTATICO, ICAM_GERAL e ICAM_OLHAL levam os fatores escolhidos:
    - API RP 2A-WSD 5.4.2.3: 2,0 / 1,35 em mar aberto, 1,5 / 1,15 em local abrigado;
    - DNV-ST-N001 Sec. 16: DAF da Tab. 16-1 × SKL × γc da Tab. 16-5 (1,30 olhal, 1,15 barras do olhal, 1,00 demais);
    - ou fatores manuais.
  - No modelo de içamento, o mesmo botão verifica:
    - as barras ligadas aos olhais pela ICAM_OLHAL e as demais pela ICAM_GERAL, na norma do modelo (vista colorida);
    - lingas: ângulo e força estática;
    - olhais: carga de projeto e força lateral de 5 % (API 5.4.2.1).
- **Apoio deslizante com atrito** (Fixação › "Deslizante com atrito μ"): Coulomb — o apoio fica preso enquanto a força
  horizontal cabe no atrito (|H| ≤ μ·N), desliza acima disso (a força de atrito μ·N age contra o movimento) e
  levanta se ficaria tracionado (só compressão). A análise itera o estado de cada apoio por fora do motor (solver
  interno, OpenSees, PyNite, Code_Aster), em 1ª e 2ª ordem; flambagem e inelástica usam os estados da 1ª ordem.
  As mensagens dizem quais apoios deslizaram/levantaram e a tabela de reações traz a coluna "Contato" (H usado de
  μ·N). Se o atrito não segura a estrutura (força horizontal maior que o atrito disponível e nenhum outro apoio
  horizontal), a análise avisa em vez de dar resultado. No `.$2k`: tabela própria `OPENSEES INTERFACE - ATRITO`; no
  `.s2k` só do SAP2000 o apoio fica fixo.
- **Salvar para o SOLIDWORKS e para o SAP2000** (*Salvar como…* › tipo, ou *Arquivo › Exportar*): o projeto continua no
  `.$2k` (com os dados do OpenFriM) e sai uma cópia:
  - `.s2k` / `.sdb` só com as tabelas do SAP2000 (sem as `OPENSEES INTERFACE - …`): o SAP2000 abre sem avisos;
  - `.sldprt` = peça soldada nativa, feita no SOLIDWORKS próprio do OpenFriM (área de trabalho virtual 4; o seu
    SOLIDWORKS não é tocado): recurso Soldagem, um esboço 3D com as linhas e UM membro estrutural por perfil (um
    grupo por barra, com o ângulo e o ponto de inserção do modelo); os perfis de soldagem (`.sldlfp`, contorno igual
    ao da vista 3D) ficam em "`<nome> - perfis SOLIDWORKS`"; material da biblioteca do SOLIDWORKS (ex. A36 → ASTM A36
    Steel; sem equivalente, o nome vai como texto) e datacard Friplan (Title/TitlePT, Spec/SpecPT, Material, Mass) na
    peça e em cada item da lista de corte. Abrir o `.sldprt` no OpenFriM devolve o mesmo modelo (teste com o
    SOLIDWORKS: sólido a menos de 0,5 mm).

Sem o OpenSees, um solver interno faz 1ª e 2ª ordem elástica e flambagem (conferido com o OpenSees em todos os modelos prontos).

### Motores de análise
O motor é escolhido no diálogo **Analisar** (F5) e na barra de ferramentas; a lista mostra só os motores instalados
nesta máquina. Na página de download o usuário marca quais motores quer (OpenSees, PyNite, Code_Aster, qualquer
combinação): o botão baixa o instalador e os pacotes marcados (das fontes oficiais) e a escolha vai no nome do
instalador (`OpenFriM-Instalador+opensees+pynite+codeaster.exe`), que já abre com ela marcada. O instalador usa os
pacotes que achar na pasta dele (também com o " (1)" do navegador) se o SHA-256 conferir; senão baixa. O que já está
instalado é pulado: os motores e o próprio OpenFriM quando o pacote é o mesmo (SHA-256 guardado na instalação). Falha ao
baixar um motor não desfaz a instalação do OpenFriM (a mensagem final avisa).

| Motor | Análises | Instalação | Licença |
|---|---|---|---|
| OpenSees | 1ª e 2ª ordem, flambagem, 2ª ordem inelástica (fibras) | programa externo (o instalador baixa) | própria da UC Berkeley (ver abaixo) |
| Solver interno | 1ª e 2ª ordem, flambagem | vem com o programa | MIT |
| PyNite ([PyNiteFEA](https://github.com/JWock82/Pynite)) | 1ª ordem, 2ª ordem (P-Δ) | o instalador baixa os pacotes do PyPI (0,3 MB) para `%LOCALAPPDATA%\Programs\PyNite` | MIT |
| Code_Aster ([code-aster.org](https://code-aster.org)) | 1ª ordem, 2ª ordem (grandes deslocamentos), flambagem | o instalador baixa o pacote Windows de [simulease.com](https://simulease.com) (400 MB; ~2,6 GB instalado) para `%LOCALAPPDATA%\Programs\code_aster`; outra instalação: *Arquivo › Configurar Code_Aster* ou `CODE_ASTER_EXE` | GPL — programa externo; o OpenFriM só escreve os arquivos e chama o `run_aster` |

- **PyNite** usa os mesmos eixos locais do solver interno: a 1ª ordem bate com ele até o arredondamento. O elemento é
  de Euler-Bernoulli (sem deformação por cortante; a rodada avisa) e não aceita links, cascas, diafragma, ligação
  semirrígida nem temperatura — nesses casos a mensagem manda usar o solver interno ou o OpenSees.
- **Code_Aster**: o OpenFriM gera a malha (`.mail`), os comandos (`.comm`: POU_D_T com área de cisalhamento ou
  POU_D_E; MECA_STATIQUE, STAT_NON_LINE GROT_GDEP, CALC_MODES MODE_FLAMB) e o `.export`; roda numa pasta temporária
  sem espaço no caminho e lê as tabelas impressas. Os arquivos ficam em `trabalho/<combinação> - <análise> - aster/`.
  Rótula = nó duplicado + LIAISON_DDL. A 2ª ordem é P-Δ, como no solver interno e no SAP2000: o `.comm` itera
  (KE + KG(N))·d = F com o N da iteração anterior até d parar de mudar, e os esforços e reações ganham a parcela
  KG·d (o Code_Aster calcula só KE·d + carga). Conferido com os modelos prontos (14/dez, Code_Aster 17.4): 1ª e 2ª
  ordem iguais ao solver interno (diferença ≤ 1,3e-4); o piperack, que passa da carga crítica (λ = 0,35), fica a
  0,9 % (lá a amplificação é de 5×, e qualquer diferença pequena da rigidez geométrica cresce junto). Na flambagem a
  rigidez geométrica do Code_Aster inclui os momentos fletores (flambagem lateral com torção, sem empenamento), então
  o fator pode sair bem menor que o do solver interno, que usa só o esforço normal (treliça 2,58 × 2,58; plataforma
  2,34 × 42,8; galpão 1,48 × 1,50; piperack 0,3538 × 0,3537 — no CALC_MODES o critério de pivô do MUMPS vai a
  NPREC=14, senão as diagonais esbeltas do piperack davam "matriz singular"). Mecanismo de verdade ele recusa.
- **Link-cinta** (*Link › Cinta (só tração)*): o link vira uma cinta de elevação — na malha, uma barra só axial com
  a rigidez EA da cinta (padrão 1 000 kN, poliéster), igual nos quatro motores; comprimida fica frouxa e a análise
  repete até estabilizar (como os cabos). Depois de rodar, a tabela *Cintas* (Ctrl+T), o log, o relatório Word e a
  vista mostram a tração máxima, o comprimento, o ângulo com a vertical e a cinta recomendada (NBR 15637-1 / EN 1492-1,
  FS 7:1, cor pela capacidade; enforcada M = 0,8, manilha M = 1,0 — tabela em `nucleo/cintas_tabela.py`). No SAP2000
  a cinta sai como link Hook (só tração em caso não linear).

## Baixar ou usar no navegador
- **Windows:** [OpenFriM-Instalador.exe](https://matheusmerlim1.github.io/OpenFriM/OpenFriM-Instalador.exe). Instala o
  programa na pasta que você escolher (a sugerida não pede administrador), baixa o OpenSees 3.8.0 do site oficial (depois de mostrar a licença) e cria os atalhos.
  Para remover: *Desinstalar OpenFriM* no Menu Iniciar ou em Aplicativos instalados do Windows.
- **Navegador:** [versão web](https://matheusmerlim1.github.io/OpenFriM/app/), com 1ª e 2ª ordem, flambagem e
  verificação pelas normas em modelos prontos ou num `.$2k`/`.s2k`. Não exporta modelo (só a imagem da vista). A tela
  segue a do programa: menus, barra de vistas (3D, Planta XY, Elevações XZ/YZ, Maximizar vista, Painel direito),
  CommandManager com as mesmas abas, árvore do modelo com os mesmos ramos, painel direito (Modelo com as tabelas,
  Barra selecionada, Resultados), Mensagens e a vista com cor por perfil, título e legenda.

## Rodar pelo código
```
git clone https://github.com/matheusmerlim1/OpenFriM.git
cd OpenFriM
pip install -r requirements.txt
python -P opensees_interface.py [modelo.$2k]
```
O OpenSees instalado pelo instalador é achado sozinho. Para usar outro, **Configurar OpenSees** ou a variável `OPENSEES_EXE`.

## Atualizações
Ao abrir, o programa pergunta ao GitHub (em segundo plano) se há commits novos no `main`. Se houver, mostra a lista
de todas as alterações desde a versão instalada e pergunta se deve atualizar: **Atualizar agora** (`git pull` no
clone e reiniciar), **Agora não** ou **Ignorar esta versão**. À mão: *Ajuda › Procurar atualizações*. O executável compara
com o último release e, havendo versão nova, chama o instalador, que troca os arquivos e abre o programa de novo. `OPENFRIM_SEM_ATUALIZACAO=1` desliga a consulta.

## Idioma (Português / English / Español)
*⚙ Configurações › Idioma / Language / Idioma* muda a tela, o relatório (Word, SMath, PowerPoint) e as figuras para
inglês ou espanhol; vale ao reiniciar (o programa oferece reiniciar). `OPENFRIM_IDIOMA=en|es|pt` tem prioridade. O código
continua em português: no outro idioma o que é exibido passa pelos dicionários `nucleo/idioma/<cod>_*.json`
(`{"exato": {pt: tr}, "modelos": {"Barra {}": "Frame {0}"}}`) e os nomes do modelo (seções, perfis) pelo glossário
`<cod>_nomes.json` só na exibição — o modelo/.$2k não muda. Em inglês a vírgula decimal vira ponto. Texto novo no código:
`python -P ferramentas/idioma_cobertura.py en --json faltando.json` lista o que falta traduzir; preencha e salve como
`nucleo/idioma/en_<bloco>.json`. Código: `nucleo/idioma/` + `interface/idioma_qt*.py` (ganchos do Qt).

## Registro de erros

Todo erro do programa fica anotado para ser corrigido depois: erro não tratado (inclusive dentro de botões), erro em
thread, falha de análise, vista/esboço que não desenhou, falha ao abrir ou exportar modelo. Cada ocorrência leva data,
versão, origem, mensagem, traceback e as últimas ações da janela. Ocorrências do mesmo defeito são agrupadas com a contagem.
Arquivo: `%LOCALAPPDATA%\OpenFriM\erros\erros.jsonl`; queda do processo sem exceção Python (VTK/Qt) vai para
`falhas_graves.log`. Para ver: *⚙ › Registro de erros* ou *Ajuda › Registro de erros*. Ali dá para **Copiar relatório**
(texto para mandar ou abrir um issue), **Abrir pasta** e **Limpar registro** depois de corrigido. No 1º erro de cada tipo
aparece um aviso; as repetições vão só para a barra de estado. Código: `nucleo/registro_erros.py` + `interface/erros_ui.py`.

## Perfis da biblioteca do SOLIDWORKS
Com o SOLIDWORKS instalado, os perfis de soldagem dele (`data\weldment profiles\`: ansi, ansi inch, AS, BSI, CISC,
DIN, GB, iso, JIS) entram no seletor de perfis como normas "SOLIDWORKS …":
```
python -P ferramentas/importar_perfis_sw.py PID    # PID de uma instância do SOLIDWORKS já aberta
python -P ferramentas/importar_perfis_sw.py --refazer
```
A ferramenta lê o esboço de cada tamanho (linhas e arcos, com os raios de concordância) e calcula as propriedades
pelo contorno: área, inércias, produto de inércia, módulos elástico e plástico (exatos); tf/tw medidos no contorno;
J e Cw por fórmulas de parede fina. I, U e tubo redondo vão para a verificação AISC; caixão, cantoneira, tê, barras e
perfis gerais entram na análise (fibras pelo contorno na 2ª ordem inelástica), sem verificação de norma. A vista 3D
desenha o contorno real. Os dados são do SOLIDWORKS: ficam só no computador (`%USERPROFILE%\.openfrim\`), fora do
repositório.

## Atalhos
Mouse e teclado como no SOLIDWORKS (*Ajuda › Atalhos*, F1); roda do mouse dá zoom no ponto do cursor. Qualquer
comando dos menus e do CommandManager pode ganhar atalho em *Ajuda › Personalizar atalhos de teclado* (avisa quando
o atalho já é de outro comando; fica salvo nas configurações).

## OpenSees — licença (importante)
O OpenSees **não é redistribuído** por este repositório: o instalador baixa o pacote oficial de
<https://opensees.berkeley.edu>, confere o SHA-256 e pede que o usuário aceite a licença.

O OpenSees é livre para ensino, pesquisa e uso interno. Para uso comercial, a UC Berkeley pede licença própria: isso
inclui revenda e incorporação em produto, e há relatos de que vale também para uso que gere receita. Consulte o Office
of Technology Licensing da UC Berkeley antes de usar em serviço pago.

A licença MIT deste repositório cobre só o código daqui.

## Publicar uma versão
1. Mexeu em `nucleo/` ou em `docs/app/`: `python -P ferramentas/gerar_web.py` (empacota o núcleo da versão web; um teste
   cobra) e `node testes/tela_web.mjs` (versão web no Chrome).
2. Mexeu em `ferramentas/instalador/`: `python -P ferramentas/gerar_instalador.py`.
3. Commit e push. Depois `python -P ferramentas/gerar_exe.py` e
   `gh release create vX.Y.Z dist/OpenFriM-windows.zip dist/OpenFriM-windows.zip.sha256`. O instalador e os programas já
   instalados usam sempre o último release.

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
- Verificação de norma: perfis I, U (Channel), tubo (Pipe), cantoneira (NBR 14762) e perfil composto (NBR).
- O comprimento destravado é o comprimento da barra no SAP2000, salvo as opções KL pela flambagem global e Lz fixo.
- Perfil composto aberto: o centro de cisalhamento não é calculado (x0 = y0 = 0, com aviso; pode ser informado).
- A verificação é uma ferramenta de apoio: o engenheiro responsável confere os resultados.

## Arquitetura e estrutura
Arquitetura **em camadas**:
- **Núcleo** (`nucleo/`): modelo, conversores, análise, normas e relatórios. Não depende da interface gráfica; o
  teste `test_organizacao.py` garante isso.
- **Apresentação** (`interface/`): PySide6 + PyVista. Usa o núcleo.
- **Motor de análise**: OpenSees (adaptador que gera o script e lê os resultados), o solver interno, PyNite ou
  Code_Aster; o `Projeto` escolhe qual usar (`MOTORES`, `ANALISES_MOTOR`).

A janela principal é uma **composição de mixins**: `interface.app.Janela` herda um mixin por assunto
(`interface/janela/`). O controle do esboço (`interface/esboco/controle.py`) e o PropertyManager seguem o mesmo
padrão. Os módulos antigos (`esboco_ui.py`, `conversor_sap.py`, `modelador.py`…) ficaram como **fachadas**: só
reexportam os nomes, então os imports antigos continuam valendo.

Regras verificadas pelos testes (`testes/test_organizacao.py`):
- nenhum arquivo `.py` tem mais de 400 linhas;
- todo módulo tem docstring;
- todos os módulos importam sozinhos, sem import circular;
- o núcleo não importa Qt nem a interface;
- não há nome indefinido (pyflakes).

```
opensees_interface.py      ponto de entrada (python -P opensees_interface.py; o .exe do PyInstaller usa o mesmo)
nucleo/                    sem interface gráfica
  modelo.py, projeto.py    modelo de análise e projeto (rodadas, resultados)
  sap/                     SAP2000: modelo em memória, leitura .$2k, áreas, conferência, montagem da análise
  edicao/                  edição do modelo: nós/barras, áreas, links/cargas, seções, combinações, exportar .$2k
  esboco_modelo/, geo_esboco/, relacoes/   esboço: planos/linhas/membros, geometria, relações e cotas
  normas/                  AISC 360-16, ASD 89, NBR 8800, NBR 14762, DNV, KL global, composto, combinações
  memoria_calculo/, passo/ memória de cálculo (.docx) e passo a passo da verificação
  prontos/                 modelos prontos (pórtico, escada, plataforma, pipe rack…)
  opensees.py, solver.py   motores de análise (+ motor_pynite.py, motor_code_aster.py + aster_leitura.py)
interface/                 PySide6 + PyVista
  app.py                   Janela = composição dos mixins de interface/janela/
  janela/                  menus, ribbon, arquivo, análise, vista, desenho, legenda, mouse, cargas, figuras, relatório…
  esboco/                  esboço como no SOLIDWORKS: controle (mixins), painéis, diálogos, canto ✓/✗
  estudo_pm/               árvore do estudo e PropertyManager (cargas, apoios, links, áreas)
  editor_abas/             editor do modelo em tabelas
  icones.py, icones_extra.py  ícones desenhados com QPainter
testes/                    pytest (um arquivo por assunto)
ferramentas/               gerar o executável, catálogo de perfis, importar perfis do SOLIDWORKS
```

## Sobre
⚙ Configurações › **Saiba mais** abre uma janela sobre o projeto. Autor: **Matheus Pinheiro Raposo**. Código-fonte:
<https://github.com/matheusmerlim1/OpenFriM> (licença MIT).
