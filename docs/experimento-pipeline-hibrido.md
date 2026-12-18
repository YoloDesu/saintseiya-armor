# Experimento — Arquitetura Híbrida do Pipeline de Armaduras (Fases 1–5)

Relatório técnico da evolução experimental do pipeline de modelagem de Sagitário clássico (`branch exp/pipeline-hibrido-blender`, Blender 5.2.3 LTS, Ryzen 5 9600X + AMD Radeon RX 9070 XT), combinando recursos nativos do Blender (modificadores não destrutivos, curvas Bézier 3D, BMesh localizado, Depsgraph e Geometry Nodes) com a base procedural em NumPy (`armorkit/kit.py`), preservando integralmente a identidade visual, as peças independentes, a hierarquia e a desmontagem no visualizador Three.js.

## 1. Fase 1 — Baseline e Comparação de Compressão Draco

Estado base medido em `main` (`4cb7e9c`, variante `classic`, `DETAIL=0.5`, 10.507.510 triângulos, 37 grupos de bake Cycles GPU):

- **Build total:** `156,06 s` (sendo `estrutura` responsável por `93,1 s`).
- **Auditoria `blend.audit`:** `4,75 s` (`0` problemas reportados).
- **Bake Cycles GPU (RX 9070 XT):** `47,59 s`.
- **GLB completo (`sagittarius-classic.glb`):** `20,35 MB` (`19,40 MiB`). **Leve (`DETAIL=2.8`):** `1.434.861` tris, `5,00 MB`.

### Comparação Draco sobre a mesma malha assada (10,51 M tris)

| Modo Draco (pos/norm/cor) | Tamanho | Export | Import | Degen. | Normais nulas | N vs winding | Erro pos. RMS (`arco`..`bracelete`) | Erro normal (p99, cantos pareados) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Desativado (`draco_off`)** | 290,86 MB (277,4 MiB) | 8,81 s | 10,59 s | 0 | 0 | 433 | 0 µm | 0,000° |
| **Atual (`16/12/8`)** | 20,35 MB (19,4 MiB) | 16,57 s | 13,22 s | 477 | 4 | 3.123 | 2,3–11,4 µm | 0,048° |
| **Precisão alta (`18/14/10`)** | 24,87 MB (23,7 MiB) | 16,41 s | 13,23 s | 48 (-90%) | 0 (-100%) | 1.975 (-37%) | 0,58–2,84 µm | 0,034° |
| **Precisão máxima (`20/16/10`)** | 30,96 MB (29,5 MiB) | 16,70 s | 13,23 s | 18 (-96%) | 0 (-100%) | 1.166 (-63%) | 0,14–0,71 µm | 0,032° |

**Conclusão Draco:** `16/12/8` continua sendo o melhor padrão para entrega web (-93% de peso e abaixo do teto de 25–30 MB), desde que as pontas finas respeitem a folga de quantização; `18/14/10` é a opção recomendada quando uma armadura exigir precisão extra (+22% de peso, zerando todos os triângulos degenerados em todas as peças vestidas e todas as normais nulas, sem impacto no tempo de export/import). Os flags `--no-draco`, `--draco-pos`, `--draco-normal` e `--draco-color` foram expostos em `build_sagittarius.py`.

## 2. Fase 2 — Infraestrutura Nativa (`armorkit/native.py`)

Implementada em [`tools/blender/armorkit/native.py`](../tools/blender/armorkit/native.py) sem substituir os pontos fortes do NumPy (`Surface`, CDT com guias de sulcos, lathes, penas finas):

