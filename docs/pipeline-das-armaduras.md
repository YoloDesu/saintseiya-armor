# Pipeline das Armaduras de Ouro

Como a armadura de Sagitário chegou ao estado atual e como repetir o processo nas outras onze. Este documento descreve o método, as convenções, os critérios de qualidade e os erros que já custaram tempo. O README cobre a instalação e os comandos; aqui fica o porquê.

Estado de referência após a revisão das formas de Sagitário clássico (23/12/2026)

| Item | Valor |
| --- | --- |
| Modelo completo | Clássica com **3,10 milhões de triângulos e 7,11 MiB (7,46 MB)** depois das formas pelo modelo do jogo (seção 4.6.3): `3,27M` e 7,78 MB na revisão das formas de 23/12, `4,07M` e 10,36 MB no `ad7bfd8`, `10,46M` antes da otimização. GLB com Draco, posições em 16 bits, normais em 12. |
| Modelo médio / leve | Clássica intermediária (`--medium`, `DETAIL 1,35`): 1,05 milhão e 3,45 MiB. Clássica leve (`DETAIL 2,8`): **754 mil e 2,73 MiB (2,86 MB)**. A EX saiu do site em 17/12/2026. |
| Build no Blender | cerca de **100 s** para os três níveis, em três processos ao mesmo tempo (`node tools/qa/build-all.mjs`, RX 9070 XT, 23/12/2026): o completo leva de 95 a 100 s, o médio 45 s e o leve 38 s. |
| Carga no site | cerca de **0,7 a 0,8 s** até o palco ficar pronto com o navegador já aquecido, e 2,8 s na primeira carga (`perf-benchmark.mjs`, 23/12/2026) |
| Desempenho | 180 quadros/s até 1440p e **143 fps (Montada) / 141 fps (Objeto) em 4K HiDPI (`3840×2160`)** na RX 9070 XT, com a máquina livre. O modelo de 4,07 milhões dava 135 e 131 fps na mesma máquina |
| Testes | QA visual com 44 cenas (cinco delas no meio do disparo da flecha), 26 testes unitários, auditoria de malha no build, verificação da postura do totem, teste de desmontagem |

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
| `ad7bfd8` | Postura do totem e acabamento completo | Centauro arqueiro com a postura numa fonte só (`stance.json`) e medida por `stance_check.py` (seção 4.8); estrutura, arco, flecha e caixa em `kit.premium` (seção 4.9); tabela de exceções da auditoria vazia. |
| 23/12/2026 | Formas da clássica e do totem | Proporções medidas na estátua (seção 4.6.2): ombreira em calha, avental longo, coxa em duas placas, joelheira em escudo, perneira com panturrilha cheia, bota em bico, asa no calcanhar e asas de 11 penas. O totem segue o modelo 3D de referência e usa as mesmas formas nas quatro pernas (seções 4.7 e 4.8). |
| 24/12/2026 | Bota de armadura | Salto em bloco, sola fina em arco e bico baixo e afilado, pela captura do jogo (`perneira_costas_jogo.png`); a sola chata de 18 mm, mais larga que o pé, parecia um tênis (seção 4.6.2). |
| 24/12/2026 | Formas pelo modelo do jogo | O modelo 3D de Sagitário de um jogo (`Armaduras_Classicas/`, só na máquina) virou a régua das formas, medido por `qa_reference.py`: elmo em máscara, ombreira em capuz com a calota em cúpula, tronco em V sem placas peitorais, gola reta, cinto e saiote mais curtos, asas rentes às costas, placa da espinha, pernas mais juntas e para trás, uma lâmina só no calcanhar e a coxa em bico. As ombreiras ganharam um jeito novo de erguer o braço no totem e no disparo, a cintura da dorsal ficou redonda dentro do cinto e o braço da estrutura começa sob a calota (seção 4.6.3). |
| 24/12/2026 | Ajuste por silhueta | Duas ferramentas novas medem a armadura inteira contra o modelo do jogo (`qa_silhouette.py`) e buscam sozinhas onde cada grupo de peças deve ficar (`qa_fit.py`). Pernas mais juntas, mais finas de frente e mais fundas de lado, quadril 5% mais estreito, bracelete 10% mais fundo, luva 8% maior e asas 2,5 cm mais perto da espinha: a silhueta frontal da armadura inteira foi de 0,675 para 0,735, a das pernas de 0,688 para 0,799 (seção 4.6.3). |
| 24/12/2026 | Esqueleto das animações | A Montada ganhou um esqueleto (`three/rig.ts`) com a cadeia dos esqueletos do jogo nas juntas do nosso portador. No disparo o corpo todo se move: passo em direção ao alvo, peso entre os pés, joelhos soltos, quadril aberto, ombros girando na puxada, recuo depois do disparo e asas abrindo no estouro do cosmo (seção 4.8.2). |
| 24/12/2026 | Virgem | A segunda armadura de ouro. As formas das peças vestidas são medidas no modelo do jogo (`Armaduras_Classicas/06_Virgem_Shaka.glb`) por raios suavizados e contornos (`virgo/measure.py` → `shapes.json`), e as placas são cortadas e curvadas pelo nosso kit: nenhuma malha do jogo vai para o build. O elmo, que o jogo não tem, e a forma Objeto, a donzela ajoelhada em prece com duas asas em leque, saem da miniatura Gold Cloth Object. O site ganhou um carregador de GLB genérico (`three/glb-library.ts`), e a descrição da caixa passou a ficar nos textos de cada armadura (seção 4.12). |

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
  virgo/             específico de Virgem: measure.py (formas medidas no modelo do jogo), shapes.json,
                     surfaces.py, pieces.py, frame.py (estrutura da forma Objeto), body.py (o portador)
  build_sagittarius.py   monta as peças, assa, exporta completo e leve, verifica o GLB
  build_virgo.py         o mesmo para Virgem (seção 4.12)
  build_pedestal.py      o pedestal do Santuário, comum a todas as armaduras (seção 7.1)
  qa_closeup.py          QA de close-up de uma peça, com e sem kit.premium: medidas e capturas (seção 4.9)
  live.py                iteração ao vivo no Blender aberto, pelo MCP do Blender (seção 8.1)
  stance_check.py        postura do totem e folga dos pares críticos (seção 4.8)
  qa_crossings.py        todos os pares de peças que se cruzam numa forma (seção 8.4)
  qa_coplanar.py         faces coincidentes à vista entre fundidos, as que podem piscar (seção 8.4)
  qa_partmap.py          mapa de partes: que peça cada pixel de uma vista mostra (seção 8.4)
  qa_occlusion.py        os canais da oclusão assada de uma peça, cada um sozinho (seções 6 e 8.4)
  qa_nonmanifold.py      onde ficam as arestas não-manifold de um nó da GLB, e que fundidos se tocam ali (seção 8.4)
  qa_sheet.py            folha de contato: capturas lado a lado, com o mesmo recorte (seção 8.4)
