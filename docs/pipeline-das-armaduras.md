# Pipeline das Armaduras de Ouro

Como a armadura de Sagitário chegou ao estado atual e como repetir o processo nas outras onze. Este documento descreve o método, as convenções, os critérios de qualidade e os erros que já custaram tempo. O README cobre a instalação e os comandos; aqui fica o porquê.

Estado de referência após o acabamento das peças vestidas de Sagitário clássico

| Item | Valor |
| --- | --- |
| Modelo completo | Clássica otimizada (tesselação adaptativa) com **4,07 milhões de triângulos e 9,88 MiB (10,36 MB)** (`3,63M` antes do acabamento da estrutura, da flecha e da caixa em 23/12/2026, seção 4.9; `10,46M` antes da otimização). GLB com Draco, posições em 16 bits, normais em 12. |
| Modelo médio / leve | Clássica intermediária (`--medium`, `DETAIL 1,35`): 1,40 milhão e 4,69 MiB. Clássica leve (`DETAIL 2,8`): **1,04 milhão e 3,86 MiB (4,04 MB)**. A EX saiu do site em 17/12/2026. |
| Build no Blender | cerca de **2 min** para os três níveis, em três processos ao mesmo tempo (RX 9070 XT, 23/12/2026). Só a geometria da estrutura leva 40 s no completo. |
| Carga no site | cerca de **0,7 a 0,8 s** até o palco ficar pronto com o navegador já aquecido, e 2,4 s na primeira carga (`perf-benchmark.mjs`, 23/12/2026) |
| Desempenho | 180 quadros/s até 1440p e **135 fps (Montada) / 131 fps (Objeto) em 4K HiDPI (`3840×2160`)** na RX 9070 XT. O modelo anterior, de 3,63 milhões, medido logo antes na mesma máquina, deu os mesmos números |
| Testes | QA visual com 38 cenas, 19 testes unitários, auditoria de malha no build, verificação da postura do totem |

## 1. O que se buscou

O alvo é uma figura colecionável (padrão Saint Cloth Myth EX) vista num visualizador web, com três formas: Caixa de Pandora, Objeto (o totem) e Montada (a vestimenta). Três exigências guiaram todas as decisões:

1. **Detalhe de figura.** Placas em camadas, bordas em relevo, entalhes cortados no metal, rebites e motivos próprios da constelação. Um modelo liso e arredondado lê como "jogo antigo", mesmo com muitos polígonos.
2. **Armadura vazia.** Nada pode sugerir um corpo dentro: sem manequim, sem pele, sem dedos, sem forro escuro com cara de roupa. O interior das cascas tem de aparecer escuro pelas aberturas.
3. **Ouro de verdade.** Metal polido refletindo um estúdio, com a sujeira escura nos sulcos (a "lavagem" das figuras) e sombras de contato entre as peças.

## 2. Linha do tempo

| Commit | Etapa | O que mudou |
| --- | --- | --- |
| `bc71c3d` | Configurador | Site Angular e modelo procedural em three.js (continua como reserva). |
| `118c8a7` a `a3aa898` | Primeiro modelo no Blender | Kit em "espaço de folha", placas com entalhes, referências do anime e da figura, Caixa de Pandora esculpida. |
| `c1b63b9` | Armadura vazia e oclusão | Remoção do manequim e de tudo que parecia corpo; slot `inner`; bake de oclusão no Cycles; correção de normais; GTAO; estúdio de reflexão corrigido; penas refeitas; corpo do cavalo como barda; QA visual. |
| `fdf87f6` | Densidade | Malha densa no topo das placas, sulcos usinados, linhas de painel, motivo de asa, peitoral de cavalo, traço em tela (`InkPass`), modelo leve por orçamento de triângulos. |
| `58436e8` | Sombras | Kernel PCF mais largo. |
| `8f27894` a `496f3ab` | Palco | Tela cheia, céu de galáxias em movimento, pedestal grego de mármore com o zodíaco. |
| `7211939`, `0edc956` | Auditoria | Painel `?debug=1` e auditoria de renderização de Sagitário, com as correções. |
| `c5740a5` a `4f4742c` | Fidelidade à figura | Tronco, elmo, membros, costas, ombreiras, gola, asas e pernas aproximados da Myth Cloth EX; pose do totem. |
| `9652250` | Versões | Clássica e EX em GLBs próprios, seletor Versão no site (a EX saiu em 17/12/2026, seção 4.6.1). |
| `7e6218b` | Referências | Pasta `referencias/` com um manifesto por armadura. |
| `ff1b3c5` | Acabamento de close-up | Modo `kit.premium` no peitoral clássico, `qa_closeup.py` e a cena `classica-perto` (seção 4.9). |
| `31f1f1c` a `a62ddc6` | Lapidação completa da clássica | Todas as 11 peças vestidas em `kit.premium` alinhadas às referências: peitoral em M, braçadeira de bíceps/tríceps, bracelete, elmo de crista curta, luvas sem dedos completas e asas de anjo em arco (seções 4.9 e 4.10). |
| `exp/pipeline-hibrido-blender` | Arquitetura híbrida (Fases 1–5) | Utilitários nativos (`armorkit/native.py`), auditoria em 3 estágios via Depsgraph/GLB (`armorkit/audit.py`), PoC híbrida da `perneira` clássica (`perneira_hybrid.py`) e 6 grupos reutilizáveis de Geometry Nodes (`armorkit/geonodes.py`); veja [`docs/experimento-pipeline-hibrido.md`](experimento-pipeline-hibrido.md). |
| `exp/pipeline-hibrido-blender` | Otimização adaptativa e LODs | Auditoria de triângulos (`tools/qa/audit_triangles.py`), benchmarks multi-resolução com câmeras idênticas (`tools/qa/perf-benchmark.mjs`), simplificação seletiva adaptativa sem decimação global (`10,46M → 3,60M` tris, `-65,6%`, GLB `19,33 → 8,97 MiB`, 3 tiers LOD com `--medium`), zero perda visual e melhoria de `-75%` em arestas non-manifold pós-Draco; veja [`docs/otimizacao-geometria-benchmarks.md`](otimizacao-geometria-benchmarks.md). |
| `41f819a` a `2c1e528` | Sprint corretiva | EX removida; auditor com núcleo único e costuras Draco comprovadas, política PASS/WARNING/FAIL/NOT_CHECKED/KNOWN_EXCEPTION, contrato de nós, crista do arco da asa sem serrilhado e teste de desmontagem; veja [`docs/correcoes-revisao-727.md`](correcoes-revisao-727.md). |
| 23/12/2026 | Postura do totem e acabamento completo | Centauro arqueiro refeito pela anatomia, com a postura numa fonte só (`stance.json`) e medida por `stance_check.py` (seção 4.8); estrutura, arco, flecha e caixa em `kit.premium` (seção 4.9); tabela de exceções da auditoria vazia. |

O avanço visual veio, nesta ordem de impacto: da oclusão assada e do ambiente de reflexão corrigido, da nitidez dos entalhes, das camadas de placas e motivos, e só depois da contagem de polígonos.

## 3. Arquitetura

```
tools/blender/
  armorkit/          genérico, serve a todas as armaduras
    kit.py           geometria em espaço de folha (slab, ribbon, lathe, tube, Surface, DETAIL)
    lod.py           perfis LOD padrão (LOD0 0.5 / LOD1 1.35 / LOD2 2.8), argumentos CLI e orçamentos
    native.py        utilitários nativos do Blender (Bevel, Solidify, Shrinkwrap, Bézier 3D, BMesh, Boolean)
    geonodes.py      6 grupos reutilizáveis de Geometry Nodes (rebites, frisos, arabescos, distribuição, penas, lames)
    audit.py         auditoria em 3 estágios: base, geometria avaliada (Depsgraph) e GLB exportado
    blend.py         objetos, materiais, limpeza de malha, auditoria, export glTF, prévias
    bake.py          oclusão por vértice no Cycles (COLOR_0), com realização prévia de modificadores/GN
  sagittarius/       específico de Sagitário (peças, superfícies, motivos, perneira_hybrid.py)
  build_sagittarius.py   monta as peças, assa, exporta completo e leve, verifica o GLB
  build_pedestal.py      o pedestal do Santuário, comum a todas as armaduras (seção 7.1)
  qa_closeup.py          QA de close-up de uma peça, com e sem kit.premium: medidas e capturas (seção 4.9)
  live.py                iteração ao vivo no Blender aberto, pelo MCP do Blender (seção 8.1)
tools/qa/viewer-shots.mjs   QA visual do site
tools/qa/perf-benchmark.mjs Benchmarks de carga, VRAM, frame time multi-resolução e diff visual de câmeras idênticas
tools/qa/audit_triangles.py Auditoria de triângulos por peça, objeto, categoria de detalhe e arestas planas-curtas
tools/qa/glb_diff.py        triângulos por nó de dois GLBs: prova que só a peça certa mudou
src/app/three/       visualizador (cena, materiais, passes, poses)
src/app/cloths/<signo>/model/  poses, ordem de montagem, adaptador do GLB
public/models/       GLBs gerados (nunca editar à mão)
```

O fluxo é sempre o mesmo: **código Python gera a malha no Blender → bake → GLB Draco (completo e leve) → o site carrega e aplica materiais próprios**. Nada é modelado à mão nem importado de terceiros.

### Contrato entre o Blender e o site

- Cada peça é um nó raiz com o id da peça (`elmo`, `peitoral`, `asa`…). O site procura os nós pelo nome.
- Só o lado esquerdo é modelado; o site espelha para o direito (`sided()` em `detailed.ts`).
- Partes articuladas são filhos com nome próprio e origem na articulação: `asa_pena0..9`, `asa_sec0..6`, `asa_braco`, `ombreira_lames`, `perneira_sapata`, `caixa_tampa`, `caixa_frente`, `dorsal_encaixes`. O site os anima pelos canais `wings` e `draw`.
- O nome do material escolhe o acabamento no site: `gold`, `trim`, `pale`, `dark`, `gem` e `inner`. O site descarta os materiais do GLB e usa os seus. Os slots `marble` e `stone` (não metálicos, `blend.DIELECTRIC`) são do pedestal; um GLB de armadura que os traga falha na verificação.
- `COLOR_0` carrega a oclusão assada (seção 6).
- A estrutura da forma Objeto (`estrutura`) é modelada já nas coordenadas do mundo dessa forma; as demais peças são modeladas no próprio referencial e posicionadas pelas poses em TypeScript.
- `REQUIRED` e `verify_glb()` em `build_sagittarius.py` listam os nós que o site espera. Toda peça ou nó novo entra nessa lista.

## 4. Método de modelagem

### 4.1 Espaço de folha

Cada placa é desenhada em 2D (x, y) com espessura z e depois embrulhada numa superfície curva `S(x, y)` (peito, cilindro do braço, cabeça, cúpula da garupa). A normal da superfície aponta para fora; por isso, vista de fora, x corre para a direita e y para cima. Errar essa orientação vira a placa do avesso.

Superfícies típicas: `chest_surface`, `back_surface`, `cylinder` (membros), `head_surface`, `_pad_surface` (ombreira), `flank_surface`, `crupper_surface`, `peytral_surface`. Para relevos locais (peitorais, músculos estilizados), compõe-se a superfície base com `bump()`.

### 4.2 Blocos de construção

