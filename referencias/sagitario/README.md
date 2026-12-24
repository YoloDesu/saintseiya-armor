# Sagitário: referências

O site e o build têm só a versão **clássica** (`classica/`). A versão EX saiu do site e do build em 17/12/2026 (último estado no commit `727cf71`); as fotos dela ficam em `ex/` só como arquivo, sem uso na modelagem atual. As decisões de motivo tiradas destas imagens estão na seção 4.6 de [`docs/pipeline-das-armaduras.md`](../../docs/pipeline-das-armaduras.md).

## Clássica (`classica/`)

O desenho original do anime.

| Arquivo | O que mostra | Fonte | Decide |
| --- | --- | --- | --- |
| `geral_frente_estatua.png` | Estátua em tamanho real, de frente, um pouco virada | Foto de uma estátua exposta numa loja no Japão, enviada pelo usuário | Escudo de sete lados com duas volutas abertas e pendente curto, abdome, cinto, saiote, elmo em espinho, braçadeiras e dorso das luvas |
| `geral_frente_exposicao.jpg` | Vista da estátua inteira, ligeiramente de baixo | [Foto de exposição, Manga Mugen](https://mangamugen.forumactif.com/t2965-l-armure-d-or-du-sagittaire-en-taille-reelle) | Confirma a silhueta dos punhos, as placas laterais do antebraço e o volume do peito. Para o traçado fino prevalece a foto da loja. |
| `geral_frente_modelo3d.png` | Modelo 3D do totem (o centauro arqueiro), de frente | Capturas de um modelo 3D de terceiros, enviadas pelo usuário | Forma Objeto: apoio das patas, pata erguida e abertura do arco. Também arco com volutas, caneleiras, joelheiras, braços |
| `geral_lado_modelo3d.png` | O mesmo totem de lado | Idem | Medidas da forma Objeto: juntas das pernas, altura do dorso e do ventre, ponta das asas (seção 4.8 do pipeline). Perfil das pernas e das asas |
| `geral_topo_modelo3d.png` | O mesmo totem visto de cima | Idem | Ombreiras e asas vistas de cima |
| `geral_costas_modelo3d.png` | O mesmo totem de costas | Idem | Costas lisas com nervura, garupa, panturrilha em painéis, asas |
| `asas_costas_3d.png` | Vista traseira de modelo 3D com asas de anjo abertas em arco estreito nos ombros e penas longas em leque diagonal até a panturrilha | Enviada pelo usuário | Silhueta em arco arredondado de anjo das asas clássicas, camadas de coberturas e leque separado das primárias |
| `luvas_punhos_serrados.png` | Close de luva sem dedos (punho cerrado) mostrando cobertura completa da mão, nós dos dedos facetados e base aberta das falanges com apenas os dedos para fora | Enviada pelo usuário | Desenho da manopla/luva clássica: luva cobrindo dorso, palma e base dos dedos/polegar, com nós facetados e aberturas curtas deixando apenas os dedos para fora |
| `perneira_costas_jogo.png` | A armadura vestida, de costas e um pouco de lado, num templo, com o Pégaso ao fundo | Captura de um jogo de Saint Seiya, enviada pelo usuário em 24/12/2026 | Bota de armadura: salto em bloco, sola fina em arco, bico afilado, peito do pé em placas e o cano subindo direto da perneira. Também a panturrilha com voluta grande do lado de fora |

### Modelo 3D do jogo (`Armaduras_Classicas/`, fora do git)

Desde 24/12/2026 a raiz do repositório tem a pasta `Armaduras_Classicas/`, enviada pelo usuário: os modelos 3D das doze armaduras de ouro com os seus cavaleiros, extraídos de um jogo de Saint Seiya. **Não versione a pasta** (está no `.gitignore`) nem copie as malhas para o build: elas servem só para medir as formas, com `tools/blender/qa_reference.py` (seção 4.6.3 do pipeline).

| Arquivo | O que mostra | Decide |
| --- | --- | --- |
| `Armaduras_Classicas/09_Sagitario_Aiolos.glb` | Aiolos vestido com a armadura de Sagitário, em T, com seis texturas | Silhueta e seções de todas as peças vestidas: elmo em máscara, ombreira em capuz e calota em cúpula, tronco em V sem placas peitorais, gola reta, placa da espinha, cinto e saiote, asas rentes às costas, pernas e lâmina do calcanhar. O braço de cima e o deltoide deformam quando o esqueleto desce da pose em T: não meça ali. |

## EX (`ex/`, arquivada)

A linha Myth Cloth EX, fora do escopo desde 17/12/2026: não use estas imagens para decidir a clássica. Fotos de produto da Bandai/Tamashii Nations da figura de Sagitário com o Seiya, enviadas pelo usuário. Só a armadura interessa; o personagem não é modelado.

| Arquivo | O que mostra | Decide |
| --- | --- | --- |
| `geral_frente.png` | Figura inteira de frente, em pé | Silhueta geral, asas vestidas pendendo até os tornozelos, pernas, saiote |
| `geral_pose-arqueiro_frente.png` | Pose de arqueiro, de frente | Arco (colares na empunhadura, pontas em gancho), flecha farpada, braço da corda |
| `geral_pose-arqueiro_costas.png` | A mesma pose, de costas | Elmo visto de trás, asas abertas para trás, mão da corda junto ao rosto |
| `ombreira_frente.png` | Busto sem elmo | Ombreiras em meia-lua com voluta, calotas no deltoide, gola alta com o oval, emblema do peito |
| `elmo_frente.png` | Close do elmo de frente | Tiara: crista em pipa, barras da testa, chifres em V, guardas da face |
| `elmo_frente_2.png` | O mesmo close, outra expressão | Confirma os detalhes do elmo |
| `geral_pose-voo.png` | Pose de voo | Asas abertas, saiote e pernas em movimento |