tools/qa/build-all.mjs      os três níveis de uma vez, em três Blenders, para tmp/build (seção 8)
tools/qa/check-all.mjs      as verificações sem navegador, todas ao mesmo tempo, e a publicação local das GLBs (seção 8)
tools/qa/export-poses.mjs   poses do TypeScript em JSON, para montar as formas no Blender
tools/qa/export-poses-virgo.mjs  o mesmo para Virgem (qa_crossings.py --build build_virgo)
tools/qa/viewer-shots.mjs   QA visual do site (SHOT_JOBS=n divide as cenas entre n navegadores)
tools/qa/perf-benchmark.mjs Benchmarks de carga, VRAM, frame time multi-resolução e diff visual de câmeras idênticas
tools/qa/audit_triangles.py auditoria de triângulos por peça, objeto, categoria de detalhe e arestas planas-curtas
tools/qa/glb_diff.py        triângulos por nó de dois GLBs: prova que só a peça certa mudou
src/app/three/       visualizador (cena, materiais, passes, poses)
src/app/cloths/<signo>/model/  poses, ordem de montagem, adaptador do GLB
public/models/       GLBs gerados (nunca editar à mão)
```

O fluxo é sempre o mesmo: **código Python gera a malha no Blender → bake → GLB Draco (completo e leve) → o site carrega e aplica materiais próprios**. Nada é modelado à mão nem importado de terceiros.

### Contrato entre o Blender e o site

- Cada peça é um nó raiz com o id da peça (`elmo`, `peitoral`, `asa`…). O site procura os nós pelo nome.
- Só o lado esquerdo é modelado; o site espelha para o direito (`sided()` em `three/glb-library.ts`).
- Partes articuladas são filhos com nome próprio e origem na articulação: `asa_pena0..4`, `asa_sec0..5`, `asa_braco`, `ombreira_calota`, `ombreira_lames`, `saiote_aba`, `saiote_placas`, `coxal_joelho`, `perneira_tornozeleira`, `perneira_sapata`, `caixa_tampa`, `caixa_frente`, `dorsal_encaixes`. O site os anima pelos canais `wings` e `totem` (seção 4.7) e, no disparo da Montada, direto pelo roteiro (seção 4.8.1); `draw` puxa a corda do arco.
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
- **Abdome e cintura:** abdome em placa única com vinco central e duas nervuras curvas de segmento; cinto com fivela hexagonal lisa e plaquinhas quadradas; saiote pendendo abaixo do cinto: um avental em escudo que desce até a coxa, com duas volutas em S espelhadas em volta de um medalhãozinho hexagonal com botão, placas laterais em ponta com a mesma voluta e uma aba traseira lisa.
- **Costas:** placa lisa, só com a nervura da coluna, uma faixa curva na lombar, o friso sob a gola e os dois encaixes redondos das asas.
- **Ombreiras:** uma calha longa e curva que nasce ao lado da gola, cruza a frente e o alto do ombro e sobe até uma ponta arredondada, com uma faixa enrolada e grossa na borda da frente e o campo liso. Embaixo, uma calota lisa e funda sobre o deltoide, em nó próprio, e a braçadeira do bíceps.
- **Braços e pernas:** a voluta em S (gancho em cima, haste ondulada, olho embaixo) é o motivo do bracelete. A coxa tem duas placas fechadas: um punho com a borda em bico sobre uma placa longa com um vinco suave na frente. O joelho é um escudo em pipa com um cabochão alto. Ele abraça a frente da perna até os lados, e atrás fica só o vão escuro. A canela tem a panturrilha cheia para trás, o tornozelo fino (0,6 da panturrilha), duas volutas em S espelhadas na frente e três painéis atrás. Ela termina numa tornozeleira larga, numa bota em bico e numa asa de três lâminas do lado de fora do calcanhar.
- **Capacete:** tiara aberta. Crista central em lança com quilha e lira de volutas, menor que as duas asas laterais e com a ponta de baixo entre os olhos; testa com dois picos e uma voluta em cada um; de cada lado, uma asa alta com dente na borda de trás, abrindo em V, que desce como guarda da face até um lóbulo na mandíbula. Fica no tamanho da cabeça nas duas formas.
- **Asas:** o braço sobe em arco atrás do ombro. Dele pendem 5 primárias, 6 secundárias e 6 coberturas, lâminas finas e lisas que se abrem em leque diagonal até a panturrilha. As posições nas três poses (caixa, vestida e totem) estão em `wing.json`, lido pelo Blender e pelo site (`wingPose`, canal `wings`).

As penas em leque ficam só nas asas, no calcanhar e na cauda do totem.

Espirais genéricas espalhadas por todas as placas deixam o modelo com cara de amador. Para as próximas: chifres e espirais em Áries, chamas e juba em Leão, garras e segmentos em Escorpião, e assim por diante, sempre a partir das referências.

### 4.6.1 Versão única: clássica

Sagitário tem uma versão só, a **clássica**: o desenho original do anime, pela estátua em tamanho real (`geral_frente_estatua.png`, `geral_frente_exposicao.jpg`) e pelos modelos 3D de referência (`asas_costas_3d.png`, `luvas_punhos_serrados.png` e vistas 3D). Elmo com crista central em lança menor que as duas asas laterais chanfradas, peitoral com borda inferior em M sutil, ombreiras em calha com calota lisa do deltoide e braçadeira de bíceps/tríceps, bracelete com bossas esféricas e caneluras, luvas anatômicas sem dedos (palma completa, nós facetados octogonais e mangas proximais abertas), asas de anjo em arco atrás dos ombros com leque até a panturrilha, joelheira em escudo, perneira de panturrilha cheia e bota em bico com asa no calcanhar.

Desde 24/12/2026 as **formas** seguem o modelo 3D do jogo (seção 4.6.3), que mudou o elmo, as ombreiras, o tronco, as asas vestidas e as pernas; a estátua e as outras imagens continuam valendo para os ornamentos e para a forma Objeto.

- **A EX saiu em 17/12/2026.** De `9652250` a `727cf71` o site também oferecia a Myth Cloth EX, com o seletor **Versão** (`?versao=classica|ex`) e `build_sagittarius.py --variant`. Ela foi removida do site, do build e do código para concentrar o trabalho na clássica. O último estado dela (GLBs, construtores e o seletor) está no commit `727cf71`. Links antigos com `?versao=` abrem a clássica e perdem o parâmetro.
- No Blender, as peças inteiras da clássica ficam em `sagittarius/classic.py` (elmo, ombreira e braçadeira de bíceps); as demais peças vestidas usam ramificações sob `kit.PREMIUM` (`torso.py`, `limbs.py`, `wings.py`). Arco, flecha, estrutura e caixa usam o modo desde 23/12/2026.
- No site, `sagittarius.model.ts` define as juntas do portador (`B`), as do centauro (`C` e `stance.json`), as articulações dentro das peças (`JOINTS`, seção 4.7) e a cinemática das asas (`wingPose` em `detailed.ts`, com `wing.json`).
- Uma armadura que um dia tenha duas versões pode recuperar o seletor e a troca no lugar (`ArmorViewer.swapModel`) do commit `9652250`.

### 4.6.2 Proporções e formas gerais

O alvo combinado com o usuário em 23/12/2026 são as **formas**: silhueta, volumes e proporções o mais perto possível das referências. Uma réplica exata não é esperada, e os detalhes finos ele fará à mão. Por isso as placas novas têm o campo liso. Os ornamentos que já existiam ficaram, menos onde a forma da peça mudou.

As medidas vêm da estátua em tamanho real, corrigidas pela perspectiva da foto. `H` é a altura do alto da cabeça à sola (cerca de 1,94 m no modelo) e `U`, a largura do peitoral (0,184 `H`).

| Medida | Estátua | Onde fica no código |
| --- | --- | --- |
| Ombros, cinto e joelhos | 0,834, 0,63 e 0,325 `H` | `B`, em `sagittarius.model.ts` |
| Ponta a ponta das ombreiras | 0,444 `H` (2,41 `U`) | `_crescent`, em `classic.py` |
| Avental | 0,74 de largura por 0,85 de altura, em `U` | `skirt`, em `torso.py` |
| Guarda da coxa | 0,55 `U` | `_thigh_plates`, em `limbs.py` |
| Panturrilha | 0,31 do trecho joelho–sola | `LEG_SIDE`, `LEG_FRONT` e `LEG_BACK`, em `perneira_hybrid.py` |
| Tornozelo | 0,6 da panturrilha | idem |
| Asa do calcanhar | 0,4 (modelo 3D) a 0,6 (estátua) do trecho joelho–sola | `_heel_wing`, em `perneira_hybrid.py` |
| Salto e sola | Salto de 30 mm até 62 mm atrás da ponta do calcanhar; sola de 8 mm que desce em arco até a planta do pé (85 mm à frente do tornozelo) e sobe 4 mm na ponta (captura do jogo) | `HEEL_H`, `HEEL_FRONT`, `BALL`, `SOLE_T` e `TOE_SPRING`, em `perneira_hybrid.py` |

- **O tronco tem dois tamanhos.** As placas são modeladas no tamanho do centauro. Vestidas, aparecem a 0,84 (`FIT`): sem isso o tronco ficava 20 a 25% largo demais para as pernas. No totem o tronco fica inteiro, e as peças das pernas crescem 1,29 (coxa) e 1,38 (perneira) para manter a mesma proporção ao lado dele.
- **O joelho e a tornozeleira se medem com a perna reta.** As placas da coxa e da canela passam por baixo do escudo: a face de dentro dele segue um arco de 88 mm de raio, com 5 a 7 mm de folga. Mudou `_thigh_plates` ou `_greave_surfaces`, meça a folga de novo nas seis pernas (duas vestidas e quatro do totem).
- **A sola fica em y = 0.** A altura do tornozelo é a da sola (66 mm) vezes a escala vertical da perneira. Com a junta 2 cm acima, a armadura montada flutuava sobre o pedestal.
- **A bota é de armadura, não um sapato.** Até 24/12/2026 o pé era um ovo achatado sobre uma sola chata de 18 mm, 5 mm mais larga que o pé em toda a volta: a entressola de um tênis. Pela captura do jogo (`perneira_costas_jogo.png`), a bota tem salto em bloco, peito do pé em placas, bico afilado e a sola acompanhando o pé. Agora o salto (`_heel_block`) fica sob o calcanhar e é 12% mais estreito e mais curto no chão. A sola de 8 mm (`_sole`) é uma placa só, enrolada numa superfície que segue o arco (`_sole_line`), com a face lisa e fina para o chão, 2,5 mm além do pé. O corpo do pé (`_boot_upper`) se apoia nela, 3 mm para dentro, e o bico ficou mais baixo e mais fino. O apoio no chão continua no salto e na planta do pé, na altura `SOLE`, então a junta do tornozelo e o teste das botas do totem no chão não mudam. As patas dianteiras do totem usam a mesma bota (`boot(wing=False)`, em `frame.py`).

### 4.6.3 Pelo modelo do jogo (24/12/2026)

Em 24/12/2026 o usuário trouxe a pasta `Armaduras_Classicas/`, na raiz do repositório: os modelos 3D das doze armaduras de ouro, cada uma com o seu cavaleiro, extraídos de um jogo de Saint Seiya (Sagitário é `09_Sagitario_Aiolos.glb`, com seis texturas). **A pasta fica fora do git** (`.gitignore`) e serve só de régua: as peças continuam procedurais, nenhuma malha do jogo entra no build. O manifesto em `referencias/sagitario/README.md` registra a fonte.

**Como medir.** O `qa_reference.py` (seção 8.4) prepara o modelo uma vez: põe o esqueleto do jogo nas juntas do portador (`B`), na mesma escala, e salva `tmp/ref/sagitario.blend` com as malhas da armadura (`CLOTH_*`, `modelOPT_00`) e do corpo. No Blender aberto, `qr.load()` traz essas malhas para a cena de trabalho e `qr.diff()` compara as silhuetas: dourado é só nosso, azul é só do jogo, e a função devolve as duas frações por vista. As seções horizontais (largura e profundidade por altura) dão os números das tabelas de forma. Desconfie do braço de cima e do deltoide do jogo: o esqueleto dele foi modelado em T e, baixado até a nossa pose, deforma a região do ombro.

| Peça | O que mudou | Antes → depois (só nosso, só do jogo) |
| --- | --- | --- |
| Elmo | Máscara do jogo (`_mask`, com `MASK` e `mask_surface` em `classic.py`): lança curta, asas laterais em raio e guardas das faces; saíram o diadema e as asas da estátua | frente (0,155; 0,002), lado (0,175; 0,037) no fim |
| Ombreira | Capuz que cobre o alto do peito, com a frente e a traseira tiradas das bordas do jogo e a ponta arredondada (`_crescent`); a calota do deltoide virou uma cúpula sob o capuz, com 5 mm de folga (`_deltoid_dome`) | frente (0,29; 0,648) → (0,059; 0,072) |
| Tronco | Seções medidas por altura (`SEC_Y`, `SEC_A`, `SEC_F`, `SEC_B` em `common.py`): cintura estreita e peito largo, em V; costas mais chatas dos lados (`BACK_FLAT`). Sem placas peitorais, com um assento para a ponta do capuz e o medalhão 7% mais estreito. A gola ficou reta e mais larga, com a subida, o peso da frente e o deslocamento suaves (a quina de `max(0, cos)` fazia 133 autointerseções) | tronco, cinto e saiote: frente (0,033; 0,143), lado (0,115; 0,164) no fim |
| Cinto e saiote | Cinto com raio 0,145 e profundidade 0,80 (`BELT_R_FINE`, `BELT_DEPTH_FINE`); avental, laterais e aba de trás mais curtos (`_shorter`) e mais justos; dobradiças novas em `SKIRT_HINGES` | idem |
| Asas vestidas | Base em `B.wing = (0,088; 1,476; −0,164)`, eixo `[1, 0, −0,08]` e escala 0,85 (`wornL.wing`): a asa fica rente às costas, como uma lâmina só, e não 40 cm para trás | caixa z −0,527…−0,094 → −0,285…−0,127; costas (0,255; 0,116) |
| Dorsal | Placa da espinha em relevo acima da faixa lombar, estreita embaixo e larga entre as escápulas, fechada sob o relevo da gola; os encaixes das asas foram para (±0,105; 0,02), um de cada lado dela. A cintura é redonda: abaixo das escápulas a costa chata some, recua 5 mm e recolhe os cantos (`WAIST_Y`, `WAIST_IN`, `WAIST_PULL` em `common.py`) | — |
| Pernas | Quadril, joelho e tornozelo 3 cm para trás e os joelhos 2,4 cm mais juntos (`B.hip`, `B.knee`, `B.ankle`); perneira 3,5% mais estreita (`wornL.greave`); a asa do calcanhar virou uma lâmina alta, de borda traseira quase vertical e inclinada para fora (`_heel_wing`); a guarda da coxa sobe num bico um pouco para dentro da frente e desce atrás (`_thigh_plates`) | frente (0,211; 0,171) → (0,112; 0,097), lado (0,199; 0,153) → (0,172; 0,083) |

- **Braços ficaram como estavam.** O antebraço do jogo é um pouco mais fundo perto do cotovelo, e a diferença maior está no braço de cima, justamente onde o esqueleto do jogo deforma. Fica para o acabamento à mão.
- **A ponta da lâmina do calcanhar precisa de 30°.** Com 19° o contorno da placa dobrou sobre si (5 pares), e uma ponta arredondada de 1,5 cm fez pior (228 pares). Com a marca de canto (`1`) e cerca de 30° entre as bordas, zero.
- **Pernas mais juntas têm limite.** Com os joelhos em x = 0,090 as perneiras se atravessavam no meio (3728 pares) e as coxas também. O jogo tem as pernas encostadas, mas as nossas placas são mais largas: os joelhos ficaram em 0,100 e o quadril em 0,110. Na segunda rodada, com as perneiras 15% mais finas de frente, os joelhos chegaram a 0,085 com 4 mm entre as pernas.
- **O cinto do jogo apertou a cintura do totem.** No totem o tronco senta 3 cm mais baixo no cinto do que na Montada e inclina 5° para trás. Com o cinto novo, a placa lombar, que foi feita para entrar nele, atravessava a faixa nos cantos das costas (901 pares no leve): a costa chata (`BACK_FLAT`) chegava até a cintura, e o cinto é quase redondo. Agora ela some abaixo das escápulas e os cantos recolhem até 8%, com o recolhimento nulo na costura com o peitoral e na espinha (`sin² 2θ`). Abaixar o cinto e o saiote afundava o saiote na estrutura (1208 pares com 1,5 cm).
- **O capuz pede outro jeito de erguer o braço.** O capuz desce mais pelas costas que a ombreira antiga, e a inclinação afinada para ela (`RAISED.right`, [−20, 20, 0]) enterrava a borda de trás na dorsal: 241 pares no totem, 255 a 405 em todos os momentos do disparo. No totem a ombreira direita agora gira [0, 5, 5] sem subir, e a esquerda inclina 3° e sobe 2 cm, com a calota acompanhando 80% do braço (era 60%). A Montada tem a sua própria afinação (`WORN_RAISED`, seção 4.8.1). As buscas foram feitas ao vivo, girando só a ombreira e mantendo calota e braçadeira onde o braço as põe, e cada candidata foi confirmada pelo `export-poses` e pelo `qa_crossings`.
- **O braço da estrutura começa sob a calota.** O tubo escuro do braço do totem saía do ombro a 20% do caminho até o cotovelo e, com o braço erguido, atravessava o capuz e a cúpula nova (178 e 215 pares). Ele começa agora a 40% (`ARM_FROM`, em `frame.py`), dentro da boca da calota: nenhuma inclinação do capuz resolvia sozinha.
- **O contrato do GLB mudou junto.** `glb_contract.json` guarda as dobradiças novas de `saiote_aba` e `saiote_placas` e os materiais do elmo (sem `pale`); o estágio 3 reprovava o build até a atualização.

#### Segunda rodada: ajuste por silhueta

A primeira rodada mediu peça por peça no Blender aberto. A segunda mede a armadura inteira em segundo plano e deixa a busca para o computador (seção 8.4):

- `qa_silhouette.py` monta a Montada, põe o personagem do jogo nas juntas do portador (`qa_reference.JOINTS`) e dá, por grupo e por vista, a IoU (a área que os dois cobrem sobre a área que algum cobre). Os grupos ficam em `tools/blender/sagittarius/silhouette.json`.
- `qa_fit.py` move um grupo como o site o colocaria (o mesmo `aimPose` e `P` do `sagittarius.model.ts`) e procura juntas e escalas que dão a maior IoU média. É busca por coordenadas com movimentos combinados (por exemplo, afinar a perneira e trazê-la para dentro juntas) e limites; nas pernas, `--gap` impede que as duas se encostem no meio. A resposta é um ponto de partida: vai para o modelo e passa pelo `qa_crossings.py` em todas as formas.

| Grupo | O que mudou | IoU antes → depois |
| --- | --- | --- |
| Pernas | Quadril (0,095; 1,091; 0), joelho (0,085; 0,624; −0,019), tornozelo (0,0825; 0,0845; −0,024); coxa [0,92; 1,08; 1,10] e perneira [0,95; 1,28; 1,12] (`wornL`) | frente 0,688 → 0,799, lado 0,743 → 0,780 |
| Quadril | Cinto e saiote 6% mais estreitos e 1% mais baixos e rasos (`wornHips`) | tronco: frente 0,824 → 0,829 |
| Antebraço | Bracelete 10% mais fundo da frente para trás e luva 8% maior (`BRACER_DEPTH`, `GLOVE_SCALE` em `limbs.py`), em todas as formas | lado 0,519 → 0,558 |
| Asas vestidas | Encaixes em (±0,075; 0,02) na dorsal e a base das asas em `B.wing = (0,063; 1,476; −0,17)` | frente 0,600 → 0,647 |
| Armadura inteira | — | frente 0,675 → 0,735 |

- **A busca por coordenadas emperra nas pernas.** Com o limite de folga entre as pernas, mexer uma coordenada por vez nunca aproximava: trazer a perna para dentro encostava uma na outra, e afinar sozinha perdia a parte de dentro que o jogo cobre. O movimento combinado (afinar e trazer para dentro, com a borda de dentro parada) e um ponto de partida manual resolveram.
- **Sem limite, a busca cruza as pernas.** Sem `--gap` a frente ia a 0,865, com as perneiras 3 cm uma dentro da outra: as pernas do jogo se encostam, e as nossas placas são peças rígidas.
- **A pose do braço não se mede contra o jogo.** O ombro do esqueleto do jogo fica 8 cm abaixo do nosso e o braço de cima é 8 cm mais curto. Como o personagem segue a direção dos nossos ossos, o cotovelo dele sempre cai noutro lugar, e a busca chegava a 0,815 só trazendo o braço para dentro, o que é perseguir a diferença de esqueleto. Do braço ficaram só as escalas das peças.
- **O que voltou atrás.** Tronco 5% mais alto (0,78 → 0,81 no grupo) enterrava a dorsal nas ombreiras e as asas nos encaixes. Uma faixa do bíceps mais longa, para o braço de cima parecer a manga do jogo, batia no bracelete com o cotovelo dobrado (totem e seguimento) e no peitoral no meio da subida: é preciso refazer a afinação das placas do ombro antes. Luva 12% maior encostava no punho do bracelete; 8% não. Com as asas mais perto da espinha, a costa curva deixava o encaixe mais saliente, e as asas recuaram 6 mm.

### 4.7 As peças na forma Objeto

O tronco do arqueiro usa as mesmas peças da Montada: elmo, peitoral, dorsal, cinturão, saiote, ombreiras, braceletes e manoplas. Os coxais armam as patas dianteiras e as perneiras, as traseiras. `frame.py` completa cada perna com as mesmas formas (`limbs._thigh_plates`, `limbs.knee`, `plain_greave`, `boot`, `anklet`), então as quatro pernas leem iguais, como no modelo 3D de referência. Até `ad7bfd8`, a dorsal virava sela, o cinturão virava cilha e as patas tinham cascos.

Uma peça dobra onde o corpo dobra. As partes que cedem são filhos com origem na junta, e `JOINTS` (em `sagittarius.model.ts`) diz para onde cada uma vai na forma Objeto, pelo canal `totem` (caixa e Montada 0, Objeto 1). `jointDelta` (em `detailed.ts`) aplica a pose do canal pesada pelo valor dele, e `export-poses.mjs` exporta o resultado de cada forma para o Blender. Na Montada as calotas e braçadeiras só se movem no disparo: o roteiro as põe quadro a quadro onde o braço do momento pede (`joints` de `BuiltPiece`, seção 4.8.1).

| Nó | Canal | O que faz |
| --- | --- | --- |
| `ombreira_calota` | `totem` (e o disparo da Montada) | Acompanha parte do giro do braço erguido (80% no esquerdo, 90% no direito) |
| `ombreira_lames` | `totem` (e o disparo da Montada) | Acompanha o braço inteiro |
| `saiote_aba` | `totem` | Deita sobre o dorso do cavalo (82°) |
| `saiote_placas` | `totem` | Abre sobre a coxa erguida (48°: com 36° a placa nova tocava o coxal direito) |
| `coxal_joelho` | `totem` | É só o escudo do joelho; o núcleo escuro e os pinos (`limbs.hinge`) ficam no `coxal`. Gira metade da dobra, como a rótula de uma armadura de verdade, e recolhe contra a dobradiça até 22 mm (`kneeTuck`, no `stance.json`, vezes o seno da dobra). Sem recolher, o escudo flutuava na frente do joelho erguido: a folga que ele precisa com a perna reta sobra quando ela dobra |
| `perneira_sapata` | `totem` | Fica nivelada no chão, com a perneira inclinada |
| `perneira_tornozeleira` | `totem` | Gira metade do que a bota gira |
| `dorsal_encaixes` | `totem` | Some (`totem > 0,5`): as asas do totem têm raiz própria |

- Depois de qualquer mudança na estrutura, renderize a forma Objeto de vários ângulos e confira cada peça.
- Detalhes que só fazem sentido numa forma ficam num nó filho e são escondidos pelo canal.

### 4.8 Pose do totem

O totem de Sagitário é um centauro arqueiro: três patas no chão e a dianteira direita erguida, o peito para a frente e o tiro cruzando o flanco esquerdo. A pose segue o modelo 3D de referência (`geral_lado_modelo3d.png`, `geral_frente_modelo3d.png` e `geral_costas_modelo3d.png`): barril curto, pernas grossas, perneiras traseiras na diagonal, botas no chão, bota da pata erguida apontando para baixo. As medidas tiradas da imagem de lado (0,004375 m por pixel) são o ponto de partida; o `stance_check.py` garante que ela fica em pé e atira.

**Uma fonte só.** `src/app/cloths/sagittarius/model/stance.json` guarda cintura, giro, inclinação, mira, asas e as juntas das quatro patas. O site importa o arquivo e `frame.py` o lê. A estrutura é modelada já na pose: mudou o JSON, reconstrua o GLB. Por dentro, o cavalo olha para `+x`; `facing` gira o totem inteiro no fim, para mostrar o peito e o arco à câmera padrão.

| Critério (`stance_check.py`) | Medido | Limite |
| --- | ---: | --- |
| Altura das três solas no chão | 0 a 2 mm | até 6 mm |
| Centro de massa em relação ao apoio das patas | 11 cm dentro | 3 cm dentro ou mais |
| Antebraço da corda contra a flecha | 15,6° | até 25° |
| Cotovelo da corda acima da flecha | 2,5 cm | -1 a 10 cm |
| Flexão do braço do arco | 21,7° | 5 a 25° |
| Linha dos ombros contra a flecha | 4,1° | até 20° |
| Giro da cintura | 0° no quadril e 8° no peito | até 35° em cada |
| Pernas traseiras | joelho 8 e 12 cm à frente do quadril, pé 35 e 33 cm atrás do joelho | 2 a 30 cm e 20 a 50 cm |
| Juntas do arqueiro no Blender e no site | iguais | até 1 mm |
| Pares de peças que não podem se cruzar | 36 pares, nenhum cruzamento | 0 |

```bash
node tools/qa/export-poses.mjs tmp/poses.json
blender -b --factory-startup --python-exit-code 1 -P tools/blender/stance_check.py -- public/models/sagittarius-classic-lite.glb tmp/poses.json
# --rebuild estrutura --detail 2.8 mede o código atual, antes do build completo (cerca de 20 s)
```

- **A mudança de uma pose passa pelo `stance_check` antes da imagem.** Uma captura pode parecer plausível com mais de mil pares de faces cruzados.
- As asas pendem das costas do arqueiro como na Montada, abertas para trás (`wingSweep`) e a 0,78 do tamanho (`wingScale`), com as pontas acima das pernas.
- Os braços são resolvidos por alcance de dois ossos (`elbowFor`, braço 0,31 m e antebraço 0,26 m). A mão do arco fecha na empunhadura, a flecha apoia sobre ela (`arrowRest`) e a mão da corda ancora sob o maxilar.
- A distância da corda (`BOW.draw`, escala 1,15 do arco) tem de caber no braço do arco, e o arco do site (`BOW`) tem de bater com `draw` e `arrowRest` da postura. Os testes de `sagittarius.model.spec.ts` conferem isso, as pernas e as solas sem o Blender.
- A coxa erguida sai de baixo do saiote em curva (`_muscle`). Reta, atravessava o avental.
- A linha do ventre (`tuck`, em `frame.py`) é mais funda no peito e sobe para o flanco.

### 4.8.1 O disparo da Montada

A Montada fica em repouso: braços caídos, o arco na mão esquerda junto ao quadril, a flecha na direita, elmo para a frente (`wornL`, `wornBow`, `wornArrow` em `sagittarius.model.ts`). Só o botão **Disparar a flecha** a põe em posição de tiro e a traz de volta (seção 7.2). Entre 23/12 (`d53e627`) e esta versão ela ficava sempre com o arco tensionado; o usuário preferiu a pose de repouso, com o corpo todo se movendo para atirar.

A posição de tiro é a do totem: de lado para o alvo, peito para a frente, ombros na linha da flecha, flecha para a esquerda da armadura (`+x`) com a mesma elevação (`aimPitch`), elmo virado para o alvo pelo mesmo `headYaw`, cotovelo do arco para trás e para baixo. Desde 24/12/2026 o corpo inteiro acompanha, pelo esqueleto da seção 4.8.2. As duas formas saem da mesma função, `fullDraw`: cabeça, ombros, direção do peito e do tiro entram, e saem arco, flecha, os dois braços e o elmo. O totem continua lendo `stance.json`, que `frame.py` também lê; a Montada usa as juntas `B` do corpo invisível (`WORN_ARCHER`).

`wornArms(detailed)` diz onde ficam elmo, ombreiras, braceletes, manoplas, arco e flecha, e as calotas e braçadeiras das ombreiras, em cada momento, no referencial do peito em repouso; `wornShot(detailed)` leva tudo isso pelo esqueleto (seção 4.8.2) e devolve a função `stance(ready, pull, reach)` do `ShotModel`:

- **`ready`** vai do repouso (0) à flecha encaixada (1): o arco sobe no punho esquerdo, a mão direita leva a flecha do quadril à corda e o elmo vira para o alvo. Cada braço gira no ombro e no cotovelo, com os ossos do tamanho certo, passando por uma direção intermediária à frente do corpo (`armBetween`, `arcDir`), para a mão não atravessar o peito. Resolver o cotovelo pelo pulso interpolado não serve: com o braço quase reto do repouso, o cotovelo pulava 7 cm no começo do movimento.
- **`reach`** é o braço do arco, de recolhido a estendido. A flecha é encaixada com o arco perto do peito, mais baixo e um pouco à frente (`NOCKING`: 0,45 m para trás na linha do tiro, 0,25 m abaixo e 0,12 m à frente). Com o braço já esticado, a mão da corda precisaria cruzar o corpo inteiro até a corda frouxa: chegava a `x` = +0,37 m, na altura do rosto. O braço empurra o arco até a mira enquanto a outra mão puxa, como fazem os arqueiros.
- **`pull`** é a mão da corda ao longo da flecha: 0 na corda frouxa, 1 na puxada completa, acima de 1 no follow-through. A flecha vai junto com a mão, e a corda (`draw`) acompanha a puxada.
- **Ombreiras:** a calota e a braçadeira acompanham o braço do momento (`shoulderJoints`). O giro extra que afasta as placas dos vizinhos, e a inclinação da ombreira, foram afinados para a puxada completa (`WORN_RAISED`, separado do `RAISED` do totem). Eles crescem com o quanto o braço já chegou à direção de tiro e ficam completos no último quinto do caminho; com `ease`, o giro de uma placa espera mais (`w ** ease`). O afastamento ao longo do braço (`out`) vem assim que o braço sai do repouso (40°), mais 3 cm enquanto ele passa (`PASSING`).
- **O arco tem o tamanho da puxada de quem o segura.** Com a escala 1,15 do totem, o pulso do arco ficava a 0,623 m do ombro, além dos 0,57 m do braço: o peito da Montada é mais estreito que o do centauro. A puxada de uma pessoa é cerca de um 2,5 avos da envergadura; a da Montada (envergadura de ~1,87 m) dá 0,75 m, e o arco dela fica em `WORN_BOW_SCALE` 1,06. Os valores vizinhos mostram a margem: 1,05 dobra o braço do arco 27°, 1,07 o deixa quase travado (9°). Em repouso o arco volta ao tamanho 1 e cresce enquanto sobe.
- **A ombreira do braço da corda sobe e rola, sem inclinar.** Com o capuz, a inclinação do totem enterrava a borda de trás na dorsal em todos os momentos. Na Montada ela gira [0, 10, 20] e sobe 2 cm. A calota fica mais afastada (`out` 0,035 em vez de 0,01: com o peito estreito, ela raspava o peitoral sob o braço) e não rola (`roll` 0). A braçadeira rola −100°, mas só no fim (`ease` 2), quando o cotovelo chega perto do bracelete: com o giro linear ela tocava o peitoral no começo do movimento ou o bracelete no fim. O `qa_crossings` passa nos sete momentos.

Os testes conferem:
- a posição de tiro com as mesmas regras do totem (`expectFullDraw`), nos braços de `wornArms`;
- que `stance(0, 0, 0)` é exatamente a pose de repouso, com as placas no lugar;
- que `stance(1, 1, 1)` é a de tiro;
- que, ao longo de 240 passos, os braços ficam inteiros e ao alcance e nenhuma peça salta entre dois passos;
- que a flecha fica na corda em qualquer puxada;
- que o corpo leva os braços como um bloco, que as pernas mantêm o comprimento dos ossos, que o pé direito não sai do lugar e que o esquerdo dá o passo inteiro.

O teste de espelhamento volta a cobrir todas as peças, porque o repouso é simétrico.

| Medida (posição de tiro) | Valor |
| --- | ---: |
| Flexão do braço do arco | 20,1° (o totem tem 21,7°) |
| Pulso do arco até o ombro | 0,561 m de 0,57 m |
| Puxada (corda até a empunhadura) | 0,753 m |

**Cruzamentos.** `export-poses.mjs` exporta, além das formas, sete momentos do disparo como formas `disparo-*` (`SHOT_FRAMES`: subida, meio, encaixe, puxada, tensa, seguimento e descida), e `qa_crossings.py --form disparo-tensa` monta cada um. Contatos esperados: manopla esquerda com o arco e a flecha, manopla direita com a flecha e a corda, arco com flecha e corda, bracelete direito com a flecha que ele carrega (como no repouso) e as asas nos encaixes da dorsal. O repouso e a puxada completa não têm outros. Nos momentos de passagem (meio, encaixe, puxada e descida), a borda interna da calota ainda toca o peitoral ou a dorsal (200 a 770 triângulos), sempre por baixo da casca da ombreira. As capturas de perto, de frente, de cima e por trás no Blender não mostram nada atravessando, e o contato dura frações de segundo. Rolar as placas pelo quanto o braço saiu do repouso, em vez do quanto chegou à mira, piorou.

### 4.8.2 O esqueleto das animações (`three/rig.ts`)

A Montada é uma armadura vazia sobre um corpo invisível, e desde 24/12/2026 esse corpo tem esqueleto. Ele segue a cadeia dos esqueletos dos modelos do jogo (`Waist`, `Stomach`, `Chest`, `Neck`, `Head`; `Leg1`, `Leg2`, `Foot`), mas nas juntas do nosso portador: os modelos do jogo não trazem animações, só o esqueleto, e nada dele entra no site. Em Sagitário (`RIG`):

| Osso | Pivô | Leva |
| --- | --- | --- |
| Quadril | entre as juntas do quadril, (0; 1,091; −0,01) | cinto, saiote e a coluna |
| Coluna | lombar, (0; 1,2; −0,03), a altura do `Stomach` do jogo | peitoral, dorsal, asas, ombreiras, braços, arco e flecha |
| Pescoço | alto do pescoço, (0; 1,66; −0,01) | elmo |
| Pernas | quadril → joelho → tornozelo, com os pés plantados | coxal e perneira |

Uma peça anda com o osso dela: o movimento do osso desde o repouso (um movimento rígido no mundo, `carry`) é aplicado à pose de repouso da peça. Em repouso nenhum osso se move e todas as peças ficam exatamente onde estavam. As pernas não giram: saem do quadril e chegam ao tornozelo que se mandou, com o joelho por alcance de dois ossos (`twoBone`). A bota fica nivelada sob a perneira inclinada (`ankleJoints`) e a joelheira acompanha metade da dobra (`kneeJoint`), as duas descontando o que já tinham em repouso.

O disparo (`shotBody`, `SHOT_BODY`), por cima dos braços:

- **Ao pegar o arco** (`ready`), o pé esquerdo dá um passo de 11 cm em direção ao alvo, o peso vai 3,5 cm para o meio dos pés, o quadril desce 4 mm e abre 5° para o alvo, e a coluna desfaz esse giro para o peito continuar de frente.
- **Na puxada** (`pull`), os ombros giram mais 2,5° para o lado da corda. A flecha voa na linha em que está na puxada completa (`wornShotModel`), com o giro do corpo incluído.
- **Depois do disparo** (`pull` além de 1,03), a coluna recua 1,5° do arco e as asas abrem em volta da raiz ([0; 10; 12]°), fechando de novo enquanto o arco desce. O pescoço desfaz os giros da coluna, e o elmo continua apontado pelo giro dele mesmo (`helmetQ`).
- O quadro do disparo pode trazer canais (`ShotFrame.channels`): o visualizador os aplica antes de pôr as peças, e o `export-poses` os passa aos momentos `disparo-*`. O leque das penas (`fan`) ficou em 0: com 0,22, a ponta da pena de fora virava para a luz no auge do cosmo e acendia uma bola no bloom.

- **Joelho quase reto dobra muito.** Com a perna quase esticada, encurtar 1 cm dobra o joelho cerca de 7 cm para fora da linha. Na primeira versão o quadril descia 1,2 cm e o lado da dobra vinha do pequeno desvio do joelho em repouso, que aponta para dentro: os joelhos se cruzavam no meio (até 2700 pares nos momentos do disparo). Agora o quadril desce 4 mm e o joelho é empurrado 10 cm para a frente antes de os comprimentos decidirem a dobra; `qa_crossings` limpo nos sete momentos.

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

Registro da lapidação de `31f1f1c` a `a62ddc6`. As formas mudaram depois, em 23/12/2026: para a ombreira, o saiote, a dorsal, o coxal, a perneira e a asa valem as seções 4.6 e 4.6.2, e as medidas da subseção "Revisão das formas", mais abaixo.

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

#### Estrutura, arco, flecha e caixa (`ad7bfd8`)

As quatro peças que faltavam. Com elas, a tabela de exceções da auditoria (seção 8.3) ficou vazia. Nenhuma imagem de referência foi usada nesta etapa: as formas novas (guarda da coxa, joelheira traseira, volutas e constelação da porta) são ornamento original. As contagens são de `qa_closeup.py` no modo de close-up, antes e depois das correções na peça.

| Peça | Autointerseções | Área coplanar em mm² | Ajuste principal |
| --- | ---: | ---: | --- |
| Arco | 0 → 0 | 0 → 0 | Já saía limpo. Só ligou o modo; a malha não mudou. |
| Flecha | 88 → 35 | 565,1 → 0 | As duas metades da lâmina terminam no plano médio em vez de se sobreporem, e o friso das penas fica mais recuado que a ponta. |
| Caixa | 6.404 → 0 | cerca de 105.700 → 19,0 | Filetes e molduras com canto arredondado (`turned`), painéis encaixados na base e nas laterais, relevo recomposto dentro da moldura, volutas em linha contínua, sulcos do relevo com fileiras-guia, coxas do centauro como placas próprias e a constelação de Sagitário no canto vazio. Rebites e argolas redondos em vez de octogonais, e chapas com fileiras de contato para a oclusão (seção 6). |
| Estrutura | não medida → 41 | cerca de 27.700 → 113,2 | Modelada na nova pose, com lâminas fechadas na cintura e no ventre, guarda da coxa em chama, joelheira canelada nas patas traseiras, garupa cheia e ventre com linha de cavalo. |

Arestas abertas, não-manifold e trocadas estão em **zero** nas quatro, nos três níveis de detalhe. Antes, no modo padrão, a estrutura tinha 1.004 abertas e 1.103 não-manifold, e a caixa, 145 e 274. O que resta de autointerseção são de 12 a 35 pares por friso, dentro do próprio metal, nos vértices das chamas e das penas. A estrutura inteira leva mais de um minuto e meio no script, então os números finais dela somam treze grupos medidos em paralelo (`_barding`, `_waist`, `_flank`, `_haunch`, `_stifle_cop`...), com uma perna de cada par. As pernas e a garupa descritas aqui já foram trocadas (seções 4.7 e 4.8).

#### Revisão das formas (23/12/2026)

As peças que mudaram de forma e as cinco partes novas da estrutura (as duas canelas, a coxa, a gola e a cintura) passaram pelo `qa_closeup.py` no modo de close-up, com as capturas no estúdio e na zebra. Aberturas, arestas não-manifold ou trocadas, componentes invertidos e triângulos degenerados: **zero** em todas. Sobram autointerseções minúsculas nos cantos vivos, dentro do metal (elmo 216 pares, núcleo escuro do braço 109, peitoral 86, saiote 45, dorsal 22), e nenhuma face coincidente à vista na armadura vestida.

Três lições desta revisão:
- **`fine_edge` onde a borda da placa fica à mostra.** Numa placa em relevo sem friso por cima, o reflexo ao longo da borda sai em dentes (faixa da ombreira, asa do elmo, crista e fivela do cinto). `fine_edge=True` resolve, desde que os cantos do contorno sejam arredondados: num canto vivo ele faz bolhas, e o chanfro sai lascado. Passe o contorno por `turned` com raio maior que 4/3 do chanfro (fivela e tachas do cinto).
- **O arquivo exportado tem um passo de até 0,02 mm.** Pontos mais próximos que isso podem cair no mesmo lugar, e o build passa ou reprova por sorte. `_ribbon_fine` une os pontos a menos de 0,05 mm (`CROWD`) no lado de dentro dos cantos e começa as pontas afinadas na primeira seção que o arquivo distingue.
- **Meça as peças montadas, não só cada uma.** As interseções entre peças apareceram nas poses: a coxa erguida contra o saiote, a joelheira contra a guarda, a calota contra o braço. O `stance_check.py` cobre os pares críticos do totem.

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
- **Asas em arco (`_statue_wing_arm` e `blade`, em `wings.py`; posições em `wing.json`):**
  - **Lâmina de forma simples:** duas faces planas de cada lado de uma espinha, bordas paralelas e ponta cortada em diagonal. Cada pena gira 15° em torno da própria espinha (`tilt`), e assim uma fileira se sobrepõe como telhas sem se atravessar.
  - **Raiz escondida no braço:** a origem de cada pena fica sobre a linha do braço, a raiz é cortada na inclinação dele (`slant`) e as coberturas entram no metal (`tuck`). Raízes apoiadas na face externa aparecem como degraus quadrados de perto.
  - **A ordem das fileiras vale até a raiz:** de trás para a frente, cobertura, secundária e primária. Quando só a cobertura entrava no braço, ela mergulhava por baixo da secundária, que aparecia como uma aba reta entre a cobertura e o braço. Por isso a secundária também entra (`tuck` de 20 mm; a cobertura de trás, 30 mm). Confira de trás e de cima, nas duas formas, porque no totem as penas giram mais.
  - **Uma tabela de posições:** `wing.json` guarda, por pena, a raiz, o comprimento, a largura, a curva e o ângulo em cada forma. O Blender e o site leem o mesmo arquivo; para redesenhar a silhueta, mexa ali.
- **Partes que dobram dentro de uma peça (`JOINTS`):** braçadeira, calota, joelheira, tornozeleira e placas do saiote vivem como nós filhos, com origem na junta. Uma tabela só (peça, canal, nó, posição e giro) as anima pelo canal `totem`, sem criar peça nova nem código por peça (`jointed`, em `detailed.ts`); o disparo da Montada põe as das ombreiras direto (`joints`). `export-poses.mjs` exporta o resultado para o Blender, inclusive os momentos do disparo.

### 4.11 Arquitetura híbrida (nativo + Geometry Nodes)

O `armorkit` combina três camadas complementares — escolha a camada que resolve melhor cada geometria sem aumentar polígonos à toa nem aplicar modificadores de forma cega (estudo completo, benchmark Draco e provas de conceito em [`docs/experimento-pipeline-hibrido.md`](experimento-pipeline-hibrido.md)):

- **NumPy em espaço de folha (`armorkit/kit.py`):** continua sendo a escolha principal para placas com entalhes usinados (`chased_plate` com fileiras-guia), superfícies analíticas `Surface`, lathes com micro-chanfros e penas primárias com sulcos duplos ajustadas à quantização Draco.
- **Recursos nativos do Blender (`armorkit/native.py`):** use para cascas abertas com `SOLIDIFY` + `BEVEL` seletivo (`clamp_overlap=True`), painéis sobrepostos conformados com `SHRINKWRAP`, curvas Bézier 3D (`surface_bezier_curve`) com perfis `dome`/`leaf` e transporte paralelo `MINIMUM` (eliminando dobras e autointerseções de polilinhas), reparos cirúrgicos em BMesh e booleanas pontuais. Objetos auxiliares (perfis, guias, cortadores) usam `native.mark_helper()` para não vazarem no GLB.
- **Geometry Nodes (`armorkit/geonodes.py`):** 6 grupos paramétricos reutilizáveis (`ArmorGN_Rivets`, `ArmorGN_OrnamentalTrim`, `ArmorGN_Arabesque`, `ArmorGN_DistributeOnCurve`, `ArmorGN_MetalFeather`, `ArmorGN_SegmentedPlates`) ideais para rebites, ornamentos seriados sobre curvas, placas segmentadas em telha e frisos sobre malhas arbitrárias. Todos realizam instâncias (`RealizeInstances`), aplicam material e smooth shading, e passam integralmente pelo bake Cycles (`COLOR_0`) e exportação Draco GLB.

### 4.12 Virgem, pelo modelo do jogo (24/12/2026)

A segunda armadura segue o caminho que Sagitário abriu na seção 4.6.3, só que desde o começo: **as formas vêm do modelo do jogo, e a geometria é toda nossa.** `Armaduras_Classicas/06_Virgem_Shaka.glb` (fora do git) mostra Shaka vestido, sem o elmo. O manifesto fica em `referencias/virgem/README.md`. Limpar e publicar as malhas do jogo seria redistribuir o modelo dele: em vez disso, medimos as formas e as reconstruímos com o kit.

**Medir.** O `qa_reference.py bake` põe o personagem do jogo na nossa postura (escala 1,0086, sola em −0,111) e grava as juntas posadas em `tmp/ref/virgem.joints.json`. O `virgo/measure.py` lança raios de fora para dentro em volta de cada superfície. Um acerto só conta se a face olha de volta para o raio; as costas de uma face marcam abertura. Daí saem:

- **Os raios.** Suavizados por uma gaussiana normalizada (8° em volta, 1,5 cm ao longo) e guardados numa grade de 7,5° × 1,5 cm.
- **Os contornos.** Saem da cobertura fina (3,75° × 7,5 mm), borrada e traçada em 0,5 por *marching squares*, reamostrada a cada 6 mm e relaxada.

O resultado fica em `virgo/shapes.json` (cerca de 135 KiB), com as juntas medidas.

| Superfície | Malhas do jogo | Forma |
| --- | --- | --- |
| tronco | `CLOTH_body` | cilindro em volta do eixo do peito, simétrico; peitoral de −88° a 88°, dorsal de 92° a 268° |
| ombreira, calota | `CLOTH_pad`, `CLOTH_shoulders2` | cilindro em volta do eixo x, na altura do ombro: a asa sobe até a ponta e desce num V pelo peito e pelas costas |
| saiote (frente, lado, trás), cinto | `CLOTH_west_F/S/B`, mais `CLOTH_body` no cinto | cilindros na cintura; quatro abas |
| braçal, bracelete, manopla, coxal, perneira | `CLOTH_arms`, `CLOTH_globe`, `CLOTH_legs` | cilindros ao longo de cada osso (`aimPose`), só as faces do lado esquerdo; `fill` fecha cada linha entre a primeira e a última coluna coberta |
| bota | `CLOTH_legs` | do calcanhar ao bico, com a frente para cima |
| cabeça | `FACE_normal`, `PARTS_hair` | esfera com os polos nas orelhas, para assentar o elmo |

**Construir.** As placas (`virgo/pieces.py`) são recortadas do contorno medido e curvadas sobre a superfície medida com a face interna `t` abaixo dela, para a face externa ficar onde a do jogo está. A luva e a bota são *lofts* fechados das seções. O elmo é desenhado:

- uma calota fechada sobre a cabeça medida;
- dois chifres em crescente que sobem da testa (`spline3`, uma Catmull-Rom 3D, porque `kit.spline` é 2D);
- guardas laterais longas até os ombros.

Cada peça nasce no próprio referencial (`surfaces.FRAMES`) e o site a posiciona com as mesmas juntas (`body.json`). O tronco parte da junta do peito, cinto e saiote da cintura, o elmo do meio da cabeça, e cada guarda dos membros da junta de cima, com −y ao longo do osso.

**A forma Objeto.** Vem da miniatura Gold Cloth Object (Tamashii, 2024): a donzela ajoelhada, com as mãos juntas em prece diante do rosto e a cabeça curvada e inclinada para a direita. O `virgo/body.py` escreve as juntas das duas formas com os mesmos ossos:

- coxas 8° para trás e canelas deitadas no chão;
- cabeça 12° para a frente e 5° para o lado, girando no alto do pescoço;
- cotovelos baixos e um pouco abertos, para os antebraços subirem à frente das ombreiras;
- punhos meio alinhados com os antebraços.

A bota gira no tornozelo pelo canal `totem` (`perneira_sapata`, sola para cima). A estrutura (`virgo/frame.py`) é modelada já nas coordenadas da forma Objeto e tem três partes:

- o rosto sob o elmo;
- duas asas em leque pregueado, de dez lâminas, que saem da lombar e sobem até a altura do elmo;
- um núcleo escuro que preenche os vãos entre as peças.

**O que a montagem ensinou.**

- **As pernas do jogo se encostam.** Os joelhos ficam a 5,9 cm do meio, e as nossas perneiras, coxais e botas, peças rígidas com espessura, se atravessavam (978 pares só nas perneiras). Cada perna abre 2,5° no quadril (`SPREAD`), nas duas formas.
- **O tampo de baixo do leve é grosso.** O `slab` deixa a face interna com uma grade de até 4,8 cm no modelo leve, e entre os pontos a corda afunda alguns milímetros numa superfície curva. Por isso o cinto fica 10 mm acima da medida e as abas do saiote encolhem até 6 mm por dentro dele (`under_belt`: as duas superfícies têm o mesmo eixo). A ombreira e a calota têm 6 mm de folga sobre o tronco medido, contados ao longo da normal dele (`surface(..., clear=)`): no alto do ombro o tronco foge do eixo, e a mesma distância no raio dá menos de 1 mm.
- **Juntas.** O braçal termina 3 cm acima do cotovelo e 2 cm abaixo do ombro, o bracelete começa 1,2 cm abaixo do cotovelo, a luva começa 6 mm abaixo do punho e o coxal termina onde começa a joelheira. Cada um foi conferido pelo `qa_crossings.py`.
- **A prece tem contatos naturais.** Das poses testadas com o `qa_crossings.py`, a que lê como prece (mãos juntas e de pé diante do queixo) tem estes contatos esperados na forma Objeto:
  - a dobra do cotovelo (braçal com bracelete);
  - a borda da ombreira sobre o braçal erguido;
  - o punho (bracelete com luva);
  - a dobra do joelho ajoelhado (perneira com coxal);
  - o núcleo escuro encostando por dentro.

  Uma pose com menos contatos deixava os antebraços na horizontal e as mãos apontando para a frente, e não parecia prece.
- **Na Montada sobram oito contatos pequenos.** São a borda da ombreira e a da calota contra a gola e o ombro do tronco, onde o jogo também as encosta.
- **Tesselado de close-up na armadura inteira.** No modelo completo (`DETAIL` 0,5), os contornos medidos deixavam buracos e arestas não-manifold no `slab`. Havia lascas nos dentes do contorno, chanfros que se cruzavam nas quinas e pontos da grade em cima dos lados retos dos membros. O `build_virgo.py` constrói todas as peças dentro de `kit.premium()`, e as placas usam `edge_gap` de 1,6 mm.

| Nível | Triângulos | GLB |
| --- | ---: | ---: |
| LOD0 (completo) | 345 mil | 0,82 MB |
| LOD1 (médio) | 132 mil | 0,46 MB |
| LOD2 (leve) | 72 mil | 0,30 MB |

**No site.** O carregador de GLB que era de Sagitário virou genérico (`three/glb-library.ts`: `GlbLibrary`, `sided`, `jointed`, `jointDelta`, `wantsLite`). A caixa de Pandora agora é descrita nos textos de cada armadura (`ClothInfo.box`), e a URL `?armadura=virgem` abre a Virgem. O `viewer-shots.mjs` tem cenas `virgem-*` (`cloth: 'virgem'`), e o `virgo.model.spec.ts` confere:

- as juntas medidas;
- os ossos iguais nas duas formas;
- a pose ajoelhada;
- o espelho das peças direitas.

**Para refazer:**

```
blender -b --factory-startup -P tools/blender/qa_reference.py -- bake Armaduras_Classicas/06_Virgem_Shaka.glb tmp/ref/virgem.blend
blender -b --factory-startup -P tools/blender/virgo/measure.py -- tmp/ref/virgem.blend tools/blender/virgo/shapes.json
python tools/blender/virgo/body.py
blender -b --factory-startup -P tools/blender/build_virgo.py -- --out public/models/virgo-classic.glb \
    --medium public/models/virgo-classic-medium.glb --lite public/models/virgo-classic-lite.glb
