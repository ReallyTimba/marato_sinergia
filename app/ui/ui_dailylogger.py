"""Daily log screen. Every answer is saved as soon as it is given (see DAILY_LOG.md)."""
import datetime

import flet as ft

from app.config import (
    ACCENT, BORDER_COLOR, DAY_START_HOUR, ICON_COLOR, INPUT_FILL_COLOR, SUN_ICON_COLOR, SURFACE_COLOR,
    TEMP_PILL_TEXT,
)
from app.data_input import (
    InputTheme, MultiChoice, Option, SingleChoice, Toggle, set_locale,
)
from app.db_manager import Database
from app.ui.evolution_visuals import HIGH as RED, LOW as TURQUOISE, MID as YELLOW
from app.ui.ui_theme import make_card, make_input_border

TABLE = 'daily_log'
DAYS_BACK = 2          # how many past days can still be filled in or edited
NIGHT_HOUR = DAY_START_HOUR   # before this hour the screen opens on "yesterday" (same day as the prediction)
DEFAULT_SLEEP = 7
MAX_SLEEP = 18         # slider end; above 16 a warning is shown

GOOD, FAIR, HIGH, BAD = '#7BE0A3', SUN_ICON_COLOR, '#FFA45C', '#FF8A80'
INTEGER_KEYS = ('fatigue', 'stress', 'sleep_quality')   # sliders may return floats


def tr(ca, es, en):
    return {'ca': ca, 'es': es, 'en': en}


NAV_LABEL = tr('Registre', 'Registro', 'Log')

TEXTS = {
    'title': tr('Registre diari', 'Registro diario', 'Daily log'),
    'days': [tr('Avui', 'Hoy', 'Today'), tr('Ahir', 'Ayer', 'Yesterday'),
             tr("Abans d'ahir", 'Anteayer', '2 days ago')],
    'saved': tr('Desat', 'Guardado', 'Saved'),
    'pending': tr('Només cal la fatiga. La resta és opcional.',
                  'Solo hace falta la fatiga. El resto es opcional.',
                  'Only fatigue is needed. The rest is optional.'),
    'fatigue': tr('En general, quanta fatiga has sentit avui?',
                  'En general, ¿cuánta fatiga has sentido hoy?',
                  'Overall, how much fatigue have you felt today?'),
    'fatigue_help': tr('1 = gens de fatiga · 10 = fatiga extrema',
                       '1 = nada de fatiga · 10 = fatiga extrema',
                       '1 = no fatigue · 10 = extreme fatigue'),
    'symptoms': tr('Has tingut algun símptoma avui?', '¿Has tenido algún síntoma hoy?',
                   'Any symptoms today?'),
    'over_24h': tr("Algun símptoma nou, o l'empitjorament d'un d'antic, ha durat més de 24 hores?",
                   '¿Algún síntoma nuevo, o el empeoramiento de uno antiguo, ha durado más de 24 horas?',
                   'Has a new symptom, or the worsening of an old one, lasted more than 24 hours?'),
    'relapse': tr('Podria ser un brot. Contacta amb el teu equip clínic.',
                  'Podría ser un brote. Contacta con tu equipo clínico.',
                  'This could be a relapse. Contact your clinical team.'),
    'relapse_infection': tr(
        'Amb febre o infecció els símptomes poden empitjorar sense que sigui un brot. Contacta igualment amb el teu equip clínic.',
        'Con fiebre o infección los síntomas pueden empeorar sin que sea un brote. Contacta igualmente con tu equipo clínico.',
        'With fever or infection, symptoms can worsen without it being a relapse. Contact your clinical team anyway.'),
    'sleep': tr('Quantes hores has dormit aquesta nit?', '¿Cuántas horas has dormido esta noche?',
                'How many hours did you sleep last night?'),
    'sleep_confirm': tr('Confirmar {h} h', 'Confirmar {h} h', 'Confirm {h} h'),
    'sleep_check': tr('Més de 16 hores. Segur?', 'Más de 16 horas. ¿Seguro?',
                      'More than 16 hours. Are you sure?'),
    'activity': tr('Quina activitat física has fet avui?', '¿Cuánta actividad física has hecho hoy?',
                   'How physically active were you today?'),
    'unanswered': tr("Toca l'escala o + / −", 'Toca la escala o + / −', 'Touch the scale or + / −'),
    'activity_help': tr(
        'Lleugera: passejos curts, feines de casa · Moderada: caminar 30+ min, fisioteràpia · Intensa: esport, esforç llarg',
        'Ligera: paseos cortos, tareas de casa · Moderada: caminar 30+ min, fisioterapia · Intensa: deporte, esfuerzo largo',
        'Light: short walks, housework · Moderate: walking 30+ min, physiotherapy · Intense: sport, long effort'),
    'more': tr('Més preguntes (opcional)', 'Más preguntas (opcional)', 'More questions (optional)'),
    'stress': tr('Quant estrès has sentit avui?', '¿Cuánto estrés has sentido hoy?',
                 'How much stress have you felt today?'),
    'stress_help': tr('0 = gens · 10 = extrem', '0 = nada · 10 = extremo', '0 = none · 10 = extreme'),
    'sleep_quality': tr('Com has dormit?', '¿Qué tal has dormido?', 'How well did you sleep?'),
    'sleep_quality_help': tr('1 = molt malament · 5 = molt bé', '1 = muy mal · 5 = muy bien',
                             '1 = very badly · 5 = very well'),
    'note': tr('Nota', 'Nota', 'Note'),
    'save_error': tr("No s'ha pogut desar.", 'No se ha podido guardar.', 'Could not save.'),
}

