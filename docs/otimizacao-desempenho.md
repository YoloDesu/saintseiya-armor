# Análise de desempenho e decisões de otimização

Dezembro de 2026. Diagnóstico completo das causas de *stutters*, travamentos, consumo elevado de RAM/VRAM e gargalos de GPU/CPU no visualizador 3D — com foco em **otimizações sem perda de fidelidade visual**, partindo de medições reais no hardware de desenvolvimento (**AMD Radeon RX 9070 XT + AMD Ryzen 5 9600X + 32 GB RAM**) e projetando o comportamento para desktops/notebooks com GPU integrada e celulares.

> **Escopo deste documento:** registro de análise técnica e matriz de decisões arquiteturais (ADRs) para execução futura. Nenhuma otimização abaixo foi aplicada nesta etapa.

> **Nota de 17/12/2026:** a versão EX e a troca de versão no site foram removidas. As medições e propostas abaixo que envolvem `sagittarius-ex*.glb`, `swapVersion` ou o pico duplo da troca ficam como registro histórico.

---

## 1. Resumo executivo

A build atual sustenta **180 fps** em órbita estacionária em `1600×1000` (`dpr=1`) na RX 9070 XT, mas apresenta **travamentos perceptíveis até nessa máquina topo de linha**:

1. **Passar o mouse sobre a armadura** dispara *raycast* força-bruta em JavaScript contra até **13,52 milhões de triângulos** a cada `90 ms`, bloqueando a *main thread* por **65–90,5 ms** por evento no Ryzen 5 9600X (queda instantânea para ~11 fps).
2. **Logo após a tela de carregamento sumir**, o visualizador congela por **até 344,6 ms** (cold boot) ou **94,4 ms** (warm) devido à captura síncrona de 3 miniaturas (`renderThumbs`), readbacks GPU→CPU (`drawImage` + `toDataURL`), compilação preguiçosa de shaders e entrada tardia do pedestal.
3. **Multiplicação excessiva de geometria por quadro:** uma cena parada desenha **22,36 M triângulos** (Montada) ou **29,33 M** (Objeto) por causa do passe extra de GBuffer do GTAO; chega a **40,55 M** em *Detalhes Técnicos* (material `transparent + DoubleSide` desenha duas vezes) e **56,36 M** (576 draw calls) no modo *Anime* (`outline` de 13,5 M triângulos desenhado tanto no `RenderPass` quanto no `InkPass`).
4. **Custo de pixel/fillrate explode em HiDPI/4K:** em `3200×2000` (`dpr=2`), mesmo a RX 9070 XT já cai de **180 fps para 133 fps** (e `formTransition` sobe para `27,8 ms` máx) somando MSAA 4× HalfFloat, GTAO full-res (`16+16` amostras), shader do céu sem Early-Z (`30` ruídos 3D/pixel + `7` galáxias em 100% da tela) e mármore procedural (`12` ruídos 3D/pixel).
5. **Consumo de memória e classificação de hardware:** uma única armadura consome **~590 MB** só em buffers de malha (CPU + GPU) e **~1,0–1,4 GB de VRAM** em `dpr=2`, com pico duplo durante a troca de versão; notebooks com GPU integrada (8 threads, 8 GB RAM) caem em `richDevice() === true` e recebem o perfil de RX 9070 XT, enquanto celulares ainda recebem `MSAA 4× HalfFloat` hardcoded e `dpr` até `1,75`.

Todas as otimizações principais identificadas abaixo (**Ondas P0 a P2**) removem esses gargalos **sem degradar a silhueta, o ouro, os entalhes ou a nitidez em close-up**.

---

## 2. Baseline medido (RX 9070 XT + Ryzen 5 9600X + 32 GB RAM)

Medições coletadas na build de produção (`dist/saintseiya-armor/browser` + `public/models`), em Edge headless com aceleração de GPU D3D11/ANGLE (monitor/taxa alvo de 180 Hz, ~5,56 ms por quadro).

### 2.1 Tempos de quadro e travamentos medidos

| Cenário (`versao=classica`) | `readyMs` | Pior frame pós-boot (`2,5 s`) | Órbita estável (`avg / p95 / max`) | Hover mouse (`handler JS max / frame max`) | Transição de forma (`avg / max`) | Calls / Triângulos por quadro |
| --- | ---: | ---: | --- | --- | --- | ---: |
| **Montada Full** (`1600×1000`, `dpr=1`) | `3.132 ms` | **`344,6 ms`** (`2 > 100 ms`) | `5,54 / 5,6 / 5,7 ms` (180 fps) | **`81,3 ms` / `83,4 ms`** (`6 > 33 ms`) | `5,62 / 33,3 ms` | `300` / `22,36 M` |
| **Montada Full HiDPI** (`3200×2000`, `dpr=2`) | `1.510 ms`* | **`94,4 ms`** (`1 > 50 ms`) | `7,25 / 11,2 / 16,7 ms` (133 fps) | **`65,6 ms` / `66,8 ms`** (`6 > 33 ms`) | `9,16 / 27,8 ms` | `300` / `22,36 M` |
| **Montada Lite** (`1600×1000`, `dpr=1`) | `719 ms`* | `49,9 ms` (`1 > 33 ms`) | `5,55 / 5,6 / 5,7 ms` (180 fps) | `12,2 ms` / `11,1 ms` (`0 > 16 ms`) | `5,56 / 11,1 ms` | `156` / `1,54 M` |
| **Objeto Full** (`1600×1000`, `dpr=1`) | — | — | `5,55 / 5,7 / 5,7 ms` | **`90,5 ms` / `88,9 ms`** (`8 > 33 ms`) | — | `320` / `29,33 M` |
| **Objeto Full — Modo Anime** | — | — | `5,98 / 5,7 / 50,0 ms` (troca) | — | — | **`576` / `56,36 M`** |
| **Objeto Full — Detalhes Técnicos** | — | — | `5,59 / 5,6 / 16,7 ms` (troca) | — | — | **`412` / `40,55 M`** |
| **Troca de versão (`EX → Clássica Full`)** | — | — | pico de **`50,0 ms`** (`2 > 33 ms`) | — | — | — |

*\*Cargas subsequentes na mesma instância do navegador, já com cache HTTP e shaders compilados aquecidos.*

### 2.2 Inventário de geometria e memória dos GLBs

Os GLBs exportam `POSITION` (Float32 após decode Draco), `NORMAL` (Float32 após decode), `COLOR_0` (`VEC4 UNSIGNED_SHORT` normalizado, 8 B/vértice) e índices (`Uint16`/`Uint32`). O Three.js mantém os `TypedArrays` decodificados na RAM da CPU **e** envia cópias para VBOs/IBOs na VRAM.