node tools/qa/export-poses-virgo.mjs
blender -b --factory-startup -P tools/blender/qa_crossings.py -- --form worn --poses tmp/poses-virgo.json \
    --build build_virgo --glb public/models/virgo-classic-lite.glb
```

Quando uma peça ou um nó mudar de propósito, passe `--write-contract` uma vez para regravar `virgo/glb_contract.json`.

## 5. Materiais e acabamentos

- Os acabamentos ficam em `src/app/three/materials.ts` (`PBR` e `TOON`), por slot.
- O Ouro Clássico usa rugosidade 0,16–0,21 e um pouco de verniz (clearcoat). O polido reflete mais o estúdio; rugosidade abaixo de 0,1 deixa tudo preto.
- `inner` precisa ser bem escuro (`#4a3217` no clássico). Quando os reflexos ficaram quentes, um `inner` mais claro voltou a parecer "corpo".
- O shader (`shadeMetal`) aplica a oclusão e uma variação leve de polimento e tom, por ruído 3D no espaço do objeto (só nos materiais físicos).

## 6. Oclusão assada (`armorkit/bake.py`)

- O Cycles (GPU quando houver) assa dois AO por vértice: próximo (0,010 m), para sulcos e frestas, e distante (0,11 m), para o interior das cascas. A convexidade das arestas é calculada à parte.
- `COLOR_0`: R = AO próximo, G = AO distante, B = convexidade.
- Cada grupo é assado sozinho, porque as peças são construídas sobrepostas na origem. Filhos articulados (penas, tampa, porta, lâminas) são assados isolados, porque se movem no site. `TOGETHER` lista as montagens assadas juntas, cujas partes continuam encostadas mesmo quando giram um pouco (`estrutura`, `perneira`, `coxal`, `saiote`).
- Os valores são quantizados em 64 níveis. O exportador grava as cores como inteiros de 16 bits que o Draco não quantiza; sem isso o GLB passava de 11 MB.
- O AO por vértice só tem a resolução da malha. A faixa de contato que um relevo projeta na placa é mais estreita que o espaçamento dos vértices (cerca de 1 mm), e o GPU a desenhava como dentes que seguem a triangulação, em volta de cada voluta e na borda do medalhão. `wash` trata isso nos dois canais. Primeiro `fill_pits` levanta cada vértice até o segundo mais escuro dos vizinhos na mesma face, o que apaga manchas de um vértice só; depois `soften` faz três passes de média. A faixa vira uma lavagem suave. Os dois canais só fazem média entre vértices da mesma face (dobra menor que 10°): no distante, para o escuro do interior de uma casca não vazar para a borda iluminada; no próximo, para o fundo escuro de um sulco gravado ficar dentro dele. Com a média atravessando as paredes do sulco, o escuro se espalhava pelo campo ao lado até onde a grade alcançava, e os sulcos do arco saíam com uma fileira de dentes de cada lado. No peitoral e na ombreira a troca não muda nada visível. A sombra de contato fina vem do GTAO. Vértices enterrados sob outra fundição (`fill_buried`) herdam o AO dos vizinhos visíveis.
- Suavizar não basta numa chapa plana de grade larga (7 a 13 mm nos painéis da caixa): um vértice bem ao pé de um rebite sai quase preto, o seguinte sai claro, e o shader eleva o valor ao quadrado. O resultado é um hexágono escuro em volta de cada rebite e uma fileira de dentes ao longo da moldura. `kit.contact_rows` resolve isso na malha: uma fileira de pontos paralela ao pé de cada fundido, mais uma grade fina só até 9 mm dele. Na caixa custou cerca de 95 mil triângulos no completo, já com os rebites refeitos; uma grade fina larga em volta dos fundidos, a primeira tentativa, custava 340 mil e passava do orçamento. Para ver um canal sozinho, ligue o atributo de cor a uma emissão no Blender: no R tudo parecia certo, e o defeito estava no G. `tools/blender/qa_occlusion.py` faz isso numa peça: assa como o build e põe lado a lado os dois canais assados e os dois depois do `wash` (seção 8.4).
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

