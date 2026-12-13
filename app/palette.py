"""Colours that carry a meaning: how a level of fatigue, stress or sleep is painted.

    from app import palette
    palette.color('high')          # '#FF8A80', or '#F08A3C' with the colour-blind scheme

Two schemes:
- 'default': the app's teal / yellow / coral, and green for good stress or sleep.
- 'colorblind' (Settings -> Colour-blind friendly colours): blue / light yellow / orange, after the
  Okabe-Ito palette. Low, moderate and high stay clearly apart with protanopia, deuteranopia and
  tritanopia (app/prediction/tests.py measures it), and high-fatigue days also get a dot in the day strip.
The words next to each colour always stay, so colour is never the only cue.

Colours are read when a screen is built: after a change, App.change_colorblind() rebuilds the UI.
"""
DEFAULT, COLORBLIND = 'default', 'colorblind'

BLUE, YELLOW, ORANGE = '#7CC4F2', '#FFE38F', '#F08A3C'

# role -> colour. low / mid / high: fatigue levels (log, home card, day strip, notes);
# good / fair / warn / bad: stress, sleep quality and hours of sleep in the daily log, and alerts.
SCHEMES = {
    DEFAULT: {'low': '#4DD0C1', 'mid': '#FFD166', 'high': '#FF8A80',
              'good': '#7BE0A3', 'fair': '#FFD166', 'warn': '#FFA45C', 'bad': '#FF8A80'},
    COLORBLIND: {'low': BLUE, 'mid': YELLOW, 'high': ORANGE,
                 'good': BLUE, 'fair': YELLOW, 'warn': ORANGE, 'bad': ORANGE},
}

_scheme = DEFAULT


def use(scheme):
    """Switch the scheme ('default' or 'colorblind'); anything else means default."""
    global _scheme
    _scheme = scheme if scheme in SCHEMES else DEFAULT


def use_setting(enabled):
    use(COLORBLIND if enabled else DEFAULT)


def scheme():
    return _scheme


def colorblind():
    return _scheme == COLORBLIND


def color(role):
    return SCHEMES[_scheme][role]