# The keys are what gets stored: do not rename them. Labels can change freely.
SYMPTOMS = {
    'none': tr('Cap', 'Ninguno', 'None'),
    'vision': tr('Visió borrosa o doble', 'Visión borrosa o doble', 'Blurred or double vision'),
    'balance': tr('Equilibri o mareig', 'Equilibrio o mareo', 'Balance or dizziness'),
    'walking': tr('Dificultat per caminar', 'Dificultad para caminar', 'Difficulty walking'),
    'weakness': tr('Debilitat', 'Debilidad', 'Weakness'),
    'numbness': tr('Formigueig o adormiment', 'Hormigueo o entumecimiento', 'Tingling or numbness'),
    'spasticity': tr('Rigidesa o espasmes', 'Rigidez o espasmos', 'Stiffness or spasms'),
    'pain': tr('Dolor', 'Dolor', 'Pain'),
    'bladder': tr('Bufeta', 'Vejiga', 'Bladder'),
    'cognition': tr('Concentració o memòria', 'Concentración o memoria', 'Concentration or memory'),
    'mood': tr("Ànim baix o ansietat", 'Ánimo bajo o ansiedad', 'Low mood or anxiety'),
    'fever': tr('Febre o infecció', 'Fiebre o infección', 'Fever or infection'),
}

ACTIVITY = [
    (0, tr('Repòs', 'Reposo', 'Rest'), ft.Icons.WEEKEND),
    (1, tr('Lleugera', 'Ligera', 'Light'), ft.Icons.DIRECTIONS_WALK),
    (2, tr('Moderada', 'Moderada', 'Moderate'), ft.Icons.DIRECTIONS_BIKE),
    (3, tr('Intensa', 'Intensa', 'Intense'), ft.Icons.FITNESS_CENTER),
]

SLEEP_FACES = [
    ft.Icons.SENTIMENT_VERY_DISSATISFIED, ft.Icons.SENTIMENT_DISSATISFIED,
    ft.Icons.SENTIMENT_NEUTRAL, ft.Icons.SENTIMENT_SATISFIED, ft.Icons.SENTIMENT_VERY_SATISFIED,
]


