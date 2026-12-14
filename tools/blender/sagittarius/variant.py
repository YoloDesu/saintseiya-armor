"""Which version of the Sagittarius cloth is being built.

    ex       Myth Cloth EX (the default): tiara helmet, thick crescent pauldrons over round caps,
             high collar, slim hanging wing blades, oval knee caps, greaves flared under the knee
             and pointed sabatons.
    classic  the original anime design, as on the life-size statue: tall spike helmet with
             upswept wings, flat layered pauldrons with lames, open collar, broad feathers,
             keeled greaves and rounded sabatons.

build_sagittarius.py --variant sets NAME before any piece is built."""
NAMES = ('ex', 'classic')
NAME = 'ex'


def classic():
    return NAME == 'classic'