| Arquivo | Disco | Nós / Primitivas | Vértices | Triângulos (arquivo) | Triângulos visíveis (com espelhamento) | Buffers decodificados (CPU + GPU) |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| `sagittarius-classic.glb` | `20,51 MB` | `43` / `97` | `5.813.208` | `10.646.636` | Montada `10,03 M` · Objeto `13,52 M` · Caixa `0,84 M` | `~295 MB` × 2 = **`~590 MB`** |
| `sagittarius-classic-lite.glb` | `5,03 MB` | `43` / `97` | `909.677` | `1.453.613` | Montada `1,21 M` · Objeto `1,79 M` · Caixa `0,14 M` | `~40 MB` × 2 = **`~80 MB`** |
| `sagittarius-ex.glb` | `19,05 MB` | `43` / `95` | `5.027.729` | `9.057.859` | Montada `7,55 M` · Objeto `11,04 M` · Caixa `0,84 M` | `~251 MB` × 2 = **`~502 MB`** |
| `sagittarius-ex-lite.glb` | `5,09 MB` | `43` / `95` | `904.578` | `1.407.271` | Montada `1,09 M` · Objeto `1,67 M` · Caixa `0,14 M` | `~40 MB` × 2 = **`~79 MB`** |
| `pedestal.glb` | `1,95 MB` | `13` / `15` | `659.057` | `1.146.262` | `1,15 M` (todos os modos exceto Blueprint) | `~34 MB` × 2 = **`~68 MB`** |
| `pedestal-lite.glb` | `0,70 MB` | `13` / `15` | `195.273` | `328.440` | `0,33 M` | `~9 MB` × 2 = **`~19 MB`** |

**Distribuição dos maiores consumidores na Clássica Full (após espelhamento dos pares):**

| Conjunto | Triângulos (1 lado) | Multiplicador | Triângulos em cena | Draw calls | Participação na forma Objeto |
| --- | ---: | ---: | ---: | ---: | ---: |
| `asa` (braço + raiz + 17 penas) | `1.993.966` | `×2` | `3.987.932` | `46` | **29,5%** |
| `estrutura` (só na forma Objeto) | `3.491.192` | `×1` | `3.491.192` | `12` | **25,8%** |
| `perneira` + `sapata` | `569.782` | `×2` | `1.139.564` | `12` | **8,4%** |
| `caixa` (só na forma Caixa) | `838.620` | `×1` | `838.620` | `11` | — (`100%` na Caixa) |
| `coxal` | `334.848` | `×2` | `669.696` | `8` | **5,0%** |
| `ombreira` + `lames` | `317.472` | `×2` | `634.944` | `12` | **4,7%** |
| `peitoral` | `614.902` | `×1` | `614.902` | `4` | **4,5%** |
| Demais 8 conjuntos (`elmo`, `bracelete`, `saiote`, `manopla`, `arco`, `dorsal`, `cinturao`, `flecha`) | `2.285.854` | `×1`/`×2` | `2.985.458` | `38` | **22,1%** |

**Framebuffers / RenderTargets em VRAM (`3200×2000`, `dpr=2`):**
- `EffectComposer` render target principal (`HalfFloatType`, `MSAA 4×` + depth 24-bit 4×): `~307 MB`
- Ping-pong do `EffectComposer` + `UnrealBloomPass` mip chain: `~170 MB`
- `GTAOPass` (`normalRenderTarget` HalfFloat + depthStencil + `gtaoRenderTarget` + `pdRenderTarget`): `~180 MB`
- Shadow Map `4096×4096` (depth 24/32-bit): `~64 MB`
- **Total de render targets:** `~720 MB` de VRAM. Somado aos buffers da armadura (`~295 MB`) e do pedestal (`~34 MB`), a cena passa facilmente de **`1,05–1,4 GB` de VRAM** e **`370–790 MB` de JS Heap** em HiDPI/4K.

---

## 3. Mapa de causas-raiz dos stutters e travamentos

| ID | Sintoma observado | Causa-raiz exata no código | Severidade (9070 XT / Integrada / Mobile) |
| --- | --- | --- | --- |
| **C1** | Engasgos severos ao mover o mouse ou clicar na armadura | `armor-viewer.ts` (`onMove` L882–888, `pick` L913–919): `ray.intersectObjects(this.pickables, false)` faz teste triângulo-por-triângulo em JS contra **143 malhas / até 13,52 M tris** a cada `90 ms`, sem BVH e sem pular malhas ocultas (o `Raycaster` do Three.js não checa `visible`; o filtro `.find(isShown)` roda *depois* de testar todos os triângulos). | **Crítica / Crítica / Alta (no toque)** |
| **C2** | Congelamento de `94–345 ms` logo após a página abrir e hitches de `~50 ms` ao trocar acabamento/versão | 1) `renderThumbs()` (`armor-viewer.ts` L665–669, L802–867) roda sincronamente dentro do `tick()`: renderiza as 3 formas inteiras no mesmo frame, ativa `estrutura` (3,49 M tris) e `caixa` pela primeira vez (upload súbito de VBOs), faz 3× `drawImage(webglCanvas)` (stall GPU→CPU) + 3× `toDataURL('image/webp')` na main thread + 1× `composer.render(0)`. 2) Compilação *lazy* de shaders WebGL/D3D11 (27 → 36 programas) sem `compileAsync`. 3) `pedestal.glb` (1,15 M tris) entra de forma assíncrona executando `sanitizeNormals()` em 659k vértices e forçando re-render da sombra 4096². | **Crítica / Crítica / Crítica** |
| **C3** | Queda abrupta de FPS em *Anime*, *Detalhes Técnicos*, forma *Objeto* e durante animações | 1) `GTAOPass` (`armor-viewer.ts` L179) renderiza a cena inteira pela 2ª vez a cada quadro (`22,36 M` Montada, `29,33 M` Objeto). 2) No modo *Anime*, `outline.visible = true` (`materials.ts` L310) dobra a armadura no `RenderPass` **e** também é renderizado pelo `InkPass` (`ink-pass.ts` L105) → **`56,36 M` tris / `576` draw calls/quadro**. 3) Em *Detalhes Técnicos*, `blueprintMat` usa `transparent: true` + `DoubleSide` (`materials.ts` L195), o que faz o Three.js desenhar cada malha duas vezes (`BackSide` + `FrontSide`) + passe do `InkPass` → **`40,55 M` tris / `412` draw calls/quadro**. 4) Durante transições (`moving`), soma o passe de sombra 4096² (`33–44 M` tris/quadro). | **Alta / Crítica / Crítica** |
| **C4** | Queda forte de FPS em monitores 1440p/4K/HiDPI (`dpr=2`: 180 → 133 fps na 9070 XT) | Soma de 4 gargalos de fillrate: 1) `sky.ts` (`DOME_FRAGMENT` L45–139) calcula **6× FBM 3D de 5 oitavas (30 ruídos 3D = 240 hashes/pixel) + 7 galáxias + 3 camadas de estrelas** com `depthTest: false` e `renderOrder = -1000` (desenhado *antes* da armadura → 0% Early-Z culling). 2) `GTAOPass` roda em resolução cheia (`3200×2000` × 32 amostras = `>200 M` buscas/quadro). 3) `pedestal.ts` (`stone` L71–78) avalia `3× FBM 3D` (96 hashes/pixel) todo frame. 4) `RenderTarget` principal em `HalfFloatType` + `MSAA 4×` com teto `prCap = 2,5`, e `materials.ts` usando `DoubleSide` em placas fechadas (sem backface culling de hardware). | **Média / Crítica / Crítica** |
| **C5** | Alto uso de RAM/VRAM, picos na troca de versão e risco de *WebGL Context Lost* / OOM | 1) Draco quantiza posições em 16 bits e normais em 12 bits no arquivo (`blend.py` L270–271), mas `DRACOLoader` expande tudo para `Float32` (32 bits), dobrando VRAM e bandwidth de vértice sem ganhar precisão. 2) `TypedArrays` (~295 MB) ficam retidos na RAM JS após upload. 3) `swapVersion()` (`armor-stage.ts` L184–196) chama `loadDetailed(newUrl)` *antes* de `bank.release()`, mantendo as duas versões (~550 MB CPU + ~550 MB VRAM) vivas ao mesmo tempo; `detailed.ts` ainda retém `scene` em módulo (vazando nós não usados como a 2ª `caixa`). 4) `estrutura` (33% do GLB) e `caixa` (8%) são sempre carregadas mesmo que o usuário nunca mude de forma. | **Média / Alta / Crítica** |
| **C6** | Carga inicial demorada (`3,13 s` local no 9600X; dezenas de segundos em 4G/CPU modesta) | GLB monolítico de `20,51 MB` com Draco nível 10 (decode pesado em CPU); `gltf.ts` usa o padrão `workerLimit = 4` do `DRACOLoader`; `bank.adopt()` roda `sanitizeNormals()` sincronamente sobre ~7,8 M vértices (processando as 6 peças espelhadas duas vezes na mesma `BufferGeometry`). | **Média / Alta / Crítica** |
| **C7** | Notebooks/desktops com GPU integrada travam severamente; celulares superaquecem | `richDevice()` (`armor-viewer.ts` L923–930) e `wantsLite()` (`detailed.ts` L21–29) checam apenas `pointer: coarse`, `hardwareConcurrency <= 4` e `deviceMemory <= 4`. Notebooks com Intel Iris Xe / UHD ou GPUs de entrada (8–12 threads, 8 GB RAM) caem em `rich = true` e recebem o perfil completo de RX 9070 XT. O governador `governResolution()` (`armor-viewer.ts` L467–487) para em `pr = 1,75` e nunca desliga GTAO nem reduz sombras. Além disso, `samples: 4, type: HalfFloatType` (`armor-viewer.ts` L172) está hardcoded até no perfil `lite`/mobile! | **Baixa / Crítica / Crítica** |
| **C8** | Desperdício contínuo de CPU, alocações de GC e bateria a 180 Hz parado | 1) `clothBox()` (`armor-viewer.ts` L637, L698–703) cria `new Box3()` e percorre 143 malhas com `expandByObject()` todo frame. 2) `placePieces()` chama `apply(ch)` todo frame recalculando 34 penas e a corda mesmo parado. 3) `MaterialBank` cria ~264 instâncias de `Material` (12 por peça × 22 peças) e itera todas em `bank.glow()` todo frame, impedindo batching por material. 4) `Cosmo.emit()` aloca `Vector3` e arrays temporários e `Cosmo.update()` reenvia VBOs todo frame mesmo em Blueprint. 5) `ArmorStage.loop()` roda um 2º `requestAnimationFrame` chamando `querySelectorAll('.pin')` no DOM todo frame quando pins/seleção estão ativos. 6) O loop renderiza a 180 Hz contínuos mesmo com câmera parada e aba ociosa. | **Baixa / Média / Alta (bateria/térmico)** |

