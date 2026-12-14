# Auditoria de renderização e geometria — Sagitário

Dezembro de 2026. Objetivo: separar os artefatos causados pelo renderizador dos problemas reais da malha, sem alterar a geometria, sem redesenhar a armadura e sem esconder defeitos limitando o zoom. Nada foi corrigido nesta etapa; a seção 5 lista o que corrigir depois.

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
blender -b --factory-startup --python-exit-code 1 -P tools/qa/glb_geometry_audit.py -- public/models/sagittarius.glb tmp/render-audit/geometria.json
```

`render-audit.mjs` abre o site em Edge/Chrome headless, posiciona a câmera, aplica uma variante por vez e captura. A mesma variante capturada duas vezes difere em 0 pixels, então toda diferença medida vem da variável alterada. `glb_geometry_audit.py` só lê o GLB.

## 2. Configuração medida (RX 9070 XT, 1600×1000, densidade 1)

| Item | Valor |
| --- | --- |
| Resolução interna | 1600×1000 (pixelRatio 0,93 sobre o palco de 1728×1080) = 100% da nativa |
| Antialiasing | contexto sem AA; cena em render target HalfFloat com MSAA 4× |
| Depth da cena | 24 bits, 4 amostras; near 0,05, far 120 (razão 2.400); sem depth logarítmico nem reverso |
| Passo de profundidade | 0,10 mm na distância padrão (9,2 m); 0,001 mm a 1 m |
| Sombra | 2048² cobrindo 5,2×4,4 m → texel de 2,54 mm; PCF raio 2,2; `bias` −0,0004; `normalBias` 0,02 (= 7,9 texels, 2 cm); depth de 24 bits (passo 0,8 µm); redesenhada só quando algo se move |
| GTAO / bloom | GTAO em resolução cheia sem MSAA; bloom em meia resolução |
| Triângulos por quadro | 9 a 24 M somando todos os passes (a cena é desenhada de novo pelo GTAO) |
| Texturas na armadura | nenhuma: todo relevo é geometria; a única textura que afeta o ouro é o ambiente (PMREM) |

## 3. Achados

| # | Artefato | Causa | Classe | Gravidade |
| --- | --- | --- | --- | --- |
| R1 | Silhuetas e frisos serrilhados na distância padrão apesar do MSAA 4× | O GTAO calcula a oclusão num pré-passe sem MSAA e multiplica sobre a imagem já resolvida | Renderização | Alta (visível sempre) |
| R2 | Placas sobrepostas sem sombra de contato (lâminas abdominais, penas, ombreira) | `normalBias` 0,02 desloca a consulta da sombra 2 cm ao longo da normal e apaga a auto-sombra abaixo dessa escala; com texel de 2,5 mm ele não pode baixar sem acne | Renderização | Média |
| R3 | Faixas pretas nas lâminas cilíndricas das pernas | Metal puro refletindo as zonas escuras do estúdio (IBL); some no cinza fosco e não muda com AO, GTAO, sombra ou faces internas | Renderização (direção de arte) | Média |
| R4 | Perda de nitidez em telas grandes ou de alta densidade | `pixelRatio` limitado a 1,75: 81% da nativa em 4K, 61% em 5K | Renderização (configuração) | Baixa a média |
| G1 | Faixas pretas sob a barriga do centauro, com fio de brilho que vira "pontinhos brancos" à distância | As tiras de `estrutura_corpo` (slot `gold`, ~(−0,27; 0,83; 0,07)) têm o enrolamento invertido: de fora se vê o verso, escurecido ×0,3 | Geometria | Média |
| G2 | Reflexos "derretidos" no peito e nas lâminas do modelo leve | O Decimate deixou normais desviando 30–45°+ das faces | Geometria (asset leve) | Alta para celulares |
| G3 | ~300–430 pixels que trocam de ordem de profundidade (bordas de frisos) | Frisos `trim` assentados sobre as placas sem folga, com quantização Draco de 0,02–0,11 mm por primitiva | Geometria + exportação | Baixa |
| G4 | Pontos magenta nas pontas da estrela do peitoral, das cristas do elmo e das garras | Pontas pinçadas: 10.317 triângulos degenerados e 96 normais nulas, concentrados onde a quantização Draco é mais grossa (`estrutura_pernas`, 0,107 mm) | Geometria + exportação | Baixa |
| G5 | Brilho em dente de serra ao longo de sulcos das perneiras, de perto | Parede do sulco irregular na malha: continua no cinza sem sombras e no modo de faces planas | Geometria | Baixa |

Medições de apoio:

- **R1**: na mesma câmera, desligar o GTAO devolve as bordas suavizadas do MSAA; o render padrão fica igual ao "sem MSAA" nas silhuetas finas (haste da flecha), e MSAA 8× continua serrilhado com o GTAO ligado.
- **R2**: na região abdominal, `normalBias` 0,005 recupera a sombra de contato e 0 mostra hachura diagonal. Na joelheira (superfície rasante à luz), 0,005 e 0,008 com mapa de 2048 deixam um pontilhado fino de acne; mapa de 4096 com 0,01 fica limpo e mantém o contato no abdome.
- **R3**: as faixas resistem a AO assada, GTAO, mapa de sombra e faces internas desligados; sem o reflexo do estúdio o ouro fica preto (é todo reflexo).
- **G1**: o Alt + clique confirma triângulos voltados para dentro; no cinza fosco as tiras aparecem normais.
- **G3**: near 10× maior (mais precisão) muda só 0,02–0,03% dos pixels; near 10× menor muda 0,2–0,3% e 1% a 100×, todos em frisos sobre placas (saiote, peitoral, bracelete, manopla, braço da asa).
- **Sombra**: 1024² e 4096² mudam 1,1% e 0,5% dos pixels de perto; a resolução do mapa não é a causa de nenhum artefato visto. O filtro Basic mostra os degraus que o PCF esconde.

Análise de geometria do GLB completo (9,82 M triângulos): 0 arestas não-manifold, 0 arestas com enrolamento trocado dentro de uma superfície (as tiras de G1 estão invertidas por inteiro, por isso não aparecem nesse teste), 10.317 triângulos degenerados (0,1%), 96 normais nulas e 12.884 cantos cuja normal gravada contraria o enrolamento do próprio triângulo (`estrutura_pernas` 3.095, `estrutura_corpo` 1.957, `asa_braco` 1.145).

## 4. O que não é defeito

- **Interior escuro das cascas e da cintura**: slot `inner` mais o escurecimento das faces internas, de propósito (armadura vazia). O modo normais mostra a cintura de frente para a câmera.
- **Estrias na pilha de penas**: são as bordas reais das penas sobrepostas; não mudam sem sombra, sem GTAO, com MSAA 8× ou com resolução 2×.
- **Precisão de profundidade na configuração do site**: adequada (G3 é margem, não falha visível).
- **Resolução do mapa de sombra**: adequada com PCF.

## 5. Próximos passos sugeridos (não aplicados)

Renderização:

1. R1: aplicar SMAA ou FXAA depois do GTAO, ou trocar por uma oclusão em tela que respeite o MSAA.
2. R2: o `normalBias` é medido em metros; reduzir o texel e baixar o bias junto. Mapa de 4096 com 0,01, depois um volume de sombra ajustado à armadura, validando no painel as regiões de `render-audit.sagitario.json`.
3. R3: preencher as lacunas escuras do estúdio com um degradê suave, se a direção de arte quiser menos contraste.
4. R4: subir o limite de `pixelRatio` para 2–2,5 nos aparelhos capazes, ou adaptá-lo pela taxa de quadros.
5. Profundidade: `reversedDepthBuffer` (EXT_clip_control) ou near 0,1–0,2 com far 70, para folga contra G3.

Geometria:

6. G1: corrigir a orientação das tiras no build (o `_orient_outward` por volume assinado não resolve faixas abertas; orientar para fora do eixo do barril).
7. G2: gerar o modelo leve reconstruindo com `DETAIL` maior em vez de decimar, como no pedestal.
8. G3 e G4: erguer os frisos 0,2–0,3 mm acima das placas, fechar as pontas com uma tampa mínima e avaliar quantização de posição de 16 bits nos nós maiores (`estrutura_*`, `arco`).
9. G5: densificar as guias dos sulcos das perneiras ou suavizar a parede no build.

O zoom do site não foi alterado; o painel libera o zoom só para inspeção.