| Função | Uso |
| --- | --- |
| `slab(outline, t, bevel, step, inner=)` | Placa com espessura e borda arredondada. `inner='inner'` dá à face de baixo o material escuro do interior. |
| `chased_plate(surf, contour, t, marks, panel=, lift=, inner=)` | Placa embrulhada com entalhes cortados no topo. É a peça-padrão. |
| `marks` | Lista de `(caminho, largura, profundidade[, fechado])`. Traços abertos afinam nas pontas; fechados (folhas, contornos) correm inteiros. |
| `panel=inset` | Linha de painel: sulco que acompanha o contorno da placa a `inset` metros da borda. |
| `plate_rim(...)` | Borda em relevo (friso) seguindo o contorno; interrompida onde a placa estreita. |
| `plate_rivets(...)` | Rebites ao longo do contorno. |
| `ribbon(...)` | Linha em relevo livre (ornamento, friso). |
| `lathe`, `tube`, `ellipsoid` | Peças de revolução, tubos, bossas. A densidade cresce com `DETAIL`. |
| `gem_on(surf, ...)` | Gema lapidada com aro. |
| `feather(L, w, curl)` | Pena fundida: seção em lente, espinha, chanfro e vãos gravados nas duas faces. |

Hoje `chased_plate`, `panel_line`, `chase_depth`, `plate_rim`, `plate_rivets`, `cylinder`, `sym`, `bump` e `outline` estão em `sagittarius/common.py`, mas são genéricos. Antes da segunda armadura, mover para `armorkit` (seção 11).

### 4.3 Densidade e nitidez

- `DETAIL` (variável `ARMOR_DETAIL`, padrão `0,5`) multiplica todos os passos em espaço de folha. Menor é mais denso. Os três níveis procedurais padrão (sem decimação) são definidos em `armorkit/lod.py` e compartilhados por todas as armaduras: **`LOD0 Full`** (`--out`, `DETAIL 0,5`, teto `<= 4,2M` tris / `11 MiB`), **`LOD1 Medium`** (`--medium`, `DETAIL 1,35`, teto `<= 1,65M` tris / `5,5 MiB`) e **`LOD2 Lite`** (`--lite`, `DETAIL 2,8`, teto `<= 1,20M` tris / `4,5 MiB`); use `--enforce-budget` para travar o build em caso de estouro.
- Contagens e espaçamentos fixos (estações e seção das penas, loft do arco, guias dos sulcos) passam por `kit.dense(n)` e `kit.coarse(passo)`: valem exatamente o número original em `DETAIL` 0,5 e afinam em builds mais grossos. Toda densidade nova deve passar por um deles, senão os modelos médio e leve não diminuem.
- Contornos usam amostragem adaptativa à curvatura (`kit.adaptive`) inclusive no completo, protegendo cantos vivos (`>= 10°`) e flancos adjacentes para manter os miters do chanfro intactos. O topo liso das placas escala suavemente (`min(max(g_raw·2,0; 3,2 mm); g_raw·2,4)`) para equilibrar curvatura e lavagem de AO por vértice; a face interna (`g_bot`) fica em `>= 8,5 mm`. Altos-relevos esculpidos (`relief._cast`) passam `grid` explícito.
- Os entalhes são sulcos usinados: fundo levemente arredondado e paredes íngremes (perfil em `chase_depth`). Nove fileiras de pontos-guia paralelas ao traço definem as paredes (`±0,42`, `±0,72`, `±1,02`, `±1,45`) com passo longitudinal estritamente menor que o limite de inversão de Delaunay (`dx < 2·dy_min`), evitando serrilhado diagonal; os pontos da grade hexagonal perto de um sulco são removidos.
- Penas usam tiers por papel (`primary`, `secondary`, `covert`, `small`), mantendo as 6 colunas de sulco nas duas faces em todas as penas visíveis da asa e economizando longitudinalmente e no verso oculto das penas pequenas.
- Valores que funcionaram nesta escala (metros):

| Elemento | Faixa |
| --- | --- |
| Espessura de placa base | 0,0065 a 0,009 |
| Espessura de placa sobreposta | 0,008 a 0,016 |
| Largura de entalhe (`width` em `marks`) | 0,0013 a 0,0042 |
| Profundidade de entalhe | 0,0015 a 0,006 |
| Linha de painel (`panel`) | 0,011 (lâminas) a 0,034 (placas grandes) |
| Friso (`plate_rim`, recuo) | 0,0055 a 0,0095 |
| Rebite (raio) | 0,0022 a 0,0042, a 0,012–0,022 da borda |

Rebites não podem cair em cima da linha de painel: mantenha 4–5 mm entre eles.

### 4.4 Camadas e sobreposição

- Placas sobrepostas usam `lift >= 0` em relação à superfície da placa de baixo. Com `lift` negativo, o fundo da placa de cima atravessa a casca e aparece por dentro como mancha preta.
- Lâminas em sequência (abdômen, barda do cavalo) sobrepõem a seguinte e sobem 3–5 mm a cada uma, para não precisarem de forro por baixo.
- Peças em destaque (ombreiras, peitoral, braçadeiras, coxais) têm duas ou três camadas: casca base, placa intermediária com entalhe e uma crista ou escudo no topo.

### 4.5 Armadura vazia

Regras que valem para todas as armaduras:

1. Nenhum manequim, máscara facial ou volume com forma de corpo, nem na forma Objeto.
2. Toda casca tem a face interna em `inner` (`slab(..., inner='inner')` ou `chased_plate(..., inner='inner')`).
3. Membros abrem no lado interno: braçadeira com abertura de cerca de 120°, perneira e coxal abertos atrás.
4. Manoplas e luvas sempre ocas em `inner`, sem pele nem dedos nus: quando a referência usar **luva sem dedos** (padrão clássico/anime), a casca cobre dorso, palma inteira e base do polegar com mangas proximais curtas e abertas (deixando apenas os dedos de fora, sem modelar dedos humanos); quando a referência tiver dedos blindados (padrão EX), usar falanges metálicas ocas.
5. Nada de material `dark` em superfícies grandes. Ele fica para detalhes pequenos (enrolamento do arco, anéis de articulação).
6. Na forma Objeto, a estrutura é uma barda oca: núcleo em `inner` visto pelas frestas, lâminas e placas por cima. Tubos de ligação ficam abertos nas pontas (`tube(..., caps=False)`), sem tampa chata.

### 4.6 Motivos e identidade

**Fidelidade antes de invenção.** Todo motivo vem da referência (figura, estátua oficial, anime), nunca de um elemento "temático" inventado. A estrela que pusemos no peitoral e no cinto de Sagitário não existe no original e foi removida. Antes de modelar uma peça, ponha a foto de referência ao lado da prévia do Blender no mesmo ângulo e compare elemento por elemento. As referências ficam em `referencias/<armadura>/`, com um manifesto que diz o que cada imagem mostra e que peças ela decide (as imagens não vão para o git; veja `referencias/README.md`).

Em Sagitário, pela estátua oficial, pelo modelo 3D de referência e pelas fotos de produto da Myth Cloth EX (frente, arqueiro de frente e de costas, closes do elmo e das ombreiras):

- **Peito:** peitorais altos e quase planos (domos redondos parecem busto), com a voluta saindo do canto de cima do medalhão, correndo pelo topo da placa e enrolando o olho na ponta de fora, mais uma voluta pequena ao lado. O medalhão é um hexágono lapidado (topo estreito, chanfros íngremes, ponta funda embaixo), da largura de um peitoral, saliente, com borda dupla, duas volutas de olho alto e uma pá estreita apontando para baixo. Gola alta: uma lingueta sobe do medalhão até a garganta levando o oval com voluta em "6", e duas paredes se abrem em volta do pescoço até a mandíbula, baixas no V da frente.
- **Abdome e cintura:** abdome em placa única com vinco central e duas nervuras curvas de segmento; cinto com fivela hexagonal lisa e plaquinhas quadradas; saiote pendendo abaixo do cinto, com duas volutas em S espelhadas em volta de um medalhãozinho hexagonal com botão, e a mesma voluta em S nas placas laterais.
- **Costas:** placa lisa, só com a nervura da coluna, uma faixa curva na lombar e o friso sob a gola.
- **Ombreiras:** meia-lua grossa que sobe da gola, passa por cima do ombro e termina numa ponta erguida na altura dos olhos, com a face inclinada para a frente (deitada, só se via a borda), aro saliente e uma voluta: olho na metade de fora e cauda correndo de volta até o pescoço. Embaixo, uma calota funda e redonda sobre o deltoide.
- **Braços e pernas:** a voluta em S (gancho em cima, haste ondulada, olho embaixo) é o motivo do bracelete e do coxal. A joelheira é uma calota oval com aro concêntrico e espiral. A caneleira se abre larga sob o joelho, com duas volutas em S espelhadas e asas laterais curtas, e termina em ponta no meio da canela; a canela de baixo é lisa e fina, a panturrilha é fechada por três painéis e a sapata termina em bico.
- **Capacete:** tiara aberta. Crista em pipa com quilha e lira de volutas, cerca de 10 cm acima da testa e com a ponta de baixo entre os olhos; barras retas na testa com uma voluta cada; de cada lado, um chifre alto com dente na borda de dentro, abrindo em V, e a guarda da face virando para dentro até um lóbulo na mandíbula. Fica 1,1× maior e 2,5 cm mais baixo que a cabeça do manequim, como na figura.
- **Asas:** vestidas, o braço da asa sobe atrás do ombro e as penas, lâminas finas, pendem ao longo do corpo, abrindo um pouco nas pontas (canal `wings` em três poses: caixa, vestida e totem, ver `wingPose`).

As penas em leque ficam só nas asas, nos tornozelos e no peitoral do cavalo.

Espirais genéricas espalhadas por todas as placas deixam o modelo com cara de amador. Para as próximas: chifres e espirais em Áries, chamas e juba em Leão, garras e segmentos em Escorpião, e assim por diante, sempre a partir das referências.

### 4.6.1 Versão única: clássica

Sagitário tem uma versão só, a **clássica**: o desenho original do anime, pela estátua em tamanho real (`geral_frente_estatua.png`, `geral_frente_exposicao.jpg`) e pelos modelos 3D de referência (`asas_costas_3d.png`, `luvas_punhos_serrados.png` e vistas 3D). Elmo com crista central em lança menor que as duas asas laterais chanfradas, peitoral com borda inferior em M sutil, ombreiras em camadas com calota lisa do deltoide e braçadeira de bíceps/tríceps, bracelete com bossas esféricas e caneluras, luvas anatômicas sem dedos (palma completa, nós facetados octogonais e mangas proximais abertas), asas de anjo em arco compacto atrás dos ombros com leque côncavo até a panturrilha, caneleira com quilha até o tornozelo e sapata redonda.

- **A EX saiu em 17/12/2026.** De `9652250` a `727cf71` o site também oferecia a Myth Cloth EX, com o seletor **Versão** (`?versao=classica|ex`) e `build_sagittarius.py --variant`. Ela foi removida do site, do build e do código para concentrar o trabalho na clássica. O último estado dela (GLBs, construtores e o seletor) está no commit `727cf71`. Links antigos com `?versao=` abrem a clássica e perdem o parâmetro.
- No Blender, as peças inteiras da clássica ficam em `sagittarius/classic.py` (elmo, ombreira e braçadeira de bíceps); as demais peças vestidas usam ramificações sob `kit.PREMIUM` (`torso.py`, `limbs.py`, `wings.py`). Arco, flecha, estrutura e caixa usam o modo desde 23/12/2026.
- No site, `makeModel(detailed)` define a pose do elmo (no tamanho da cabeça), a pose da braçadeira de bíceps no Centauro (`lamesObjectPose` em `sagittarius.model.ts` e `LamesPose` em `detailed.ts`) e a cinemática das asas (`wingPose` em `detailed.ts`).
- Uma armadura que um dia tenha duas versões pode recuperar o seletor e a troca no lugar (`ArmorViewer.swapModel`) do commit `9652250`.