---

## 4. Decisões de otimização (sem perda de fidelidade visual)

As decisões estão organizadas em **4 ondas de prioridade** (P0 a P3). Em todas elas, a regra é **zero perda visual perceptível** na distância padrão e em close-up, validada por comparação de capturas (`viewer-shots.mjs` e `render-audit.mjs`).

---

### Onda P0 — Eliminação imediata de stutters na main thread e bugs de passe

*Maior retorno por esforço; elimina quase 100% dos engasgos sentidos hoje na RX 9070 XT + Ryzen 5 9600X.*

#### D1 — Picking rápido sem raycast força-bruta (`C1`)
- **Problema:** `onMove` (`armor-viewer.ts` L882–888) e `pick` (L913–919) consomem até **90,5 ms** síncronos na main thread do 9600X testando milhões de triângulos em JS.
- **Opções avaliadas:**
  1. **`three-mesh-bvh` sobre as malhas atuais (com `firstHitOnly = true`)**: reduz o raycast de `O(N)` para `O(log N)` (< `0,2 ms`), mas construir a BVH para 5,8 M vértices no boot consome CPU e ~120–180 MB extras de RAM (ou exige pré-serializar a BVH no build).
  2. **GPU ID-Buffer picking (1×1 pixel readback ou render target reduzido de IDs sob demanda)**: precisão de pixel perfeita e independe de manter vértices na CPU (habilitando liberar os `TypedArrays` em D11!). Porém, no `pointermove`, um `readPixels` síncrono ainda exige atenção (pode ser assíncrono via `PBO` em WebGL2 ou restrito ao clique, usando proxy no hover).
  3. **Malha de colisão / proxy leve para picking** (ou usar o próprio GLB `lite` / proxies convexos simplificados ~15–30 k tris por armadura + pré-filtro `isShown(o)` e teste de `boundingSphere`/`boundingBox` antes dos triângulos) **combinado com BVH sobre o proxy** (ou GPU picking só no clique e proxy+BVH no hover).
- **Decisão recomendada:**
  - **Passo imediato (mínimo):** filtrar `isShown(o)` antes de intersectar e usar `firstHitOnly` com **`three-mesh-bvh` em malha proxy leve** (ou `GPU ID-buffer` com PBO WebGL2 para não carregar geometria extra). Entre as duas, **GPU ID-buffer sob demanda** (1 draw call por peça com cor de ID ou `WebGL2 PBO` assíncrono) tem duas vantagens únicas: **zero memória de vértice na CPU** (desbloqueia D11) e **zero custo de build de BVH**. Como alternativa puramente CPU sem pipeline WebGL extra, gerar um **proxy de picking** de ~20 k triângulos no próprio build do Blender (ou usar o `lite` + `three-mesh-bvh`, cuja BVH leva ~15 ms e ~15 MB) resolve tanto hover quanto clique em **< 0,15 ms**.
  - Além disso, desabilitar `pick()` durante `this.transitioning` e enquanto o usuário arrasta a câmera (`OrbitControls` ativo).
- **Impacto visual:** **Zero** (não altera o que é renderizado).
- **Ganho esperado:** handler de hover de `81–90 ms` → **`< 0,2 ms`** (**> 400× mais rápido**); elimina completamente os stutters ao passar o mouse em qualquer CPU.

