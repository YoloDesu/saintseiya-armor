import type { ClothInfo, PieceInfo } from '../cloth-info';

const t = (pt: string, en: string) => ({ pt, en });

const HEAD = t('Cabeça', 'Head');
const TORSO = t('Tronco', 'Torso');
const ARMS = t('Braços', 'Arms');
const WAIST = t('Cintura', 'Waist');
const LEGS = t('Pernas', 'Legs');
const WINGS = t('Asas', 'Wings');
const WEAPONS = t('Armas', 'Weapons');

const pair = (id: string, pt: string, en: string, desc: ReturnType<typeof t>, group: ReturnType<typeof t>, femPt = false): PieceInfo[] => [
  { id: `${id}-e`, name: t(`${pt} ${femPt ? 'esquerda' : 'esquerdo'}`, `Left ${en}`), desc, group },
  { id: `${id}-d`, name: t(`${pt} ${femPt ? 'direita' : 'direito'}`, `Right ${en}`), desc, group },
];

export const SAGITTARIUS_PIECES: PieceInfo[] = [
  { id: 'elmo', name: t('Elmo', 'Helmet'), group: HEAD, desc: t(
    'Tiara com crista central em lâmina e penas nas têmporas. Protege a cabeça sem fechar o rosto.',
    'A circlet with a central blade crest and feathers at the temples. It guards the head without closing the face.') },
  { id: 'peitoral', name: t('Peitoral', 'Chest plate'), group: TORSO, desc: t(
    'Placa frontal do tronco, com relevo muscular, frisos em espiral e o emblema de flecha no esterno.',
    'The front torso plate, with muscle relief, spiral ridges and an arrow emblem on the sternum.') },
  { id: 'dorsal', name: t('Dorsal', 'Back plate'), group: TORSO, desc: t(
    'Protege as costas e carrega os encaixes das asas, tanto no corpo quanto no arqueiro do centauro.',
    "Guards the back and carries the wing sockets, on the body and on the centaur's archer alike.") },
  ...pair('ombreira', 'Ombreira', 'pauldron', t(
    'Meia-lua que nasce junto à gola, passa sobre o ombro e sobe até a ponta. Por baixo, uma calota cobre o alto do braço.',
    'A crescent that starts beside the collar, crosses the shoulder and rises to its tip. A cap beneath it covers the top of the arm.'), ARMS, true),
  ...pair('bracelete', 'Bracelete', 'bracer', t(
    'Protege o antebraço e o cotovelo, com uma aleta externa.',
    'Guards the forearm and elbow, with an outer fin.'), ARMS),
  ...pair('manopla', 'Manopla', 'gauntlet', t(
    'Cobre o dorso da mão. No centauro, uma segura o arco e a outra puxa a corda.',
    'Covers the back of the hand. On the centaur, one holds the bow and the other draws the string.'), ARMS, true),
  { id: 'cinturao', name: t('Cinturão', 'Belt'), group: WAIST, desc: t(
    'Cinta da cintura com medalhão do signo. No centauro, marca onde o arqueiro encontra o corpo do cavalo.',
    "The waist band with the sign's medallion. On the centaur it marks where the archer meets the horse's body.") },
  { id: 'saiote', name: t('Saiote', 'Tassets'), group: WAIST, desc: t(
    'Placa frontal e tassets laterais que protegem o quadril. No centauro, a aba de trás se deita sobre o dorso do cavalo.',
    "A front plate and side tassets that protect the hips. On the centaur the rear flap lies down on the horse's back.") },
  ...pair('coxal', 'Coxal', 'thigh guard', t(
    'Protege a coxa e o joelho. No centauro, forma as patas dianteiras.',
    "Guards the thigh and knee. On the centaur they become the front legs."), LEGS),
  ...pair('perneira', 'Perneira', 'greave', t(
    'Protege a canela e a panturrilha e termina numa bota com uma asa no calcanhar. No centauro, forma as patas traseiras.',
    'Guards the shin and calf and ends in a boot with a wing at the heel. On the centaur they become the hind legs.'), LEGS, true),
  ...pair('asa', 'Asa', 'wing', t(
    'Onze penas articuladas que se abrem em leque. Dão ao portador a capacidade de voar.',
    'Eleven hinged feathers that open like a fan and let the bearer fly.'), WINGS, true),
  { id: 'arco', name: t('Arco de Ouro', 'Golden Bow'), group: WEAPONS, desc: t(
    'Arco recurvo com ornamentos de penas nas lâminas. Só se tensiona por quem luta pela justiça.',
    'A recurve bow with feather ornaments on its limbs. Only one who fights for justice can draw it.') },
  { id: 'flecha', name: t('Flecha de Ouro', 'Golden Arrow'), group: WEAPONS, desc: t(
    'Dizem que, disparada com o cosmo certo, nada consegue detê-la.',
    'It is said that, loosed with the right cosmo, nothing can stop it.') },
  { id: 'estrutura', name: t('Estrutura de objeto', 'Object frame'), group: t('Totem', 'Totem'), desc: t(
    'Armação interna que sustenta o corpo de cavalo na forma de objeto, como as peças de estrutura das figuras colecionáveis. Some quando a armadura é montada.',
    "The inner frame that holds the horse body together in object form, like a collectible figure's object-frame parts. It vanishes when the cloth is assembled.") },
];

