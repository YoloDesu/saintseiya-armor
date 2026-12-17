# Auditoria de Tesselação, Otimização Adaptativa e Benchmarks — Sagitário Clássica

Estudo completo de complexidade geométrica, redução seletiva sem decimação global, níveis de detalhe (LOD) e benchmarks de carregamento, memória, desempenho multi-resolução e fidelidade visual com câmeras idênticas na branch `exp/pipeline-hibrido-blender`.

> **Prioridade absoluta:** zero perda visual perceptível. Nenhuma redução foi aceita apenas por passar nos testes automatizados — todas passaram por inspeção visual lado a lado em Blender MCP (estúdio, zebra e wireframe) e em 9 câmeras determinísticas idênticas no visualizador Three.js.

---

## 1. Resumo Executivo

| Métrica | Baseline (`10,46M`) | Otimizado LOD0 (`3,60M`) | Variação | LOD1 Medium (`1,38M`) | LOD2 Lite (`1,03M`) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Triângulos single-side (GLB) | 10.463.494 | **3.603.677** | **-65,6%** | 1.376.779 (-86,8%) | 1.028.875 (-90,2%) |
| Vértices decodificados (GLB) | 5.720.758 | **2.088.353** | **-63,5%** | 863.758 (-84,9%) | 674.285 (-88,2%) |
| Tamanho GLB Draco (disco) | 19,33 MiB (20,27 MB) | **8,97 MiB (9,40 MB)** | **-53,6%** | 4,60 MiB (4,82 MB) | 3,80 MiB (3,98 MB) |
| Memória geometria CPU+GPU (armadura) | 571,13 MB | **200,08 MB** | **-65,0%** | ~78,5 MB | 58,10 MB |
| Memória geometria CPU+GPU (cena c/ pedestal) | 655,22 MB | **276,51 MB** | **-57,8%** | 151,27 MB | 84,24 MB |
| VRAM total estimada em 1080p (RT + sombras + geo) | 565,64 MB | **376,28 MB** | **-33,5%** | 313,66 MB | 192,59 MB |
| VRAM total estimada em 4K HiDPI (`3840×2160`) | 1.087,72 MB | **898,36 MB** | **-17,4%** | 835,74 MB | 407,56 MB |
| JS Heap (forma Objeto) | 688,7 MB | **309,9 MB** | **-55,0%** | 178,8 MB | 109,4 MB |
| Carga + decode Draco warm (Objeto, Three.js) | 1.368 ms | **717 ms** | **-47,6%** | 467 ms (-65,9%) | 497 ms (-63,7%) |
| Carga + decode Draco cold (Montada, Three.js) | 2.811 ms | **2.261 ms** | **-19,6%** | 2.230 ms | 1.962 ms |
| Decode Draco + importação no Blender | 13,16 s | **5,18 s** | **-60,6%** | — | 1,65 s |
| Tempo de build (geometria + bake GPU) | 173,5 s + 47,6 s | **54,8 s + 21,4 s** | **-65,5%** | ~20 s + 10 s | ~15 s + 8 s |
| Quadro 4K HiDPI — Montada (mean / p95 / FPS) | 9,02 / 11,20 ms (`110,8 fps`) | **7,41 / 11,20 ms (`135,0 fps`)** | **+21,8% FPS** | 6,69 / 11,20 ms (`149,6 fps`) | 5,56 / 5,70 ms (`180 fps`) |
| Quadro 4K HiDPI — Objeto (mean / p95 / FPS) | 9,80 / 11,20 ms (`102,0 fps`) | **7,79 / 11,20 ms (`128,4 fps`)** | **+25,9% FPS** | 6,84 / 11,10 ms (`146,2 fps`) | 5,56 / 5,70 ms (`180 fps`) |
| Pós-Draco: `nonmanifold_edges` / `degenerate_tris` / `zero_normals` | 6.286 / 475 / 4 | **1.563 / 68 / 0** | **-75% / -86% / -100%** | 1.126 / 8 / 0 | 232 / 6 / 0 |