### 4.7 Reaproveitamento de peças na forma Objeto

No totem, peças da vestimenta assumem outros papéis: a `dorsal` vira a sela e o `cinturao` vira a cilha do cavalo. Isso causou três problemas: a sela ficou escondida dentro do barril, a cilha ficou sob as lâminas e os encaixes das asas, levados junto para a sela, viraram calombos. Para evitar:

- Depois de qualquer mudança na estrutura, renderize a forma Objeto de vários ângulos e confira cada peça reaproveitada.
- Detalhes que só fazem sentido numa forma ficam num nó filho e são escondidos pelo canal (`dorsal_encaixes` some quando `draw > 0,5`, ver `detailed.ts`).

### 4.8 Pose do totem

O totem de Sagitário é um centauro arqueiro: três patas no chão e a dianteira direita erguida, tronco girado na cintura com o peito para o observador, cabeça mirando ao longo da flecha. A postura foi refeita em 23/12/2026 pela anatomia do cavalo e do arqueiro, com critérios medidos. Ela não copia uma imagem: o manifesto não tem referência do totem.

**Uma fonte só.** `src/app/cloths/sagittarius/model/stance.json` guarda cintura, giro, inclinação, mira, asas e as juntas das quatro patas. O site importa o arquivo e `frame.py` o lê. O antigo `TWIST`, repetido nos dois lados, não existe mais. A estrutura é modelada já na pose: mudou o JSON, reconstrua o GLB.

| Critério (`stance_check.py`) | Antes | Agora | Limite |
| --- | ---: | ---: | --- |
| Centro de massa em relação ao apoio das patas | 10,3 cm fora | 4,8 cm dentro | 3 cm dentro ou mais |
| Antebraço da corda contra a flecha | 76,5° | 22,0° | até 25° |
| Cotovelo da corda acima da flecha | 23,1 cm | 8,0 cm | -1 a 10 cm |
| Flexão do braço do arco | 39,3° | 16,5° | 5 a 25° |
| Linha dos ombros contra a flecha | 16° | 17,1° | até 20° |
| Giro da cintura | 70° numa junta | 28° no quadril e 30° no peito | até 35° em cada |
| Pernas traseiras | colunas retas | joelho 14 e 20 cm à frente do quadril, jarrete 28 e 18 cm atrás do joelho | 8 a 30 cm e 10 a 40 cm |
| Pares de peças que não podem se cruzar | não medido | 28 pares, nenhum cruzamento | 0 |

```bash
node tools/qa/export-poses.mjs tmp/poses.json
blender -b --factory-startup --python-exit-code 1 -P tools/blender/stance_check.py -- public/models/sagittarius-classic-lite.glb tmp/poses.json
# --rebuild estrutura --detail 2.8 mede o código atual, antes do build completo (cerca de 20 s)
```

- **A mudança de uma pose passa pelo `stance_check` antes da imagem.** Na revisão da cilha, uma busca numérica achou o encaixe certo e a pose recebeu as escalas com os eixos trocados. A captura parecia plausível; o verificador acusou 1.826 pares cruzados. Em `basisPose`, a primeira escala segue o eixo `x` da peça, que na cilha é a vertical do cavalo.
- As asas abrem em V para trás (`wingSweep`) e sobem 34° (`wingRise`). Elas giram com o peito e não herdam a inclinação do tronco. Mais baixas, atravessam a garupa, a cauda e a sela.
- Os braços são resolvidos por alcance de dois ossos (`elbowFor`, braço 0,31 m e antebraço 0,26 m). A mão do arco fecha na empunhadura e a da corda ancora ao lado do maxilar, do lado do observador, com o cotovelo na linha da flecha.
- A distância da corda (`BOW.draw`, escala 1,15 do arco) tem de caber no braço do arco. Os testes `draws the bow like an archer` e `shares the turn of the waist and joints the hind legs like a horse` conferem isso sem o Blender.
- A linha do ventre (`tuck`, em `frame.py`) é mais funda no peito, onde passa a cilha, e sobe para o flanco. Com o ventre raso, a cilha pendia 6 cm abaixo do corpo como um aro solto.

### 4.9 Acabamento de close-up (`kit.premium`)

O primeiro estudo foi o **peitoral clássico**. O modo `kit.premium` controla a tesselação e os encaixes por peça. Em `build_sagittarius.py`, `closeup(builder)` habilita o modo na versão clássica durante a construção do nó inteiro, incluindo seus filhos articulados. A EX continua no modo padrão. As medidas abaixo são do primeiro estudo, no commit `ff1b3c5`.

Defeitos do peitoral clássico antes do acabamento, com a causa e a correção:

| Defeito (antes → depois) | Causa | Correção |
| --- | --- | --- |
| Buracos e arestas não-manifold (496 + 496 → 0 + 0) | A triangulação da tampa (casco convexo) fecha cada reentrância e cada trecho colinear do contorno com uma lasca cujo centroide cai sobre o contorno, e o teste de ponto no polígono a mantém. Nos cantos agudos, o laço recuado do chanfro cruza a si mesmo, e a triangulação insere um vértice que o anel do chanfro não tem. | `_outside_slivers` e `_uncross` em `kit.slab`. |
| Z-fighting: o fundo do medalhão coincidia com a face interna da couraça (160 cm² → 0) | Duas placas com `z = 0` na mesma superfície. | O medalhão começa na metade da espessura da couraça; o fundo que aparece acima do decote fica em `inner` (`_underside`). |
| Friso do abdome furando a couraça por dentro (854 pares de triângulos → 0) | Com `lift` de -9,5 mm, o topo do friso passava 0,1 mm da face interna. | `lift` de -11 mm. |
| Linha serrilhada no pé da voluta do peitoral | A linha de painel corria por baixo do braço da voluta. | `chased_plate(..., keepout=)`: nenhum sulco passa sob um relevo. |
| Ornamentos fundidos: volutas sobre os frisos do medalhão, espiral sobre o friso do peitoral, ponta da pá no V do friso interno (606 pares → 0) | Relevos cruzando frisos. | Volutas 2,5 mm mais baixas; os frisos param antes do ornamento (`plate_rim(..., clear=)`, ponta de 5 mm). |
| Costura reta atravessando placa e voluta; brilho quebrado nos reflexos | A tampa (16,5 mm) e os relevos ficam deslocados ao longo da normal da superfície. Onde ela curva mais apertado que esse deslocamento, a superfície deslocada dobra sobre si. Havia duas dobras: `bump(..., p ≤ 1)` faz um vinco na borda da elipse (raio de 1,1 mm), e `interp` é um Catmull-Rom uniforme sobre nós desiguais, cuja inclinação salta em cada nó. | `_soft_bump` (smootherstep na metade de fora: raio mínimo de 36 mm, até 1,3 mm de diferença na forma) e `interp_c1` (Hermite com a média das inclinações laterais, até 0,7 mm). |
| Volutas facetadas, ponta pinçada, metal "rasgado" no olho da espiral | Caminho amostrado a cada 2 mm (19 lados por volta no olho), domo com 6 segmentos e última seção colapsada. Onde a espiral fecha mais que a largura do friso, a seção dobra sobre si. | `_ribbon_fine`: reinterpolação Catmull-Rom, amostras a cada 3° de curva, domo com 14 segmentos, largura limitada a 82% do raio de curvatura (`_room`, variando no máximo 6% por mm) e polo na ponta, com o mesmo perfil `sin^0,7` do afilamento. |
| Chanfros com degraus | 4 passos por quarto. | 6 passos. |

O que **não** se usou, e por quê:
- **Weighted Normals:** testado na zebra, sem ganho. As tampas são curvas e a triangulação é irregular, e a ponderação por área ondulou os reflexos nos frisos. Funciona em faces planas com chanfros, o que esta armadura não tem.
- **Remesh ou subdivisão global:** a densidade sobe só onde a curva pede (relevos) e nos chanfros.
- **Texturas no lugar de geometria:** nenhuma.

Custo no peitoral clássico: de 443 mil para 603 mil triângulos (+36%), +0,19 MB no GLB completo (20,00 para 20,19 MB). O leve ficou com 65 mil triângulos e o mesmo tamanho.

**Validação.** O script `tools/blender/qa_closeup.py` constrói a peça com e sem o acabamento e mede cada versão: componentes, arestas abertas e não-manifold, interseções entre componentes (BVH), sobreposição coplanar abaixo de 0,04 mm, triângulos degenerados ou finos e dobras sombreadas como lisas. Com `--shots`, ele renderiza as duas versões com as mesmas câmeras e luzes, no estúdio e na **zebra** (cromo espelhado num mundo listrado). A zebra é o que revela dobras e quebras de reflexo invisíveis no estúdio. Duas lições:
- **Script sem erro não é validação.** Três "correções" deste trabalho pioraram a peça e só a zebra mostrou: a primeira amostragem fina expôs as dobras nas espirais, o limite de curvatura medido sobre a polilinha fez "contas" ao longo do tubo, e a borda macia estreita demais dobrou a tampa.
- **Uma linha reta numa vista em perspectiva, cruzando superfícies em profundidades diferentes, pode ser uma propriedade da superfície base.** Antes de culpar a renderização, varra as normais da superfície em espaço de folha.

#### Peças vestidas da clássica

A referência principal é `geral_frente_estatua.png` (com `geral_frente_exposicao.jpg`, `asas_costas_3d.png` e `luvas_punhos_serrados.png` para a silhueta completa das asas de anjo e das luvas sem dedos). As vistas do modelo 3D completam as partes ocultas na foto. Mantivemos os eixos de articulação e as poses. O peitoral (escudo de sete lados com duplo C e dardo facetado, gola contínua em U com oval central, volutas largas no busto, borda inferior em **M sutil** e abdome encaixado no cinturão), o conjunto do ombro e braço superior (calota lisa do deltoide sob a meia-lua em camadas e braçadeira envolvente de bíceps/tríceps com guarda lateral escalonada alinhada ao osso do úmero nas duas formas), o bracelete (bossas esféricas do cotovelo, guarda lateral facetada com rebite, faixas horizontais, caneluras verticais e punho escalonado), a manopla (luva anatômica completa cobrindo dorso, palma e base do polegar nas formas Montada e Objeto, com punho oval encaixado no bracelete, escudo dorsal emoldurado, quatro nós dos dedos facetados octogonais e mangas proximais curtas e abertas deixando apenas os dedos para fora), o elmo (crista frontal em lança mais baixa que as duas asas laterais com quilha facetada e volutas barrocas em lira, testa com picos triangulares e ondas em relevo, asas laterais altas duplamente chanfradas integradas às guardas da face e lóbulos pentagonais do maxilar), as asas em formato de anjo (arco superior compacto e arredondado atrás dos ombros ligeiramente acima das ombreiras, manto duplo de coberturas com raízes embutidas sob o arco e abertura de transição na cintura, e dez primárias esguias em leque diagonal côncavo até o meio/baixo da panturrilha deixando as costas centrais livres), além dos contornos das demais placas, foram ajustados diretamente pelas referências. As áreas polidas que aparecem lisas na foto perderam rebites e linhas de painel que cruzavam as placas superiores.

