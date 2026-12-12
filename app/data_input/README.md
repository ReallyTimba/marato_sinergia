# `app.data_input` · Data input components for Flet

A generic library: it knows nothing about patients or databases. Each field has `value`, `on_change` and `control`.

```
pip install flet==1.1.4
python -m app.data_input.demo          # add --web for the browser
```

## Quick start

```python
from app.data_input import Form, Slider, Stepper

form = Form(
    [Slider("fatigue", label="Fatigue", max=10, required=True),
     Stepper("sleep_hours", label="Sleep", max=24, step=0.5, start=7, unit="h")],
    on_change=lambda form, event: print(event.key, event.value),
    on_submit=lambda values: print(values),   # {"fatigue": 4, "sleep_hours": 7.5}
    show_progress=True,
)
page.add(form.control)
```

A single field also works on its own: `page.add(field.control)`.

## Components

| Class | `value` | Specific options |
|---|---|---|
| `Slider` | number | `min`, `max`, `step`, `unit`, `min_label`, `max_label`, `zones`, `value_format`, `show_value` |
| `Stepper` | number | `min`, `max`, `step`, `start`, `unit`, `repeat_delay` (holding it down repeats) |
| `SingleChoice` | the option's value | `variant`: `chips`, `cards`, `segmented`, `radio`, `dropdown`; `deselectable` |
| `MultiChoice` | list | `variant`: `chips`, `cards`, `checkbox`; `max_selected`, `exclusive`, `allow_custom` |
| `Toggle` | `True` / `False` | `variant`: `buttons`, `switch`; `yes_label`, `no_label` |
| `StepFlow` | `values` (dictionary) | like `Form`, plus `auto_advance`, `review`; one question per screen |
| `Form` | `values` (dictionary) | `title`, `on_change`, `on_submit`, `submit_label`, `show_progress`, `scroll` |

**`None` means "unanswered"** (different from `0` or `False`). In `MultiChoice`, having nothing checked is `None`; if "none" needs to be a possible answer, make it an exclusive option.

Options can be `Option(value, label, icon)`, tuples, `{value: label}` or text strings.

## Quick logging

```python
flow = StepFlow(fields, previous=yesterday_values, on_submit=save)
page.add(flow.control)
```

One question per screen, it advances on its own when you pick an option, and lets you skip the non-required ones and review before saving. `previous` (also in `Form`) adds the "Same as yesterday" button.

## Common to all fields

- **Arguments:** `key`, `label`, `help`, `default`, `required`, `validator`, `clearable`, `disabled`, `visible`, `on_change`, `on_commit`, `theme`, `style`.
- **`value`:** read or assign. Assigning from code doesn't call the callbacks (`set(v, notify=True)` if you want it to).
- **`on_change`:** every change. **`on_commit`:** when the change is finished (on a `Slider`, on release): it's the best place to save.
- **`validator`:** a function that receives the value and returns an error text or `None`.
- **Others:** `validate()`, `reset()`, `refresh()`, `display_value`, `is_answered`.

`Form` adds `form["key"]`, `set_values(dict)`, `display_values()`, `progress`, `validate()`, `reset()`, `submit()`.

## Languages

Any visible text can be a `str`, a dictionary `{"ca": ..., "es": ..., "en": ...}` or a function (to hook up `translations.py`).

```python
set_locale("es")
form.refresh()
```

`add_strings("fr", {"yes": "Oui", ...})` adds a language to the internal texts.

## Styles

```python
set_default_theme(InputTheme.soft())                 # global
Slider("x", theme=InputTheme.large())                # one field
Slider("x", style={"card": True, "label_size": 20})  # just a few changes
```

Presets: `default`, `soft`, `large` (accessibility), `compact`, `minimal`, `high_contrast`, `glass`, `on_dark`, `on_light`, `forest`, `sunset`, `lavender`, `ocean` and `from_color("#RRGGBB")`. The available fields are in `theme.py`.

## Creating a new component

Inherit from `InputField`, implement `_build()` (returns the control) and call `self._user_change(value)` from the events. If needed, override `_normalize` and `_format`. Call `self._sync()` at the end of `__init__`.