*Hardware de medição:* AMD Ryzen 5 9600X, 32 GB RAM, AMD Radeon RX 9070 XT (ANGLE D3D11 / Edge headless, limite de vsync desativado com teto de 180 Hz do compositor), Blender 5.2.3 LTS.

---

## 2. Auditoria de Distribuição de Triângulos (Baseline vs. Otimizado)

A auditoria instrumentada (`tools/qa/audit_triangles.py`) interceptou cada construtor geométrico sem alterar o código de produção, classificando 100% dos triângulos por peça, objeto, categoria de detalhe, densidade superficial (`tris/cm²`) e desperdício plano-curto (`diedro < 1°` e `aresta < 2,5 mm`).

### 2.1 Diagnóstico dos Excessos no Baseline (`10,46M` tris)

1. **`kit.adaptive()` desativado no Full (`DETAIL = 0.5`):** a guarda `if DETAIL <= 0.5: return fine` forçava amostragem uniforme de `0,7–1,5 mm` inclusive em bordas retas, multiplicada por `13` anéis de chanfro (`plates_bevel_rings`: `1,61M` tris).
2. **Grades hexagonais submilimétricas em chapas lisas e fundos planos:** `plates_plain_top` (`1,45M` tris) e o fundo fora de sulcos em `plates_chased_top` (`2,38M` tris) tesselavam metal liso a `0,8–1,7 mm`. Entre **50% e 69%** das arestas em `elmo`, `peitoral`, `ombreira`, `dorsal`, `estrutura_corpo`, `arco` e `coxal` eram planas (`< 1°`) e curtas (`< 2,5 mm`).
3. **Penas com tesselação longitudinal e por papel idênticas (`2,03M` single-side = `3,69M` espelhado):** penas pequenas da cauda do cavalo (`estrutura_cauda`: `291k` tris!), tufos dos cascos e 14 coberturas empilhadas recebiam passos longitudinais de `2,2–3,8 mm` e seções de `104–136` colunas.
4. **Frisos, fitas e revoluções superamostrados:** `_ribbon_fine` usava `far = 1,2 mm` em trechos retos com `seg = 14`; `lathe`, `tube` e `ellipsoid` inflavam `seg` em `1,5×` no Full (`0,75 / 0,5`).
5. **Paredes planas da Caixa de Pandora (`839k` tris):** placas 100% planas usavam a mesma grade densa de placas curvas; além disso, `_frame()` chamava `offset()` em cantos de 90°, gerando dobras e artefatos na moldura superior esquerda.

### 2.2 Triângulos e Vértices por Peça (15 peças)

| Peça | Mult. Cena | Tris Single (Antes) | Tris Single (Depois) | Redução | Tris Cena (Depois) | Vértices Single (Depois) | Densidade (`tris/cm²`) | Build (`s`) |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `estrutura` | 1× | 3.491.192 | **1.324.570** | -62,1% | 1.324.570 | 663.010 | 29,1 → 11,1 | 96,1 → 38,0 |
| `asa` | 2× | 1.845.842 | **491.374** | -73,4% | 982.748 | 245.763 | 47,4 → 12,6 | 5,95 → 1,73 |
| `caixa` | 1× | 838.620 | **372.313** | -55,6% | 372.313 | 186.514 | 7,7 → 3,4 | 7,30 → 2,83 |
| `elmo` | 1× | 647.134 | **157.206** | -75,7% | 157.206 | 78.671 | 192,4 → 46,8 | 6,93 → 1,12 |
| `peitoral` | 1× | 633.514 | **165.654** | -73,9% | 165.654 | 82.865 | 97,6 → 25,5 | 6,26 → 1,25 |
| `perneira` | 2× | 525.766 | **285.540** | -45,7% | 571.080 | 142.816 | 63,9 → 34,7 | 3,60 → 1,97 |
| `saiote` | 1× | 488.870 | **186.150** | -61,9% | 186.150 | 93.117 | 103,4 → 39,4 | 5,55 → 2,12 |
| `arco` | 1× | 402.668 | **178.940** | -55,6% | 178.940 | 89.488 | 131,2 → 58,5 | 3,02 → 1,23 |
| `ombreira` | 2× | 376.492 | **80.076** | -78,7% | 160.152 | 40.058 | 83,9 → 17,9 | 3,13 → 0,67 |
| `coxal` | 2× | 334.848 | **86.468** | -74,2% | 172.936 | 43.256 | 57,9 → 15,0 | 3,04 → 0,79 |
| `bracelete` | 2× | 260.780 | **72.406** | -72,2% | 144.812 | 36.247 | 111,2 → 30,9 | 2,20 → 0,61 |
| `dorsal` | 1× | 238.882 | **60.960** | -74,5% | 60.960 | 30.496 | 68,8 → 17,6 | 1,94 → 0,55 |
| `cinturao` | 1× | 184.962 | **75.232** | -59,3% | 75.232 | 37.660 | 77,3 → 31,4 | 0,79 → 0,31 |
| `flecha` | 1× | 133.308 | **29.198** | -78,1% | 29.198 | 14.611 | 128,6 → 28,2 | 1,50 → 0,25 |
| `manopla` | 2× | 60.616 | **37.590** | -38,0% | 75.180 | 18.813 | 76,1 → 47,2 | 0,26 → 0,10 |
| **Total single-side** | — | **10.463.494** | **3.603.677** | **-65,6%** | — | **1.803.385** | — | **173,5 → 54,8** |

