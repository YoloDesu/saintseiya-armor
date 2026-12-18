# Auditoria de renderização e geometria — Sagitário

Dezembro de 2026. Objetivo: separar os artefatos causados pelo renderizador dos problemas reais da malha, sem redesenhar a armadura e sem esconder defeitos limitando o zoom. A primeira rodada só mediu (sem alterar a geometria); a segunda aplicou as correções. A seção 3 traz o estado de cada achado.

> **Nota de 17/12/2026:** esta auditoria foi feita sobre a versão EX, removida do site nesta data. Os comandos abaixo apontam para a clássica; as medições continuam as originais.

## 1. Ferramentas

**Painel `?debug=1`** (`src/app/three/debug-panel.ts`, carregado só quando o parâmetro está na URL; chunk próprio de ~23 kB). Funciona no build de produção e em desenvolvimento.

| Seção | Controles |
| --- | --- |
| Sombras | todas as sombras; mapa de sombra da luz principal; GTAO; oclusão assada (COLOR_0); escurecimento das faces internas; resolução 1024/2048/4096; filtro Basic/PCF/VSM; `bias`, `normalBias` e raio PCF em tempo real; redesenhar o mapa a cada quadro; volume da câmera de sombra; texel e `normalBias` em texels |
| Materiais | original, cinza fosco, normais (vértice), normais (face plana), desvio vértice × face; wireframe; texturas e normal maps; variação de polimento; reflexo do estúdio |
| Renderizador | bloom; MSAA da cena (0/2/4/8); resolução interna (0,5× a 3×); plano near; leitura de GPU, buffer, resolução interna × nativa, antialiasing, bits e amostras do depth, passo de profundidade, GTAO, bloom, triângulos por quadro |
| Câmera | zoom livre (só no painel); posição e alvo; copiar e colar câmera; focar componente |
| Inspecionar | Alt + clique: peça, sub-nó, slot, ponto, normal geométrica e se o triângulo está de frente para a câmera |
| Componentes | ocultar cada peça, cada sub-nó (penas, lâminas, encaixes…), cada slot de material e cada elemento da cena |

No modo **normais**, magenta é uma face de trás visível: interior de casca aberta (esperado) ou face invertida (defeito, quando vista de fora). No modo **desvio**, azul é normal de vértice alinhada à face, vermelho ≥ 45°, branco é normal apontando para longe da câmera e verde puro é normal nula.

`window.__armorDebug` expõe os mesmos controles a scripts: `set(id, valor)`, `ids()`, `info()`, `setCamera(pos, alvo)`, `bounds()`, `focus(id)`, `pick(x, y)`, `resetAll()`.

**Scripts** (`tools/qa`):

```
npm run build
node tools/qa/render-audit.mjs tools/qa/render-audit.sagitario.json tmp/render-audit/completo
python tools/qa/audit-sheet.py tmp/render-audit/completo saida.png e1-pernas padrao,sem-reflexo,cinza
python tools/qa/audit-diff.py tmp/render-audit/completo e7-near-objeto near-0.05 near-0.5,near-0.005
blender -b --factory-startup --python-exit-code 1 -P tools/qa/glb_geometry_audit.py -- public/models/sagittarius-classic.glb tmp/render-audit/geometria.json
```

`render-audit.mjs` abre o site em Edge/Chrome headless, posiciona a câmera, aplica uma variante por vez e captura. A mesma variante capturada duas vezes difere em 0 pixels, então toda diferença medida vem da variável alterada. `glb_geometry_audit.py` só lê o GLB.

## 2. Configuração medida (RX 9070 XT, 1600×1000, densidade 1)

| Item | Valor |
| --- | --- |
| Resolução interna | 1600×1000 (pixelRatio 0,93 sobre o palco de 1728×1080) = 100% da nativa |
| Antialiasing | contexto sem AA; cena em render target HalfFloat com MSAA 4× |
| Depth da cena | 24 bits, 4 amostras; near 0,05, far 120 na auditoria (hoje 0,1 / 90); sem depth logarítmico nem reverso |
| Passo de profundidade | 0,10 mm na distância padrão (9,2 m); 0,001 mm a 1 m |
| Sombra | na auditoria: 2048² cobrindo 5,2×4,4 m → texel de 2,54 mm; `normalBias` 0,02 (= 7,9 texels, 2 cm). Hoje: 4096² cobrindo 4,4×4,3 m → ~1,07 mm; `normalBias` 0,009. Redesenhada só quando algo se move |
| GTAO / bloom | GTAO em resolução cheia sem MSAA; bloom em meia resolução |
| Triângulos por quadro | 9 a 24 M somando todos os passes (a cena é desenhada de novo pelo GTAO) |
| Texturas na armadura | nenhuma: todo relevo é geometria; a única textura que afeta o ouro é o ambiente (PMREM) |

## 3. Achados e situação

Primeira rodada em 13/12/2026, correções em 14/12/2026. Três diagnósticos da primeira rodada estavam errados e foram revistos com medição limpa (coluna "Situação").