### 7.2 Disparo da flecha

O botão **Disparar a flecha** (trilho da direita, ao lado de Elevar o cosmo) aparece para as armaduras cujo modelo declara `shots` e fica ativo nas formas que atiram, fora das transições e da vista desmontada. O modelo diz qual peça é a flecha e qual é o arco, a direção do tiro e quanto a corda corre da puxada ao repouso (`travel`). A Montada também declara `stance` (seção 4.8.1): o corpo do arqueiro em cada momento. O totem não tem `stance`, porque já está com o arco tensionado e o braço da corda é parte da `estrutura`.

`shoot()`, em `armor-viewer.ts`, segue um roteiro em segundos a partir do clique. Na Montada (`STANCE`, depois `SHOT` a partir da soltura):

| Tempo | O que acontece |
| --- | --- |
| 0 a 1,0 | O arco sobe no punho esquerdo, a mão direita leva a flecha do quadril à corda e o elmo vira para o alvo (`ready`); o pé esquerdo dá um passo para o alvo e o quadril se acomoda entre os pés (seção 4.8.2) |
| 1,0 a 1,95 | Puxa a corda até o rosto enquanto o braço do arco o empurra até a mira (`pull` e `reach`); faíscas de cosmo começam a juntar na flecha |
| 1,95 a 2,4 | Firma: a corda e a mão recuam mais 3%, e as faíscas aumentam |
| 2,4 | Solta: a corda corre ao repouso em 0,11 s levando a flecha e vibra até parar (sem vibração com `prefers-reduced-motion`); o arco balança 7° para a frente no punho; som de corda (`CosmoAudio.twang`) |
| 2,51 a 2,96 | A flecha voa na direção do tiro, acelerando, com rastro de cosmo, e some; a mão segue para trás junto ao maxilar (follow-through), o tronco recua do arco e as asas se abrem |
| 3,25 a 4,55 | Os braços descem, o arco volta ao quadril e o elmo para a frente |
| 3,7 a 4,4 | Uma flecha nova se forma na mão direita, da ponta para trás; às 4,65 a armadura está no repouso de novo |