**Triângulos visíveis por forma (apenas armadura, contando nós espelhados):**
- **Montada:** `9.002.050` → **`2.752.110` (`-69,4%`)**, `116` primitivas.
- **Objeto:** `13.029.218` → **`4.284.818` (`-67,1%`)**, `133` primitivas.
- **Caixa:** `838.620` → **`372.313` (`-55,6%`)**, `11` primitivas.

### 2.3 Distribuição por Tipo de Detalhe (18 categorias)

| Categoria | Baseline (tris) | % | Otimizado LOD0 (tris) | % | Redução |
| --- | ---: | ---: | ---: | ---: | ---: |
| `plates_chased_top` | 2.383.082 | 22,78% | **973.529** | 27,01% | -59,1% |
| `plates_bevel_rings` | 1.607.034 | 15,36% | **435.548** | 12,09% | -72,9% |
| `plates_plain_top` | 1.448.985 | 13,85% | **390.358** | 10,83% | -73,1% |
| `plate_rims` | 964.412 | 9,22% | **257.314** | 7,14% | -73,3% |
| `custom_or_modifiers` | 903.816 | 8,64% | **563.622** | 15,64% | -37,6% |
| `feathers_primaries` | 841.632 | 8,04% | **243.588** | 6,76% | -71,1% |
| `feathers_small` | 460.266 | 4,40% | **49.066** | 1,36% | -89,3% |
| `feathers_coverts` | 429.264 | 4,10% | **97.344** | 2,70% | -77,3% |
| `ribbons_and_scrolls` | 391.214 | 3,74% | **147.868** | 4,10% | -62,2% |
| `feathers_secondaries` | 300.696 | 2,87% | **82.892** | 2,30% | -72,4% |
| `plates_bottom_inner` | 222.209 | 2,12% | **86.428** | 2,40% | -61,1% |
| `plates_bottom_cap` | 129.458 | 1,24% | **41.619** | 1,15% | -67,9% |
| `native_bezier_curves` | 127.084 | 1,21% | **104.588** | 2,90% | -17,7% |
| `lathes` | 115.524 | 1,10% | **66.824** | 1,85% | -42,2% |
| `ellipsoids_balls` | 67.402 | 0,64% | **27.534** | 0,76% | -59,1% |
| `rivets_and_studs` | 52.560 | 0,50% | **22.656** | 0,63% | -56,9% |
| `tubes` | 20.484 | 0,20% | **13.560** | 0,38% | -33,8% |
| `gems_and_bezels` | 1.728 | 0,02% | **1.152** | 0,03% | -33,3% |

### 2.4 Redução de Arestas Planas-Curtas (Top 15 Objetos)

