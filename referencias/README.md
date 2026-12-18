# Referências visuais das armaduras

Fotos e capturas que definem como cada armadura deve ficar. Elas são a fonte da verdade da modelagem: todo motivo, proporção e forma vem daqui (veja a seção 4.6 de [`docs/pipeline-das-armaduras.md`](../docs/pipeline-das-armaduras.md)). Várias IAs trabalham neste projeto em sequência; esta pasta existe para que todas partam das mesmas imagens, sem depender do que foi colado num chat.

## Estrutura

```
referencias/
  <armadura>/            uma pasta por armadura, com o slug do site (sagitario, leao, ...)
    README.md            manifesto: o que cada imagem mostra, de onde veio e para que serve
    <versao>/            uma pasta por versão da armadura (classica; ex/ em Sagitário só como arquivo)
      <peca>_<vista>[_<detalhe>].<ext>
```

Uma armadura que só tenha uma versão pode guardar as imagens direto na pasta dela.

## Nomes dos arquivos

`<peca>_<vista>[_<detalhe>].<ext>`, em minúsculas e sem acentos:

- **peça:** o id da peça no site (`elmo`, `peitoral`, `dorsal`, `cinturao`, `saiote`, `ombreira`, `bracelete`, `manopla`, `coxal`, `perneira`, `asa`, `arco`, `flecha`, `caixa`), ou `geral` para a armadura inteira vestida e `objeto` para a forma de totem.
- **vista:** `frente`, `costas`, `lado-esq`, `lado-dir` (lado da própria armadura), `lado` quando não se sabe qual, `tres-quartos-esq`, `tres-quartos-dir`, `topo`, `baixo`, ou `pose-<nome>` para poses de ação.
- **detalhe** (opcional): a fonte ou um número quando há mais de uma imagem igual (`_estatua`, `_modelo3d`, `_2`).

Exemplos: `ex/elmo_frente.png`, `classica/geral_costas_modelo3d.png`, `ex/geral_pose-arqueiro_costas.png`.

## O que fotografar ou reunir

Em ordem de utilidade:

1. **Giro da figura inteira** em ângulos conhecidos (frente, 45°, lado, costas, topo), fundo liso e lente longa (pouca perspectiva).
2. **Close de cada peça** de frente e de lado.
3. **Manual da figura** ou folha de peças, que mostra cada peça separada, quase como uma planta.
4. Fotos de produto e capturas do anime, para os motivos e a pose do totem.

## Regras

- **As imagens não vão para o git.** Fotos de produto têm direitos autorais e o repositório é público: o `.gitignore` exclui as imagens desta pasta e só os manifestos (`README.md`) e as pastas vazias (`.gitkeep`) são versionados. Quem clonar o projeto sabe pelo manifesto quais imagens faltam.
- **Toda imagem nova entra no manifesto** da armadura, com o que mostra, a fonte e as peças que ela decide.
- **Imagens de defeitos do próprio site não são referência**: elas vão para a conversa ou para o ai-memory, não para cá.
- Quando duas referências discordam (estátua e figura EX, por exemplo), isso costuma indicar versões diferentes da armadura, não um erro: registre no manifesto qual versão cada uma define.