No totem (`SHOT`):

| Tempo | O que acontece |
| --- | --- |
| 0 a 0,42 | O arqueiro firma: a corda recua mais 3% e o cosmo junta faíscas sobre a flecha |
| 0,42 | Solta, como acima |
| 0,53 a 0,98 | A flecha voa e some |
| 1,35 a 2,2 | A corda se tensiona sozinha enquanto uma flecha nova se forma nela; às 2,45 o roteiro termina |

A corda é o canal `draw`, que o roteiro escreve quadro a quadro. O resto é aplicado por cima das poses depois de `placePieces` (`poseShot`), inclusive as placas das ombreiras (`BuiltPiece.joints`). Por isso trocar de forma ou desmontar no meio do disparo só cancela o roteiro, e o próximo quadro já volta às poses da forma. As cenas `montada-encaixe`, `montada-tensa`, `montada-disparo`, `montada-recarga` e `objeto-disparo` do `viewer-shots.mjs` apertam o botão (`shoot: <ms>`) e capturam esses momentos.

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

**O ciclo inteiro em cerca de 5 minutos.** Com o código pronto, três comandos cobrem os passos 2, 3, 5 e 6 abaixo:

```bash
git show HEAD:public/models/sagittarius-classic.glb > tmp/build/head.glb             # o antes, uma vez por commit
git show HEAD:public/models/sagittarius-classic-lite.glb > tmp/build/head-lite.glb
node tools/qa/build-all.mjs                            # os três níveis em três Blenders, para tmp/build (cerca de 100 s)
node tools/qa/check-all.mjs --publish --base tmp/build/head.glb --expect <nós> \
     --base-lite tmp/build/head-lite.glb --expect-lite <nós>   # publica e roda 7 verificações (cerca de 20 s)
SHOT_JOBS=7 node tools/qa/viewer-shots.mjs tmp/qa     # as 44 cenas em sete navegadores (cerca de 80 s)
```

