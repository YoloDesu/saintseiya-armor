# Santuário · Arquivo das Armaduras de Ouro

Site estático de fã que mostra as 12 Armaduras de Ouro de Saint Seiya em 3D, com o layout inspirado no configurador [wayne.rabisco.net](https://wayne.rabisco.net). A primeira armadura disponível é a de **Sagitário**. As outras 11 aparecem no seletor como "em breve".

Cada armadura tem três estados, e as peças voam de um para o outro:

- **Caixa de Pandora**: o baú dourado com o signo em relevo. Ele sobe pelo pedestal e abre para libertar a armadura.
- **Objeto**: a forma de totem. Em Sagitário, é o centauro arqueiro com o arco tensionado.
- **Montada**: a vestimenta completa e vazia, sem cavaleiro dentro: as cascas são abertas e o interior escuro aparece pela gola, pelos punhos e pelas laterais. Em Sagitário, ela segura o arco na mão esquerda e a flecha na direita.

Também é possível desmontar a armadura (vista explodida), trocar o acabamento (Ouro Clássico, Polido, Envelhecido ou Traço de Anime), ver o desenho técnico com cotas, ativar os pinos das 19 peças (mais a estrutura do centauro), elevar o cosmo, disparar a flecha (na Montada, o corpo todo se move: ela ergue o arco, encaixa a flecha, puxa, dispara a flecha dourada num rastro de cosmo e volta ao repouso enquanto outra se forma na mão; no Objeto, o centauro solta a corda e outra flecha se forma no arco), abrir o dossiê, alternar entre PT e EN e compartilhar um link que restaura a configuração.

> Projeto de fã, sem fins lucrativos. Saint Seiya © Masami Kurumada / Toei Animation. Os modelos são interpretações próprias, esculpidas em código. Fotos oficiais de figuras e o anime serviram só como referência visual: nenhuma imagem ou modelo de terceiros está incluído no projeto.

## Stack

- Angular 21 (standalone, zoneless e signals), com CSS puro.
- three.js r187, carregado sob demanda: o bundle inicial tem cerca de 62 kB transferidos.
- Modelo detalhado de Sagitário e da Caixa de Pandora esculpido no **Blender** via Python (`tools/blender`) e exportado como GLB com Draco. A armadura clássica tem 3,27 milhões de triângulos e 7,78 MB no desktop (LOD0), 1,05 milhão e 3,61 MB no perfil médio (LOD1, gerado sob demanda) e 754 mil e 2,86 MB na versão leve (LOD2). Cada vértice leva a oclusão assada no Cycles. O modelo procedural em three.js continua como reserva.
- Céu: cúpula procedural (`sky.ts`) com nebulosas, a faixa da Via Láctea, galáxias espirais girando devagar e uma poeira de estrelas, sob milhares de estrelas cintilantes (as mais brilhantes em forma de ✦). Tudo deriva lentamente e se acende quando o cosmo é elevado; nos aparelhos modestos o céu é mais leve.
- Pedestal do Santuário: crepidoma grego de mármore branco esculpido no Blender (`tools/blender/build_pedestal.py`), com friso de grega em ouro e o círculo do zodíaco em mármore negro com os 12 signos incrustados. O signo da armadura aberta se acende e pulsa com o cosmo. Os veios do mármore são desenhados no shader; há uma versão leve para celulares.
- Renderização: ouro PBR com a oclusão assada (lavagem escura nos entalhes, interior das cascas apagado) e uma leve variação de polimento no espaço do objeto, estúdio de reflexão com faixas de luz, sombras de contato em tela (GTAO) nos computadores capazes, bloom e tons ACES. O acabamento Anime e o desenho técnico desenham o traço em tela (`InkPass`, Sobel sobre normais e profundidade), com custo independente da contagem de triângulos.
- Fontes self-hosted: Saira e Barlow Semi Condensed, ambas com licença OFL.
- Áudio da interface sintetizado com WebAudio, sem arquivos de som.
- Testes com Vitest (`ng test`).

## Rodando

```bash
npm install
npm start          # http://localhost:4200
npm test -- --watch=false
npm run build      # saída estática em dist/saintseiya-armor/browser
```

O conteúdo de `dist/saintseiya-armor/browser` pode ser publicado em qualquer host estático. Para o GitHub Pages, use `ng build --base-href /saintseiya-armor/`.

### QA visual do visualizador

```bash
npm run build
node tools/qa/viewer-shots.mjs tmp/qa
```

Abre o build no Edge ou Chrome headless e captura 44 cenas, incluindo as três formas, os acabamentos, o desenho técnico, o modelo leve, a armadura inteira e por peça, o disparo da flecha e a interface. Mede a carga do palco e a taxa de quadros com a câmera em movimento. O script falha com erro de página, armadura ausente ou pixels verdes ou vermelhos saturados. Sem GPU, use `SHOT_GL=swiftshader`. `SHOT_ONLY=classica-elmo,classica-saiote` roda só essas cenas. Uma cena com `focus: '<peça>'` enquadra a peça pelo painel `?debug=1`. A taxa de quadros varia com a carga da placa de vídeo. Compare com uma cena de controle (seção 8.2 do pipeline). No site, `?ao=0` desliga as sombras de contato e `?lod=full|lite` força o nível de detalhe.

## Modelo detalhado (Blender)

O processo completo (como Sagitário chegou aqui, convenções, critérios de qualidade, armadilhas e o checklist para as próximas armaduras) está em [`docs/pipeline-das-armaduras.md`](docs/pipeline-das-armaduras.md).

Sagitário tem uma versão só, a **clássica**: o desenho original do anime, como na estátua em tamanho real. A versão Myth Cloth EX saiu do site e do build em 17/12/2026 para concentrar o trabalho na clássica; o último estado dela está no commit `727cf71`. O GLB é gerado por código, sem edição manual, com a cópia leve (o perfil médio, `--medium`, sai do mesmo comando quando pedido):

```bash
blender -b --factory-startup --python-exit-code 1 -P tools/blender/build_sagittarius.py -- --out public/models/sagittarius-classic.glb --lite public/models/sagittarius-classic-lite.glb
# o ciclo inteiro em cerca de 5 min (seção 8 do pipeline): os três níveis em três Blenders para tmp/build,
# as verificações sem navegador ao mesmo tempo (publicando em public/models) e as 44 cenas em sete navegadores
node tools/qa/build-all.mjs
node tools/qa/check-all.mjs --publish
SHOT_JOBS=7 node tools/qa/viewer-shots.mjs tmp/qa
# prévias renderizadas de algumas peças (4 ângulos cada), já com a oclusão assada:
blender -b --factory-startup -P tools/blender/build_sagittarius.py -- --only peitoral,asa --preview <pasta>
# rascunho rápido sem o bake do Cycles:
blender -b --factory-startup -P tools/blender/build_sagittarius.py -- --only asa --preview <pasta> --no-bake
# acabamento de close-up: mede uma peça com e sem kit.premium e renderiza as duas no estúdio e na zebra:
blender -b --factory-startup -P tools/blender/qa_closeup.py -- --piece peitoral --shots <pasta>
# só a peça certa mudou? triângulos por nó entre o GLB anterior e o novo (falha se outro nó mudou):
git show HEAD:public/models/sagittarius-classic.glb > tmp/antes.glb
python tools/qa/glb_diff.py tmp/antes.glb public/models/sagittarius-classic.glb --expect peitoral
# o pedestal do Santuário (comum a todas as armaduras):
blender -b --factory-startup --python-exit-code 1 -P tools/blender/build_pedestal.py -- --out public/models/pedestal.glb --lite public/models/pedestal-lite.glb
```

- `tools/blender/armorkit/kit.py` modela no "espaço de folha": cada placa é um contorno 2D com espessura e bordas arredondadas (`slab`). Frisos, espirais e bordas em relevo (`ribbon`) ficam no mesmo espaço. Tudo é então embrulhado sobre uma superfície curva (peito, cilindro do braço, cabeça…). Nas cascas, a face de baixo usa o material `inner` (ouro escuro e fosco), para que a armadura leia como metal oco.
- A densidade é global: os passos em espaço de folha são multiplicados por `DETAIL` (variável `ARMOR_DETAIL`, padrão 0,5). O topo de cada placa, onde ficam os entalhes, é triangulado nessa densidade; a face interna fica esparsa. Os entalhes são sulcos usinados (fundo arredondado e paredes íngremes) definidos por fileiras de pontos paralelas ao traço, e `chased_plate(..., panel=)` grava a linha de painel que acompanha o contorno da placa.
- `tools/blender/armorkit/bake.py` assa a oclusão no Cycles (GPU quando houver) e grava em `COLOR_0`: R é a oclusão próxima (entalhes, frestas, base dos rebites), G a distante (interior das cascas, vãos entre placas) e B as bordas convexas. Cada peça é assada isolada; penas, tampa, porta e lâminas articuladas são assadas sozinhas, porque se movem no site.
- `tools/blender/sagittarius/` contém as peças: elmo de crista com asas, couraça com placas peitorais e abdominais, ombreiras em calha, asas com 11 penas longas, braços, pernas com botas, arco, flecha e a **estrutura de objeto**. A estrutura é a armação interna que dá corpo ao centauro, como as peças de *object frame* das figuras colecionáveis, e some quando a armadura é montada.
- As peças do lado direito são espelhadas a partir das esquerdas. Penas, calotas e braçadeiras dos ombros, placas do saiote, joelheiras, tornozeleiras e botas têm nós próprios, com origem na junta: abrem as asas e dobram com o corpo do centauro na forma Objeto (`JOINTS`, em `sagittarius.model.ts`), e as do ombro acompanham os braços da Montada quando ela dispara (`wornShot`). Os acabamentos do site usam os materiais `gold`, `trim`, `pale`, `dark`, `gem` e `inner`.
- A armadura é vazia: não há manequim, máscara, dedos ou forro com aspecto de pele. As manoplas têm falanges ocas, as braçadeiras abrem no lado interno e o abdômen é feito de lâminas sobrepostas.
- O alvo da clássica são as formas da estátua em tamanho real: silhueta, volumes e proporções medidos na foto (seção 4.6.2 do pipeline). As placas da ombreira, da coxa, do joelho e das asas têm o campo liso, prontas para receber detalhes à mão. Arco, elmo, couraça, saiote, bracelete e perneira têm entalhes e volutas modelados na malha.
- Na forma Objeto, a estrutura completa o centauro: barril em lâminas sobre um núcleo escuro, flancos e garupa em placas, cauda, cintura e braços segmentados, gola, e as pernas que faltam, com as mesmas formas do coxal e da perneira. O arqueiro veste as próprias peças da armadura; os coxais armam as patas dianteiras e as perneiras, as traseiras. Os encaixes das asas (`dorsal_encaixes`) somem nessa forma.
- `sagittarius/box.py` modela a **Caixa de Pandora**, incluindo as colunas caneladas, as dobradiças intercaladas e os medalhões laterais. `sagittarius/relief.py` define a anatomia, as placas e os sulcos do centauro em relevo na porta. A tampa e a porta são nós com origem na dobradiça para a animação no visualizador.
- **Acabamento de close-up** (`kit.premium`, seção 4.9 do pipeline). A clássica usa esse modo em todas as peças. Os frisos e as volutas são geométricos. A construção mantém as articulações e o interior oco. Para iterar no Blender aberto pelo MCP, use `tools/blender/live.py` (seção 8.1).
- A versão leve sai do mesmo build, reconstruída com `DETAIL` maior (`--lite-detail`, padrão 2,8) em vez de decimada, e assada de novo. O site escolhe a versão automaticamente (`?lod=full` ou `?lod=lite` força uma delas).
- O build audita cada perfil em três estágios com uma política só (seção 8.3 do pipeline): a malha base e a avaliada antes do bake, e a GLB exportada e decodificada, com o contrato de nós (pivôs, pais, filhos e materiais). A GLB só substitui o arquivo publicado quando a auditoria não reprova. Não há exceções registradas (`tools/blender/sagittarius/audit_exceptions.json` está vazio): qualquer defeito bloqueante reprova o build. A suíte do auditor roda com `blender -b --factory-startup --python-exit-code 1 -P tools/blender/tests/test_audit.py`.
- Referências visuais da modelagem própria. [Saint Cloth Myth EX Sagitário, Tamashii Nations](https://tamashiiweb.com/item/15298/?wovn=en) · [Cloth Sagitarius, GremorySaiyan](https://sketchfab.com/3d-models/cloth-sagitarius-8028c71014ae4c2498c8adcd2a8f6c93)

## Estrutura

```
src/app/
  core/          estado (signals), estado na URL, i18n PT/EN, áudio
  features/      cabeçalho, herói, palco 3D, seletor, dossiê, popovers, aviso de fã
  cloths/
    registry.ts                as 12 armaduras (casa, glifo, guardião, status)
    cloth-info.ts              contrato dos textos de UI de uma armadura
    sagittarius/
      sagittarius.info.ts      textos PT/EN, peças, formas e dossiê
      model/pieces.ts          os 19 construtores procedurais
      model/sagittarius.model.ts  poses (objeto/montada), ordem de montagem, câmera
  three/
    armor-viewer.ts            cena, transições, cosmo, pinos, desenho técnico, miniaturas
    kit/geometry.ts            vocabulário de geometria (shell, plate, groove, rim…)
    materials.ts               acabamentos e slots de material (gold/trim/pale/dark)
    pose.ts                    poses, espelhamento e voo em arco entre poses
    pandora-box.ts             a Caixa de Pandora
    environment.ts             palco: estúdio de reflexão, luzes, brilho do piso
    sky.ts                     céu com nebulosas, Via Láctea, galáxias girando e estrelas
    pedestal.ts                pedestal grego de mármore com o zodíaco (GLB de build_pedestal.py)
src/styles/      tokens do tema e layout do palco (desenhado em 1728×995 na paisagem e 760×1500 no retrato, escalado e esticado para preencher a janela: colunas presas às bordas, centro ao centro e a faixa inferior ao rodapé)
```

## Como adicionar uma nova armadura

1. Crie `src/app/cloths/<signo>/<signo>.info.ts` com um `ClothInfo`: textos, formas, peças e dossiê.
2. Crie `model/pieces.ts` com os construtores das peças. Cada um recebe `(bank, owner)` e devolve `{ root, apply? }`. Monte as peças com `shell`, `plate`, `groove` e `rimRow` do kit e com `Rigid` de `materials.ts`.
3. Crie `model/<signo>.model.ts` exportando um `ClothModel`. Ele define a pose de cada peça nas formas `object` e `worn` (veja os helpers `P`, `aimPose`, `basisPose`, `compose` e `mirrorPose`), a ordem de montagem, os canais de articulação, a câmera de cada forma e, se a armadura atira, o disparo (`shots`, com `stance` quando o corpo se move para atirar).
4. Em `registry.ts`, preencha `info`, `constellation` e `model: () => import(...)` da armadura. Ela passa a ficar disponível no seletor.

Os ids das peças servem também como nomes de nó. Se no futuro houver modelos `.glb`, basta trocar o construtor procedural de uma peça pelo nó correspondente, sem mudar o restante.