| Objeto | Antes (tris) | Depois (tris) | Redução | Plano `<1°` & `<2,5mm` | Aresta mediana |
| --- | ---: | ---: | ---: | ---: | ---: |
| `estrutura_corpo` | 2.064.171 | 871.546 | -57,8% | 65,3% → 35,5% | 1,79 → 1,64 mm |
| `estrutura_pernas` | 1.136.451 | 425.246 | -62,6% | 53,5% → 22,7% | 1,95 → 3,66 mm |
| `asa_braco` | 701.858 | 163.790 | -76,7% | 52,0% → 16,7% | 1,53 → 3,45 mm |
| `elmo` | 647.134 | 157.206 | -75,7% | 68,9% → 46,6% | 0,88 → 2,09 mm |
| `peitoral` | 633.514 | 165.654 | -73,9% | 68,1% → 11,2% | 1,27 → 2,97 mm |
| `saiote` | 488.870 | 186.150 | -61,9% | 59,8% → 27,9% | 1,22 → 1,18 mm |
| `perneira` | 425.028 | 260.194 | -38,8% | 28,3% → 18,1% | 1,77 → 2,32 mm |
| `arco` | 402.668 | 178.940 | -55,6% | 61,3% → 40,1% | 1,38 → 2,17 mm |
| `caixa_corpo` | 384.053 | 140.508 | -63,4% | 19,4% → 18,7% | 3,16 → 6,33 mm |
| `caixa_frente` | 342.872 | 192.348 | -43,9% | 21,6% → 20,3% | 2,13 → 2,24 mm |
| `coxal` | 334.848 | 86.468 | -74,2% | 60,1% → 12,6% | 1,63 → 3,87 mm |
| `estrutura_cauda` | 290.570 | 27.778 | -90,4% | 60,1% → 15,5% | 2,21 → 7,19 mm |
| `ombreira` | 270.120 | 56.636 | -79,0% | 67,4% → 4,4% | 1,42 → 3,50 mm |
| `bracelete` | 260.780 | 72.406 | -72,2% | 48,6% → 21,0% | 1,22 → 1,52 mm |
| `dorsal` | 230.722 | 55.520 | -75,9% | 65,2% → 7,1% | 1,59 → 3,87 mm |

---

## 3. Estratégias Aplicadas (Sem Decimação Global)

1. **Amostragem de contorno adaptativa à curvatura (`kit.adaptive()`):** ativada em `DETAIL = 0,5` com proteção explícita de cantos vivos (`>= 10°` + flancos finos adjacentes para preservar miters de chanfro); trechos retos relaxam até `~7,5 mm` enquanto curvas fechadas mantêm o passo fino original.
2. **Perfis de chanfro e grades de tampo seletivos (`kit.slab()`):** `prof = 5` para `bevel >= 3 mm` e `prof = 4` para chanfros menores (`3` no Lite); tampo liso limitado a `min(max(g_raw·2.0, 3,2 mm), g_raw·2.4)` para manter suave a lavagem de AO por vértice em peças pequenas (`elmo`, medalhão) e eliminar excesso em placas grandes; verso interno (`g_bot`) em `>= 8,5 mm`.
3. **Sulcos usinados com garantia anti-serrilhado de Delaunay (`common.groove_guides()`):** reduzido de 13 para 9 fileiras alinhadas exatamente aos joelhos do fundo (`±0,42`), meio de parede (`±0,72`) e lábios (`±1,02`), com passo longitudinal `0,52·w` estritamente abaixo do limite teórico de inversão de aresta de Delaunay (`dx < 2·dy_min = 0,60·w`).
4. **Penas por papel hierárquico (`wings._vane_section`, `feather`, `_statue_feather`):** 4 tiers (`primary`, `secondary`, `covert`, `small`). Todas as penas visíveis da asa (`primary`, `secondary`, `covert`) preservam os **6 pares exatos de colunas nas paredes de sulco em ambas as faces** (já que as coberturas traseiras mostram a face `-z` na vista posterior), economizando 60% longitudinalmente em estações suaves e limpando o verso oculto apenas em `small` (cauda, tornozelo, cascos).
5. **Frisos, revoluções, curvas Bézier e relevo escultórico:** `_keep_samples(turn_deg=4.2°, far=5 mm, dk=0.045)`, domo `seg=10/12`, remoção da inflação cega de `1,5×` em `lathe`/`tube`/`ellipsoid`, `plate_rivets` com `seg=10`, grade explícita `grid=step*1.15` em `relief._cast()` para o alto-relevo do centauro, placas planas esparsas em `box.py` e reconstrução limpa de `_frame()` por loops externo/interno explícitos.
6. **Preservação da malha nativa (`native.py`):** `make_open_surface_object` manteve perímetro uniforme (`resample`) antes de `SOLIDIFY + BEVEL` para evitar triângulos estreitos que criariam arestas non-manifold no chanfro nativo.
7. **Níveis de Detalhe (3 tiers procedurais em `build_sagittarius.py`):** suporte a `--medium` (`--medium-detail 1.35`) além de `--out` (`0.5`) e `--lite` (`2.8`), sempre reconstruindo a geometria no espaço de folha sem decimação destrutiva.