- **Helpers isolados (`mark_helper` / `is_helper`):** perfis de curva, cortadores booleanos e superfícies-guia levam `_armor_helper = True` e são ignorados automaticamente em `blend.export_glb()`, `bake.py` e `audit.py`.
- **Bevel seletivo (`mark_bevel_weight`, `add_bevel`):** controle de largura, segmentos, `clamp_overlap=True` e seleção por ângulo ou atributo de peso por aresta (`bevel_weight_edge`).
- **Solidify (`add_solidify`):** espessura não destrutiva para cascas abertas com atribuição automática do slot escuro `inner` na face interna.
- **Sombreamento (`setup_shading`):** `shade_smooth` + `set_sharp_from_angle` e `WEIGHTED_NORMAL` estritamente **opt-in** (`False` por padrão — desaconselhado em tampas curvas com triangulação CDT irregular).
- **Shrinkwrap (`add_shrinkwrap`):** conformação de painéis e ornamentos sobre superfícies-guia curvas com afastamento controlado em milímetros.
- **Curvas Bézier 3D com perfis paramétricos (`profile_dome`, `profile_leaf`, `profile_chamfer_bar`, `make_profile_curve`, `bezier_curve_object`, `surface_bezier_curve`):** perfis fechados `'POLY'` com orientação horária (normais para fora), transporte paralelo `MINIMUM` sem singularidade vertical em `±Z`, e `WELD(1e-6)` em curvas abertas para fechar tampas `use_fill_caps` sem arestas abertas.
- **BMesh localizado (`bmesh_repair`, `bmesh_bevel_edges`, `bmesh_inset_faces`, `bmesh_bridge_loops`, `bmesh_clean_slivers`):** reparos cirúrgicos sem remesh nem subdivisão global.
- **Booleanas (`add_boolean`):** `MANIFOLD`/`EXACT`/`FLOAT` com `material_mode='TRANSFER'` e cortador marcado como helper.
- **Compatibilidade com bake e export:** `bake.py` realiza objetos com modificadores/curvas/GN via `native.realize_to_mesh()` antes do bake Cycles de `COLOR_0`; `blend.count_tris(evaluated=True)` e `blend.audit()` avaliam via Depsgraph.

## 3. Fase 3 — Auditoria em 3 Estágios (`armorkit/audit.py`)

Implementada em [`tools/blender/armorkit/audit.py`](../tools/blender/armorkit/audit.py) e integrada a [`build_sagittarius.py`](../tools/blender/build_sagittarius.py), [`qa_closeup.py`](../tools/blender/qa_closeup.py), [`live.py`](../tools/blender/live.py) e [`tools/qa/glb_geometry_audit.py`](../tools/qa/glb_geometry_audit.py):

1. **Estágio 1 — Geometria base:** inspeciona o datablock original antes da pilha de modificadores.
2. **Estágio 2 — Geometria avaliada (`Depsgraph`):** `evaluated_get().to_mesh()` sobre modificadores, curvas e Geometry Nodes (pulando `to_mesh()` quando não há modificadores). Topologia vetorizada em NumPy sobre `me.edges`/`me.loops` (50× mais rápida e imune ao crash C `BM_mesh_bm_from_me` em malhas de 2M+ triângulos).
3. **Estágio 3 — GLB exportado (`glb_geometry_audit.py --strict`):** valida após decodificação Draco com solda de costura de normais (`welded_open_edges`), vértices soltos, componentes invertidos e hierarquia.

**Verificações cobertas:** arestas non-manifold, aberturas não intencionais (distinguindo cascas abertas intencionais marcadas com `mark_open_shell`), vértices/arestas soltas, faces degeneradas (`< 1e-12 m²`), normais inconsistentes (arestas invertidas, componentes fechados com volume negativo, normais nulas), autointerseções (BVH intra-fundido), sobreposições coplanares (`< 0,04 mm`), interseções entre componentes (classificando assentamento intencional de relevos vs. pares suspeitos) e integridade de hierarquia/pivôs/transformações.

**Política de falha:** tolerância **zero** para defeitos críticos em todas as peças de armadura (falha automática de build). Somente adereços legados não convertidos (`flecha`, `caixa_*`, `estrutura_*`) possuem tetos temporários (`LEGACY_AUDIT_CEILINGS`) para impedir qualquer regressão sem bloquear a branch antes da conversão deles.

> **Atualização de 17/12/2026:** os tetos `LEGACY_AUDIT_CEILINGS` foram substituídos pela política única da seção 8.3 de `docs/pipeline-das-armaduras.md`: exceções exatas por estágio e perfil em `sagittarius/audit_exceptions.json`, só para `caixa_*` e `estrutura_*`. A `flecha` deixou de precisar de exceção.