O `build-all.mjs` resume cada build (triângulos, auditoria dos estágios, orçamento) e guarda o log inteiro em `tmp/build/build-<nível>.log`; nunca escreve em `public/models`. O `check-all.mjs --publish` copia o completo e o leve para `public/models`, exporta as poses e roda ao mesmo tempo os diffs de nós, a postura do totem, as suítes do auditor e do kit, os testes unitários e o build do site, com os logs em `tmp/check/`. Os dois acham o Blender sozinhos (`tools/qa/blender-path.mjs`; `BLENDER=<caminho>` escolhe outro). Isso não substitui o olhar: depois das cenas, monte folhas de contato com `qa_sheet.py`, antes e depois lado a lado, e olhe uma por uma. O teste de desmontagem e o benchmark de desempenho ficam de fora porque disputam a placa de vídeo: rode-os depois, com a máquina livre (passo 6 e seção 8.2).

Toda iteração passa por estas etapas, nesta ordem:

1. **Prévias por peça** no Blender, já com o bake:
   `blender -b --factory-startup -P tools/blender/build_sagittarius.py -- --only peitoral --preview <pasta> --views 20:8,150:10 --size 800`
2. **Auditoria em 3 estágios com uma política só (seção 8.3).** O build audita a geometria base e a avaliada pelo `Depsgraph` antes do bake, inclusive a pilha não destrutiva da perneira híbrida antes da fusão, e depois a GLB exportada e decodificada, com o contrato de nós. A GLB sai num arquivo `.staged.glb` e só substitui o destino quando o resultado não é FAIL. Nas peças em desenvolvimento, use `qa_closeup.py --shots` (5 modos: `studio`, `clay`, `matcap`, `zebra`, `wireframe`) e `live.audit(root)` no Blender MCP. As capturas da zebra lado a lado não podem mostrar dobras. A suíte de regressão do auditor roda com `blender -b --factory-startup --python-exit-code 1 -P tools/blender/tests/test_audit.py`.
3. **Verificação do GLB** (`verify_glb`): nós exigidos, hierarquia das partes articuladas, materiais, Draco e `COLOR_0` em todas as primitivas. O estágio 3 compara ainda o grafo inteiro com `sagittarius/glb_contract.json`. Depois, `python tools/qa/glb_diff.py tmp/antes.glb public/models/<glb> --expect <nós>` confirma que só os nós esperados mudaram (o antes sai de `git show HEAD:public/models/<glb>`).
4. **Renders de montagem** das formas Objeto e Montada a partir do GLB exportado, inclusive de perto (enquadramento por caixa) e de costas.
5. **QA visual do site** com `npm run build && node tools/qa/viewer-shots.mjs tmp/qa`. São 44 cenas, incluindo a clássica inteira, as costas nas duas formas, o perfil do centauro, os closes das peças (inclusive emblema do peito, punho externo do bracelete, dorso da manopla, estrutura, arco, flecha e porta da caixa) e cinco momentos do disparo da flecha (seção 7.2). Para terminar em menos tempo, `SHOT_JOBS=7` divide as cenas entre sete navegadores (cerca de 80 s em vez de 4 a 5 min); os quadros por segundo medidos em paralelo não servem de comparação. Uma cena que não carrega ou trava (com vários navegadores, a placa às vezes para de desenhar num deles) é repetida uma vez no fim e só então conta como falha. O script falha com erro de página, armadura ausente ou "fireflies", e informa o tempo de carga e os quadros por segundo.
   - `SHOT_ONLY=classica-perto,montada node tools/qa/viewer-shots.mjs <pasta>` roda só essas cenas.
   - Uma cena com `focus: '<peça>'` abre o site com `?debug=1` e enquadra a peça pelo "focar componente…" do painel, que some da captura com o resto da interface. As setas e o zoom só giram em volta do alvo fixo na cintura, então não servem para enquadrar o peito.
   - **Antes e depois no próprio site.** O servidor de QA lê os modelos de `public/models/` e a aplicação de `dist/`. Capture a referência antes de substituir o GLB em `public/models/`. Repita as mesmas cenas em outra pasta após a troca. Recompile para atualizar também os modelos distribuídos em `dist/`.