Resultados de `qa_closeup.py` antes do Draco, em `DETAIL=0.5`. A segunda coluna conta arestas abertas / não manifold na malha anterior. As duas contagens e os triângulos degenerados ficaram em **zero** nas onze peças vestidas revisadas. A área mede proximidade abaixo de 0,04 mm entre superfícies quase paralelas e inclui contatos internos.

| Peça | Arestas antes | Área em mm², antes → depois | Ajuste principal |
| --- | ---: | ---: | --- |
| Peitoral | 496 / 496 | 16.000,0 → 0 | Escudo de sete lados com moldura elevada e poço rebaixado, duplo C colinear e dardo facetado, gola em U contínua com oval dourado, busto em dois degraus, borda inferior em M sutil e abdome encaixado no cinturão. |
| Cinturão | 12 / 88 | 9.680,9 → 0 | Faixa contínua de 7 mm, fivela assentada a meia espessura e frisos com folga. |
| Saiote | 489 / 777 | 2,2 → 0 | Volutas contínuas, retorno inferior em espelho e lâminas laterais separadas. |
| Elmo | 754 / 1.056 | 1.740,7 → 0,1 | Crista central em lança menor que as duas asas laterais (`0,210 m` vs. `0,292 m`) com quilha micro-arredondada e lira barroca, picos angulares da testa com volutas, asas laterais duplamente chanfradas integradas às guardas da face com lóbulos pentagonais e faixa traseira encaixada sem fresta. |
| Ombreira | 370 / 696 | 31,5 → 0 | Meia-lua de três placas na mesma superfície, calota lisa do deltoide e braçadeira de bíceps/tríceps (`ombreira_lames`) com crista e guarda lateral escalonada. |
| Bracelete | 258 / 418 | 60,0 → 7,5 | Bossas esféricas no cotovelo, guarda lateral arquitetônica com espinha facetada e rebite, duas faixas horizontais, caneluras verticais e punho escalonado. |
| Manopla | 462 / 38 | 0 → 14,3 | Luva sem dedos completa cobrindo dorso, palma e base do polegar nas formas Montada e Objeto (`luvas_punhos_serrados.png`), com punho oval integrado, escudo dorsal emoldurado, quatro nós facetados octogonais, quatro mangas proximais curtas abertas com septos internos e manga curta aberta do polegar. |
| Coxal | 345 / 497 | 67,7 → 5,1 | Domo com transição suave, pé da placa dentro da casca e voluta contínua. |
| Perneira e sapata | 296 / 328 | 56.568,0 → 86,4 | Volutas sem cruzamento, sola encaixada, lâminas com alturas distintas e pena do calcanhar assentada. |
| Dorsal | 112 / 252 | 89,3 → 0 | Encaixes curvos da asa, alojados na espessura da dorsal e ainda ocultáveis na sela. |
| Asa | 742 / 657 | 480,7 → 422,5 | Arco superior compacto de anjo atrás dos ombros (`asas_costas_3d.png`) acima das ombreiras com casca frontal/núcleo/traseira fechados, manto duplo de coberturas com raízes embutidas (`root_tuck`), sete secundárias com destaque na altura da cintura e dez primárias esguias em leque côncavo diagonal até a panturrilha; colunas nas paredes dos sulcos e ponta dimensionada para a quantização. |

Na perneira, quase toda a área residual fica entre a quilha e a casca; na manopla (14,3 mm²) e na asa (422,5 mm²), toda a área residual está oculta no interior dos encaixes (moldura sobre o escudo dorsal e raízes imbricadas das coberturas sob o arco). O diagnóstico por peça não verifica colisões entre nós durante toda a animação. Confira também as poses no visualizador e as normais do GLB decodificado com `tools/qa/glb_geometry_audit.py`. Ao importar o GLB, o Blender separa vértices de materiais e normais diferentes. A contagem de bordas do arquivo importado não equivale à de aberturas da malha antes da exportação.

Medição histórica (`a62ddc6`, modelo de 10 milhões de triângulos, auditor anterior à correção da seção 8.3): depois da compressão, nos 32 nós das peças vestidas revisadas, `glb_geometry_audit.py` registrou 11 triângulos degenerados no completo (5 no peitoral, 2 no elmo, 2 no coxal e 2 na perneira; todos os 19 nós da asa, ombreira, braçadeira de bíceps, bracelete e manopla em zero) e nenhum no leve. Esses nós têm zero normais nulas e zero arestas com orientação invertida nos dois níveis. A contagem de normais de canto contrárias à face ficou em 188 no completo (0 na manopla, na braçadeira de bíceps e no bracelete; 7 nos 19 nós da asa; 8 na ombreira; 19 no peitoral; 50 no elmo) e 20 no leve (0 na manopla e nos 19 nós da asa; 7 no elmo). As quatro normais nulas do arquivo completo já existiam em `estrutura_pernas`, fora das peças vestidas.

#### Estrutura, arco, flecha e caixa (23/12/2026)

As quatro peças que faltavam. Com elas, a tabela de exceções da auditoria (seção 8.3) ficou vazia. Nenhuma imagem de referência foi usada nesta etapa: as formas novas (guarda da coxa, joelheira traseira, volutas e constelação da porta) são ornamento original. As contagens são de `qa_closeup.py` no modo de close-up, antes e depois das correções na peça.

| Peça | Autointerseções | Área coplanar em mm² | Ajuste principal |
| --- | ---: | ---: | --- |
| Arco | 0 → 0 | 0 → 0 | Já saía limpo. Só ligou o modo; a malha não mudou. |
| Flecha | 88 → 35 | 565,1 → 0 | As duas metades da lâmina terminam no plano médio em vez de se sobreporem, e o friso das penas fica mais recuado que a ponta. |
| Caixa | 6.404 → 0 | cerca de 105.700 → 19,0 | Filetes e molduras com canto arredondado (`_border`), painéis encaixados na base e nas laterais, relevo recomposto dentro da moldura, volutas em linha contínua, sulcos do relevo com fileiras-guia, coxas do centauro como placas próprias e a constelação de Sagitário no canto vazio. Rebites e argolas redondos em vez de octogonais, e chapas com fileiras de contato para a oclusão (seção 6). |
| Estrutura | não medida → 41 | cerca de 27.700 → 113,2 | Modelada na nova pose, com lâminas fechadas na cintura e no ventre, guarda da coxa em chama, joelheira canelada nas patas traseiras, garupa cheia e ventre com linha de cavalo. |

Arestas abertas, não-manifold e trocadas estão em **zero** nas quatro, nos três níveis de detalhe. Antes, no modo padrão, a estrutura tinha 1.004 abertas e 1.103 não-manifold, e a caixa, 145 e 274. O que resta de autointerseção são de 12 a 35 pares por friso, dentro do próprio metal, nos vértices das chamas e das penas. A estrutura inteira leva mais de um minuto e meio no script, então os números finais dela somam treze grupos medidos em paralelo (`_barding`, `_waist`, `_flank`, `_haunch`, `_stifle_cop`...), com uma perna de cada par.

#### Roteiro para converter a próxima peça

Converta uma peça por vez e faça um commit por peça. A forma e o desenho têm de continuar os mesmos; o que muda é a tesselação e os encaixes.

1. **Escolha a peça.** Confira `PIECES` em `build_sagittarius.py` e use `closeup(builder)`.
2. **Guarde o antes:** `git show HEAD:public/models/sagittarius-classic.glb > tmp/antes.glb`. O `tmp/` está fora do git.
3. **Meça.** Rode `blender -b --factory-startup -P tools/blender/qa_closeup.py -- --piece <peça> --shots tmp/qa-<peça>`. O script força o modo na peça inteira, mesmo antes de você ligá-lo no build. A linha `padrao` é o estado atual; a linha `premium` mostra o que o modo resolve sozinho (buracos, arestas não-manifold, lascas, facetas, pontas pinçadas) e o que sobra para corrigir na própria peça. Exemplo medido no cinturão: o modo zerou 12 arestas abertas e 88 não-manifold, mas sobraram 9.681 mm² de sobreposição coplanar, um encaixe da peça a investigar como foi o fundo do medalhão.
4. **Itere** no build de uma peça só (`--only <peça> --preview <pasta> --no-bake`) ou ao vivo no Blender aberto pelo MCP (seção 8.1, cerca de 10 s por reconstrução).
5. **Ligue o modo no build** envolvendo a entrada da peça em `PIECES` com `closeup`, como em `closeup(shoulder)`.
6. **Corrija os encaixes da peça**, sempre sob `fine = kit.PREMIUM`, para a versão sem o modo continuar idêntica. Os casos já resolvidos no peitoral servem de molde:
   - fundido com o fundo coplanar à face interna de uma casca: comece o fundido dentro da espessura e dê ao fundo exposto o slot `inner` (`_underside`, em `torso.py`);
   - friso furando uma casca por dentro: afunde mais a placa de baixo (`lift` mais negativo, como o abdome: de -9,5 para -11 mm);
   - ornamento sobre um friso: `plate_rim(..., clear=[(caminho, folga)])`;
   - sulco correndo sob um relevo: `chased_plate(..., keepout=[(caminho, folga)])`;
   - linha reta ou serrilhada nos reflexos: procure vinco na superfície base (`bump` com `p <= 1`, `interp` com nós desiguais) e troque por uma curva sem vinco (`_soft_bump`, em `torso.py`; `interp_c1`, em `common.py`; os dois entram no `armorkit` com a pendência 1 da seção 11). Confirme varrendo as normais da superfície em espaço de folha, como na lição acima.
7. **Valide** (seção 8, passo 2): arestas abertas e não-manifold em zero, pares de interseção lidos um a um, sobreposição coplanar restante só por dentro, e as capturas lado a lado em `tmp/qa-<peça>` vistas por você, na zebra e no estúdio.
8. **Build completo** e `python tools/qa/glb_diff.py tmp/antes.glb public/models/sagittarius-classic.glb --expect <nó>`: o script falha se outro nó mudou.
9. **Site:** acrescente em `tools/qa/viewer-shots.mjs` uma cena com `focus: '<peça>'` (como `classica-perto`) e rode o QA inteiro. Para comparar antes e depois no próprio site, siga o passo 5 da seção 8.
10. **Feche:** testes unitários, a linha da peça na tabela de defeitos acima (antes → depois), a seção 9 (orçamento) e as armadilhas novas na seção 10. Depois faça o commit.

### 4.10 Padrões geométricos reutilizáveis (para as próximas armaduras)

Técnicas consolidadas na lapidação final de Sagitário clássico que se aplicam diretamente às outras onze armaduras:

- **Luvas sem dedos anatômicas (`_statue_glove` em `limbs.py`):** para evitar o aspecto de "canudos soltos dentro de um sino", afine a espessura dorso–palma até a ponte dos nós (~30–32 mm internos), eleve a prega palmar 8–10 mm acima da linha dorsal dos nós (anatomia real da mão) e construa mangas proximais em superelipse facetada (dorso chato chanfrado + palma redonda) quase encostando entre si, com três septos interdigitais internos (`inner`) fechando o vão entre dedos. Afile a raiz embutida da manga (`sv < 0,22`) e limite o avanço interno (`L_in ~ 4–5 mm`) para que o giro dos dedos não vaze lascas nas bordas laterais do indicador e do mindinho.
- **Facetas nítidas em peças pequenas (nós dos dedos, cristas, gemas):** `lathe(..., seg=8)` com sombreamento suave arredonda os cantos de 45° e vira uma esfera lisa. Para facetas planas e reflexos nítidos na zebra sem quebrar normais, gere anéis poligonais com **micro-chanfros explícitos em cada vértice** (ex.: 3 pontos por quina -> 24 vértices/anel no octógono) e, em quilhas de elmo, use micro-arredondamento de 2–3 passos no fio.
- **Fundido único multi-material (`Geo(..., fslot=...)`):** em peças com anéis de acabamento ou forro interno (punho da luva + friso, nós octogonais aro + domo, mangas abertas ouro + `trim` + `inner`), atribua slots por face num único sólido fechado manifold em vez de empilhar dois `lathe` concêntricos. Isso elimina interseções internas, reduz sobreposição coplanar e limpa o bake de AO.
- **Asas e plumagens em arco (`_statue_wing_arm`, `_statue_feather`, `classic_arch` em `wings.py` e `detailed.ts`):**
  - **Raízes embutidas (`root_tuck`):** nunca apoie penas de cobertura diretamente sobre a face externa do arco — as bases cortadas em `s = 0` aparecem como degraus quadrados em close-up. Afile o início da pena (`sin(...)` em `s < 0,12`), embuta a raiz para dentro do núcleo do arco com um deslocamento gaussiano (`root_tuck * exp(-(s / 0,18)^2)`) e escalone `Z` + inclinação (`shingle` em yaw/pitch) entre penas vizinhas.
  - **Silhueta de anjo em duas formas:** combine um arco estrutural compacto atrás do ombro (`classic_arch`, espelhado em `wings.py`, `detailed.ts` e `build_sagittarius.py`), ângulos de raiz mais verticais no terço superior e curvatura progressiva na metade inferior (`s^2,65`). Na Montada, a parte superior fica compacta com transição marcada na cintura e leque diagonal aberto até a panturrilha; na forma Objeto, a mesma curvatura vira elevação graciosa nas pontas sem bater no totem.
- **Peça acoplada a segmento articulado sem criar nó raiz novo (`LamesPose`):** braçadeiras de bíceps/tríceps ou guardas de ombro móveis podem viver como nó filho (`ombreira_lames`) e ser reposicionadas na forma Objeto interpolando translação e quatérnio local (`aimPose` ao longo do úmero em `lamesObjectPose`) pelo canal `draw`, preservando o contrato de nós e a compatibilidade com a versão EX.

### 4.11 Arquitetura híbrida (nativo + Geometry Nodes)

O `armorkit` combina três camadas complementares — escolha a camada que resolve melhor cada geometria sem aumentar polígonos à toa nem aplicar modificadores de forma cega (estudo completo, benchmark Draco e provas de conceito em [`docs/experimento-pipeline-hibrido.md`](experimento-pipeline-hibrido.md)):

- **NumPy em espaço de folha (`armorkit/kit.py`):** continua sendo a escolha principal para placas com entalhes usinados (`chased_plate` com fileiras-guia), superfícies analíticas `Surface`, lathes com micro-chanfros e penas primárias com sulcos duplos ajustadas à quantização Draco.
- **Recursos nativos do Blender (`armorkit/native.py`):** use para cascas abertas com `SOLIDIFY` + `BEVEL` seletivo (`clamp_overlap=True`), painéis sobrepostos conformados com `SHRINKWRAP`, curvas Bézier 3D (`surface_bezier_curve`) com perfis `dome`/`leaf` e transporte paralelo `MINIMUM` (eliminando dobras e autointerseções de polilinhas), reparos cirúrgicos em BMesh e booleanas pontuais. Objetos auxiliares (perfis, guias, cortadores) usam `native.mark_helper()` para não vazarem no GLB.
- **Geometry Nodes (`armorkit/geonodes.py`):** 6 grupos paramétricos reutilizáveis (`ArmorGN_Rivets`, `ArmorGN_OrnamentalTrim`, `ArmorGN_Arabesque`, `ArmorGN_DistributeOnCurve`, `ArmorGN_MetalFeather`, `ArmorGN_SegmentedPlates`) ideais para rebites, ornamentos seriados sobre curvas, placas segmentadas em telha e frisos sobre malhas arbitrárias. Todos realizam instâncias (`RealizeInstances`), aplicam material e smooth shading, e passam integralmente pelo bake Cycles (`COLOR_0`) e exportação Draco GLB.

## 5. Materiais e acabamentos

- Os acabamentos ficam em `src/app/three/materials.ts` (`PBR` e `TOON`), por slot.
- O Ouro Clássico usa rugosidade 0,16–0,21 e um pouco de verniz (clearcoat). O polido reflete mais o estúdio; rugosidade abaixo de 0,1 deixa tudo preto.
- `inner` precisa ser bem escuro (`#4a3217` no clássico). Quando os reflexos ficaram quentes, um `inner` mais claro voltou a parecer "corpo".
- O shader (`shadeMetal`) aplica a oclusão e uma variação leve de polimento e tom, por ruído 3D no espaço do objeto (só nos materiais físicos).

## 6. Oclusão assada (`armorkit/bake.py`)

- O Cycles (GPU quando houver) assa dois AO por vértice: próximo (0,010 m), para sulcos e frestas, e distante (0,11 m), para o interior das cascas. A convexidade das arestas é calculada à parte.
- `COLOR_0`: R = AO próximo, G = AO distante, B = convexidade.
- Cada grupo é assado sozinho, porque as peças são construídas sobrepostas na origem. Filhos articulados (penas, tampa, porta, lâminas) são assados isolados, porque se movem no site. `TOGETHER` lista as montagens rígidas assadas juntas (`estrutura`, `perneira`).
- Os valores são quantizados em 64 níveis. O exportador grava as cores como inteiros de 16 bits que o Draco não quantiza; sem isso o GLB passava de 11 MB.
- O AO por vértice só tem a resolução da malha. A faixa de contato que um relevo projeta na placa é mais estreita que o espaçamento dos vértices (cerca de 1 mm), e o GPU a desenhava como dentes que seguem a triangulação, em volta de cada voluta e na borda do medalhão. `soften_near` faz três passes de média com os vizinhos no AO próximo: a faixa vira uma lavagem suave, e os sulcos, de malha densa, continuam nítidos. A sombra de contato fina vem do GTAO. Vértices enterrados sob outra fundição (`fill_buried`) herdam o AO dos vizinhos visíveis.
- `soften_near` só trata o AO próximo. Numa chapa plana de grade larga (7 a 13 mm nos painéis da caixa), o AO distante também falha: um vértice bem ao pé de um rebite sai quase preto, o seguinte sai claro, e o shader eleva o valor ao quadrado. O resultado é um hexágono escuro em volta de cada rebite e uma fileira de dentes ao longo da moldura. `kit.contact_rows` resolve isso na malha: uma fileira de pontos paralela ao pé de cada fundido, mais uma grade fina só até 9 mm dele. Na caixa custou cerca de 95 mil triângulos no completo, já com os rebites refeitos; uma grade fina larga em volta dos fundidos, a primeira tentativa, custava 340 mil e passava do orçamento. Para ver um canal sozinho, ligue o atributo de cor a uma emissão no Blender: no R tudo parecia certo, e o defeito estava no G.
- No site, os limites contam: `occNear` nunca abaixo de 0,25 e `occFar` nunca abaixo de 0,2 (seção 10).

## 7. Renderização no site

| Recurso | Onde | Observação |
| --- | --- | --- |
| Tons ACES, exposição 0,92 | `armor-viewer.ts` | AgX lavava o ouro; Neutral o deixava laranja. |
| Estúdio de reflexão (PMREM) | `environment.ts` | Painéis, faixas estreitas, caixas diagonais, rebatimento quente e piso marrom escuro. O recorte global do renderer é desligado durante a geração. |
| GTAO | `armor-viewer.ts` | Só em máquinas capazes (`richDevice()`); `?ao=0` desliga. Fica fora do Anime e do desenho técnico. Medido com cuidado, não piora o antialiasing do MSAA (a suspeita da auditoria vinha de um bug do painel). |
| `InkPass` | `ink-pass.ts` | Traço em tela (Sobel sobre normais e profundidade) no Anime e no desenho técnico. |
| Sombras PCF | `environment.ts` | 4096² nos aparelhos capazes (2048² nos demais) num volume de 4,4×4,3 m ajustado à armadura: texel de ~1,07 mm. `normalBias` 0,009 (0,018 no leve), cerca de 8 texels: sem acne nas placas rasantes e com sombra de contato entre placas sobrepostas (o antigo 0,02 a apagava). Mapa redesenhado só enquanto algo se move. |
| Profundidade | `armor-viewer.ts` | near 0,1 e far 90: o dobro da precisão do antigo 0,05/120. |
| Resolução interna | `armor-viewer.ts` | Até 2,5 pixels físicos por pixel de palco nos aparelhos capazes (1,75 nos demais); se o quadro cair abaixo de ~45 fps, o limite desce em passos de 15% até 1,75. |
| Nível de detalhe | `detailed.ts` | Completo em desktop, leve em celular ou máquina modesta; `?lod=full|lite` força. |

### 7.1 Pedestal do Santuário

O pedestal é comum a todas as armaduras e segue o mesmo pipeline: `tools/blender/build_pedestal.py` gera, assa e exporta `public/models/pedestal.glb` (1,15 M triângulos, 2 MB) e `pedestal-lite.glb` (0,33 M, 0,7 MB):

```
blender -b --factory-startup --python-exit-code 1 -P tools/blender/build_pedestal.py -- --out public/models/pedestal.glb --lite public/models/pedestal-lite.glb [--preview <pasta>]
```

- Forma: crepidoma grego redondo (sapata com toro, degrau com óvolo, tambor com o friso), perfil feito num único `lathe`. Topo em y = 0, base em y = -0,22, logo acima do recorte do visualizador (-0,23).
- Friso de grega (meandro) em ouro sobre uma faixa de mármore negro no tambor. O ouro sobre o mármore branco sumia; a faixa escura é o que faz o desenho ler.
- No piso, o círculo do zodíaco em mármore negro com os 12 signos em ouro. Cada signo é um nó (`pedestal_signo0` = Áries … `pedestal_signo11` = Peixes). Sagitário fica de frente para a câmera padrão (`FRONT`, `FRONT_DEG`); os outros seguem na ordem do zodíaco.
- `pedestal.ts` no site: mármore com veios em ruído 3D no espaço do objeto (sem textura), oclusão assada, reflexo do estúdio reduzido (`env`), e o signo da armadura aberta aceso com uma aura sob ele (os traços têm um pixel na distância padrão). Um pedestal simples fica no lugar até o GLB carregar ou se ele falhar.
- A versão leve é **reconstruída** com `DETAIL` maior (`--lite-detail 1.6`), não decimada: o Decimate dobra os chanfros de meio milímetro das incrustações e o mármore polido mostra as normais tortas como manchas de brilho.

## 8. Qualidade e testes

Toda iteração passa por estas etapas, nesta ordem:

1. **Prévias por peça** no Blender, já com o bake:
   `blender -b --factory-startup -P tools/blender/build_sagittarius.py -- --only peitoral --preview <pasta> --views 20:8,150:10 --size 800`