#### D2 — Eliminar o freeze de `renderThumbs()` e a compilação lazy de shaders (`C2`)
- **Problema:** `renderThumbs()` bloqueia um único frame por até **344,6 ms** pós-boot (e ~50 ms em trocas de acabamento/versão) com 3 renders extras + 3 readbacks WebGL→Canvas2D + 3 encodes WebP + upload tardio de VBOs + compilação de shaders sob demanda.
- **Opções avaliadas:**
  1. **Pré-renderizar as miniaturas em tempo de build** (`public/thumbs/<armadura>-<versao>-<acabamento>-<forma>.webp`): 3 formas × 4 acabamentos × 2 versões = 24 WebPs de `440×200` (~8–12 KB cada, ~200 KB no total, carregados sob demanda só os 3 do acabamento ativo). **Custo em runtime: 0 ms.**
  2. **Escalonar `renderThumbs()` em 3 frames separados** usando um `WebGLRenderTarget` pequeno dedicado (`440×200`, sem MSAA, sem readback síncrono do canvas principal) e `canvas.toBlob()` assíncrono (ou `requestIdleCallback`).
- **Decisão recomendada:**
  - **Pré-renderizar miniaturas estáticas no build** (opção 1) via `tools/qa/viewer-shots.mjs` ou script dedicado, mantendo geração assíncrona escalonada (opção 2) apenas como *fallback*. Isso elimina 100% do stall pós-boot e nas trocas de acabamento/versão, e ainda evita ter que ligar `estrutura` (3,49 M tris) na VRAM quando o usuário só abriu a forma *Montada* (pré-requisito essencial para D11!).
  - **Pré-compilação de shaders:** usar `renderer.compileAsync(scene, camera)` (disponível no Three.js 0.187 via `KHR_parallel_shader_compile`) durante a tela de loading para os materiais principais (`pbr`, `toon`, `blueprint`, `ink`), evitando engasgos na primeira troca de acabamento.
- **Impacto visual:** **Zero** (miniaturas até ficam mais nítidas porque podem ser geradas em qualidade de estúdio).
- **Ganho esperado:** pico pós-boot cai de `344 ms` → **`< 16 ms`**; troca de acabamento/versão sem congelamento.

#### D3 — Corrigir multiplicação de geometria em *Anime* e *Detalhes Técnicos* (`C3`)
- **Problema:**
  - Modo *Anime*: **`56,36 M` tris / `576` draw calls** por quadro porque `outline` (`13,52 M` tris) é desenhado no `RenderPass` **e** novamente no `InkPass` (que sobrescreve materiais com `MeshNormalMaterial`!).
  - Modo *Detalhes Técnicos*: **`40,55 M` tris / `412` draw calls** porque `blueprintMat` tem `transparent: true` + `DoubleSide` com `forceSinglePass: false`, dobrando os desenhos do `RenderPass`.
- **Opções avaliadas:**
  1. **Em *Anime*:** (a) ocultar `outline` durante o `InkPass` (já corta de `56,4 M` para `42,8 M`, simples mas ainda dobra o `RenderPass`), **ou** (b) eliminar o mesh `outline` geométrico por completo e reforçar o limiar/espessura de borda de profundidade no próprio `InkPass` (corta de **`56,4 M` para `28,2 M`** — menos 50% dos triângulos e menos 143 meshes na cena!).
  2. **Em *Detalhes Técnicos*:** definir `blueprintMat.forceSinglePass = true` (ou `transparent: false` se a opacidade 0,92 sobre fundo `#07101d` for visualmente equivalente com cor ajustada), cortando de **`40,55 M` para `27,04 M`** (menos 33% dos triângulos e 132 draw calls).
- **Decisão recomendada:**
  - Aplicar `blueprintMat.forceSinglePass = true` (ou opaco com validação lado a lado no `viewer-shots.mjs` cena `desenho-tecnico`).
  - No *Anime*, ocultar `outline` durante o `InkPass` imediatamente (zero mudança visual, pois o `outline` já ficava atrás das normais da silhueta e só corrompia a borda!) e avaliar na comparação lado a lado (`anime.png`) substituir o hull geométrico pelo próprio `InkPass` (halving draw calls e triângulos).
- **Impacto visual:** **Zero** (no *Anime*, remover `outline` do `InkPass` até limpa a leitura da profundidade).
- **Ganho esperado:** `-24%` a `-50%` de triângulos no *Anime* (`56,4 M → 28,2 M`) e `-33%` no *Blueprint* (`40,5 M → 27,0 M`).

#### D4 — Limpeza do loop por quadro na CPU (`C6`, `C8`)
- **Problema:** trabalho desnecessário a 180 Hz na main thread + `sanitizeNormals()` duplicado no carregamento.
- **Decisões recomendadas:**
  1. **Cachear `clothBox()`** (`armor-viewer.ts` L637, L698): recalcular apenas quando `moving === true` ou `swapModel`/`snapTo`, reusando uma única `Box3` pré-alocada (elimina 143 travessias/frame = ~25.700 travessias/s a 180 fps).
  2. **Dirty flag em `placePieces()` e `apply(ch)`** (`armor-viewer.ts` L619, L672): só atualizar matrizes/penas/corda quando `moving` ou `this.piecesDirty` for verdadeiro.
  3. **Unificar o loop de projeção de pins (`ArmorStage.loop`)** (`armor-stage.ts` L239–266): substituir o 2º `requestAnimationFrame` por um callback opcional no fim do `tick()` (executado só quando a câmera ou as peças se moveram) e cachear `Map<string, HTMLElement>` dos pins em vez de chamar `querySelectorAll('.pin')` 180×/s.
  4. **`Cosmo` sem alocações por partícula** (`cosmo.ts` L68–116): usar `Vector3` scratch pré-alocado, escrever `pos[j] = ...` direto sem criar arrays `[x, y, z]`, e pular `update()` + upload de GPU (`needsUpdate`) quando `points.visible === false` ou todas as partículas estiverem com `life <= 0`.
  5. **`sanitizeNormals()` sem duplicação** (`materials.ts` L263, L358): usar um `WeakSet<THREE.BufferGeometry>` para não reescanear geometrias compartilhadas pelas peças espelhadas (corta o custo do `adopt()` pela metade de imediato) — e futuramente eliminar o scan em runtime para GLBs que trazem `0` normais nulas comprovadas no `verify_glb()` (já garantido hoje nos 32 nós vestidos; falta apenas limpar os 4 vértices residuais de `estrutura_pernas`).
- **Impacto visual:** **Zero** (matematicamente idêntico).
- **Ganho esperado:** menos pressão de GC, redução de ~50% no tempo de `bank.adopt()`, e eliminação de jank sutil durante rotação com pins ligados ou em CPUs de baixo clock.

---

### Onda P1 — Redução de custo de GPU (fillrate, shaders e draw calls) sem perda visual

*Essencial para sustentar 60–180 fps em 1440p/4K/HiDPI na RX 9070 XT e viabilizar fluidez em GPUs intermediárias/integradas.*