6. **Testes unitários**: `npm test -- --watch=false`. **Desmontagem**: `node tools/qa/perf-benchmark.mjs --label motion --out tmp/motion --motion` (seção 8.3).
7. **Comparação lado a lado** com as capturas da iteração anterior, sempre no mesmo ângulo (`qa_sheet.py`, seção 8.4).

**Diagnóstico de artefatos.** Quando algo parecer errado no site, abra `/?debug=1` antes de mexer na malha: o painel liga e desliga cada fonte de sombra, troca os materiais por cinza fosco, normais ou desvio de normais, mostra wireframe, ajusta `bias`, `normalBias`, resolução do mapa de sombra, MSAA, resolução interna e plano near, oculta cada peça e inspeciona o triângulo sob o cursor (Alt + clique). Um artefato que some no cinza fosco é de renderização; um que continua no cinza ou aparece em magenta visto de fora é de geometria. `tools/qa/render-audit.mjs` repete as mesmas variantes por script e `tools/qa/glb_geometry_audit.py` mede o GLB sem alterá-lo. O método e os achados de Sagitário estão em `docs/auditoria-renderizacao-sagitario.md`.

O passo 4 usa `tools/qa/export-poses.mjs` (poses do TypeScript para JSON, via esbuild), `tools/blender/stance_check.py` (medidas da postura e folgas, seção 4.8) e `live.assemble` (montagem no Blender, seção 8.1).

### 8.1 Iteração ao vivo pelo MCP do Blender

Com o MCP do Blender, uma IA roda Python no Blender que o usuário tem aberto (ferramenta `execute_blender_code`) e vê o resultado com `look`; `get_scene_info` e `get_addon_status` só leem. Desde 23/12/2026 o addon é o 2.11 (protocolo 23, o do servidor). Atualize o addon só com o acordo do usuário, porque o Blender é dele. O `get_addon_status(update=True)` não o atualizou; o que funcionou foi `uvx mcp-for-blender install-addon` com `PYTHONIOENCODING=utf-8 PYTHONUTF8=1`, porque no Windows o instalador quebra (`UnicodeEncodeError`, cp1252) ao imprimir a mensagem final. O Blender aberto continua com a versão antiga na memória: recarregue o addon sem reiniciar, num `bpy.app.timers.register` que chama `addon_utils.disable('blender_mcp')`, tira o módulo de `sys.modules` e chama `addon_utils.enable('blender_mcp', default_set=True, persistent=True)`. A conexão cai uma vez e volta já na versão nova. Reconstruir uma peça leva cerca de 10 s, contra uns 5 min do build completo. É o caminho para iterar, mas o GLB final sai sempre do build em linha de comando (seção 3).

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

Para comparar versões com a mesma câmera e a mesma luz, construa cada uma numa coleção (`into='v0'`, `into='v1'`) e renderize as duas com `live.shots(vistas, saida, only='v0')` e `only='v1'`. Cada vista (`'nome:azimute:elevação:x,y,z:largura'`, nos eixos do site) sai em dois modos: `zebra` (EEVEE, cromo listrado: uma dobra ou quebra de normal vira um degrau nas faixas) e `solid` (Workbench, ouro chapado: silhueta e volumes; `cavity=True` escurece os vincos, para formas inteiras). A função troca o motor, a câmera e as coleções visíveis e devolve tudo como estava. As imagens ficam onde você mandar, fora do repositório, e se comparam com `qa_sheet.py`:

```python
live.build('arco', premium=True, into='v1')
live.shots(['curva:90:0:0,0.3,0.04:0.2', 'braco:90:0:0,0.42,0.03:0.36'], r'C:/.../out/arco-depois', only='v1')
```

Para a forma inteira, depois de `live.assemble`: `live.shots(['perfil:90:0:0,1.1,0:2.8'], saida, modes=('solid',), cavity=True)`. Com o `look`, use `mode='camera'` e alterne `shading` entre `solid`, `wireframe` e `rendered`. O wireframe é o que mostra dobras e costuras na malha.

**Antes de culpar a malha por uma linha estranha:**
- esconda luzes e câmeras da cena de trabalho (o contorno delas é desenhado no viewport);
- teste com `scene.ray_cast` a partir da câmera, cruzando a linha, e compare as normais das faces atingidas;
- varra as normais da superfície base em espaço de folha.

A costura do peitoral foi achada assim, depois de três hipóteses erradas.

Ao terminar, devolva a janela à cena do usuário (`bpy.context.window_manager.windows[0].scene = bpy.data.scenes['<a dele>']`) e só então remova a cena de trabalho com `bpy.data.scenes.remove`, junto com a `live_cam`, se ele não quiser guardá-la. Os materiais e mundos `live_*` ficam sem usuários, e o Blender não grava dados sem usuário se ele salvar o arquivo. Se a conexão cair ("Not connected to Blender"), continue pela linha de comando (`qa_closeup.py`, build com `--only`).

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

**Contrato de nós.** `sagittarius/glb_contract.json` guarda nome, pai, filhos, translação, rotação (quatérnio, com `q` e `-q` equivalentes), escala e materiais de cada um dos 42 nós. Os três perfis têm o mesmo grafo. O estágio 3 reprova qualquer diferença: sapata deslocada, peça girada, escala alterada, nó renomeado, perdido ou sobrando. Regenere o contrato só com uma mudança intencional de pivô ou hierarquia, revisada. Independentemente do contrato, o estágio 3 também reprova transformações que a desmontagem não carrega: raiz de peça fora da identidade (o `cloneNode` do site zera a raiz, e o deslocamento se perderia em silêncio) e qualquer escala diferente de 1 (o site espelha o lado direito e anima os filhos articulados supondo escala unitária).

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

### 8.4 Ferramentas de diagnóstico

O auditor e o QA visual dizem se algo está errado; estas ferramentas dizem onde e por quê. Rodam em segundo plano (`blender -b --factory-startup --python-exit-code 1 -P tools/blender/<script> -- <argumentos>`) e recusam rodar num Blender aberto quando esvaziam a cena. As que montam uma forma leem as poses de `tmp/poses.json` (`node tools/qa/export-poses.mjs tmp/poses.json`), e `--rebuild <peças>` troca as peças da GLB pelas do código atual, para medir uma mudança antes do build completo. As vistas usam os eixos do site (y para cima, metros; azimute 0 na frente da armadura, 90 à esquerda dela, 180 nas costas).

| Ferramenta | Pergunta que responde | Exemplo | O que já achou |
| --- | --- | --- | --- |
| `qa_reference.py` | Quanto a silhueta de uma peça difere do modelo do jogo, e de que lado | `bake Armaduras_Classicas/09_Sagitario_Aiolos.glb tmp/ref/sagitario.blend` (segundo plano, uma vez); no Blender aberto, `qr.load()` e `qr.diff(['front:0:0:0,1.4,0:0.7'], <pasta>, ours='v1', ref=['CLOTH_body2'])` | As formas da seção 4.6.3. Dourado é só nosso, azul só do jogo; as frações dizem se a mudança aproximou. |
| `virgo/measure.py` | Que forma tem cada peça vestida de Virgem no modelo do jogo | `blender -b --factory-startup -P tools/blender/virgo/measure.py -- tmp/ref/virgem.blend tools/blender/virgo/shapes.json` (depois do `qa_reference.py bake`) | Os raios e contornos da seção 4.12. Só conta a face que olha para o raio: as costas de uma face marcam abertura. |
| `virgo/body.py` | Onde ficam as juntas do portador de Virgem, vestido e ajoelhado | `python tools/blender/virgo/body.py` | Escreve `src/app/cloths/virgo/model/body.json`, que o site e a estrutura leem. |
| `qa_silhouette.py` | Quanto a Montada inteira difere do modelo do jogo, por grupo de peças e por vista | `tmp/sil/v1 --spec tools/blender/sagittarius/silhouette.json --scores tmp/sil/v1.json [--rebuild bracelete]` | A segunda rodada da seção 4.6.3. A IoU de uma placa fina (as asas do jogo vistas de lado ou de cima) não diz nada: qualquer espessura nossa a derruba. |
| `qa_fit.py` | Onde um grupo de peças deve ficar para a silhueta bater com a do jogo | `legs tmp/fit-legs.json --poses tmp/poses.json --iters 3` | As pernas, o quadril e as asas da segunda rodada. Sempre confira os cruzamentos depois: a busca não os vê, só a folga entre as pernas. |
| `qa_crossings.py` | Que peças se atravessam numa forma, e onde | `--form object --rebuild coxal`; Virgem: `--poses tmp/poses-virgo.json --build build_virgo --glb public/models/virgo-classic-lite.glb` | As interseções da revisão das formas: a coxa erguida contra o saiote, a joelheira contra a guarda, a calota contra o braço. Contatos esperados no totem: a luva com o arco, a flecha e a corda; o bracelete com o braço; o arco com a flecha e a corda. |
| `stance_check.py` | O totem fica em pé e atira como um centauro, com os pares críticos livres? | seção 4.8 | É a lista de aprovação. O `qa_crossings.py` lista todos os pares, inclusive os que ninguém previu. |
| `qa_coplanar.py` | Que faces de fundidos diferentes estão uma sobre a outra, viradas para o mesmo lado, onde a câmera vê | `--form worn --parts asa-e,asa-d --detail 0.5` | Raízes das penas (primárias 3 e 4, secundárias 4 e 5) e o braço da asa contra a raiz. Faces costas com costas (uma placa colada noutra) só são somadas, porque não piscam. |
| `qa_partmap.py` | Que peça cada pixel de uma vista mostra | `--form worn --view 180:5:0.21,1.42,-0.2:0.46 --out tmp/partmap/asa.png` | A secundária saindo por cima da cobertura na raiz da asa, que no render parecia uma aba chata do braço. `--split asa_braco` (padrão) separa as coberturas, que são fundidos do braço. |
| `qa_occlusion.py` | Qual canal da oclusão faz um dente escuro, e se o `wash` resolve | `--piece arco --views curva:90:0:0,0.3,0.04:0.2` | Os dentes em volta dos relevos (canal distante) e ao longo dos sulcos do arco (canal próximo, suavizado através das paredes). Imprime a extensão da peça; `auto` enquadra a peça inteira. |
| `qa_nonmanifold.py` | Onde ficam as arestas não-manifold de um nó da GLB e que fundidos se encontram nelas | `public/models/sagittarius-classic.glb peitoral` | Cantos de friso amontoados numa célula do Draco (`kit.CROWD`). |
| `qa_closeup.py` | Medidas e capturas de uma peça, com e sem o modo de close-up | seção 4.9 | Buracos, lascas e sobreposições de cada peça convertida. |
| `qa_sheet.py` | Antes e depois lado a lado, com o mesmo recorte | `--out tmp/folha.png --height 640 --cols 4 --crop 0.2,0.05,0.8,0.95 tmp/antes/x.png tmp/depois/x.png` | Roda no Blender, sem dependências além das do pipeline. |
| `glb_diff.py` | Só os nós esperados mudaram? | seção 8, passo 3 | Um nó que sai da GLB aparece com 0 triângulos (as penas 5 a 9 da asa antiga). |
| `live.shots` | A mesma vista, em zebra e em sólido, de uma peça ou forma montada no Blender aberto | seção 8.1 | No arco, que o vinco nos reflexos vinha das normais e que o resto do defeito é geometria. |