## 4. Fase 4 — Prova de Conceito (`perneira` clássica)

A `perneira` clássica foi escolhida na Fase 1 por concentrar os defeitos mais representativos entre as placas ornamentadas (`86,44 mm²` de sobreposição coplanar, `1.388` slivers, `15.577` dobras > 25°, `21` autointerseções e `71` normais contrárias à orientação após Draco).

A implementação híbrida em [`tools/blender/sagittarius/perneira_hybrid.py`](../tools/blender/sagittarius/perneira_hybrid.py) combina:
- Canela com quilha loftada dentro da espessura da casca (eliminando Z-fighting coplanar);
- Volutas em S e frisos em curvas Bézier 3D nativas (`surface_bezier_curve`) com perfis `leaf`/`dome` e redução adaptativa de raio por curvatura (`_curvature_radii`);
- Guarda traseira da panturrilha com `SOLIDIFY` + `BEVEL(clamp_overlap=True)` + 3 painéis verticais em arco semicircular real conformados via `SHRINKWRAP` (fiel a `geral_costas_modelo3d.png`);
- Asas laterais e penas do tornozelo limpas com `fine=True` + `bmesh_repair`.

### Resultados objetivos — `perneira` + `perneira_sapata` (Original vs. Híbrida)

| Métrica | Original (`main`) | Híbrida (`perneira_hybrid`) | Variação |
| --- | ---: | ---: | ---: |
| Triângulos avaliados | 569.782 | **525.766** | **-7,7%** |
| Tamanho GLB da peça | 1.104.636 B | **1.025.768 B** | **-7,1%** |
| Tempo de build da peça | 4,64 s | **3,96 s** | **-14,7%** |
| Defeitos críticos (Depsgraph) | 0 | **0** | Mantido |
| Desvio de pivô / hierarquia | 0 | **0** | Intacto (`ANKLE`) |
| Autointerseções intra-fundido | 21 | **0** | **-100%** |
| Sobreposição coplanar (`< 0,04 mm`) | 86,44 mm² | **17,35 mm²** | **-80,0%** |
| Slivers (`aspect > 60`) | 1.388 | **494** | **-64,4%** |
| Dobras sombreadas lisas (`> 25°`) | 15.577 | **5.519** | **-64,6%** |
| Pós-Draco: faces degeneradas | 2 | **0** | **-100%** |
| Pós-Draco: arestas non-manifold | 0 | **0** | Mantido |
| Pós-Draco: `normal_vs_winding` | 71 (56 + 15) | **0 (0 + 0)** | **-100%** |

### Validação visual em 7 modos e compatibilidade com o frontend

- **Modos 1–6 (`qa_closeup.py` + Blender MCP):** inspeção lado a lado com câmera e iluminação idênticas em `studio` (ouro metálico), `clay` (cinza fosco), `matcap` (Workbench), `zebra` (cromo listrado), `wireframe` (Cycles) e close-ups extremos — volutas sem beliscões, guarda da panturrilha com 3 arcos sem ondulação e asas laterais livres de degraus na zebra.
- **Modo 7 (frontend Three.js):** rebuild completo (`sagittarius-classic.glb`: `20,27 MB`, `10.463.494` tris, `CRITICAL=0`) e leve (`sagittarius-classic-lite.glb`: `5,12 MB`, `1.488.661` tris, `CRITICAL=0`). `glb_diff.py --expect perneira,perneira_sapata` confirmou que **somente** `perneira` e `perneira_sapata` mudaram nos dois GLBs. `npm test -- --watch=false` (`17/17`), `npm run build` e `viewer-shots.mjs` (`5/5` cenas, `0 fireflies`, `180 fps`) aprovados visualmente nas formas Montada, Costas, Objeto (Centauro) e Leve.

## 5. Fase 5 — Sistemas Reutilizáveis em Geometry Nodes (`armorkit/geonodes.py`)

