# Correções da revisão independente de `727cf71`

17/12/2026 · branch `exp/pipeline-hibrido-blender` · Blender 5.2.3 LTS · Node 25.9.0 · Edge headless, ANGLE D3D11, RX 9070 XT

A revisão independente de `727cf71` deu parecer desfavorável ao merge com quatro bloqueadores (B01 a B04) e cinco ressalvas. Esta sprint foi só corretiva: nenhuma otimização nova, nenhuma mudança artística fora dos defeitos apontados. Antes de tudo, por decisão do usuário, a versão EX saiu do site e do build.

## Commits

| Commit | O que fecha |
| --- | --- |
| `41f819a` | Remoção da EX (site, build, GLBs). Encerra B01 por mudança de escopo. |
| `0add37b` | B02 e B03: auditor reescrito, política única dos três estágios, contrato de nós, suíte de regressão. |
| `94d90e5` | Benchmark confere perfil e arquivo (Medium carregava o Full). |
| `115eeac` | B04: serrilhado na crista do arco da asa. |
| `1458ece` | Fase 5: transformações incompatíveis com a desmontagem e teste de desmontagem permanente. |
| `2c1e528` | GLB sem Draco auditada contra a fonte; correções no relatório da otimização. |

## Bloqueadores

### B01. A EX deixou de ser reconstruível

**Resolução:** a EX saiu do projeto a pedido do usuário. O site perdeu o seletor Versão, `?versao=` e a troca no lugar; o build perdeu `--variant` e os construtores usados só pela EX. O último estado da EX está em `727cf71`.

**Evidência:** os três perfis reconstruídos depois da remoção saem idênticos byte a byte aos anteriores (Full e Lite contra os publicados, Medium contra o build da revisão).

**Validação:** 17/17 testes, build de produção, `viewer-shots.mjs` com 31 cenas sem erro nem fireflies.

### B02. A classificação pós-exportação falhava nos dois sentidos

**Causa:** o auditor da GLB media orientação e volume antes de soldar os vértices que o glTF divide por material e normal, e chamava de costura Draco qualquer borda aberta a até 5 passos de grade, sem provar compressão. Uma fresta de 0,04 mm sem Draco virava costura, um cubo invertido dividido por materiais passava. Normais nulas eram contadas depois do importador do Blender, que as troca pela normal da face.

**Correção:** `armorkit/topology.py` é o núcleo comum aos três estágios (solda de posições idênticas antes de medir; cavidade não conta como inversão). A costura exige três provas: as duas primitivas comprimidas (extensão no JSON e bits, origem e alcance lidos do fluxo Draco por `tools/qa/glb_decode_check.cjs`, o decodificador do próprio site), primitivas diferentes e bordas correspondentes dentro de (passo A + passo B) / 2 por eixo. Normais lidas do arquivo. Malha vazia reprova. Verificações profundas que não rodam viram NOT_CHECKED. Interseção entre componentes usa limites de vértices. A pilha da perneira híbrida é auditada antes da fusão.

**Evidência:**

```bash
blender -b --factory-startup --python-exit-code 1 -P tools/blender/tests/test_audit.py
blender -b --factory-startup --python-exit-code 1 -P tools/qa/glb_geometry_audit.py -- tmp/review727/probe.glb tmp/probe.json --no-contract --strict
```

**Validação:** 48/48 casos (fresta de 0,04 mm com e sem Draco, vão de 2 mm, costura legítima comprovada, inversão e troca de orientação divididas por material, componentes com orientações distintas, cavidade, malha vazia, degenerados, autointerseção, interseção entre componentes, casca aberta permitida, fallback sem decodificador). O controle `probe.glb` da revisão agora reprova em quatro nós: `peitoral` 8 aberturas reais (antes "8 costuras Draco"), `arco` 8 aberturas (antes aviso), `elmo` 1 componente invertido, `perneira` 4 arestas trocadas. Medição corrigida do Full: 23.732 costuras comprovadas, 1.176 aberturas reais e 1.712 não-manifold só nas peças legadas, 186 arestas trocadas em `caixa_frente`, 68 colapsos de quantização, nenhuma normal nula.

### B03. O modo estrito não refletia a política

**Correção:** `armorkit/policy.py` dá a cada verificação PASS, WARNING, FAIL, NOT_CHECKED ou KNOWN_EXCEPTION. Exceções em `sagittarius/audit_exceptions.json`, só para as cinco peças legadas (`caixa_*`, `estrutura_*`), com a contagem exata por estágio e perfil: acima reprova, abaixo avisa para baixar. O build roda os três estágios e só substitui a GLB publicada quando não reprova. `glb_geometry_audit.py --strict` sai com 1 exatamente quando a política reprova; `--absolute` ignora as exceções. Uma GLB sem Draco usa as contagens do estágio avaliado.

**Validação:** build dos três perfis com `--enforce-budget`: FAIL 0 em todos os estágios, 22/22/20 KNOWN_EXCEPTION nos estágios 1 e 2 e 11/11/10 no 3. A exportação sem Draco bate com a fonte (1.188 aberturas, 186 trocadas, nenhuma costura nem degenerado).