| # | Artefato | Causa | Classe | Situação |
| --- | --- | --- | --- | --- |
| R1 | Silhuetas serrilhadas na distância padrão | Suspeita: o GTAO desfazia o MSAA | — | **Falso achado.** A captura "sem GTAO" vinha logo depois da variante de resolução 2×, e o `resetAll` do painel não redimensionava os alvos do composer: ela saía supersampleada. Em ordem limpa, o efeito do GTAO tem o mesmo perfil com e sem MSAA (razão alta/baixa frequência 1,42 contra 1,43). Bug do painel corrigido; GTAO mantido como estava. |
| R2 | Placas sobrepostas sem sombra de contato | `normalBias` 0,02 (2 cm, 7,9 texels de 2,54 mm) apagava a auto-sombra abaixo dessa escala | Renderização | **Corrigido.** Mapa 4096² (2048² no leve) num volume de 4,4×4,3 m ajustado à armadura (texel ~1,07 mm), `normalBias` 0,009 (0,018 no leve), `bias` −0,0016, raio PCF 2,2. Lâminas, penas e ombreira voltam a se sombrear; nas joelheiras, de muito perto, ainda resta um pontilhado tênue na penumbra. |
| R3 | Faixas escuras nas lâminas das pernas | Suspeita: reflexo das zonas escuras do estúdio | — | **Falso achado.** São o núcleo `inner` (metal escuro e fosco) entre as lâminas, de propósito: escondendo o slot, os vãos ficam vazados. O cinza fosco "apagava" as faixas só porque ignora a cor do slot. |
| R4 | Menos nitidez em 4K e 5K | `pixelRatio` limitado a 1,75 (81% da nativa em 4K, 61% em 5K) | Renderização | **Corrigido.** Até 2,5 nos aparelhos capazes; abaixo de ~45 fps o limite desce em passos de 15% até 1,75. |
| — | Margem de profundidade | near 0,05 / far 120 | Renderização | **Ajustado.** near 0,1 / far 90: os pixels sensíveis a 10× mais precisão caíram de 0,03% para 0,01%. |
| G1 | Tiras pretas sob a barriga | Tiras de `estrutura_corpo` com enrolamento invertido | Geometria | **Corrigido.** O `_orient_outward` mediu o volume a partir da origem do mundo, o que numa casca aberta só diz se ela aponta para longe da origem. Agora mede em torno do centroide de cada componente (igual para peças fechadas). Mudaram 4 componentes: as 3 tiras e a cabeça do arqueiro no relevo da caixa. Os dois pontinhos brancos vistos de longe **continuam**: são o reflexo de uma faixa de luz do estúdio na borda polida das tiras, não um defeito. |
| G2 | Reflexos "derretidos" no modelo leve | Decimate entortava as normais 30–45°+ | Geometria (leve) | **Corrigido.** O leve é reconstruído com `DETAIL` 2,8 (1,11 M triângulos, 3,9 MB); contagens fixas passam por `kit.dense`/`kit.coarse`. O desvio de normais fica como no completo. |
| G3 | Pixels que trocam de ordem de profundidade em frisos | Suspeita: frisos colados às placas | — | **Diagnóstico revisto.** Os frisos já ficam embutidos 0,6 mm na placa (`plate_rim`, base do `ribbon` 0,35×altura abaixo de z0); os pixels são linhas de interseção, normais em qualquer malha. Só o ajuste de near/far foi aplicado. |
| G4 | Pontinhos escuros nas pontas da estrela, quinas do escudo, cristas do elmo e garras | Dois defeitos: o chanfro do `slab` recuava mais que a largura da ponta (o anel cruzava a bissetriz) e o friso `plate_rim` seguia o contorno recuado dobrado; além disso a quantização Draco de 14 bits esmagava triângulos minúsculos | Geometria + exportação | **Corrigido.** `_safe_inset` limita o recuo à largura local; `plate_rim` remove as dobras do caminho; posições em 16 bits (+0,95 MB). Triângulos degenerados: 10.317 → 613; normais nulas: 96 → 4. |
| G5 | Sulcos de parede em dente de serra | O offset da linha de painel dobrava sobre si mesmo (reversões de 180° com segmentos de micrômetros) | Geometria | **Corrigido.** `panel_line` remove as dobras e suaviza o caminho: a pior virada caiu de 180° para 76° e o menor segmento para ~1,2 mm. |

Ficam como estão: o facetamento dos frisos `trim` vistos a menos de 1 m (segmentos de 2 mm ao longo do caminho) e o brilho da borda das tiras da barriga.

## 4. Medições finais (GLB completo)

| Medida | Antes | Depois |
| --- | --- | --- |
| Triângulos | 9.817.471 | 9.743.046 |
| Tamanho | 18,4 MB | 19,3 MB |
| Arestas não-manifold / enrolamento trocado | 0 / 0 | 0 / 0 |
| Triângulos degenerados | 10.317 | 613 |
| Normais nulas | 96 | 4 |
| Cantos com normal contra o enrolamento | 12.884 | 5.634 |
| Modelo leve | 850 mil (decimado) | 1,11 milhão (reconstruído) |
| Pixels sensíveis a 10× mais precisão de profundidade | 0,03% | 0,01% |

QA visual: 13 cenas sem fireflies; testes unitários 15/15; o plano completo de 160 capturas roda sem erros de página nas duas versões.

## 5. O que não é defeito

- **Interior escuro das cascas, da cintura e entre as lâminas das pernas**: slot `inner` mais o escurecimento das faces internas, de propósito (armadura vazia).
- **Estrias na pilha de penas**: são as bordas reais das penas sobrepostas.
- **GTAO**: não piora o antialiasing.
- **Brilho branco sob a barriga à distância**: reflexo real na borda polida das tiras.

## 6. Lição para as próximas auditorias

Toda variante que muda resolução, MSAA ou tamanho de alvo precisa ser restaurada por completo antes da próxima captura. Hoje o `render-audit.mjs` captura a mesma variante duas vezes em ordens diferentes (`ordem-a` e `ordem-b`) para provar isso. E o cinza fosco não separa iluminação de cor de material: para isso, esconda o slot.

O zoom do site não foi alterado; o painel libera o zoom só para inspeção.