> **Nota sobre a variante EX:** como `kit.py`, `common.py`, `wings.py`, `frame.py`, `box.py` e `weapons.py` são compartilhados, um build de diagnóstico `--variant ex` confirmou queda proporcional (`9,06M → 3,20M`, `-64,6%`) e redução das aberturas herdadas das peças não migradas a `kit.premium` (ex.: `peitoral` EX `496 → 88` aberturas, `elmo` EX `754 → 256`). Os arquivos `sagittarius-ex*.glb` não foram substituídos nesta branch por ainda aguardarem migração para `kit.premium` e políticas próprias de auditoria estrita.

---

## 4. Auditoria em Três Estágios (Base → Depsgraph → GLB Pós-Draco)

| Estágio / Arquivo | Tris | Disco | `wOpen` | `nonman` | `flip` | `looseV` | `degen` | `zeroN` | `N-vs-wind` | Status |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Stage 1+2 (Depsgraph, LOD0) | 3.603.677 | — | 1.188* | 1.559* | 186* | 0 | 0 | 0 | 440 | `CRITICAL=0` |
| Stage 3 GLB Baseline (Full) | 10.463.494 | 19,33 MiB | 31.968 | 6.286 | 0 | 0 | 475 | 4 | 3.052 | 8 críticos (legado + `flecha`/`peitoral`) |
| **Stage 3 GLB LOD0 (Full)** | **3.603.677** | **8,97 MiB** | **11.307** | **1.563** | **0** | **0** | **68** | **0** | **764** | **-75,1% nonman, -85,7% degen, 0 zeroN** |
| **Stage 3 GLB LOD1 (Medium)** | **1.376.779** | **4,60 MiB** | **10.121** | **1.126** | **0** | **0** | **8** | **0** | **699** | **-82,1% nonman, -98,3% degen, 0 zeroN** |
| **Stage 3 GLB LOD2 (Lite)** | **1.028.875** | **3,80 MiB** | **5.169** | **232** | **0** | **0** | **6** | **0** | **360** | **-96,3% nonman, -98,7% degen, 0 zeroN** |

*\*Todos os contadores não nulos em Stage 1+2 pertencem exclusivamente aos 5 objetos legados ainda não migrados (`caixa_corpo`, `caixa_frente`, `caixa_tampa`, `estrutura_corpo`, `estrutura_pernas`), todos muito abaixo do teto histórico. As 11 peças vestidas + armas apresentam **zero** arestas abertas, não-manifold, degeneradas ou invertidas em Stage 1+2, e no Stage 3 a `flecha` caiu de 100 `wOpen` / 40 `nonman` para **0 / 0**.*

**Por que a topologia pós-Draco melhorou drasticamente?** A eliminação de arestas submilimétricas (`< 0,5 mm`) reduziu colapsos induzidos pela quantização Draco de 16 bits (`q = 0,006–0,027 mm`), derrubando faces degeneradas em `-85,7%`, zerando normais nulas (`4 → 0`) e cortando desvios `N-vs-wind` em `-75,0%`.