Implementados 6 grupos paramétricos de `GeometryNodeTree` em [`tools/blender/armorkit/geonodes.py`](../tools/blender/armorkit/geonodes.py), todos finalizados com `RealizeInstances`, `SetShadeSmooth`, `SetMaterial` e solda de tampas (`MergeByDistance`) para compatibilidade nativa com Depsgraph, Cycles AO bake (`COLOR_0`) e exportação GLB Draco:

| Grupo (`ArmorGN_*`) | Finalidade | Entradas principais | Caso ideal |
| --- | --- | --- | --- |
| `ArmorGN_Rivets` | Rebites e fixadores em domo com colar de assentamento | `Spacing`/`Count`, `Trim Ends`, `Radius`, `Height`, `Collar Flare`, `Surface Target`, `Material` | Fileiras interativas sobre qualquer placa curva |
| `ArmorGN_OrnamentalTrim` | Frisos ornamentais conformados à superfície (`SetCurveNormal='Free'`) | `Resample Length`, `Width`, `Height`, `Sink`, `Chamfer`, `Surface Target`, `Material` | Molduras sobre malhas arbitrárias ou com bevel/boolean |
| `ArmorGN_Arabesque` | Arabescos e volutas com afilamento caligráfico `sin(πt)^p` + espiral interna opcional | `Generate Spiral`, `Spiral Rotations`, `Tip Scale` (`≥ 0.08`), `Taper Power`, `Surface Target` | Volutas vivas e espirais barrocas sem dobras nas pontas |
| `ArmorGN_DistributeOnCurve` | Distribuição genérica de qualquer objeto-elemento sobre curva | `Element`, `Count`/`Spacing`, `Start/End Scale`, `Local Rotation`, `Surface Target`, `Override Material` | Gemas, pinos, fivelas, flores-de-lis e adornos seriados |
| `ArmorGN_MetalFeather` | Pena metálica fechada 100% quad-manifold com ráquis central e bevel Catmull-Clark | `Length`, `Width`, `Thickness`, `Spine Height`, `Curl`, `Sweep`, `Camber`, `Subdiv Level` | Penas secundárias, adornos de elmo/tornozelo e prototipagem rápida |
| `ArmorGN_SegmentedPlates` | Placas segmentadas arqueadas com quilha em V, escala progressiva e sobreposição em telha | `Count`, `Plate Width/Length/Thickness`, `Arch Curvature`, `Chevron Point`, `Overlap Pitch`, `Custom Plate`, `Fallback Normal` | Lâminas de ombreira, saias, sapatas articuladas e caudas/espinhas |

### Verificação end-to-end (Blender MCP + Bake GPU + GLB `--strict`)

Testado num conjunto completo de 9 objetos (todos os 6 grupos + placa curva + helper `_gn_diamond_stud`), validado visualmente no Blender MCP (`rendered`, `wireframe`, `zebra`) e em pipeline automatizado:

- **Build dos 6 sistemas GN:** `0,065 s` (`38.488` triângulos avaliados).
- **Auditoria Depsgraph pré-exportação:** `CRITICAL=0, WARN=0` (`open=0, nonman=0, looseV=0, degen=0, inv=0, flip=0, nullN=0, selfIsect=0, copl=0.0 mm²`).
- **Caminho A — Exportação GLB direta (`export_apply=True`, Draco):** `90,7 KB`, `0,19 s`; todas as instâncias realizadas (11 rebites, 5 gemas, 6 lâminas), todos os 5 materiais preservados, helper `_gn_diamond_stud` excluído, `0` defeitos críticos.
- **Caminho B — Pipeline completo com Bake Cycles GPU (`COLOR_0`) + Draco GLB:** bake de 4 grupos em `3,02 s` (RX 9070 XT), GLB de `116,4 KB`, AO com contraste real (`r_min=0,159..0,332`), e `glb_geometry_audit.py --strict` aprovado com **zero em todas as métricas** (`welded_open=0, nonman=0, flip=0, looseV=0, degen=0, inv=0, zeroN=0, N-vs-wind=0`).