#### D5 — Otimizar o céu procedural (`sky.ts`) com Early-Z + pré-bake em CubeMap (`C4`)
- **Problema:** `DOME_FRAGMENT` executa **30 avaliações de ruído 3D (`240 hashes`) + 7 galáxias + 3 camadas de estrelas** em **100% dos pixels da tela** (inclusive atrás da armadura e do pedestal, por usar `depthTest: false` e `renderOrder = -1000`).
- **Opções avaliadas:**
  1. **Apenas habilitar Early-Z** (desenhar o céu *depois* dos opacos com `depthTest: true`, `depthFunc: THREE.LessEqualDepth`, `gl_Position.z = gl_Position.w` no vertex shader): economiza 15–45% dos fragmentos (os cobertos pela armadura/pedestal), mas ainda paga 240 hashes/pixel no fundo inteiro todo frame.
  2. **Pré-assar o céu estático em CubeMap (`1024²` ou `2048²` por face, `HalfFloat`) uma única vez na inicialização** (renderizando o mesmo `DOME_FRAGMENT` com `CubeCamera` em `t = 0`), e durante o runtime apenas **girar o skybox** (`dome.rotation.y`) + modular o brilho por `1.0 + uCosmo * 0.55` + manter o `Points` das estrelas cintilantes por cima! O giro sutil dos braços das 7 galáxias (`spin * 0.04 rad/s`, ~2°/s) pode ser feito com 7 quads/sprites leves orientados na esfera celeste ou mantido no CubeMap estático (a olho nu a rotação do céu já dá movimento).
- **Decisão recomendada:** **Pré-bake em CubeMap (opção 2) + Early-Z (opção 1)**.
  - O shader atual já está escrito em espaço direcional 3D (`vec3 n`) — renderizá-lo uma única vez em um `WebGLCubeRenderTarget(1024)` (ou `2048` em `ultra`) leva ~5–15 ms no boot e transforma o custo por quadro de **240 hashes 3D + 7 `atan`/`log` por pixel** em **1 única leitura `textureCube()` por pixel**!
- **Impacto visual:** **Praticamente zero** (em `1024²`–`2048²` por face com filtro linear + `stars` em `Points` vetoriais nítidos por cima, a Via Láctea e nebulosas ficam indistinguíveis). Se quiser preservar a rotação independente dos braços das galáxias, basta separar as 7 galáxias em 7 planos orientados com blending aditivo (custo insignificante, cobrindo < 3% da tela).
- **Ganho esperado:** redução de **~85–95% do tempo de GPU do fundo** em HiDPI/4K e enorme alívio térmico em notebooks e celulares.

#### D6 — `GTAOPass` em meia resolução (0,5×) e compartilhamento de GBuffer (`C3`, `C4`)
- **Problema:** `GTAOPass` hoje (1) re-renderiza todos os `11–14,7 M` triângulos da cena em resolução cheia (`3200×2000` em `dpr=2`) para gerar normais+depth e (2) roda `16` amostras GTAO + `16` amostras Poisson Denoise em resolução cheia (`>200 M` texture fetches/frame).
- **Opções avaliadas:**
  1. **Manter passe de geometria em resolução reduzida (`0,5×` ou `0,75×` da largura/altura)** para `GTAOPass`: reduz os fragmentos do GBuffer, do GTAO e do Poisson Denoise em **4× (em 0,5×)** ou **1,8× (em 0,75×)**, com o Poisson Denoise preservando bordas (bilateral em depth+normal). O custo de vertex shader no GBuffer ainda existe, mas o fillrate de AO cai 75%.
  2. **Reusar depth/normal do passe principal (sem 2ª passagem de geometria)**: em WebGL2 com `RenderPass` MSAA 4×, ler depth de um MSAA render target exige `gl.blitFramebuffer` (resolve) para uma `DepthTexture` não-MSAA e reconstruir normais por `dFdx/dFdy` (ou MRT em passe não-MSAA + pós-AA). O Three.js `GTAOPass.setGBuffer(depthTexture)` suporta `normalTexture = undefined` (reconstrói normais pela profundidade — `NORMAL_VECTOR_TYPE = 0`, ver `GTAOPass.js` L337!). Com um depth-resolve via `blitFramebuffer`, **elimina-se 100% da 2ª renderização de 11–14,7 M triângulos por quadro**!
  3. **Avaliar necessidade real do GTAO em distância média/alta vs AO assado:** a armadura já possui AO próximo (`0,010 m`) e distante (`0,11 m`) assados no Cycles em `COLOR_0` + Shadow Map 4096² (`normalBias` de 9 mm). O GTAO só agrega contato entre peças *distintas* (ex.: ombreira sobre peitoral, braço perto do tronco). Rodá-lo em **0,5× com depth resolvido do passe principal** (ou `0,5×` + `8–12` amostras + bilateral upsample) entrega o mesmo contato suave por uma fração do custo.
- **Decisão recomendada:**
  - **Passo 1 (baixo risco):** desacoplar a resolução do `GTAOPass` para **0,5×** (`Math.round(w * pr * 0.5)`) com upsample bilateral — validar lado a lado no `render-audit.mjs` (`e1-pernas`, `classica-perto`, `classica-montada`).
  - **Passo 2 (alto ganho de geometria):** testar **depth resolve do passe principal** (via `WebGL2 blitFramebuffer` ou `renderTarget.depthTexture` sem MSAA + SMAA/TAA, ou resolve do MSAA depth) passando `gtao.setGBuffer(resolvedDepth)` — eliminando a duplicação de `11–14,7 M` triângulos/quadro (corta `22,4 M → 11,2 M` na Montada e `29,3 M → 14,7 M` no Objeto!).
- **Impacto visual:** **Zero / imperceptível** (AO é efeito de baixa frequência espacial; 0,5× com filtro bilateral é padrão da indústria em engines AAA; validar com `audit-diff.py`).
- **Ganho esperado:** **-75% no custo de pixel do GTAO** (Passo 1) e **-50% no total de triângulos por quadro** (Passo 2).

#### D7 — Mármore do pedestal em textura pré-gerada (`C4`)
- **Problema:** `pedestal.ts` (`stone` L71–78) executa **3× `pFbm` de 4 oitavas (96 hashes 3D)** por fragmento de mármore todo frame.
- **Decisão recomendada:** gerar uma textura `512²` ou `1024²` (ou 2 texturas: mármore branco + mármore negro) **uma única vez na inicialização** em GPU (via `WebGLRenderTarget` com o mesmo shader) ou em `OffscreenCanvas`, aplicando via projeção planar/cilíndrica simples no shader do pedestal (ou UV exportado pelo `build_pedestal.py`). O AO em `COLOR_0` continua intacto.
- **Impacto visual:** **Zero** (os veios são estáticos; em 1024² ficam idênticos e sem *shimmering* de ruído procedural).
- **Ganho esperado:** elimina ~95% do custo de fragment shader do pedestal (particularmente forte quando o pedestal ocupa 30–40% da tela em ângulos elevados e em mobile).

#### D8 — Backface culling (`THREE.FrontSide`) nos slots fechados (`C3`, `C4`)
- **Problema:** `materials.ts` L204 aplica `side: THREE.DoubleSide` em **todos os 6 slots**, desativando o *hardware backface culling* da GPU tanto no passe principal quanto no shadow map e no GBuffer.
- **Verificação realizada no código Blender:**
  - Todas as 11 peças vestidas (`slab` + `ribbon` + `lathe` fechados) têm `0` arestas abertas e já modelam explicitamente a face interna com o slot `inner`.
  - Apenas cascas abertas de parede única (como os tubos `caps=False` de `estrutura` em `tools/blender/sagittarius/frame.py:81`, que usam `slot='inner'`) realmente precisam de `DoubleSide`.