---

## 5. Benchmarks no Visualizador Web (Three.js)

Coletados com `tools/qa/perf-benchmark.mjs` em máquina livre, medindo cada forma (`montada`, `objeto`, `caixa`) e 4 resoluções (`720p`, `1080p`, `1440p`, `4K HiDPI 3840×2160`).

### 5.1 Carregamento, Draw Calls, Vértices e Memória (1080p)

| Perfil | Forma | Ready (`ms`) | Fetch (`ms`) | Draw Calls | Frame Tris | Vértices Únicos (cena) | Geo GPU (`MB`) | Geo CPU+GPU (`MB`) | VRAM Total (`MB`) | JS Heap (`MB`) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Baseline Full** | `montada` (cold) | 2.811 | 39,4 | 302 | 21.373.146 | 6.381.100 | 327,61 | 655,22 | 565,64 | 343,6 |
| **Baseline Full** | `objeto` (warm) | 1.368 | 21,3 | 322 | 28.339.210 | 6.381.100 | 327,61 | 655,22 | 565,64 | 688,7 |
| **Baseline Full** | `caixa` (warm) | 1.313 | 20,5 | 78 | 3.974.206 | 6.381.100 | 327,61 | 655,22 | 565,64 | 353,4 |
| **Otimizado LOD0** | `montada` (cold) | **2.261** | **14,0** | 302 | **8.217.590** | **2.748.695** | **138,26** | **276,51** | **376,28** | **157,1** |
| **Otimizado LOD0** | `objeto` (warm) | **717** | **11,9** | 322 | **10.855.850** | **2.748.695** | **138,26** | **276,51** | **376,28** | **309,9** |
| **Otimizado LOD0** | `caixa` (warm) | **671** | **12,3** | 78 | **3.041.592** | **2.748.695** | **138,26** | **276,51** | **376,28** | **304,7** |
| **Otimizado LOD1 Med** | `montada` (cold) | **2.230** | **8,7** | 302 | **4.267.542** | **1.531.900** | **75,64** | **151,27** | **313,66** | **97,6** |
| **Otimizado LOD1 Med** | `objeto` (warm) | **467** | **7,1** | 322 | **5.440.576** | **1.531.900** | **75,64** | **151,27** | **313,66** | **178,8** |
| **Otimizado LOD1 Med** | `caixa` (warm) | **444** | **7,1** | 78 | **2.641.014** | **1.531.900** | **75,64** | **151,27** | **313,66** | **176,2** |
| **Baseline Lite** | `montada` (cold) | 2.013 | 10,0 | 157 | 1.606.054 | 1.130.695 | 55,31 | 110,63 | 205,79 | 75,3 |
| **Baseline Lite** | `objeto` (warm) | 468 | 7,4 | 167 | 2.179.232 | 1.130.695 | 55,31 | 110,63 | 205,79 | 139,6 |
| **Otimizado LOD2 Lite** | `montada` (cold) | **1.962** | **7,6** | 157 | **1.076.774** | **870.843** | **42,12** | **84,24** | **192,59** | **59,0** |
| **Otimizado LOD2 Lite** | `objeto` (warm) | **497** | **5,9** | 167 | **1.533.119** | **870.843** | **42,12** | **84,24** | **192,59** | **109,4** |
| **Otimizado LOD2 Lite** | `caixa` (warm) | **317** | **5,8** | 45 | **433.832** | **870.843** | **42,12** | **84,24** | **192,59** | **154,8** |

*Nota sobre `drawCalls` e `frameTriangles`:* os draw calls permanecem idênticos (`302` Montada / `322` Objeto em Full, somando passes principal + pré-passo de profundidade/normais do GTAO; `157`/`167` no Lite sem GTAO) porque preservamos integralmente a hierarquia de 43 nós articulados e o sistema de desmontagem/animação peça a peça. O corte de `frameTriangles` (`21,37M → 8,22M` na Montada; `28,34M → 10,86M` no Objeto) alivia diretamente o vertex shading e a rasterização de micro-triângulos em ambos os passes.