### B04. Regressão localizada no arco da asa

**Causa** (Blender MCP: wireframe, zebra, raios e normais): o topo da crista é suave até o chanfro, então a normal inclinada do primeiro anel do chanfro tinge os triângulos do topo que tocam nele. Eles vão até o ponto mais próximo da grade hexagonal, e o limite interno do tingimento segue a grade, serrilhando. A posição da borda está certa (±0,05 mm) e as normais do campo dourado também (0,01°). O defeito já existia em `main` em escala menor; a tesselação adaptativa dobrou o passo da grade e espaçou o contorno até 4,5 mm.

**Correção local:** `slab(fine_edge=True)` no Full: amostragem uniforme do contorno e anel de apoio no topo a um terço do raio do chanfro. Só nas duas cristas do arco da asa. Médio e leve idênticos byte a byte; no Full só `asa_braco` muda (+23.082 triângulos, +40 kB).

**Evidência:** `tools/blender/tests/test_kit.py` mede a largura da faixa tingida (0,81 mm com o anel, mediana de 2,64 mm sem ele). Na câmera `close-elmo` do visualizador, com a mesma iluminação, os dentes somem, inclusive os menores que `main` já tinha.

```bash
node tools/qa/perf-benchmark.mjs --label antes --out tmp/antes --lod full --model-override <glb anterior> --shots-only
node tools/qa/perf-benchmark.mjs --label depois --out tmp/depois --lod full --shots-only --compare tmp/antes
```

## Ressalvas

| Ressalva | Correção | Validação |
| --- | --- | --- |
| Pivôs: sapata deslocada 10 cm e nós renomeados passavam; Euler comparado em modo quatérnio | Contrato de nós (`sagittarius/glb_contract.json`) bloqueante; quatérnios com `q` e `-q` equivalentes; contrato ausente é erro; raízes de peça na identidade e escala 1 obrigatórias | `wrong.glb` da revisão reprova (sapata movida 100 mm, `asa_raiz` e `estrutura_cauda` perdidos); testes de deslocamento, meia volta, `-q`, escala, renomeação, reparentamento e filhos |
| Malha vazia, interseção por centroides, totais zerados sem a opção profunda, perneira não auditada antes da fusão | Corrigidos no auditor (B02) | Casos na suíte; 351 achados `rig:` por build |
| Medium carregava o Full no benchmark | `--lod medium` exige `--model-override`; cada carga confere arquivo e SHA-256 | Medium medido com hash `ba713d76` |
| Desmontagem verificada só manualmente | `perf-benchmark.mjs --motion` falha se uma peça não sair, não voar, gerar matriz não finita ou não voltar, ou se a caixa não abrir e fechar | 19 peças nas duas formas, estrutura ancorada, retorno 4×10⁻⁵, caixa abre 0,45 e volta |
| README, pipeline e ai-memory categóricos demais | Números atuais, medições históricas identificadas, correções no relatório da otimização e nos quatro registros do ai-memory | Esta sprint |

## Validação final (Fase 6)

| Verificação | Resultado |
| --- | --- |
| Suíte do auditor e do kit | 48/48 e 3/3 |
| Build Clássica, três perfis, `--enforce-budget` | FAIL 0 nos três estágios; Full 3.626.759 tris / 9,44 MB, Medium 1.376.779 / 4,82 MB, Lite 1.028.875 / 3,98 MB, todos dentro dos tetos |
| Reprodutibilidade | Full e Lite idênticos byte a byte aos publicados; Medium inalterado desde `727cf71` |
| Exportação sem Draco | Estágio 3 igual à fonte |
| Testes unitários e build de produção | 17/17; bundle inicial 61,6 kB transferidos |
| QA visual | 31 cenas, 0 fireflies, 0 erros |
| Desmontagem e remontagem | `--motion` OK nas quatro formas |
| Benchmarks (uma rodada por perfil) | Full 180 fps até 1440p, 4K HiDPI 134,6 / 128,7 fps, warm Objeto 739 ms, VRAM 376,9 MB; Medium 149,7 / 146,7 fps, 465 ms; Lite 180 fps em todas, 419 ms. Revisão: 133,4 / 127,5 (Full) e 148,3 / 142,6 (Medium) |

## Limites e pendências conhecidas

- As verificações profundas (autointerseção, coplanaridade) não rodam na GLB; aparecem como NOT_CHECKED. Nos estágios 1 e 2 exigem `--deep-audit`.
- Abaixo do passo de grade do Draco, uma fresta e uma costura não se distinguem na GLB; quem garante a fonte são os estágios 1 e 2.
- Defeitos legados registrados como exceção, não corrigidos: aberturas e não-manifold de `caixa_*` e `estrutura_*`, 186 arestas trocadas no relevo de `caixa_frente`.
- Marcas escuras pequenas na faixa externa do arco da asa existem desde `main` (em maior número lá) e ficaram fora do escopo de B04.
- O benchmark mede cadência de quadros a 180 Hz, não tempo de GPU, e a VRAM é estimada.