- **Decisão recomendada:** após confirmar no `qa_closeup.py` / `glb_geometry_audit.py` que nenhuma face exposta dos slots `gold`, `trim`, `pale`, `dark`, `gem` é casca aberta de 1 lado, mudar esses 5 slots para `THREE.FrontSide`, mantendo `THREE.DoubleSide` apenas no slot `inner` (ou em cascas abertas marcadas).
- **Impacto visual:** **Zero** nas peças fechadas (na prática, elimina risco de z-fighting com faces traseiras internas!).
- **Ganho esperado:** **~35–45% menos fragmentos sombreados** e menor custo de rasterização no passe principal e no shadow pass.

#### D9 — Compartilhar materiais no `MaterialBank` em vez de 264 clones (`C8`)
- **Problema:** `MaterialBank` cria `6 PBR + 6 Toon = 12` materiais exclusivos por peça (`~264` instâncias), unicamente para animar `emissiveIntensity` quando uma peça está selecionada (`materials.ts` L198–219, L319–328). Isso obriga o WebGLRenderer a rebindar uniformes por peça e impede ordenação ótima por material.
- **Decisão recomendada:** manter apenas **1 conjunto global compartilhado** (`6 PBR + 6 Toon = 12` materiais ao todo) + **1 conjunto de destaque** (`6 PBR + 6 Toon`) atribuído *somente* à peça atualmente selecionada (`selected`). Quando `cosmo === 0` e `selected === null`, `bank.glow()` faz `0` trabalho; quando `cosmo > 0`, atualiza apenas 6 materiais em vez de 264.
- **Impacto visual:** **Zero** (resultado visual 100% idêntico).
- **Ganho esperado:** reduz instâncias de material em **~91%** (`264 → 24`), melhora agrupamento de estado WebGL (menos *uniform uploads* por frame) e reduz o tempo de `setFinish()` e compilação inicial.

---

### Onda P2 — Redução de RAM/VRAM em 50%+ e carregamento 5–10× mais rápido

*Crítica para notebooks de 8 GB, GPUs de 4–6 GB VRAM, celulares e para escalar de 1 para 12 armaduras.*

#### D10 — Migrar de Draco nível 10 para `EXT_meshopt_compression` + `KHR_mesh_quantization` (`C5`, `C6`)
- **Problema:**
  - O Blender exporta Draco nível 10 (`20,51 MB`), que leva **~1–2,5 s** de decodificação pesada em Web Workers no Ryzen 5 9600X (muito mais em celulares/notebooks).
  - Embora o arquivo já quantize `POSITION` em **16 bits** e `NORMAL` em **12 bits**, o `DRACOLoader` decodifica de volta para `Float32Array` (32 bits/componente), desperdiçando **2× VRAM e 2× largura de banda de vértice**!
- **Opções avaliadas:**
  1. **Permanecer em Draco, apenas subindo `workerLimit`** (`Math.min(hardwareConcurrency, 8)`): ganho modesto no tempo de carga (~20–30% em CPUs 8+ cores), mas não reduz VRAM nem ajuda celulares (4 cores) ou bandwidth de GPU.
  2. **Pós-processar o GLB com `gltfpack` / `meshoptimizer` (`EXT_meshopt_compression` + `KHR_mesh_quantization` sem simplificação `-noq` desligado, `-vp 16 -vn 12 -cc`):**
     - Mantém **exatamente 16 bits em posição e 12–16 bits em normal** (mesma precisão atual, **zero perda visual!**).
     - Mantém os buffers quantizados **como `Int16` diretamente na GPU** (suportado nativamente por `GLTFLoader` + `MeshoptDecoder` no Three.js 0.187!): `POSITION` cai de `12 B → 6/8 B` (Int16×4 alinhado), `NORMAL` cai de `12 B → 4 B` (Int8×4 ou Int16×4 = 8 B), reduzindo buffers de vértice em **~40–50%** (`~295 MB → ~165 MB` por cópia!).
     - Reordena índices e vértices para **Post-Transform Vertex Cache + Overdraw** (`meshopt_optimizeVertexCache` / `optimizeOverdraw`), reduzindo invocações do Vertex Shader em **20–40%** sem remover um único triângulo.
     - **Decodificação WASM SIMD 5–10× mais rápida que Draco** (~100–250 ms vs ~1.500–2.500 ms).
     - Tamanho em disco: ~10–25% maior que Draco puro antes de HTTP, mas **praticamente empatado com Brotli/gzip** na rede (servidores modernos servem `.glb` comprimido ou `meshopt -cc` já fica próximo de Draco).
- **Decisão recomendada:** adotar **`EXT_meshopt_compression` + `KHR_mesh_quantization` (16 bits posição, 12–16 bits normal) + otimização de Vertex Cache** como passo final do `build_sagittarius.py` / `build_pedestal.py`, medindo antes e depois com `glb_geometry_audit.py` e `viewer-shots.mjs`.
- **Impacto visual:** **Zero** (mesma quantização 16-bit/12-bit já validada em `auditoria-renderizacao-sagitario.md` G4, zero decimação).
- **Ganho esperado:** **-40% a -50% de VRAM/RAM de vértices**, **5–10× menos tempo de decodificação**, **+20–35% de eficiência no Vertex Shader**.

#### D11 — Particionamento por forma, carga progressiva e liberação de RAM CPU (`C5`, `C6`)
- **Problema:**
  - `estrutura` (`3,49 M tris`, **33%** do arquivo) e `caixa` (`838 k tris`, **8%**) são baixadas, decodificadas e ocupam VRAM mesmo se o usuário abrir direto em `?forma=montada`.
  - `swapVersion` duplica o pico de RAM/VRAM (~550 MB CPU + ~550 MB VRAM simultâneos) e `detailed.ts` vaza a `caixa` não adotada da 2ª versão.
  - `TypedArrays` (~295 MB) ficam presos na RAM da CPU eternamente após upload para GPU.
- **Decisões recomendadas:**
  1. **Particionar o GLB em 3 pacotes por armadura:**
     - `<signo>-<versao>-worn.glb` (as 11 peças vestidas + arco/flecha: ~6,3 M tris, **~12 MB** em vez de 20,5 MB);
     - `<signo>-object-frame.glb` (`estrutura`: compartilhado entre Clássica e EX! Carregado sob demanda só quando o usuário escolhe *Objeto* — evita até duplicar 3,5 M tris entre as duas versões!);
     - `<signo>-box.glb` (`caixa`: também compartilhado entre Clássica e EX! Carregado só para a forma *Caixa* ou em background).
  2. **Carga progressiva (*lite → full*):** no desktop, carregar primeiro o `-lite.glb` (`~0,7 s`, interativo imediato!) e fazer *upgrade* silencioso para o `-full.glb` em segundo plano (ou sob demanda ao dar zoom), mantendo o spinner de abertura abaixo de **1 segundo** mesmo em conexões lentas.
  3. **Corrigir ciclo de vida no `swapVersion`:** (a) liberar `bank.release()` **antes** de alocar/enviar os novos buffers para a GPU (mostrando estado `swapping` por ~200 ms para evitar pico duplo de OOM); (b) descartar explicitamente a referência `scene` em `detailed.ts` (ou dar `dispose()` nas geometrias não clonadas) após montar as peças.
  4. **Liberar `TypedArrays` da CPU pós-upload:** uma vez que D1 (GPU picking ou proxy leve) desacoplar o `Raycaster` das malhas de alta densidade, definir `attr.onUploadCallback = function() { this.array = null; }` nos atributos das malhas de visualização — libera **~295 MB de RAM JS imediatamente** após o primeiro draw!