### 5.2 Desempenho Multi-Resolução (`mean`, `p50`, `p95`, `max` e VRAM)

| Perfil | Forma | Resolução | Buffer | Mean (`ms`) | p50 (`ms`) | p95 (`ms`) | Max (`ms`) | FPS | VRAM (`MB`) |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline Full | `montada` | 720p | `1326×746` | 5,56 | 5,60 | 5,70 | 5,70 | 180,0 | 474,65 |
| Baseline Full | `montada` | 1080p | `1920×1080` | 5,56 | 5,60 | 5,70 | 5,70 | 180,0 | 565,64 |
| Baseline Full | `montada` | 1440p | `2560×1440` | 5,56 | 5,60 | 5,60 | 5,70 | 180,0 | 700,99 |
| Baseline Full | `montada` | **4K HiDPI** | `3840×2160` | **9,02** | **11,00** | **11,20** | 16,70 | **110,8** | **1.087,72** |
| Baseline Full | `objeto` | 1440p | `2560×1440` | 5,66 | 5,60 | 5,70 | 11,20 | 176,7 | 700,99 |
| Baseline Full | `objeto` | **4K HiDPI** | `3840×2160` | **9,80** | **11,10** | **11,20** | **22,30** | **102,0** | **1.087,72** |
| **Otimizado LOD0** | `montada` | 720p | `1326×746` | 5,56 | 5,60 | 5,60 | 5,70 | 180,0 | **285,29** |
| **Otimizado LOD0** | `montada` | 1080p | `1920×1080` | 5,56 | 5,60 | 5,70 | 5,90 | 180,0 | **376,28** |
| **Otimizado LOD0** | `montada` | 1440p | `2560×1440` | 5,56 | 5,60 | 5,70 | 5,80 | 180,0 | **511,63** |
| **Otimizado LOD0** | `montada` | **4K HiDPI** | `3840×2160` | **7,41** | **5,60** | **11,20** | 16,80 | **135,0** | **898,36** |
| **Otimizado LOD0** | `objeto` | 1440p | `2560×1440` | **5,56** | 5,60 | 5,70 | **5,70** | **180,0** | **511,63** |
| **Otimizado LOD0** | `objeto` | **4K HiDPI** | `3840×2160` | **7,79** | **5,60** | **11,20** | **16,70** | **128,4** | **898,36** |
| **Otimizado LOD1 Med** | `montada` | **4K HiDPI** | `3840×2160` | **6,69** | **5,60** | **11,20** | 16,70 | **149,6** | **835,74** |
| **Otimizado LOD1 Med** | `objeto` | **4K HiDPI** | `3840×2160` | **6,84** | **5,60** | **11,10** | 16,60 | **146,2** | **835,74** |
| **Otimizado LOD2 Lite** | `montada`/`objeto` | **4K HiDPI** | `3095×1741` | **5,56** | **5,60** | **5,70** | **5,80** | **180,0** | **407,56** |

*Destaque em 4K HiDPI:* a mediana (`p50`) caiu de `11,0–11,1 ms` para **`5,60 ms`** (metade do tempo de quadro!) e o pico (`max` no Objeto) caiu de `22,30 ms` para **`16,70 ms`**, eliminando completamente os micro-engasgos na 1440p (`176,7 → 180,0 fps`, `max 11,2 → 5,7 ms`).

---

## 6. Comparações Visuais com Câmeras Idênticas e Lições de QA

### 6.1 Regressões Reais Capturadas pela Inspeção Visual (v1 → v2)

A primeira versão da otimização (`2,79M` tris) passou em **100%** das auditorias automáticas (`CRITICAL=0`), porém a inspeção visual pixel a pixel das 9 câmeras idênticas revelou 3 regressões reais que foram imediatamente corrigidas:

1. **Serrilhado diagonal nos sulcos usinados (`estrutura`, abdome do `peitoral`, `arco`):** relaxar o passo longitudinal de `groove_guides()` para `1,9·w` violou o limite de Delaunay (`dx < 2·dy_min`), fazendo a triangulação cruzar o fundo do sulco em zigue-zague. **Correção:** passo uniforme `0,52·w < 0,60·w` com 9 fileiras alinhadas — sulcos 100% lisos confirmados em close-up.
2. **Suavização dos canais na face traseira das coberturas da `asa`:** omitir colunas de sulco na face `-z` em `tier='covert'` removeu os sulcos visíveis na vista posterior (`close-asa`). **Correção:** preservação das 6 colunas de parede de sulco em ambas as faces para `primary`, `secondary` e `covert` — canais duplos restaurados com nitidez idêntica ao baseline.
3. **Facetas no alto-relevo do centauro da Caixa de Pandora (`caixa-frente`):** `relief._cast()` desloca o tampo verticalmente em até `30 mm` sem `guides`; ao herdar o grid largo de placa lisa (`3,4 mm`), perdeu suavidade. **Correção:** `grid=step*1.15` explícito em `_cast()` e `grid=0.014` na porta frontal — além de restaurar o alto-relevo, o novo `_frame()` eliminou uma mancha escura pré-existente no canto superior esquerdo do baseline.

### 6.2 Resultado Final nas 9 Câmeras Determinísticas (v2 vs. Baseline Full)

| Cena | Câmera / Foco | PSNR (`dB`) | `meanAbsRGB` | Inspeção Visual Lado a Lado |
| --- | --- | ---: | ---: | --- |
| `montada-frente` | Corpo inteiro frente | 32,37 | 1,534 | Indistinguível (diferença residual concentrada no fundo estrelado animado) |
| `montada-costas` | Corpo inteiro costas / asas | 27,80 | 3,303 | Indistinguível; sulcos das penas primárias e coberturas perfeitos |
| `close-peitoral` | Macro peitoral + abdome | 31,00 | 2,583 | Indistinguível; volutas, medalhão, gola e sulcos abdominais lisos |
| `close-elmo` | Macro elmo + ombreiras | 31,06 | 1,973 | Indistinguível; crista em lança, lira barroca e asas laterais íntegros |
| `close-asa` | Macro asas traseiras | 24,34 | 6,075 | Indistinguível na forma e sulcos; leve variação especular/estrelas |
| `close-perneira` | Macro perneira + arco | 29,29 | 2,428 | Indistinguível; volutas em S, joelho e arco espiralado espelhados |
| `objeto-perfil` | Totem Centauro perfil | 28,85 | 2,311 | Indistinguível; barding, pernas, cauda e asas sem artefatos |
| `close-estrutura` | Macro barding do cavalo | 29,35 | 2,474 | Indistinguível; linhas de chama gravadas e rebites nítidos |
| `caixa-frente` | Macro Caixa de Pandora | 24,98 | 3,559 | **Superior ao baseline** (moldura superior esquerda sem mancha de dobra) |

**QA oficial do site (`tools/qa/viewer-shots.mjs`):** `0 fireflies`, `0 erros de página`, `180 fps` e `ready in 0.6 s` em todas as cenas testadas (`caixa`, `classica-objeto`, `classica-montada`, `classica-perto`, `classica-elmo`, `classica-perneira-e`, `classica-asa-e`, `classica-costas`). Testes unitários (`npm test`): **17/17 OK**.

---

## 7. Recomendações de LOD para o Visualizador Web

| Nível | `DETAIL` | Tris | GLB | VRAM 1080p | Uso Recomendado |
| --- | ---: | ---: | ---: | ---: | --- |
| **LOD0 Full** | `0,5` | `3,60M` | `8,97 MiB` | `376 MB` | Desktop com GPU dedicada e inspeção macro de close-up (zero perda perceptível) |
| **LOD1 Medium** | `1,35` | `1,38M` | `4,60 MiB` | `314 MB` | Notebooks/GPUs integradas ou carga progressiva instantânea (`467 ms`) antes de promover para LOD0 |
| **LOD2 Lite** | `2,8` | `1,03M` | `3,80 MiB` | `193 MB` | Dispositivos móveis e ambientes de baixa VRAM (`< 200 MB`, `180 fps` em 4K) |