# value -> (highest value of the level, word, colour), used by the big indicator above each slider
LEVELS = {
    'fatigue': [(2, tr('Molt poca', 'Muy poca', 'Very little'), TURQUOISE), (3, tr('Lleu', 'Leve', 'Mild'), TURQUOISE),
                (5, tr('Moderada', 'Moderada', 'Moderate'), YELLOW), (8, tr('Alta', 'Alta', 'High'), RED),
                (10, tr('Extrema', 'Extrema', 'Extreme'), RED)],
    'stress': [(0, tr('Gens', 'Nada', 'None'), GOOD), (3, tr('Poc', 'Poco', 'Low'), GOOD),
               (6, tr('Moderat', 'Moderado', 'Moderate'), FAIR), (8, tr('Alt', 'Alto', 'High'), HIGH),
               (10, tr('Extrem', 'Extremo', 'Extreme'), BAD)],
    'sleep_quality': [(1, tr('Molt malament', 'Muy mal', 'Very badly'), BAD),
                      (2, tr('Malament', 'Mal', 'Badly'), HIGH), (3, tr('Regular', 'Regular', 'So-so'), FAIR),
                      (4, tr('Bé', 'Bien', 'Well'), GOOD), (5, tr('Molt bé', 'Muy bien', 'Very well'), GOOD)],
    'sleep_hours': [(4.5, tr('Molt poques', 'Muy pocas', 'Very few'), BAD),
                    (6.5, tr('Poques', 'Pocas', 'Few'), FAIR), (9.5, tr('Bon descans', 'Buen descanso', 'Good rest'), GOOD),
                    (MAX_SLEEP, tr('Moltes', 'Muchas', 'Many'), FAIR)],
}


def level_of(key, value):
    """(index, word, colour) of the level a value belongs to."""
    levels = LEVELS[key]
    index = next((i for i, level in enumerate(levels) if value <= level[0]), len(levels) - 1)
    return index, levels[index][1], levels[index][2]


def number_text(value, lang):
    """7.5 -> '7,5' in Catalan and Spanish."""
    text = f'{value:g}'
    return text if lang == 'en' else text.replace('.', ',')


class TouchScale:
    """Big tap-and-drag scale: the whole area is touchable, not just a thin track.
    Has `value` (None = unanswered) and `control`, like the data_input fields."""

    def __init__(self, key, low, high, step, on_change):
        self.on_change = on_change
        self.values = [low + i * step for i in range(int((high - low) / step) + 1)]
        self.colors = [level_of(key, v)[2] for v in self.values]
        self.width = 0
        self._value = None

        numbered = len(self.values) <= 11      # too many steps: separate ruler instead
        self.blocks = [ft.Container(height=36, border_radius=6 if numbered else 2) for _ in self.values]
        columns = []
        for v, block in zip(self.values, self.blocks):
            label = [ft.Text(f'{v:g}', size=17, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)] if numbered else []
            columns.append(ft.Column(label + [block], spacing=4, expand=True,
                                     alignment=ft.MainAxisAlignment.END,
                                     horizontal_alignment=ft.CrossAxisAlignment.STRETCH))
        rows = [ft.Row(columns, spacing=3 if numbered else 1, height=84 if numbered else 58,
                       vertical_alignment=ft.CrossAxisAlignment.END)]
        if numbered:
            for column in columns:
                column.controls[0].text_align = ft.TextAlign.CENTER
        else:
            rows.append(ft.Row([ft.Text(str(h), size=15, color=ft.Colors.WHITE)
                                for h in range(low, high + 1, 3)],
                               alignment=ft.MainAxisAlignment.SPACE_BETWEEN))

        # tap on release (not on touch down), so scrolling the page does not answer by accident
        self.control = ft.GestureDetector(
            ft.Container(ft.Column(rows, spacing=4), padding=ft.Padding(top=10, bottom=14),
                         bgcolor=ft.Colors.TRANSPARENT),
            on_tap_up=self._touch,
            on_horizontal_drag_start=self._touch,
            on_horizontal_drag_update=self._touch,
            drag_interval=30,
            on_size_change=self._resized,
        )
        self._paint()

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, new):
        self._value = new
        self._paint()

    def _paint(self):
        for v, color, block in zip(self.values, self.colors, self.blocks):
            selected = v == self._value
            filled = self._value is not None and v <= self._value
            block.bgcolor = color if filled else ft.Colors.with_opacity(0.3, color)
            block.height = 50 if selected else 36
            block.border = ft.Border.all(3, ft.Colors.WHITE) if selected else None

    def _resized(self, e):
        self.width = e.width

    def _touch(self, e):
        if not self.width or e.local_position is None:
            return
        index = int(e.local_position.x / self.width * len(self.values))
        value = self.values[min(len(self.values) - 1, max(0, index))]
        if value != self._value:
            self.value = value
            self.on_change()