2. **Auditoria em 3 estágios com uma política só (seção 8.3).** O build audita a geometria base e a avaliada pelo `Depsgraph` antes do bake, inclusive a pilha não destrutiva da perneira híbrida antes da fusão, e depois a GLB exportada e decodificada, com o contrato de nós. A GLB sai num arquivo `.staged.glb` e só substitui o destino quando o resultado não é FAIL. Nas peças em desenvolvimento, use `qa_closeup.py --shots` (5 modos: `studio`, `clay`, `matcap`, `zebra`, `wireframe`) e `live.audit(root)` no Blender MCP. As capturas da zebra lado a lado não podem mostrar dobras. A suíte de regressão do auditor roda com `blender -b --factory-startup --python-exit-code 1 -P tools/blender/tests/test_audit.py`.
3. **Verificação do GLB** (`verify_glb`): nós exigidos, hierarquia das partes articuladas, materiais, Draco e `COLOR_0` em todas as primitivas. O estágio 3 compara ainda o grafo inteiro com `sagittarius/glb_contract.json`. Depois, `python tools/qa/glb_diff.py tmp/antes.glb public/models/<glb> --expect <nós>` confirma que só os nós esperados mudaram (o antes sai de `git show HEAD:public/models/<glb>`).
4. **Renders de montagem** das formas Objeto e Montada a partir do GLB exportado, inclusive de perto (enquadramento por caixa) e de costas.
5. **QA visual do site** com `npm run build && node tools/qa/viewer-shots.mjs tmp/qa`. São 38 cenas, incluindo a clássica inteira, as costas nas duas formas, o perfil do centauro e os closes das peças (inclusive emblema do peito, punho externo do bracelete, dorso da manopla, estrutura, arco, flecha e porta da caixa). Para terminar em menos tempo, divida as cenas em três ou quatro processos com `SHOT_ONLY`; os quadros por segundo medidos em paralelo não servem de comparação. O script falha com erro de página, armadura ausente ou "fireflies", e informa o tempo de carga e os quadros por segundo.
   - `SHOT_ONLY=classica-perto,montada node tools/qa/viewer-shots.mjs <pasta>` roda só essas cenas.
   - Uma cena com `focus: '<peça>'` abre o site com `?debug=1` e enquadra a peça pelo "focar componente…" do painel, que some da captura com o resto da interface. As setas e o zoom só giram em volta do alvo fixo na cintura, então não servem para enquadrar o peito.
   - **Antes e depois no próprio site.** O servidor de QA lê os modelos de `public/models/` e a aplicação de `dist/`. Capture a referência antes de substituir o GLB em `public/models/`. Repita as mesmas cenas em outra pasta após a troca. Recompile para atualizar também os modelos distribuídos em `dist/`.
6. **Testes unitários**: `npm test -- --watch=false`. **Desmontagem**: `node tools/qa/perf-benchmark.mjs --label motion --out tmp/motion --motion` (seção 8.3).
7. **Comparação lado a lado** com as capturas da iteração anterior, sempre no mesmo ângulo.

**Diagnóstico de artefatos.** Quando algo parecer errado no site, abra `/?debug=1` antes de mexer na malha: o painel liga e desliga cada fonte de sombra, troca os materiais por cinza fosco, normais ou desvio de normais, mostra wireframe, ajusta `bias`, `normalBias`, resolução do mapa de sombra, MSAA, resolução interna e plano near, oculta cada peça e inspeciona o triângulo sob o cursor (Alt + clique). Um artefato que some no cinza fosco é de renderização; um que continua no cinza ou aparece em magenta visto de fora é de geometria. `tools/qa/render-audit.mjs` repete as mesmas variantes por script e `tools/qa/glb_geometry_audit.py` mede o GLB sem alterá-lo. O método e os achados de Sagitário estão em `docs/auditoria-renderizacao-sagitario.md`.

O passo 4 usa `tools/qa/export-poses.mjs` (poses do TypeScript para JSON, via esbuild), `tools/blender/stance_check.py` (medidas da postura e folgas, seção 4.8) e `live.assemble` (montagem no Blender, seção 8.1).

### 8.1 Iteração ao vivo pelo MCP do Blender

Com o MCP do Blender, uma IA roda Python no Blender que o usuário tem aberto (ferramenta `execute_blender_code`) e vê o resultado com `look`. Reconstruir uma peça leva cerca de 10 s, contra uns 5 min do build completo. É o caminho para iterar, mas o GLB final sai sempre do build em linha de comando (seção 3).

**O Blender aberto é do usuário.** Regras:
1. **Nunca** chame `blend.reset()` nem o `main()` do `build_sagittarius.py` nele. O `reset()` recarrega as configurações de fábrica e joga fora o arquivo inteiro do usuário.
2. Construa numa cena própria, nunca nas cenas dele. `live.scene()` cria uma cena marcada e recusa uma cena existente com objetos e sem a marca.
3. Os materiais `gold`, `trim`… do arquivo podem ser do usuário: `live.build()` aponta as peças para cópias privadas (`live_gold`…). Não altere os originais.
4. Não salve o arquivo nem apague objetos dele. Os nomes num arquivo do Blender são globais: se ele já tem um `peitoral`, o seu vira `peitoral.001`.
5. Antes de qualquer alteração, só leia: `get_scene_info` e `look` não mudam nada (o `look` restaura o que muda para capturar).

Receita (cada chamada de `execute_blender_code` começa com um namespace novo, mas os módulos importados continuam carregados; por isso, `live.reload()` depois de editar o código):

```python
import sys; sys.path.insert(0, r'C:/dev/saintseiya-armor/tools/blender')
import live
live.reload()
live.scene('wip')
root = live.build('peitoral', premium=True, into='v1')   # premium=None segue o build
live.report(root)            # as mesmas medidas do qa_closeup.py, com os pares de interseção
live.zebra(True)             # cromo num mundo listrado; depois MCP look(shading='rendered')
live.zebra(False)
live.clear('v1')
```

Para ver a armadura montada, exporte as poses e monte uma forma inteira a partir do GLB. `rebuild` troca as peças da lista pelas do código atual:

```python
live.assemble(r'C:/dev/saintseiya-armor/tmp/poses.json', r'C:/dev/saintseiya-armor/public/models/sagittarius-classic-lite.glb',
              form='object', rebuild=['estrutura'])   # form='worn' para a Montada
```

Para comparar versões com a mesma câmera e a mesma luz, construa cada uma numa coleção (`into='v0'`, `into='v1'`), crie câmeras fixas na cena de trabalho e renderize com `bpy.ops.render.render(write_still=True)`, mostrando uma coleção por vez. Com o `look`, use `mode='camera'` e alterne `shading` entre `solid`, `wireframe` e `rendered`. O wireframe é o que mostra dobras e costuras na malha.

**Antes de culpar a malha por uma linha estranha:**
- esconda luzes e câmeras da cena de trabalho (o contorno delas é desenhado no viewport);
- teste com `scene.ray_cast` a partir da câmera, cruzando a linha, e compare as normais das faces atingidas;
- varra as normais da superfície base em espaço de folha.

A costura do peitoral foi achada assim, depois de três hipóteses erradas.

Ao terminar, remova a cena de trabalho (`bpy.data.scenes.remove`) se o usuário não quiser guardá-la. Se a conexão cair ("Not connected to Blender"), continue pela linha de comando (`qa_closeup.py`, build com `--only`).

### 8.2 Medir quadros por segundo

O número do `viewer-shots.mjs` depende do que mais usa a placa de vídeo. Neste trabalho, a mesma cena, sem nenhuma mudança, caiu de 180 para 27 quadros/s em execuções seguidas, com um Blender pesado aberto. A primeira cena de uma execução também sai mais lenta (navegador frio).
- Para comparar dois GLBs, alterne antigo e novo na mesma sessão e inclua uma cena de controle que não mudou (`caixa`, por exemplo, quando a caixa não mudou). Compare a razão entre a cena medida e a de controle, não o número absoluto.
- O valor de referência é o de uma execução completa com a máquina livre.
- `perf-benchmark.mjs --lod full|lite` mede os GLBs que o site distribui. O Medium (LOD1) não é distribuído: `--lod medium` exige `--model-override <medium.glb>` e o serve no lugar do completo. O relatório grava o perfil efetivo, o arquivo, o tamanho, o SHA-256 e os triângulos, e a medição para se a página carregar outro arquivo.

### 8.3 Política de auditoria

Os três estágios medem a mesma coisa com o mesmo núcleo (`armorkit/topology.py`) e são aprovados pela mesma política (`armorkit/policy.py`):

| Estágio | O que mede | Onde |
| --- | --- | --- |
| 1. Base | `ob.data` de cada objeto (e de cada parte da perneira híbrida antes da fusão, como `rig:<parte>`) | `armorkit/audit.py` |
| 2. Avaliado | a malha do `Depsgraph`, com modificadores, curvas e Geometry Nodes | `armorkit/audit.py` |
| 3. GLB | o arquivo exportado, decodificado pelo importador do Blender e pelo decodificador Draco do próprio site | `armorkit/glb_audit.py`, `tools/qa/glb_decode_check.cjs` |

**Como se mede.** Vértices com posição idêntica são soldados antes de julgar fechamento, orientação e volume: o glTF divide um vértice onde muda a normal ou o material, e a fonte pode ter duplicatas. Medir antes da solda escondia componentes invertidos e arestas trocadas atrás das divisões por material (bloqueador B02 da revisão de `727cf71`). Sobre a superfície soldada: arestas abertas, não-manifold e trocadas (dois triângulos percorrendo a aresta no mesmo sentido), componentes fechados com volume negativo (uma superfície voltada para dentro dentro de outro sólido é cavidade, não inversão), vértices e arestas soltos, triângulos de área zero e normais nulas. As verificações profundas (BVH: autointerseção, interseção entre componentes, sobreposição coplanar) só rodam com `--deep-audit` e, sem ele, aparecem como NOT_CHECKED, nunca como zero.

**Costuras do Draco.** O Draco quantiza cada primitiva glTF numa grade própria, então as duas cópias de um vértice que fica na divisa entre `gold` e `inner` se afastam até meio passo de grade cada uma. O estágio 3 só aceita uma borda como costura com três provas: as duas primitivas comprimidas (extensão `KHR_draco_mesh_compression` no JSON e bits, origem e alcance da quantização lidos do próprio fluxo Draco), primitivas diferentes (uma grade só nunca separa um vértice) e as duas bordas correndo uma sobre a outra dentro de (passo A + passo B) / 2 por eixo. Uma fresta dentro de uma primitiva, ou numa GLB sem Draco, é sempre abertura real. Sem Node no PATH, a prova de compressão cai para a grade encontrada nas posições decodificadas, e as normais nulas ficam NOT_CHECKED (o importador do Blender troca normais nulas pela normal da face). Abaixo do passo de grade, uma fresta e uma costura não se distinguem na GLB; quem garante que a fonte não tem frestas são os estágios 1 e 2.

**Triângulos de área zero na GLB.** Dentro de uma primitiva comprovadamente comprimida, viram `quantization_collapse` (aviso com contagem): uma aresta menor que o passo caiu num ponto só, ou um triângulo fino com altura menor que o passo ficou chato. Os estágios 1 e 2 reprovam qualquer degenerado na fonte, então num build aprovado essa é a única origem possível. Numa primitiva sem Draco, todo triângulo de área zero reprova.

**Status.** Cada verificação de cada nó em cada estágio termina em um de cinco:

| Status | Quando |
| --- | --- |
| PASS | medida e limpa |
| WARNING | medida e não limpa numa verificação que não bloqueia (normais contra o enrolamento, duplicatas, colapso de quantização, interseções, coplanaridade, compressão sem prova) ou exceção registrada acima do medido (baixe o número) |
| FAIL | medida e quebrada numa verificação que bloqueia: o build para |
| NOT_CHECKED | não rodou; nunca conta como zero |
| KNOWN_EXCEPTION | defeito bloqueante de uma peça legada com exatamente a contagem registrada |

Bloqueiam: malha vazia, aberturas, não-manifold, arestas trocadas, componentes invertidos, geometria solta, degenerados (no estágio 3, os não explicados por quantização), normais nulas e qualquer quebra de hierarquia, pivô ou contrato.

**Exceções.** Ficam em `sagittarius/audit_exceptions.json`, só para as peças em `legacy_nodes`. As duas listas estão **vazias** desde 23/12/2026, quando a estrutura e a caixa receberam o acabamento de close-up: qualquer defeito bloqueante reprova o build. Se uma exceção voltar a ser necessária, ela nomeia um nó, uma verificação bloqueante, o motivo e a contagem exata por estágio e perfil (`lod0`, `lod1`, `lod2`). Acima dela, FAIL. Abaixo, KNOWN_EXCEPTION com um aviso para baixar o número, para que a folga nunca esconda um defeito novo. Uma peça vestida não pode ter exceção, e o carregador recusa a tabela que tentar. Num build com outro `DETAIL` o perfil é `custom` e nenhuma exceção vale. Numa GLB sem nenhuma primitiva comprimida (`--no-draco`), o estágio 3 usa as contagens do estágio avaliado: sem quantização, o arquivo tem de bater com a fonte.

**Contrato de nós.** `sagittarius/glb_contract.json` guarda nome, pai, filhos, translação, rotação (quatérnio, com `q` e `-q` equivalentes), escala e materiais de cada um dos 43 nós. Os três perfis têm o mesmo grafo. O estágio 3 reprova qualquer diferença: sapata deslocada, peça girada, escala alterada, nó renomeado, perdido ou sobrando. Regenere o contrato só com uma mudança intencional de pivô ou hierarquia, revisada. Independentemente do contrato, o estágio 3 também reprova transformações que a desmontagem não carrega: raiz de peça fora da identidade (o `cloneNode` do site zera a raiz, e o deslocamento se perderia em silêncio) e qualquer escala diferente de 1 (o site espelha o lado direito e anima os filhos articulados supondo escala unitária).

**Desmontagem e remontagem no site.** `node tools/qa/perf-benchmark.mjs --label motion --out tmp/motion --motion` aciona os cartões de forma e o botão Desmontar da própria página em Montada, Objeto, Caixa e Montada de novo, e sai com código 1 se alguma peça visível (exceto a estrutura ancorada) não sair do lugar, não for vista em voo, gerar matriz não finita ou não voltar à pose (tolerância 1e-3), ou se a caixa não abrir e fechar de volta.

**Comandos.**

```bash
# a suíte de regressão do auditor (casos positivos e negativos dos três estágios)
blender -b --factory-startup --python-exit-code 1 -P tools/blender/tests/test_audit.py
# auditar uma GLB pronta; --strict sai com código 1 quando a política reprova (o que o build faz)
blender -b --factory-startup --python-exit-code 1 -P tools/qa/glb_geometry_audit.py -- public/models/sagittarius-classic.glb tmp/glb.json --profile lod0 --strict
# medição sem exceções (todo defeito conhecido reprova); nunca para publicar
blender -b --factory-startup --python-exit-code 1 -P tools/qa/glb_geometry_audit.py -- public/models/sagittarius-classic.glb tmp/glb.json --absolute
# build com os relatórios JSON dos estágios
blender -b --factory-startup --python-exit-code 1 -P tools/blender/build_sagittarius.py -- --out public/models/sagittarius-classic.glb --lite public/models/sagittarius-classic-lite.glb --audit-dir tmp/audit
```

## 9. Orçamento

Na versão clássica (após tesselação adaptativa e simplificação seletiva; relatório completo em [`docs/otimizacao-geometria-benchmarks.md`](otimizacao-geometria-benchmarks.md)), a contagem de triângulos single-side por conjunto inclui os filhos articulados (`4,07M` no total, abaixo dos `10,46M` anteriores à otimização):

| Elmo | Peitoral | Dorsal | Cinturão | Saiote | Ombreira | Bracelete | Manopla | Coxal | Perneira | Asa | Arco | Flecha | Estrutura | Caixa |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 157.206 | 165.654 | 60.960 | 75.232 | 186.150 | 80.076 | 72.406 | 37.590 | 86.468 | 285.540 | 514.456 | 178.940 | 32.894 | 1.562.740 | 577.808 |

O baseline da Clássica desde 23/12/2026 é de `4,07M` tris (`9,88 MiB` GLB) no LOD0, `1,40M` (`4,69 MiB`) no LOD1 e `1,04M` (`3,86 MiB`) no LOD2, com tetos padronizados em `armorkit/lod.py` (`4,20M` / `1,65M` / `1,20M` tris) e critérios completos de regressão em [`docs/otimizacao-geometria-benchmarks.md`](otimizacao-geometria-benchmarks.md). Nunca decime para gerar LODs: o Decimate entorta as normais 30–45° e o ouro mostra reflexos derretidos.

A posição é quantizada pelo Draco em 16 bits (passo de 0,002 a 0,03 mm conforme o tamanho do nó). Em 14 bits, os triângulos minúsculos das pontas afinadas colapsavam: no modelo de 10 milhões de triângulos anterior à tesselação adaptativa eram 10.317 degenerados e 96 normais nulas no GLB, e em 16 bits 614 e 6, por +0,95 MB. Na Clássica atual (3,60 milhões), o estágio 3 mede 68 colapsos de quantização e nenhuma normal nula no completo, 8 e 0 no médio, 6 e 0 no leve (seção 8.3).

## 10. Armadilhas conhecidas