- **Impacto visual:** **Zero** (na carga progressiva, o modelo final exibido é exatamente o Full).
- **Ganho esperado:** `-41%` no download e VRAM inicial da forma Montada; **~295 MB a menos de RAM JS**; eliminação do risco de OOM na troca de versão; reutilização de `estrutura` e `caixa` entre Clássica e EX economiza ~7 MB de download duplicado.

---

### Onda P3 — Escalabilidade real para notebooks, mobile e 12 armaduras

*Garante fluidez em hardware modesto sem sacrificar o teto visual em PCs fortes.*

#### D12 — Perfis de qualidade em 4 níveis + detecção real de GPU + governador completo (`C7`)
- **Problema:**
  - `richDevice()` classifica qualquer notebook com 8 threads e GPU integrada Intel UHD/Iris Xe como máquina topo de linha (`rich = true`).
  - `governResolution()` só desce `pixelRatio` até `1,75` e nunca ajusta GTAO, sombras ou MSAA.
  - Celulares (`rich = false`) ainda recebem `samples: 4, type: HalfFloatType` hardcoded no `EffectComposer` + `Shadow 2048²` + `UnrealBloomPass` + `dpr` até `1,75`.
- **Decisão recomendada:** substituir o booleano `rich` por **4 perfis explícitos** (sobrescrevíveis por `?qualidade=ultra|alto|medio|mobile` ou seletor na UI):

| Parâmetro | `ultra` (GPU dedicada forte, ex. RX 9070 XT) | `alto` (GPU dedicada média, ex. RTX 3060 / RX 6600) | `medio` (GPU integrada moderna: Iris Xe / Radeon 780M / M1) | `mobile` (Celulares / GPUs fracas) |
| --- | --- | --- | --- | --- |
| Modelo | `full` (progressivo via `lite`) | `full` (progressivo) | `lite` (com opção manual para `full`) | `lite` |
| `pixelRatio` teto | `2,0` (até `2,5` se >90 fps) | `1,5` | `1,25` | `1,0–1,25` |
| RenderTarget / AA | `HalfFloat`, `MSAA 4×` | `HalfFloat`, `MSAA 4×` | `HalfFloat`, `MSAA 2×` | `UnsignedByte` ou `HalfFloat` sem MSAA (ou `MSAA 2×` só se suportado sem queda <45 fps) |
| GTAO | `0,5×` + depth resolve | `0,5×` (ou desligado em transição) | Desligado (usa AO assado `COLOR_0`) | Desligado (usa AO assado `COLOR_0`) |
| Shadow Map | `4096²` PCF (`normalBias 0,009`) | `2048²` PCF | `2048²` (atualizado só ao pousar peças, não a cada frame de voo) | `1024²` (atualizado só ao pousar) |
| Bloom | `0,5×` | `0,5×` | `0,5×` (só com cosmo > 0 ou reduzido) | Desligado ou `0,25×` |
| Céu (`sky.ts`) | CubeMap `2048²` + 7000 estrelas | CubeMap `1024²` + 5000 estrelas | CubeMap `1024²` + 3000 estrelas | CubeMap `512²` + 1500 estrelas |

- **Detecção inicial + governador adaptativo:**
  1. Inspecionar `UNMASKED_RENDERER_WEBGL` (quando disponível) para identificar GPUs integradas comuns (`Intel(R) UHD`, `Iris`, `HD Graphics`, `SwiftShader`, `llvmpipe`, `Mali`, `Adreno`, `PowerVR`, `Apple GPU` em `coarse`) e nunca classificá-las como `ultra`.
  2. Expandir `governResolution()` para uma **escada de degradação graciosa** (medida em janelas de 2 s quando `fps < 50`):
     `Degrau 1:` baixar `pixelRatio` até `1,0` (não travar em `1,75`!) → `Degrau 2:` reduzir GTAO para `0,5×` → `Degrau 3:` desligar GTAO (AO assado permanece!) → `Degrau 4:` reduzir `MSAA 4× → 2×` → `Degrau 5:` shadow `4096² → 2048²`.
  3. **Durante transições (`moving === true`) em perfis `medio`/`mobile`:** atualizar o Shadow Map a cada 2–3 frames (ou só no fim do voo) em vez de 100% dos frames, eliminando o 3º passe completo durante animações.
- **Impacto visual:** **Zero** no perfil `ultra` (RX 9070 XT); preservação máxima de fidelidade (mesmos materiais, mesmo ouro, mesmo AO assado) com fluidez constante em máquinas inferiores.

#### D13 — Otimização geométrica adaptativa no gerador Blender (`estrutura`, `asa`, `pedestal`) (`C3`, `C5`)
- **Problema:** três conjuntos fora do foco de close-up do rosto/peitoral respondem por **~65% de todos os triângulos da cena Objeto**: `asa` (`3,99 M` com espelhamento), `estrutura` (`3,49 M`) e `pedestal` (`1,15 M`).
- **Oportunidades sem perda visual (em `tools/blender/`):**
  1. **`pedestal.glb` (`1,15 M → ~250–350 k tris`):** o tambor/crepidoma circular é uma superfície de revolução lisa (`lathe`) que hoje usa passos densos uniformes inclusive nas faixas retas; tesselação adaptativa por curvatura + redução da densidade nas faces planas do piso reduz ~70% dos triângulos mantendo a grega e os 12 signos intactos.
  2. **`asa` (`1,99 M → ~0,9–1,2 M` por lado):** cada uma das 17 penas tem `36 k–135 k` tris, sendo grande parte na região plana/suave das lâminas e na face de trás menos exposta; espaçar longitudinalmente onde a curvatura da pena é baixa (mantendo os sulcos e as pontas densas para o Draco/meshopt!) economiza ~2 M tris com espelhamento, e agrupar penas que compartilham material ou reduzir slots redundantes reduz as `46` draw calls.
  3. **`estrutura` (`3,49 M → ~1,3–1,8 M`):** o corpo/pernas do cavalo usam `DETAIL = 0,5` uniforme inclusive no núcleo `inner` escondido pelas frestas e nas faces internas das lâminas da barda; usar `DETAIL` mais grosso (`1,0–1,4`) no núcleo `inner` e nas áreas não-ornamentadas economiza ~1,8–2,0 M tris sem diferença visível a nenhuma distância.
  4. **Manter `kit.premium` integral** nas peças vestidas de destaque (`peitoral`, `elmo`, `bracelete`, `manopla`, `ombreira`, `cinturao`, `saiote`, `coxal`, `perneira`).
