import type { ClothInfo, PieceInfo } from '../cloth-info';

const t = (pt: string, en: string) => ({ pt, en });

const HEAD = t('Cabeça', 'Head');
const TORSO = t('Tronco', 'Torso');
const ARMS = t('Braços', 'Arms');
const WAIST = t('Cintura', 'Waist');
const LEGS = t('Pernas', 'Legs');

const pair = (id: string, pt: string, en: string, desc: ReturnType<typeof t>, group: ReturnType<typeof t>, femPt = false): PieceInfo[] => [
  { id: `${id}-e`, name: t(`${pt} ${femPt ? 'esquerda' : 'esquerdo'}`, `Left ${en}`), desc, group },
  { id: `${id}-d`, name: t(`${pt} ${femPt ? 'direita' : 'direito'}`, `Right ${en}`), desc, group },
];

export const VIRGO_PIECES: PieceInfo[] = [
  { id: 'elmo', name: t('Elmo', 'Helmet'), group: HEAD, desc: t(
    'Calota fechada com dois chifres curvos que sobem da testa e guardas longas descendo pelos lados do rosto.',
    'A closed cap with two curved horns rising from the brow and long guards running down the sides of the face.') },
  { id: 'peitoral', name: t('Peitoral', 'Chest plate'), group: TORSO, desc: t(
    'Frente do tronco, do cinto à gola alta, aberta em V sob o queixo.',
    'The front of the torso, from the belt up to the high collar, open in a V under the chin.') },
  { id: 'dorsal', name: t('Dorsal', 'Back plate'), group: TORSO, desc: t(
    'Costas do tronco, com a metade de trás da gola.',
    'The back of the torso, with the rear half of the collar.') },
  ...pair('ombreira', 'Ombreira', 'pauldron', t(
    'Placa larga em asa sobre o ombro, que desce num V pelo peito e pelas costas. Por baixo, uma calota cobre o alto do braço.',
    'A broad, wing-like plate over the shoulder that runs down in a V over the chest and the back. A cap beneath it covers the top of the arm.'), ARMS, true),
  ...pair('bracal', 'Braçal', 'upper arm guard', t(
    'Cinge o braço acima do cotovelo e sobe em ponta pelo lado de fora.',
    'Rings the arm above the elbow and rises to a point up its outer side.'), ARMS),
  ...pair('bracelete', 'Bracelete', 'bracer', t(
    'Cobre o antebraço do cotovelo ao punho.',
    'Covers the forearm from the elbow to the wrist.'), ARMS),
  ...pair('manopla', 'Manopla', 'gauntlet', t(
    'Luva fechada que cobre a mão inteira. Na forma de objeto, as duas se juntam em prece.',
    'A closed glove that covers the whole hand. In object form the two join in prayer.'), ARMS, true),
  { id: 'cinturao', name: t('Cinturão', 'Belt'), group: WAIST, desc: t(
    'Cinta da cintura com a fivela em laço e uma gema no centro.',
    'The waist band, with a bow-shaped buckle and a gem in its middle.') },
  { id: 'saiote', name: t('Saiote', 'Tassets'), group: WAIST, desc: t(
    'Quatro abas: a da frente em ponta entre as pernas, uma larga sobre cada quadril e a de trás. Na forma de objeto, são a veste da donzela.',
    'Four flaps: a pointed one in front between the legs, a broad one over each hip and one at the back. In object form they are the maiden’s robe.') },
  ...pair('coxal', 'Coxal', 'thigh guard', t(
    'Do meio da coxa até sobre o joelho, subindo em ponta na frente.',
    'From the middle of the thigh to over the knee, rising to a point in front.'), LEGS),
  ...pair('perneira', 'Perneira', 'greave', t(
    'Da joelheira ao tornozelo, terminando numa bota de salto em bloco.',
    'From the kneecap down to the ankle, ending in a boot with a block heel.'), LEGS, true),
  { id: 'estrutura', name: t('Estrutura de objeto', 'Object frame'), group: t('Totem', 'Totem'), desc: t(
    'O rosto e as asas em leque da donzela na forma de objeto, e o núcleo escuro entre as peças, como as peças de estrutura das figuras colecionáveis. Some quando a armadura é montada.',
    "The maiden's face and fan-shaped wings in object form, and the dark core between the parts, like a collectible figure's object-frame parts. It vanishes when the cloth is assembled.") },
];