export const BOX_INFO: PieceInfo = {
  id: 'caixa', name: t('Caixa de Pandora', 'Pandora Box'), group: t('Transporte', 'Transport'), desc: t(
    'Baú dourado que guarda e transporta a armadura. Na porta, o centauro arqueiro em alto-relevo entre volutas; na tampa, uma estrela de oito pontas; nas costas, alças de couro para carregá-la.',
    'The gold chest that stores and carries the cloth. Its door shows the centaur archer in high relief among scrolls; the lid bears an eight-pointed star and the back has leather straps to carry it.'),
};

/** The "teapot" of Sagittarius, roughly as seen in the sky. */
export const SAGITTARIUS_SKY = {
  stars: [
    [0.18, 0.62], [0.36, 0.55], [0.4, 0.78], [0.42, 0.34], [0.56, 0.5],
    [0.6, 0.74], [0.72, 0.38], [0.84, 0.52], [0.74, 0.66], [0.9, 0.3],
  ] as Array<[number, number]>,
  lines: [[0, 1], [0, 2], [1, 2], [1, 3], [3, 4], [1, 4], [4, 5], [2, 5], [4, 6], [6, 7], [7, 8], [8, 5], [6, 9]] as Array<[number, number]>,
};

export const SAGITTARIUS_INFO: ClothInfo = {
  kicker: t('ARMADURA DE OURO DA 9ª CASA', 'GOLD CLOTH OF THE 9TH HOUSE'),
  facts: [
    { label: t('GUARDIÃO', 'GUARDIAN'), value: t('Aiolos de Sagitário', 'Aiolos of Sagittarius'), note: t('Irmão mais velho de Aiolia de Leão', 'Elder brother of Aiolia of Leo') },
    { label: t('CONSTELAÇÃO', 'CONSTELLATION'), value: t('Sagitário', 'Sagittarius'), note: t('O centauro arqueiro', 'The centaur archer') },
    { label: t('TEMPLO', 'TEMPLE'), value: t('Casa de Sagitário', 'House of Sagittarius'), note: t('Entre Escorpião e Capricórnio', 'Between Scorpio and Capricorn') },
  ],
  story: t(
    'A armadura do centauro arqueiro traz asas que permitem voar e o Arco e a Flecha de Ouro. Mesmo sem o seu guardião, continua respondendo ao cosmo de quem luta por Athena.',
    'The centaur archer’s cloth carries wings for flight and the Golden Bow and Arrow. Even without its guardian, it still answers the cosmo of those who fight for Athena.',
  ),
  stats: [
    { label: t('CASA', 'HOUSE'), value: 'IX' },
    { label: t('PEÇAS', 'PARTS'), value: '19' },
    { label: t('ALTURA', 'HEIGHT'), value: '—', unit: t('m', 'm'), live: 'height' },
  ],
  mid: { left: t('ARMADURA|DE OURO|DO|ZODÍACO', 'GOLD|CLOTH|OF THE|ZODIAC'), right: t('VOO|PRECISÃO|LEALDADE', 'FLIGHT|PRECISION|LOYALTY') },
  forms: [
    {
      id: 'box', title: t('CAIXA DE PANDORA', 'PANDORA BOX'), sub: t('Guardada e selada', 'Stored and sealed'),
      status: t('A armadura repousa na caixa.', 'The cloth rests in its box.'),
      chips: [t('CAIXA SELADA', 'BOX SEALED'), t('SIGNO EM RELEVO', 'SIGN IN RELIEF'), t('19 PEÇAS GUARDADAS', '19 PARTS STORED')],
      context: t('Escolha outra forma para abrir a caixa e libertar a armadura.', 'Pick another form to open the box and release the cloth.'),
    },
    {
      id: 'object', title: t('OBJETO', 'OBJECT'), sub: t('O centauro arqueiro', 'The centaur archer'),
      status: t('O centauro arqueiro desperta.', 'The centaur archer awakens.'),
      chips: [t('ASAS ABERTAS', 'WINGS OPEN'), t('ARCO TENSIONADO', 'BOW DRAWN'), t('FLECHA DE OURO PRONTA', 'GOLDEN ARROW NOCKED')],
      context: t('Na forma de objeto, as peças se encaixam na figura da constelação.', 'In object form, the parts lock together into the figure of the constellation.'),
    },
    {
      id: 'worn', title: t('MONTADA', 'ASSEMBLED'), sub: t('Pronta para ser vestida', 'Ready to be worn'),
      status: t('Pronta para ser vestida.', 'Ready to be worn.'),
      chips: [t('ASAS RECOLHIDAS', 'WINGS FOLDED'), t('ARCO EM REPOUSO', 'BOW AT REST'), t('SEM CAVALEIRO', 'NO SAINT INSIDE')],
      context: t('Cada peça assume o lugar do corpo e espera pelo seu portador.', 'Every part takes its place on the body and waits for its bearer.'),
    },
  ],
  exploded: {
    status: t('Veja como cada peça se encaixa.', 'See how every part fits together.'),
    context: t('A vista desmontada acompanha a forma escolhida.', 'The exploded view follows the chosen form.'),
  },
  pieces: SAGITTARIUS_PIECES,
  box: BOX_INFO,
  dossier: {
    overview: {
      title: t('A armadura do centauro arqueiro', 'The cloth of the centaur archer'),
      body: [
        t('Uma das doze Armaduras de Ouro, guardada na nona casa do Santuário. Na forma de objeto, assume a figura de um centauro com o arco tensionado; montada, se divide em dezenove peças que cobrem o corpo do portador.',
          "One of the twelve Gold Cloths, kept in the Sanctuary's ninth house. In object form it takes the shape of a centaur with a drawn bow; assembled, it splits into nineteen parts that cover the bearer’s body."),
        t('As asas articuladas e as armas de ouro fazem dela uma das armaduras mais reconhecíveis do Santuário.',
          'Its hinged wings and golden weapons make it one of the most recognisable cloths in the Sanctuary.'),
      ],
      list: [t('Classe: Armadura de Ouro', 'Class: Gold Cloth'), t('Casa: 9ª, Sagitário', 'House: 9th, Sagittarius'), t('Peças: 19', 'Parts: 19'), t('Armas: Arco e Flecha de Ouro', 'Weapons: Golden Bow and Arrow'), t('Dom: voo com as asas', 'Gift: flight with its wings')],
    },
    forms: {
      title: t('Três estados, as mesmas peças', 'Three states, the same parts'),
      body: [
        t('Na Caixa de Pandora, a armadura viaja selada. Quando a caixa se abre, as peças se erguem e se encaixam na forma de objeto: o centauro arqueiro.',
          'In the Pandora box the cloth travels sealed. When the box opens, the parts rise and lock into the object form: the centaur archer.'),
        t('Para ser vestida, a figura se desfaz e cada peça voa para o seu lugar no corpo, das botas ao elmo. Aqui você vê a armadura montada sem ninguém dentro, o arco na mão esquerda e a flecha na direita.',
          'To be worn, the figure comes apart and each part flies to its place on the body, from the boots to the helmet. Here you see it assembled with no one inside, the bow in its left hand and the arrow in its right.'),
        t('O botão Disparar a flecha, no trilho à direita, solta a flecha dourada num rastro de cosmo. Montada, a armadura ergue o arco, encaixa a flecha, puxa a corda até o rosto e dispara, depois baixa os braços enquanto outra flecha se forma na mão. O centauro já está com o arco tensionado: solta a corda, e outra flecha se forma no arco.',
          'The Shoot the arrow button on the right-hand rail lets the golden arrow fly on a trail of cosmo. Assembled, the cloth raises its bow, nocks the arrow, draws the string to its face and shoots, then lowers its arms as another arrow forms in its hand. The centaur already holds its bow drawn: it lets the string go, and another arrow forms on the bow.'),
      ],
    },
    pieces: { title: t('Dezenove peças', 'Nineteen parts'), body: [t('Clique numa peça da lista para destacá-la no modelo.', 'Click a part in the list to highlight it on the model.')] },
    bearers: {
      title: t('Quem a vestiu', 'Who wore it'),
      body: [
        t('Aiolos de Sagitário, o guardião original. Há treze anos, salvou a recém-nascida Athena de um atentado no Santuário e a confiou a Mitsumasa Kido. Morreu acusado injustamente de traição.',
          'Aiolos of Sagittarius, its original guardian. Thirteen years ago he saved the newborn Athena from an attempt on her life in the Sanctuary and entrusted her to Mitsumasa Kido. He died wrongly branded a traitor.'),
        t('Seiya de Pégaso, Cavaleiro de Bronze. A armadura veio em seu auxílio em batalhas decisivas, como se reconhecesse nele o mesmo coração de Aiolos.',
          'Seiya of Pegasus, a Bronze Saint. The cloth came to his aid in decisive battles, as if it recognised in him the same heart as Aiolos.'),
      ],
    },
    legend: {
      title: t('O centauro e a mensagem', 'The centaur and the message'),
      body: [
        t('Na mitologia, a constelação de Sagitário costuma ser ligada a um centauro arqueiro, às vezes identificado com Quíron, mestre de heróis.',
          'In mythology, the Sagittarius constellation is often tied to a centaur archer, sometimes identified with Chiron, teacher of heroes.'),
        t('No templo de Sagitário, Aiolos deixou gravada uma mensagem confiando Athena aos jovens que chegassem até ali.',
          'In the temple of Sagittarius, Aiolos left a message carved in stone, entrusting Athena to the young ones who would reach it.'),
      ],
    },
  },
};