def load_day(date):
    """Stored row for a datetime.date, or {} if that day has no log."""
    return Database.get_day(TABLE, date.isoformat()) or {}


def input_theme():
    """Look of every input: app colours from config.py, large text and targets.
    No card of its own: each question already sits on the app's gradient card."""
    return InputTheme(
        accent_color=ACCENT, on_accent_color=TEMP_PILL_TEXT, option_bgcolor=SURFACE_COLOR,
        text_color=ft.Colors.WHITE, muted_color=ft.Colors.WHITE_70, error_color=ft.Colors.RED_200,
        label_size=19, help_size=15, value_size=26, option_size=17, icon_size=32, spacing=10,
    )


class DailyLogger:
    def __init__(self, app, lang='ca'):
        self.app = app
        self.lang = lang if lang in NAV_LABEL else 'en'
        set_locale(self.lang)          # language of data_input's own texts

        self.input_style = {'theme': input_theme()}

        self.body = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True,
                              horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self.control = ft.Container(self.body, padding=ft.Padding(left=20, right=20, top=40, bottom=10),
                                    expand=True)

    def _t(self, key):
        return TEXTS[key][self.lang]

    def _card(self, *controls, **kwargs):
        return make_card(ft.Column(list(controls), spacing=8), padding=14, **kwargs)

    def _input(self, cls, key, **kwargs):
        kwargs.setdefault('clearable', True)   # a mistap can always be undone
        return cls(key, on_change=self._on_change, **self.input_style, **kwargs)

    def _scale(self, key, low, high, title, step=1, hint=None):
        """Question card: title, big value with -/+ buttons and the touch scale."""
        scale = TouchScale(key, low, high, step, self._on_change)
        number = ft.Text(size=52, weight=ft.FontWeight.BOLD)
        word = ft.Text(size=18, weight=ft.FontWeight.W_600, text_align=ft.TextAlign.CENTER)
        face = ft.Icon(ft.Icons.BEDTIME, size=42)

        def button(icon, direction):
            return ft.IconButton(icon, icon_size=44, icon_color=ICON_COLOR,
                                 on_click=lambda e: self._nudge(key, direction, low, high, step))

        def clear(e):
            scale.value = None
            self._on_change()

        header = [ft.Row([ft.Text(title, size=19, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE, expand=True),
                          ft.IconButton(ft.Icons.CLOSE, icon_color=ft.Colors.WHITE_54, on_click=clear)],
                         vertical_alignment=ft.CrossAxisAlignment.START)]
        if hint:
            header.append(ft.Text(hint, size=15, color=ft.Colors.WHITE_70))
        card = self._card(
            *header,
            ft.Row([button(ft.Icons.REMOVE_CIRCLE_OUTLINE, -1),
                    ft.Column([ft.Row([face, number], tight=True, spacing=8), word], spacing=0,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    button(ft.Icons.ADD_CIRCLE_OUTLINE, 1)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            scale.control,
        )
        self.indicators[key] = (card, face, number, word)
        return scale, card

    def _nudge(self, key, direction, low, high, step):
        field = self.fields[key]
        if field.value is None:     # first press: a starting point, then adjust
            value = self.sleep_start if key == 'sleep_hours' else low
        else:
            value = min(high, max(low, field.value + direction * step))
        field.value = value
        self._on_change()

    def _update_indicator(self, key):
        card, face, number, word = self.indicators[key]
        value = self.fields[key].value
        if value is None:
            text, color = TEXTS['unanswered'][self.lang], ft.Colors.WHITE_54
            number.value, index = '–', 2
        else:
            index, label, color = level_of(key, value)
            text = label[self.lang]
            number.value = f'{number_text(value, self.lang)} h' if key == 'sleep_hours' else f'{value:g}'
        if key == 'sleep_hours':
            face.icon = ft.Icons.BEDTIME
        else:
            # sleep quality: higher is better; fatigue and stress: higher is worse
            faces = SLEEP_FACES if key == 'sleep_quality' else SLEEP_FACES[::-1]
            face.icon = faces[2 if value is None else min(index, 4)]
        word.value = text
        face.color = number.color = word.color = color
        card.border = ft.Border.all(1 if value is None else 2, BORDER_COLOR if value is None else color)

    # ------------------------------------------------------------------ build

    def refresh(self):
        """Call every time the screen is opened: the date may have changed."""
        self._show_day(1 if datetime.datetime.now().hour < NIGHT_HOUR else 0)

    def _show_day(self, offset):
        today = datetime.date.today()
        self.date = today - datetime.timedelta(days=offset)
        row = load_day(self.date)
        previous = load_day(self.date - datetime.timedelta(days=1))
        lang = self.lang

        day_picker = SingleChoice(
            'day', options=[Option(i, TEXTS['days'][i][lang]) for i in range(DAYS_BACK + 1)],
            variant='segmented', deselectable=False, default=offset,
            on_change=lambda *_: self._change_day(day_picker.value), **self.input_style,
        )

        self.indicators = {}
        fatigue, fatigue_card = self._scale('fatigue', 1, 10, self._t('fatigue'), hint=self._t('fatigue_help'))

        stored = [s for s in (row.get('symptoms') or '').split(',') if s]
        options = [Option(k, v[lang]) for k, v in SYMPTOMS.items()]
        options += [Option(s, s) for s in stored if s not in SYMPTOMS]   # patient's own entries
        symptoms = self._input(MultiChoice, 'symptoms', label=self._t('symptoms'), options=options,
                               variant='chips', exclusive=['none'], allow_custom=True)

        over_24h = self._input(Toggle, 'symptoms_over_24h', label=self._t('over_24h'), variant='buttons')

        self.sleep_start = previous.get('sleep_hours')
        if self.sleep_start is None:
            self.sleep_start = DEFAULT_SLEEP
        sleep, sleep_card = self._scale('sleep_hours', 0, MAX_SLEEP, self._t('sleep'), step=0.5)

        activity = self._input(SingleChoice, 'activity', label=self._t('activity'), help=self._t('activity_help'),
                               options=[Option(v, text[lang], icon) for v, text, icon in ACTIVITY],
                               variant='cards')
        stress, stress_card = self._scale('stress', 0, 10, self._t('stress'), hint=self._t('stress_help'))
        quality, quality_card = self._scale('sleep_quality', 1, 5, self._t('sleep_quality'),
                                            hint=self._t('sleep_quality_help'))

        self.fields = {
            'fatigue': fatigue, 'symptoms': symptoms, 'symptoms_over_24h': over_24h,
            'sleep_hours': sleep, 'activity': activity, 'stress': stress, 'sleep_quality': quality,
        }

        # restore stored answers (assigning .value does not fire on_change)
        for key, field in self.fields.items():
            value = row.get(key)
            if value is None:
                continue
            if key == 'symptoms':
                value = stored or None
            elif key == 'symptoms_over_24h':
                value = bool(value)
            field.value = value

        self.note = ft.TextField(
            label=self._t('note'), value=row.get('note') or '', multiline=True, min_lines=2,
            color=ft.Colors.WHITE, cursor_color=ACCENT, border=make_input_border(),
            filled=True, fill_color=INPUT_FILL_COLOR, label_style=ft.TextStyle(color=ft.Colors.WHITE_70),
            on_change=self._on_change,
        )

        self.status = ft.Text(size=14, color=ft.Colors.WHITE_70)
        self.over_card = self._card(over_24h.control)
        self.relapse_text = ft.Text(size=17, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE, expand=True)
        self.relapse_card = self._card(
            ft.Row([ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=SUN_ICON_COLOR, size=32),
                    self.relapse_text]),
            border=ft.Border.all(2, SUN_ICON_COLOR),
        )
        self.sleep_button = ft.OutlinedButton(
            self._t('sleep_confirm').format(h=number_text(self.sleep_start, self.lang)), icon=ft.Icons.CHECK,
            style=ft.ButtonStyle(color=ft.Colors.WHITE, side=ft.BorderSide(1, BORDER_COLOR)),
            on_click=self._confirm_sleep,
        )
        self.sleep_warning = ft.Text(self._t('sleep_check'), color=SUN_ICON_COLOR)

        has_extra = any(row.get(k) not in (None, '') for k in ('stress', 'sleep_quality', 'note'))
        self.extra = ft.Column([stress_card, quality_card, self._card(self.note)],
                               spacing=12, visible=has_extra,
                               horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        more = ft.TextButton(self._t('more'), icon=ft.Icons.EXPAND_MORE,
                             style=ft.ButtonStyle(color=ACCENT), on_click=self._toggle_extra)

        sleep_card.content.controls += [self.sleep_button, self.sleep_warning]

        self.body.controls = [
            ft.Text(self._t('title'), size=30, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
            day_picker.control,
            self.status,
            fatigue_card,
            self._card(symptoms.control),
            self.over_card,
            self.relapse_card,
            sleep_card,
            self._card(activity.control),
            more,
            self.extra,
        ]
        self._update_state()
        if row.get('fatigue') is not None:
            self.status.value = f"{self._t('saved')} ✓"

    # ------------------------------------------------------------------ events

    def _change_day(self, offset):
        if offset is not None:
            self._show_day(offset)
            self.app.page.update()

    def _toggle_extra(self, e=None):
        self.extra.visible = not self.extra.visible
        self.app.page.update()

    def _confirm_sleep(self, e=None):
        self.fields['sleep_hours'].value = self.sleep_start
        self._on_change()

    def _has_symptoms(self):
        return any(s != 'none' for s in self.fields['symptoms'].value or [])

    def _update_state(self):
        """Conditional parts of the screen."""
        symptoms = self._has_symptoms()
        if not symptoms:
            self.fields['symptoms_over_24h'].value = None
        self.over_card.visible = symptoms
        self.relapse_card.visible = symptoms and self.fields['symptoms_over_24h'].value is True

        infection = 'fever' in (self.fields['symptoms'].value or [])
        self.relapse_text.value = self._t('relapse_infection' if infection else 'relapse')

        for key in self.indicators:
            self._update_indicator(key)

        hours = self.fields['sleep_hours'].value
        self.sleep_button.visible = hours is None
        self.sleep_warning.visible = hours is not None and hours > 16

        if self.fields['fatigue'].value is None:
            self.status.value = self._t('pending')

    def _values(self):
        """All columns of the screen; unanswered ones are None (NULL), never 0."""
        values = {key: field.value for key, field in self.fields.items()}
        for key in INTEGER_KEYS:
            if values[key] is not None:
                values[key] = round(values[key])
        # commas separate the stored symptoms, so they can't be inside a custom one
        values['symptoms'] = ','.join(s.replace(',', ';') for s in values['symptoms'] or []) or None
        over = values['symptoms_over_24h']
        values['symptoms_over_24h'] = None if over is None else int(over)
        values['note'] = (self.note.value or '').strip() or None
        return values

    def _on_change(self, *_):
        self._update_state()
        try:
            # the whole screen every time: None clears an answer that was undone
            Database.save_day(TABLE, date=self.date.isoformat(), **self._values())
        except Exception as error:      # never lose an answer silently
            self.status.value = self._t('save_error')
            self.app.error_banner.show(f"{self._t('save_error')} ({error})")
            return
        if self.fields['fatigue'].value is not None:
            self.status.value = f"{self._t('saved')} ✓"
        self.app.page.update()
        # The home card follows the log. Debounced: one refresh 1 s after the last answer, not one per tap.
        self.app.refresh_prediction(delay=1.0)
