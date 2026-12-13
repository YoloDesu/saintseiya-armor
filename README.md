# Santuário · Arquivo das Armaduras de Ouro

Site estático de fã que mostra as 12 Armaduras de Ouro de Saint Seiya em 3D, com o layout inspirado no configurador [wayne.rabisco.net](https://wayne.rabisco.net). A primeira armadura disponível é a de **Sagitário**. As outras 11 aparecem no seletor como "em breve".

Cada armadura tem três estados, e as peças voam de um para o outro:

- **Caixa de Pandora**: o baú dourado com o signo em relevo. Ele sobe pelo pedestal e abre para libertar a armadura.
- **Objeto**: a forma de totem. Em Sagitário, é o centauro arqueiro com o arco tensionado.
- **Montada**: a vestimenta completa, sem cavaleiro dentro.

Também é possível desmontar a armadura (vista explodida), trocar o acabamento (Ouro Clássico, Polido, Envelhecido ou Traço de Anime), ver o desenho técnico com cotas, ativar os pinos das 19 peças, elevar o cosmo, abrir o dossiê, alternar entre PT e EN e compartilhar um link que restaura a configuração.

> Projeto de fã, sem fins lucrativos. Saint Seiya © Masami Kurumada / Toei Animation. Os modelos são interpretações estilizadas geradas em código. Nenhuma imagem ou modelo oficial foi usado.

## Stack

- Angular 21 (standalone, zoneless e signals), com CSS puro.
- three.js r187, carregado sob demanda: o bundle inicial tem cerca de 62 kB transferidos.
- Modelos **procedurais**, sem `.glb`: cascas elípticas, placas extrudadas e tubos.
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
    environment.ts             céu, estrelas, pedestal e luzes
src/styles/      tokens do tema e layout do palco (1728×995 em paisagem, 760×1500 em retrato)
```

## Como adicionar uma nova armadura

1. Crie `src/app/cloths/<signo>/<signo>.info.ts` com um `ClothInfo`: textos, formas, peças e dossiê.
2. Crie `model/pieces.ts` com os construtores das peças. Cada um recebe `(bank, owner)` e devolve `{ root, apply? }`. Monte as peças com `shell`, `plate`, `groove` e `rimRow` do kit e com `Rigid` de `materials.ts`.
3. Crie `model/<signo>.model.ts` exportando um `ClothModel`. Ele define a pose de cada peça nas formas `object` e `worn` (veja os helpers `P`, `aimPose`, `basisPose`, `compose` e `mirrorPose`), a ordem de montagem, os canais de articulação e a câmera de cada forma.
4. Em `registry.ts`, preencha `info`, `constellation` e `model: () => import(...)` da armadura. Ela passa a ficar disponível no seletor.

Os ids das peças servem também como nomes de nó. Se no futuro houver modelos `.glb`, basta trocar o construtor procedural de uma peça pelo nó correspondente, sem mudar o restante.