- **Impacto visual:** **Zero** (regiões lisas têm a mesma normal e os mesmos reflexos com metade dos triângulos; sulcos, chanfros e volutas permanecem intactos).
- **Ganho esperado:** corte de **~4,5 M triângulos** na forma Objeto (`14,67 M → ~10 M` antes mesmo do D6) e **-35% no tamanho do arquivo e VRAM**.

#### D14 — Cadência inteligente em ociosidade e aba oculta (`C8`)
- **Problema:** o visualizador renderiza continuamente a `180 fps` (ou a taxa máxima do monitor) mesmo quando o usuário não está interagindo — torrando 100–250 W de GPU em desktop, disparando ventoinhas em notebooks e drenando bateria em celulares. Além disso, em `tick()` (`armor-viewer.ts` L576), `document.hidden` só pausa `governResolution()`, mas não interrompe cálculos/render se o navegador disparar timers.
- **Decisão recomendada:**
  - Pausar completamente `composer.render()` quando `document.hidden === true`.
  - Quando a cena estiver **estacionária** (sem arrasto de câmera, sem `camGoal`, sem `autoRotate`, sem `transitioning`, sem `cosmoLevel > 0,01`, e `controls` em repouso), limitar a cadência de atualização do brilho das estrelas/aura para **30 fps** (ou **60 fps** no desktop) — voltando instantaneamente para taxa nativa (`180 Hz` / VSync) no primeiro `pointerdown`, `wheel`, `keydown` ou mudança de estado!
- **Impacto visual:** **Zero** durante qualquer interação ou rotação (100% fluido na taxa nativa do monitor); o cintilar lento das estrelas (período de vários segundos) é indistinguível a 30–60 fps quando parado.
- **Ganho esperado:** redução de **65–85% no uso médio de GPU/energia** em repouso e mitigação de *thermal throttling* em celulares e notebooks.

---

## 5. Projeção de impacto por classe de hardware

| Métrica | Desktop High-End (RX 9070 XT + 9600X, 4K/HiDPI) | Notebook / GPU Integrada (Iris Xe / 8 GB RAM, 1080p) | Celular Intermediário (Adreno 619 / Mali-G57 / iOS) |
| --- | --- | --- | --- |
| **Situação atual** | 133–180 fps base, mas **stutters de 65–90 ms no hover** e **freeze de 345 ms pós-boot**; 56 M tris no modo Anime; ~1,2 GB VRAM. | Classificado como `rich=true`: 15–30 fps com engasgos >250 ms no hover, >1 s pós-boot, risco de swap de memória na troca de versão. | 15–30 fps com thermal throttling rápido (`MSAA 4× HalfFloat` + `dpr 1,75` + `Shadow 2048²`), >500 ms no toque, risco de *Context Lost* na troca de versão. |
| **Após Onda P0 (D1–D4)** | **180 fps sem stutters** em 1080p; hover `< 0,2 ms`; pós-boot `< 16 ms`; Anime cai de 56 M para ~28 M tris. | Fim dos freezes de hover e pós-boot; ainda limitado por GPU até P1/P3. | Fim do travamento no toque e pós-boot; ainda pesado em GPU/VRAM até P2/P3. |
| **Após Onda P1 (D5–D9)** | **180 fps sustentados até em HiDPI/4K** (GTAO 0,5× + depth resolve + Sky CubeMap + FrontSide). | Ganho de **2,5×–4× em FPS** mesmo mantendo qualidade alta. | Queda drástica de fillrate (céu + pedestal + backface culling) e menor aquecimento. |
| **Após Onda P2 (D10–D11)** | Carga inicial `< 1 s`, VRAM reduzida em ~50%, troca de versão instantânea sem pico duplo. | RAM JS cai de ~400–750 MB para `< 150 MB`; elimina risco de OOM na troca de versão. | Download inicial cai para `~3 MB` (worn lite meshopt); RAM/VRAM cabem com folga em 4 GB. |
| **Após Onda P3 (D12–D14)** | Energia/ruído em repouso cai ~75%; pronto para 12 armaduras. | **60 fps estáveis** automáticos via perfil `medio` + governador gracioso. | **60 fps estáveis** sem MSAA 4× HalfFloat forçado, sem superaquecimento. |

---

## 6. Ordem recomendada de implementação futura

Quando o foco passar para otimização, executar **uma decisão (ou par acoplado) por commit**, seguindo a regra da [`auditoria-renderizacao-sagitario.md`](auditoria-renderizacao-sagitario.md) de medir antes e depois sem misturar variáveis:

1. **Fase 1 — Stutters críticos (P0):** `D1` (picking sem força-bruta) → `D2` (miniaturas pré-geradas + `compileAsync`) → `D3` (fix de Anime 56 M e Blueprint 40 M) → `D4` (limpeza do loop CPU e `WeakSet` em `sanitizeNormals`).
2. **Fase 2 — Eficiência de GPU (P1):** `D5` (Sky CubeMap + Early-Z) → `D7` (mármore em textura) → `D9` (compartilhar materiais no `MaterialBank`) → `D8` (`FrontSide` nos slots fechados) → `D6` (GTAO 0,5× + teste de depth resolve).
3. **Fase 3 — Memória e carregamento (P2):** `D10` (pipeline `meshopt` + `KHR_mesh_quantization` + vertex cache) → `D11` (particionamento `worn` / `estrutura` / `caixa`, carga progressiva, fix de `swapVersion` e liberação de `TypedArrays` CPU).
4. **Fase 4 — Escalabilidade multi-dispositivo (P3):** `D12` (4 perfis + detecção real de GPU + governador até `pr = 1,0`) → `D13` (otimização adaptativa de `estrutura`, `asa` e `pedestal` no Blender) → `D14` (cadência inteligente em ociosidade).

### Critérios de aceitação por etapa
- **Fidelidade visual:** `node tools/qa/viewer-shots.mjs` (35 cenas, `0 fireflies`) + comparação lado a lado com a captura anterior (`audit-diff.py` em `classica-perto`, `classica-emblema`, `classica-punho`, `classica-dorso`, `classica-objeto`, `anime` e `desenho-tecnico`).
- **Frame pacing (RX 9070 XT + 9600X):** `p99 <= 8 ms` em 1080p e `<= 16,6 ms` em HiDPI/4K, `hoverSyncHandlerMs < 1 ms`, `postBoot max < 25 ms`, `0` frames `> 33 ms` em hover, transição e troca de acabamento.
- **Memória:** JS Heap `< 150 MB` em repouso na versão Full (após D11) e ausência de crescimento cumulativo após 5 trocas consecutivas `EX ↔ Clássica`.
- **Auditoria de malha:** `glb_geometry_audit.py` mantendo `0` arestas não-manifold, `0` arestas invertidas e `0` normais nulas nos nós vestidos após migração para `meshopt`/quantização.