### Matriz de Decisão: Quando usar Geometry Nodes vs. Modificadores Nativos vs. NumPy (`kit.py`)

| Cenário de modelagem | Ferramenta recomendada | Motivo técnico objetivo |
| --- | --- | --- |
| Rebites, gemas e adornos seriados sobre superfícies curvas | **Geometry Nodes (`gn_rivets`, `gn_distribute_on_curve`)** | Ajuste interativo de espaçamento/escala e snapping/alinhamento automático sobre qualquer malha, sem recalcular quadros 2D. |
| Placas segmentadas / lâminas articuladas sobrepostas | **Geometry Nodes (`gn_segmented_plates`)** | Sobreposição em telha (`Overlap Pitch`), afilamento progressivo e troca instantânea de `Custom Plate` com malha 100% quad. |
| Frisos e arabescos sobre malhas já esculpidas ou booleanas | **Geometry Nodes (`gn_ornamental_trim`, `gn_arabesque`)** | `SampleNearestSurface` + `SetCurveNormal('Free')` dispensa superfície analítica; afilamento contínuo por `SplineParameter`. |
| Volutas e frisos de precisão sobre superfícies analíticas `kit.Surface` | **Curvas Bézier nativas (`native.surface_bezier_curve`)** | Controle exato de alças cúbicas, raio por curvatura local (`_curvature_radii`) e perfil `leaf` afiado. |
| Casca curva simples + borda chanfrada + painéis elevados | **Modificadores nativos (`SOLIDIFY` + `BEVEL` + `SHRINKWRAP`)** | Iteração não destrutiva de espessura/chanfro, atribuição automática de `inner` e eliminação de Z-fighting coplanar. |
| Placas com entalhes usinados (`chased_plate`) e guias de sulco | **NumPy (`kit.py`)** | A CDT com fileiras-guia paralelas ao sulco produz paredes nítidas impossíveis de replicar com malha uniforme sem explodir polígonos. |
| Penas primárias longas das asas com sulcos gravados nas duas faces | **NumPy (`wings.feather` `fine=True`)** | Controle exato do polo em `1,004 L` para quantização Draco e sulcos duplos usinados; usar `gn_metal_feather` quando não houver entalhes gravados. |
| Peças de revolução com micro-chanfros explícitos (`lathe`) | **NumPy (`kit.py`)** | Leve, exato e determinístico para anéis octogonais, bossas e gemas lapidadas. |

## 6. Armadilhas Específicas do Blender 5.2 Descobertas no Experimento

1. **`NodesModifier` sem IDProperties no Blender 5.2:** `mod[socket_id] = val` lança `TypeError` em Blender 5.2; use `getattr(mod.properties.inputs, sock.identifier).value = val` (já encapsulado em `geonodes.apply_geonodes`).
2. **Exportador glTF (`io_scene_gltf2`) descartando materiais em `CURVE` + GN:** ao exportar uma curva com modificador de Geometry Nodes diretamente (`export_apply=True`), o exportador lê `curve.materials` em vez de `eval_me.materials`. `geonodes.apply_geonodes` sincroniza automaticamente os materiais para `ob.data.materials` em curvas.
3. **`BevelModifier(miter_outer='MITER_ARC')` após `Solidify` em bordas CDT quase colineares:** o solver de arco do Blender 5.2 pode disparar vértices para `10^12 m`; usar `miter_outer='MITER_SHARP'` e `loop_slide=False` quando a borda tiver segmentos quase colineares, ou base em quads.
4. **Orientação de perfil no `GeometryNodeCurveToMesh`:** com `SetCurveNormal(Mode='Free', Normal=N)`, o eixo **`+X`** do perfil 2D aponta ao longo de `N` (crista para fora) e **`±Y`** define a largura lateral — o inverso do `Curve.bevel_object` tradicional (`+Y` = normal).
5. **Crash de memória em `bmesh.from_mesh` em malhas de 2M+ triângulos:** `audit.inspect_mesh` foi migrado para análise topológica vetorizada em NumPy (`me.edges`/`me.loops`), evitando o crash e acelerando a auditoria em ~50×.