**Um defeito do começo ao fim: os sulcos do arco.** No close da manopla, os sulcos do arco saíam quebrados, já no `ad7bfd8`. Os canais de oclusão vistos sozinhos (`qa_occlusion.py`) tinham dentes no canal próximo depois do `wash`, e não no assado: era a suavização atravessando as paredes do sulco (seção 6). Restava um reflexo piscando ao longo do sulco. As paredes têm cerca de 37°, e o arco marcava como vivas as arestas acima de 38° (`blend.make_object(..., sharp_deg=38.0)`, o padrão): umas passavam do limite e outras não, e o sombreamento saltava de face em face. Com `sharp_deg=60` só no arco, as volutas e os caminhos em S ficaram lisos sem mudar um triângulo. O que ainda sobra, visto no sólido do `live.shots`, é geometria: o sulco comprido corre colado à borda do braço do arco (seção 11). Uma tentativa com metade do passo das fileiras-guia custou 60 mil triângulos e não curou os sulcos retos; foi desfeita.

## 9. Orçamento

Na versão clássica (após tesselação adaptativa e simplificação seletiva; relatório completo em [`docs/otimizacao-geometria-benchmarks.md`](otimizacao-geometria-benchmarks.md)), a contagem de triângulos single-side por conjunto inclui os filhos articulados: `3,10M` no total desde as formas pelo modelo do jogo (24/12/2026), contra `3,27M` na revisão das formas de 23/12, `4,07M` no `ad7bfd8` e `10,46M` antes da otimização. A asa caiu de 514 mil para 43 mil, com as lâminas da estátua (`blade`) no lugar das penas com barbas, e a estrutura de 1,56 milhão para 1,01 milhão:

| Elmo | Peitoral | Dorsal | Cinturão | Saiote | Ombreira | Bracelete | Manopla | Coxal | Perneira | Asa | Arco | Flecha | Estrutura | Caixa |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 119.612 | 131.122 | 99.292 | 138.988 | 214.360 | 85.314 | 72.386 | 37.590 | 60.964 | 290.788 | 42.688 | 178.940 | 32.876 | 1.007.362 | 577.688 |

O baseline da Clássica desde as formas pelo modelo do jogo (24/12/2026) é de `3,10M` tris (`7,11 MiB` GLB) no LOD0, `1,01M` (`3,32 MiB`) no LOD1 e `722 mil` (`2,64 MiB`) no LOD2, com tetos padronizados em `armorkit/lod.py` (`4,20M` / `1,65M` / `1,20M` tris) e critérios completos de regressão em [`docs/otimizacao-geometria-benchmarks.md`](otimizacao-geometria-benchmarks.md). Nunca decime para gerar LODs: o Decimate entorta as normais 30–45° e o ouro mostra reflexos derretidos.

A posição é quantizada pelo Draco em 16 bits (passo de 0,002 a 0,03 mm conforme o tamanho do nó). Em 14 bits, os triângulos minúsculos das pontas afinadas colapsavam: no modelo de 10 milhões de triângulos anterior à tesselação adaptativa eram 10.317 degenerados e 96 normais nulas no GLB, e em 16 bits 614 e 6, por +0,95 MB. Na Clássica atual (3,10 milhões), o estágio 3 mede 23 colapsos de quantização e nenhuma normal nula no completo, 0 e 0 no médio, 2 e 0 no leve (seção 8.3).

## 10. Armadilhas conhecidas

| Sintoma | Causa | Solução |
| --- | --- | --- |
| Tensionar o arco da Montada abriria o saiote, dobraria joelhos e esconderia os encaixes das asas | Um canal só (`draw`) puxava a corda e também movia todas as juntas do totem | Um canal para cada coisa: `draw` só puxa a corda e `totem` move as juntas da forma Objeto; as da Montada vêm do roteiro do disparo (seções 4.7 e 4.8.1). |
| No disparo da Montada, o cotovelo pulava uns 7 cm no começo da subida do braço | O cotovelo era resolvido (dois ossos) a partir do pulso interpolado em linha reta; com o braço quase reto do repouso, um centímetro de pulso move o cotovelo cerca de seis | Girar cada osso no ombro e no cotovelo, do repouso à pose de tiro, por uma direção intermediária (`armBetween`). O teste de 240 passos pega o salto (seção 4.8.1). |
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
| Dentes escuros em volta de volutas e medalhões | AO assado por vértice amostrando uma faixa de contato mais fina que a malha | `wash` no bake, nos dois canais (seção 6). Até 23/12/2026 só o AO próximo era suavizado, e os dentes que sobravam vinham do distante. |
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
| Filete fechado rasgado nos cantos (milhares de autointerseções na borda da tampa e da base da caixa) | Um friso não acompanha um canto vivo: a metade interna da seção dobra sobre si | Passe a linha por `turned` (`common.py`), que recua o contorno e arredonda o canto com raio maior que o friso. |
| Furinhos de poucos micrômetros que só a auditoria do nó vê | No canto vivo de um `slab`, o chanfro amontoa pontos a menos de 5 µm e o Blender descarta os triângulos entre eles | Canto com raio maior que o chanfro (`_frame`). Meça a malha montada no Blender, não só os `Geo`. |
| Placas inteiras piscando ou manchadas numa caixa ou base | Painéis que se encontram no mesmo plano (parede, fundo e base) | Encaixe cada painel de 3 a 4 mm no vizinho, cada um numa cota própria. |
| Relevo em dente de serra ao longo do eixo de pernas e braços | A distância ao contorno tem um vinco no eixo do membro, e a grade hexagonal o serrilha | `_edge_distance` (`relief.py`) tira a média num disco que nunca alcança o contorno. |
| Anel branco estourado em volta da cintura ou da perna | A borda de cima plana de uma lâmina torneada tem uma normal só: reflete a luz do alto inteira de uma vez, e o bloom espalha | Borda enrolada, `_lip` (`frame.py`), que espalha o reflexo numa linha fina. |
| Tampas de uma lâmina parcial e do friso dela piscando juntas | As duas terminam no mesmo ângulo, então as pontas caem no mesmo plano | O friso termina 2° antes da lâmina. |
| Lâmina parcial (`lathe` com `a0` e `a1`) aberta nas pontas | Um perfil fechado girado em parte da volta não tem tampas | `lathe(..., ends=True)`. |
| Tampa de friso reto (`taper=0`) virada para dentro | As duas tampas de `_ribbon_fine` saíam com o enrolamento das faces laterais | Corrigido no kit. |
| Penas de cobertura em degraus, com a raiz estreita onde o braço da asa sobe | A raiz cortada em diagonal (`slant`) afinava a pena inteira também do lado que sobe | O afinamento da raiz cai à metade com `slant` negativo (`blade`, em `wings.py`). |
| Joelheira deitada como um chapéu na perna erguida, ou parada num pino | O escudo pertencia à coxa e era plano | Nó próprio que gira metade da dobra, com a face de dentro seguindo um arco em volta da perna (`limbs.knee`). |
| 48 arestas não-manifold na gola do totem | Três anéis iguais a 19 mm um do outro: o pé de um coincidia com o lábio do outro, e a solda juntou as duas arestas | Passo de 18,5 mm. Em peças repetidas, confira se o passo não é a altura de um trecho do perfil. |
| Paredes internas de lâminas repetidas no mesmo plano (31.000 mm² na cintura e nos braços) | Lâminas iguais e sobrepostas, com a parede de dentro reta | A parede de dentro abre 1,5 mm até o pé (`_ring_lame`), e as lâminas abertas têm ângulos diferentes. |
| Vértices soltos ao ligar `fine_edge` numa placa com pontas finas | O anel de apoio deixa na ponta um ponto que nenhum triângulo usa | Corrigido em `slab`, que só cria os vértices usados. |
| Reflexo piscando ao longo de um sulco gravado fundo (volutas e caminhos em S do arco) | Paredes do sulco perto do limite de aresta viva (cerca de 37° contra `sharp_deg=38`): umas arestas viram vivas e outras não, e o sombreamento salta de face em face | `blend.make_object(..., sharp_deg=60)` na peça de sulcos fundos (o arco). Confira na zebra do `live.shots`. |
| Fileira de dentes escuros dos dois lados de um sulco gravado | O AO próximo era suavizado também através das paredes, e o escuro do fundo ia até onde a grade ao lado alcançava | `wash` suaviza os dois canais só dentro de cada face (seção 6). O `qa_occlusion.py` mostra o canal sozinho. |
| QA visual em paralelo parado numa cena, sem erro | Com vários navegadores, a placa às vezes para de desenhar num deles, e a medição de quadros espera um quadro que não vem | Tempo limite de 30 s em cada chamada ao navegador e uma nova tentativa da cena no fim (`viewer-shots.mjs`). |
| Render de diagnóstico só com o fundo | Vista mirada nos eixos do Blender (z para cima) num script que usa os do site | Os scripts de QA usam os eixos do site; o `qa_occlusion.py` imprime a extensão da peça e aceita `auto`. |
| `Connection closed` no MCP do Blender | O `uvx.exe` cai (0xC0000005) antes de iniciar o servidor | Atualize o `uv`, ou aponte o comando do MCP para o `mcp-for-blender.exe` já instalado no cache dele. |

## 11. Pendências antes da próxima armadura

1. Mover para `armorkit` os auxiliares genéricos que estão em `sagittarius/common.py` (`chased_plate`, `panel_line`, `chase_depth`, `plate_rim`, `plate_rivets`, `cylinder`, `sym`, `bump`, `outline`).
2. Generalizar `build_sagittarius.py` num build comum (peças, `TOGETHER`, `REQUIRED`, verificação e exportação como parâmetros da armadura).
3. Versionar o render de montagem por linha de comando (`tools/blender/render_assembly.py`). A exportação de poses (`tools/qa/export-poses.mjs`), a montagem ao vivo (`live.assemble`) e a verificação da postura já estão no repositório.
4. Estender o QA visual para escolher a armadura pela URL.
5. Otimizações a avaliar: carga progressiva (leve primeiro, completo depois), compressão de malha mais forte (`EXT_meshopt_compression` + `KHR_mesh_quantization`), GTAO em meia resolução, picking acelerado e perfis adaptativos. A análise completa medida e a matriz de decisões (Ondas P0–P3) estão em [`docs/otimizacao-desempenho.md`](otimizacao-desempenho.md).
6. Todas as peças usam o acabamento de close-up (seção 4.9) desde 23/12/2026. Falta ligar `kit.PREMIUM` por padrão, remover as condicionais `fine` e levar `turned` (`common.py`) e `_edge_distance` (`relief.py`) para o `armorkit`.
7. Os sulcos compridos do arco ainda quebram no alto do braço, onde o sulco corre a poucos milímetros da borda. No sólido do `live.shots` a parede sai ondulada, então é geometria: provavelmente as fileiras-guia do sulco se misturam às da borda (não confirmado). Afaste o caminho do sulco da borda ou dê à borda e ao sulco fileiras comuns, e confira com o `live.shots` e o close `classica-manopla-e`.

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
