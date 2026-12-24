# Virgem: referências

Só a versão **clássica** (o desenho original do anime), direto nesta pasta. As decisões tiradas destas imagens estão na seção 4.12 de [`docs/pipeline-das-armaduras.md`](../../docs/pipeline-das-armaduras.md).

| Arquivo | O que mostra | Fonte | Decide |
| --- | --- | --- | --- |
| `objeto_frente_figura-appendix.jpg` | A forma Objeto em miniatura, sobre o pedestal da constelação | Foto de produto da Tamashii Nations: Saint Cloth Myth Appendix, Gold Cloth Object (2024), [tamashiiweb.com/item/15173](https://tamashiiweb.com/item/15173/) | Forma Objeto: donzela ajoelhada, mãos juntas em prece diante do rosto, cabeça um pouco inclinada, elmo com dois chifres curvos para cima e guardas laterais até o ombro, ombreiras arredondadas, saiote como veste sobre as coxas, perneiras deitadas para trás e duas asas em leque pregueado (peças de estrutura, translúcidas na figura) |
| `geral_frente_modelo3d.png` | Shaka vestido com a armadura, em T, de frente | Render do modelo do jogo em `Armaduras_Classicas/06_Virgem_Shaka.glb` (abaixo) | Silhueta vestida: ombreiras largas em asa que descem num V sobre o peito, gola alta, tronco até o cinto, saiote de quatro abas, braços cobertos do ombro ao punho, pernas inteiras com joelheira e bota de salto |
| `geral_lado-esq_modelo3d.png` | O mesmo, do lado esquerdo | Idem | Perfil: ombreira inclinada para trás, saiote abrindo para fora, panturrilha e bota |
| `geral_costas_modelo3d.png` | O mesmo, de costas | Idem | Costas: o V das ombreiras repetido atrás, aba traseira do saiote em ponta |
| `geral_tres-quartos-esq_modelo3d.png` | O mesmo, a três quartos | Idem | Volume das ombreiras e da gola |

### Modelo 3D do jogo (`Armaduras_Classicas/`, fora do git)

| Arquivo | O que mostra | Decide |
| --- | --- | --- |
| `Armaduras_Classicas/06_Virgem_Shaka.glb` | Shaka vestido com a armadura de Virgem, em T, **sem o elmo** | As formas de todas as peças vestidas, medidas por seções (`tools/blender/virgo/measure.py`). A malha não entra no build nem no site: só os raios suavizados das seções, em `tools/blender/virgo/shapes.json`. Malhas: `CLOTH_pad` (ombreiras e o V do peito), `CLOTH_body` (tronco e gola), `CLOTH_west_F/S/B` (abas do saiote), `CLOTH_arms` (braço inteiro), `CLOTH_globe` (luvas), `CLOTH_legs` (pernas e botas), `CLOTH_shoulders2` (calotas sob as ombreiras). |

O elmo não está no modelo do jogo: a forma vem da figura acima e do anime (chifres curvos, calota fechada e guardas laterais longas).