export const VIRGO_BOX: PieceInfo = {
  id: 'caixa', name: t('Caixa de Pandora', 'Pandora Box'), group: t('Transporte', 'Transport'), desc: t(
    'Baú dourado que guarda e transporta a armadura, com o signo de Virgem em relevo na porta.',
    'The gold chest that stores and carries the cloth, with the sign of Virgo in relief on its door.'),
};

/** Virgo roughly as seen in the sky: Spica at the foot, the maiden's body and her outstretched arms. */
export const VIRGO_SKY = {
  stars: [
    [0.5, 0.88], [0.46, 0.62], [0.3, 0.52], [0.16, 0.58], [0.58, 0.44],
    [0.7, 0.3], [0.84, 0.22], [0.62, 0.66], [0.78, 0.74], [0.4, 0.32],
  ] as Array<[number, number]>,
  lines: [[0, 1], [1, 2], [2, 3], [1, 4], [4, 5], [5, 6], [1, 7], [7, 8], [4, 9], [9, 2]] as Array<[number, number]>,
};

export const VIRGO_INFO: ClothInfo = {
  kicker: t('ARMADURA DE OURO DA 6ª CASA', 'GOLD CLOTH OF THE 6TH HOUSE'),
  facts: [
    { label: t('GUARDIÃO', 'GUARDIAN'), value: t('Shaka de Virgem', 'Shaka of Virgo'), note: t('O homem mais próximo de Deus', 'The man closest to God') },
    { label: t('CONSTELAÇÃO', 'CONSTELLATION'), value: t('Virgem', 'Virgo'), note: t('A donzela', 'The maiden') },
    { label: t('TEMPLO', 'TEMPLE'), value: t('Casa de Virgem', 'House of Virgo'), note: t('Entre Leão e Libra', 'Between Leo and Libra') },
  ],
  story: t(
    'A armadura da donzela veste o cavaleiro que medita de olhos fechados para guardar o seu cosmo. Na forma de objeto, é uma donzela alada ajoelhada em prece.',
    'The maiden’s cloth dresses the Saint who meditates with his eyes closed to hoard his cosmo. In object form it is a winged maiden kneeling in prayer.',
  ),
  stats: [
    { label: t('CASA', 'HOUSE'), value: 'VI' },
    { label: t('PEÇAS', 'PARTS'), value: '17' },
    { label: t('ALTURA', 'HEIGHT'), value: '—', unit: t('m', 'm'), live: 'height' },
  ],
  mid: { left: t('ARMADURA|DE OURO|DO|ZODÍACO', 'GOLD|CLOTH|OF THE|ZODIAC'), right: t('SERENIDADE|SABEDORIA|COSMO', 'SERENITY|WISDOM|COSMO') },
  forms: [
    {
      id: 'box', title: t('CAIXA DE PANDORA', 'PANDORA BOX'), sub: t('Guardada e selada', 'Stored and sealed'),
      status: t('A armadura repousa na caixa.', 'The cloth rests in its box.'),
      chips: [t('CAIXA SELADA', 'BOX SEALED'), t('SIGNO EM RELEVO', 'SIGN IN RELIEF'), t('17 PEÇAS GUARDADAS', '17 PARTS STORED')],
      context: t('Escolha outra forma para abrir a caixa e libertar a armadura.', 'Pick another form to open the box and release the cloth.'),
    },
    {
      id: 'object', title: t('OBJETO', 'OBJECT'), sub: t('A donzela em prece', 'The maiden in prayer'),
      status: t('A donzela se ajoelha em prece.', 'The maiden kneels in prayer.'),
      chips: [t('MÃOS EM PRECE', 'HANDS IN PRAYER'), t('ASAS EM LEQUE', 'FAN-SHAPED WINGS'), t('CABEÇA INCLINADA', 'HEAD BOWED')],
      context: t('Na forma de objeto, as peças se encaixam na figura da constelação.', 'In object form, the parts lock together into the figure of the constellation.'),
    },
    {
      id: 'worn', title: t('MONTADA', 'ASSEMBLED'), sub: t('Pronta para ser vestida', 'Ready to be worn'),
      status: t('Pronta para ser vestida.', 'Ready to be worn.'),
      chips: [t('OMBREIRAS EM ASA', 'WING-LIKE PAULDRONS'), t('GOLA EM V', 'V COLLAR'), t('SEM CAVALEIRO', 'NO SAINT INSIDE')],
      context: t('Cada peça assume o lugar do corpo e espera pelo seu portador.', 'Every part takes its place on the body and waits for its bearer.'),
    },
  ],
  exploded: {
    status: t('Veja como cada peça se encaixa.', 'See how every part fits together.'),
    context: t('A vista desmontada acompanha a forma escolhida.', 'The exploded view follows the chosen form.'),
  },
  pieces: VIRGO_PIECES,
  box: VIRGO_BOX,
  dossier: {
    overview: {
      title: t('A armadura da donzela', 'The cloth of the maiden'),
      body: [
        t('Uma das doze Armaduras de Ouro, guardada na sexta casa do Santuário. Na forma de objeto, assume a figura de uma donzela alada ajoelhada em prece; montada, se divide em dezessete peças que cobrem o corpo do portador.',
          "One of the twelve Gold Cloths, kept in the Sanctuary's sixth house. In object form it takes the shape of a winged maiden kneeling in prayer; assembled, it splits into seventeen parts that cover the bearer’s body."),
        t('As ombreiras largas em asa, que descem num V sobre o peito, e o elmo de chifres curvos são a sua marca.',
          'Its broad, wing-like pauldrons running down in a V over the chest and its helmet with curved horns are its hallmarks.'),
      ],
      list: [t('Classe: Armadura de Ouro', 'Class: Gold Cloth'), t('Casa: 6ª, Virgem', 'House: 6th, Virgo'), t('Peças: 17', 'Parts: 17'), t('Técnicas do guardião: Tesouro do Céu, Rendição Divina', "Its guardian's techniques: Heaven's Treasure, Divine Surrender")],
    },
    forms: {
      title: t('Três estados, as mesmas peças', 'Three states, the same parts'),
      body: [
        t('Na Caixa de Pandora, a armadura viaja selada. Quando a caixa se abre, as peças se erguem e se encaixam na forma de objeto: a donzela ajoelhada, as mãos juntas diante do rosto e as asas abertas em leque.',
          'In the Pandora box the cloth travels sealed. When the box opens, the parts rise and lock into the object form: the kneeling maiden, her hands joined before her face and her wings spread like fans.'),
        t('Para ser vestida, a figura se desfaz e cada peça voa para o seu lugar no corpo, das botas ao elmo. Aqui você vê a armadura montada sem ninguém dentro.',
          'To be worn, the figure comes apart and each part flies to its place on the body, from the boots to the helmet. Here you see it assembled with no one inside.'),
      ],
    },
    pieces: { title: t('Dezessete peças', 'Seventeen parts'), body: [t('Clique numa peça da lista para destacá-la no modelo.', 'Click a part in the list to highlight it on the model.')] },
    bearers: {
      title: t('Quem a vestiu', 'Who wore it'),
      body: [
        t('Shaka de Virgem, o guardião da sexta casa, tido como a reencarnação de Buda. Mantém os olhos fechados para concentrar o cosmo e só os abre para lutar com todo o seu poder.',
          'Shaka of Virgo, guardian of the sixth house, held to be the reincarnation of the Buddha. He keeps his eyes closed to gather his cosmo and opens them only to fight with all his power.'),
        t('Shun de Andrômeda, Cavaleiro de Bronze, vestiu a armadura de Virgem na batalha final contra Hades, nos Campos Elíseos.',
          'Shun of Andromeda, a Bronze Saint, wore the Virgo cloth in the final battle against Hades, in Elysion.'),
      ],
    },
    legend: {
      title: t('A donzela das estrelas', 'The maiden of the stars'),
      body: [
        t('Na mitologia, a constelação de Virgem costuma ser ligada a Astreia, a deusa da justiça que foi a última a deixar a Terra, ou a Deméter e Perséfone, com a espiga de trigo marcada pela estrela Espiga.',
          'In mythology, the Virgo constellation is often tied to Astraea, the goddess of justice who was the last to leave the Earth, or to Demeter and Persephone, with the ear of wheat marked by the star Spica.'),
        t('No templo de Virgem fica o Jardim das Árvores Gêmeas, onde Shaka escolheu o lugar da própria morte.',
          'In the temple of Virgo lies the Garden of the Twin Sal Trees, where Shaka chose the place of his own death.'),
      ],
    },
  },
};