| Sintoma | Causa | Solução |
| --- | --- | --- |
| Dentes escuros ao longo da borda de uma faixa em relevo polida (crista do arco da asa no `close-elmo`), visíveis com todas as sombras desligadas | O topo da faixa é suave até o chanfro: a normal do primeiro anel do chanfro tinge os triângulos do topo que tocam nele, e eles vão até o ponto mais próximo da grade hexagonal. O limite interno do tingimento segue a grade e serrilha. A tesselação adaptativa dobrou o passo da grade e espaçou o contorno, e os dentes cresceram | `slab(..., fine_edge=True)` (e `chased_plate`): contorno com amostragem uniforme fina e um anel de apoio no topo a um terço do raio do chanfro, só no modelo completo. Medido em `tools/blender/tests/test_kit.py` (largura da faixa tingida). Confira na zebra: o degrau some da linha de reflexo. |
| Partes escuras demais no site e pretas no AO distante | Componentes com normais invertidas (o `recalc_face_normals` do Blender erra em fundidos que se cruzam) | `_orient_outward` vira todo componente de volume negativo; `audit` impede a regressão. |
| Casca aberta do avesso (tiras da barriga, cabeça do arqueiro na caixa) | O volume medido a partir da origem do mundo, numa superfície aberta, só diz se ela aponta para longe da origem | Volume em torno do centroide de cada componente (`_tri_volumes`), igual para peças fechadas. |
| Sulco com parede em dente de serra | O offset da linha de painel dobra sobre si mesmo onde o contorno curva mais que o recuo | `panel_line` e `plate_rim` removem as dobras (`_unfold`) e suavizam o caminho (`_relax`). |
| Pontinhos escuros nas pontas de estrelas, quinas de escudos e cristas | O chanfro do `slab` recuava o contorno mais do que a largura da ponta: o anel cruzava a bissetriz e as faces do chanfro saíam do avesso | `_safe_inset` limita o recuo a 45% da largura local (raio até o lado oposto), afina o chanfro de forma gradual perto da quina e desfaz inversões restantes. |
| Pontinhos verdes ou vermelhos brilhando | NaN no sombreamento espalhado pelo bloom: normais nulas em pontas comprimidas e base muito escura com brilho muito estreito | Triangular ou remover as faces de normal nula; `SAFE_NORMAL` e `sanitizeNormals` no site; limites no shader. |
| Placas voltadas para baixo refletindo preto | `renderer.clippingPlanes` também cortava o estúdio na geração do PMREM | Desligar o recorte durante `pmrem.fromScene`. |
| Página congelada ao trocar para Anime | `EdgesGeometry` na CPU custa proporcional aos triângulos (15,6 s com 10 M) | `InkPass` na GPU. |
| Manchas pretas dentro das cascas | Placa sobreposta com `lift` negativo atravessando a casca | `lift >= 0`. |
| Sulcos serrilhados | Pontos da grade ao lado das paredes do sulco | Remover os pontos da grade a menos de 0,7 espaçamento de grade de qualquer guia (já feito em `slab`). |
| Sulcos em degraus no arco | O entalhe era cortado numa grade regular de 640×150, com dois vértices na largura do sulco | As faces dos braços do arco são triangulações com fileiras-guia (`groove_guides`), como as placas. Nunca corte entalhe em grade. |
| Dentes escuros em volta de volutas e medalhões | AO assado por vértice amostrando uma faixa de contato mais fina que a malha | `soften_near` no bake (seção 6). |
| Volutas e contornos poligonais no modelo leve | Linhas em relevo e contornos amostrados com o passo grosso do `DETAIL` (11 mm a 2,8) | `adaptive`: passo cheio onde a linha curva (8° no máximo por segmento), grosso onde é reta. |
| Haste escura no AO | Faces longas com poucos vértices interpolam o AO das pontas | Densificar (`tube(..., step=)`). |
| GLB enorme depois do bake | Cores em 16 bits sem quantização | Quantizar em 64 níveis. |
| Peça reaproveitada sumida ou estranha na forma Objeto | Pose do totem atravessando a estrutura nova | Renderizar a forma Objeto após cada mudança; nós filhos por forma. |
| Prévia preta no Blender | Render de montagem sem bake (o material de prévia espera `COLOR_0`) | Assar antes de renderizar. |
| Mancha de brilho no mármore ou reflexo derretido no ouro da versão leve | Decimate dobrando chanfros e entortando normais | Reconstruir com `DETAIL` maior em vez de decimar (pedestal e armadura). |
| Brilho do signo aceso invisível | Traços de 6 mm ficam com um pixel na distância padrão | Aura aditiva no piso sob o signo, além do emissivo. |
| Arestas abertas e não-manifold nos cantos das placas | Lascas da triangulação da tampa fora do contorno, e laço do chanfro cruzado em canto agudo | `_outside_slivers` e `_uncross` (modo premium, seção 4.9). |
| Padrão pontilhado ou serrilhado visto por dentro da casca | Fundo de um fundido coplanar com a face interna da casca (z-fighting) | Começar o fundido dentro da espessura da casca; fundo exposto em `inner`. |
| Linha reta ou serrilhada atravessando placa e relevo nos reflexos | Superfície base com vinco (`bump` com `p ≤ 1`, `interp` com nós desiguais) e tampa ou relevo deslocado ao longo da normal mais do que o raio de curvatura | `_soft_bump`, `interp_c1`; conferir varrendo as normais em espaço de folha. |
| Metal rasgado no olho das volutas; ponta pinçada | Seção do friso mais larga que o raio da espiral; última seção colapsada | `_ribbon_fine` (largura limitada pela curvatura, polo na ponta). |
| Arquivo do usuário perdido durante iteração ao vivo | `blend.reset()` (ou o `main()` do build) chamado no Blender aberto pelo MCP | Usar só `tools/blender/live.py`, numa cena própria (seção 8.1). |
| Modo premium "forçado" sem efeito numa peça nova | O builder da peça não chamava `kit.premium` | `qa_closeup.py` e `live.build` envolvem a peça inteira no modo forçado. |
| Pontas das penas colapsam só depois da exportação | Colunas dos sulcos chegam a menos de um passo da quantização Draco | Calcular o afilamento até o polo em 1,004 L e espaçar as últimas colunas antes do lábio. Auditar novamente o arquivo decodificado. |
| Quadros por segundo despencando em todas as cenas | Placa de vídeo ocupada (outro programa, Blender aberto) ou navegador frio | Cena de controle e execuções alternadas (seção 8.2). |
| Beliscão ou entalhe no meio de voluta composta (`chasing.leaf`) | Alças de Bézier cúbicas não colineares na junção interna criam pico de curvatura e o limite de raio comprime a largura do friso | Garantir alças de entrada e saída colineares em cada nó interno da curva. |
| Arestas abertas em molduras com furo (`slab(..., holes=[...])`) | `kit.offset` de contorno com cantos vivos cruza a si mesmo nos vértices | Definir o laço externo e o furo com `outline(...)` explícito e cantos suavizados (mantém 0 arestas abertas no completo e no leve). |
| Nós dos dedos ou adornos octogonais parecendo bolinhas lisas | `lathe(..., seg=8)` suaviza os cantos de 45° como cilindro | Construir o anel octogonal com micro-chanfros explícitos em cada quina (24 vértices/anel) em fundido único com `fslot`. |
| Lasca da raiz da manga do dedo vazando no dorso (indicador/mindinho) | Raiz cilíndrica reta (`L_in` longo) da manga curvada atravessa a curvatura lateral da mão | Encurtar `L_in` (~4,5 mm) e afilar a seção embutida (`sv < 0,22`) para dentro da espessura da casca. |
| Degraus quadrados no topo do arco da asa em close-up | Penas de cobertura apoiadas sobre a face externa do arco expõem a base chata em `s = 0` | Afilar a raiz da pena e embutir o trecho inicial dentro do núcleo do arco com `root_tuck` e casca frontal/núcleo/traseira fechados. |
| Peças clonadas de cabeça para baixo ou asa direita invertida em testes no Blender ao vivo | `obj.matrix_local` ainda está desatualizada antes do depsgraph após `blend.place`, e `mirrorPose(M, 'z')` + `sided(-1)` no Three.js equivale a `Mw_z · M` (não `Mw_z · M · Mw_z`) | Chamar `bpy.context.view_layer.update()` (ou copiar `location`/`rotation_euler`/`scale`) e aplicar `diag(1, 1, -1, 1) @ M` ao simular o espelhamento em `z`. |
| `TypeError: id properties not supported` ao configurar Geometry Nodes no Blender 5.2 | Blender 5.2 removeu IDProperties de `NodesModifier` (`mod[socket_id]`) | Usar `getattr(mod.properties.inputs, sock.identifier).value = val` (encapsulado em `geonodes.apply_geonodes`). |
| Curva com Geometry Nodes exporta sem material no GLB (`export_apply=True`) | `io_scene_gltf2` lê `curve.materials` em vez de `eval_me.materials` quando a curva ainda não foi convertida em malha | Sincronizar os materiais do GN e dos objetos instanciados para `ob.data.materials` (já feito em `geonodes.apply_geonodes`) ou realizar antes do bake. |
| Vértice dispara para `10^12 m` em `SOLIDIFY` + `BEVEL` sobre placa curva triangulada | `BevelModifier(miter_outer='MITER_ARC')` no Blender 5.2 diverge em arestas de borda quase colineares | Usar `miter_outer='MITER_SHARP'` e `loop_slide=False` nessas bordas ou construir a placa base em quads. |
| Friso em `GeometryNodeCurveToMesh` virado de lado em relação à normal da superfície | Em `CurveToMesh`, o eixo **`+X`** do perfil 2D alinha com `Curve Normal` (oposto ao `+Y` do `bevel_object` tradicional) | Construir perfis de GN com a crista em `+X` e largura lateral em `±Y` (padrão de `geonodes.py`). |
| Sulco usinado com zigue-zague diagonal (`estrutura`, abdome, `arco`) | Passo longitudinal das `groove_guides` maior ou igual a `2·dy_min` faz o círculo circunscrito de Delaunay engolir a fileira vizinha e inverter a aresta através do fundo do sulco | Manter o passo longitudinal estritamente abaixo de `2·dy_min` (`0,52·w < 0,60·w` para 9 fileiras). |
| Alto-relevo esculpido facetado ao ampliar a grade padrão de `slab()` | `relief._cast()` desloca os vértices da tampa em até 30 mm sem `guides` | Passar `grid=step*1.15` explícito em `_cast()` para preservar a malha de escultura sem encarecer placas lisas. |
| Arestas non-manifold ao aplicar `SOLIDIFY + BEVEL` sobre contorno adaptativo | Segmentos retos longos ao lado de grade CDT fina criam triângulos rasos pinçados pelo `BevelModifier` | Manter perímetro uniforme (`resample`) em `native.make_open_surface_object`. |
| Canais das coberturas traseiras da asa suavizados vistos por trás | Omissão das colunas de sulco na face `-z` (`lower`) em `tier='covert'` | Preservar as 6 colunas de sulco em `upper` e `lower` para `primary`, `secondary` e `covert`; omitir `lower` só em `small` (cauda/tornozelo/casco). |
| Hexágonos escuros em volta de rebites e dentes ao longo de molduras, em chapas planas | AO distante (canal G) assado numa grade mais larga que a sombra de contato | `kit.contact_rows` como `guides` da chapa (`_plate`, em `box.py`; seção 6). |
| Arestas abertas na borda reta de uma chapa com `guides` | A folga de 1,2 mm é medida até os vértices do contorno: num trecho reto, com 14 mm entre eles, um ponto da grade cai sobre a linha e a parte em duas | `slab(..., edge_gap=0.0012)`, que mede até os lados. |
| Cálculo no espaço de folha que falha só nos frisos | `ribbon` sai do kit com as faces do avesso; `blend.py` desvira depois | Oriente cada `Geo` pelo sinal do volume antes de usar as normais (`contact_rows`). |
| Filete fechado rasgado nos cantos (milhares de autointerseções na borda da tampa e da base da caixa) | Um friso não acompanha um canto vivo: a metade interna da seção dobra sobre si | Passe a linha por `_border` (`box.py`), que recua o contorno e arredonda o canto com raio maior que o friso. |
| Furinhos de poucos micrômetros que só a auditoria do nó vê | No canto vivo de um `slab`, o chanfro amontoa pontos a menos de 5 µm e o Blender descarta os triângulos entre eles | Canto com raio maior que o chanfro (`_frame`). Meça a malha montada no Blender, não só os `Geo`. |
| Placas inteiras piscando ou manchadas numa caixa ou base | Painéis que se encontram no mesmo plano (parede, fundo e base) | Encaixe cada painel de 3 a 4 mm no vizinho, cada um numa cota própria. |
| Relevo em dente de serra ao longo do eixo de pernas e braços | A distância ao contorno tem um vinco no eixo do membro, e a grade hexagonal o serrilha | `_edge_distance` (`relief.py`) tira a média num disco que nunca alcança o contorno. |
| Anel branco estourado em volta da cintura ou da perna | A borda de cima plana de uma lâmina torneada tem uma normal só: reflete a luz do alto inteira de uma vez, e o bloom espalha | Borda enrolada, `_lip` (`frame.py`), que espalha o reflexo numa linha fina. |
| Tampas de uma lâmina parcial e do friso dela piscando juntas | As duas terminam no mesmo ângulo, então as pontas caem no mesmo plano | O friso termina 2° antes da lâmina. |
| Lâmina parcial (`lathe` com `a0` e `a1`) aberta nas pontas | Um perfil fechado girado em parte da volta não tem tampas | `lathe(..., ends=True)`. |
| Tampa de friso reto (`taper=0`) virada para dentro | As duas tampas de `_ribbon_fine` saíam com o enrolamento das faces laterais | Corrigido no kit. |
| `Connection closed` no MCP do Blender | O `uvx.exe` cai (0xC0000005) antes de iniciar o servidor | Atualize o `uv`, ou aponte o comando do MCP para o `mcp-for-blender.exe` já instalado no cache dele. |

## 11. Pendências antes da próxima armadura

1. Mover para `armorkit` os auxiliares genéricos que estão em `sagittarius/common.py` (`chased_plate`, `panel_line`, `chase_depth`, `plate_rim`, `plate_rivets`, `cylinder`, `sym`, `bump`, `outline`).
2. Generalizar `build_sagittarius.py` num build comum (peças, `TOGETHER`, `REQUIRED`, verificação e exportação como parâmetros da armadura).
3. Versionar o render de montagem por linha de comando (`tools/blender/render_assembly.py`). A exportação de poses (`tools/qa/export-poses.mjs`), a montagem ao vivo (`live.assemble`) e a verificação da postura já estão no repositório.
4. Estender o QA visual para escolher a armadura pela URL.
5. Otimizações a avaliar: carga progressiva (leve primeiro, completo depois), compressão de malha mais forte (`EXT_meshopt_compression` + `KHR_mesh_quantization`), GTAO em meia resolução, picking acelerado e perfis adaptativos. A análise completa medida e a matriz de decisões (Ondas P0–P3) estão em [`docs/otimizacao-desempenho.md`](otimizacao-desempenho.md).
6. Todas as peças usam o acabamento de close-up (seção 4.9) desde 23/12/2026. Falta ligar `kit.PREMIUM` por padrão, remover as condicionais `fine` e levar `_border` e `_edge_distance` para o `armorkit`.

## 12. Checklist de uma nova armadura

1. **Referências.** Reúna o anime (vestimenta e totem), a estátua e fotos de figuras em `referencias/<armadura>/` e registre cada imagem no manifesto. Defina o motivo gravado da constelação.
2. **Peças e formas.** Liste as peças da vestimenta, o que cada uma vira no totem e o que precisa de estrutura própria na forma Objeto.
3. **Poses.** Crie `src/app/cloths/<signo>/model/<signo>.model.ts` com as juntas do manequim, as poses Montada e Objeto, os canais e a câmera (Sagitário é o modelo de referência).
4. **Peças no Blender.** Crie `tools/blender/<signo>/` com superfícies e peças, modelando só o lado esquerdo. Comece pela casca base com `inner`, depois frisos, linhas de painel, camadas, entalhes do motivo e rebites.
5. **Prévias por peça** até cada uma se sustentar sozinha de perto.
6. **Build.** Exporte completo e leve, com o bake. Inclua os nós em `REQUIRED` e os grupos rígidos em `TOGETHER`.
7. **Adaptador no site.** Registre a armadura (`registry.ts`) e o adaptador do GLB (como `detailed.ts`), com os nós articulados.
8. **Montagem.** Renders das duas formas de vários ângulos, de perto e de costas. Confira as regras de armadura vazia (seção 4.5) e as peças reaproveitadas (seção 4.7).
9. **Testes.** QA visual sem falhas, testes unitários, tempo de carga e quadros por segundo dentro do orçamento.
10. **Documentação.** Atualize o README e a tabela de orçamento deste documento.
