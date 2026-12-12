# `app.data_input` · Components d'entrada de dades per a Flet

Llibreria genèrica: no coneix pacients ni bases de dades. Cada camp té `value`, `on_change` i `control`.

```
pip install flet==1.1.4
python -m app.data_input.demo          # afegeix --web per al navegador
```

## Ús ràpid

```python
from app.data_input import Form, Slider, Stepper

form = Form(
    [Slider("fatigue", label="Fatiga", max=10, required=True),
     Stepper("sleep_hours", label="Son", max=24, step=0.5, start=7, unit="h")],
    on_change=lambda form, event: print(event.key, event.value),
    on_submit=lambda values: print(values),   # {"fatigue": 4, "sleep_hours": 7.5}
    show_progress=True,
)
page.add(form.control)
```

Un camp sol també funciona: `page.add(field.control)`.

## Components

| Classe | `value` | Opcions pròpies |
|---|---|---|
| `Slider` | número | `min`, `max`, `step`, `unit`, `min_label`, `max_label`, `zones`, `value_format`, `show_value` |
| `Stepper` | número | `min`, `max`, `step`, `start`, `unit`, `repeat_delay` (mantenir premut repeteix) |
| `SingleChoice` | valor de l'opció | `variant`: `chips`, `cards`, `segmented`, `radio`, `dropdown`; `deselectable` |
| `MultiChoice` | llista | `variant`: `chips`, `cards`, `checkbox`; `max_selected`, `exclusive`, `allow_custom` |
| `Toggle` | `True` / `False` | `variant`: `buttons`, `switch`; `yes_label`, `no_label` |
| `StepFlow` | `values` (diccionari) | com `Form`, més `auto_advance`, `review`; una pregunta per pantalla |
| `Form` | `values` (diccionari) | `title`, `on_change`, `on_submit`, `submit_label`, `show_progress`, `scroll` |

**`None` vol dir "sense contestar"** (diferent de `0` o `False`). A `MultiChoice`, no tenir res marcat és `None`; si cal respondre "cap", fes-ne una opció exclusiva.

Les opcions poden ser `Option(value, label, icon)`, tuples, `{value: label}` o textos.

## Registre ràpid

```python
flow = StepFlow(fields, previous=yesterday_values, on_submit=save)
page.add(flow.control)
```

Una pregunta per pantalla, avança sol en triar una opció, permet saltar les no obligatòries i revisar abans de desar. `previous` (també a `Form`) afegeix el botó "Igual que ahir".

## Comú a tots els camps

- **Arguments:** `key`, `label`, `help`, `default`, `required`, `validator`, `clearable`, `disabled`, `visible`, `on_change`, `on_commit`, `theme`, `style`.
- **`value`:** llegir o assignar. Assignar des del codi no crida els callbacks (`set(v, notify=True)` si els vols).
- **`on_change`:** cada canvi. **`on_commit`:** quan s'acaba (al `Slider`, en deixar anar): és el millor lloc per desar.
- **`validator`:** funció que rep el valor i retorna un text d'error o `None`.
- **Altres:** `validate()`, `reset()`, `refresh()`, `display_value`, `is_answered`.

`Form` afegeix `form["key"]`, `set_values(dict)`, `display_values()`, `progress`, `validate()`, `reset()`, `submit()`.

## Idiomes

Qualsevol text visible pot ser un `str`, un diccionari `{"ca": ..., "es": ..., "en": ...}` o una funció (per connectar-hi `translations.py`).

```python
set_locale("es")
form.refresh()
```

`add_strings("fr", {"yes": "Oui", ...})` afegeix un idioma als textos interns.

## Estils

```python
set_default_theme(InputTheme.soft())                 # global
Slider("x", theme=InputTheme.large())                # un camp
Slider("x", style={"card": True, "label_size": 20})  # només uns canvis
```

Presets: `default`, `soft`, `large` (accessibilitat), `compact`, `minimal`, `high_contrast`, `glass`, `on_dark`, `on_light`, `forest`, `sunset`, `lavender`, `ocean` i `from_color("#RRGGBB")`. Els camps disponibles són a `theme.py`.

## Crear un component nou

Hereta d'`InputField`, implementa `_build()` (retorna el control) i crida `self._user_change(valor)` des dels esdeveniments. Si cal, redefineix `_normalize` i `_format`. Crida `self._sync()` al final de `__init__`.
