"""Language handling. Every visible text can be flexible (see ``Text``)."""
from __future__ import annotations

from typing import Callable, Union

# A plain string, a {"ca": ..., "es": ..., "en": ...} dict, or a function (e.g. your app translator).
Text = Union[str, "dict[str, str]", Callable[[], str], None]

_STRINGS = {
    "ca": {"back": "Enrere", "next": "Següent", "skip": "Saltar", "same": "Igual que ahir", "review": "Revisa-ho",
           "yes": "Sí", "no": "No", "required": "Cal respondre", "clear": "Esborrar", "add": "Afegir",
           "other": "Afegir-ne un altre", "progress": "{done} de {total}", "submit": "Desar",
           "max": "Màxim {n} opcions", "increase": "Augmentar", "decrease": "Disminuir"},
    "es": {"back": "Atrás", "next": "Siguiente", "skip": "Saltar", "same": "Igual que ayer", "review": "Revísalo",
           "yes": "Sí", "no": "No", "required": "Hay que responder", "clear": "Borrar", "add": "Añadir",
           "other": "Añadir otro", "progress": "{done} de {total}", "submit": "Guardar",
           "max": "Máximo {n} opciones", "increase": "Aumentar", "decrease": "Disminuir"},
    "en": {"back": "Back", "next": "Next", "skip": "Skip", "same": "Same as yesterday", "review": "Check your answers",
           "yes": "Yes", "no": "No", "required": "This is required", "clear": "Clear", "add": "Add",
           "other": "Add another", "progress": "{done} of {total}", "submit": "Save",
           "max": "Maximum {n} options", "increase": "Increase", "decrease": "Decrease"},
}
_locale = "ca"


def set_locale(code: str) -> None:
    """Global language. Call ``form.refresh()`` afterwards to redraw what is on screen."""
    global _locale
    if code not in _STRINGS:
        _STRINGS[code] = dict(_STRINGS["en"])
    _locale = code


def add_strings(code: str, strings: dict[str, str]) -> None:
    """Add a new language or override built-in texts."""
    _STRINGS.setdefault(code, dict(_STRINGS["en"])).update(strings)


def tr(key: str, **kw) -> str:
    return _STRINGS[_locale].get(key, _STRINGS["en"][key]).format(**kw)


def resolve(text: Text) -> str:
    if text is None:
        return ""
    if callable(text):
        return text()
    if isinstance(text, dict):
        return text.get(_locale) or text.get("en") or next(iter(text.values()), "")
    return text


def format_number(value: float) -> str:
    out = f"{value:g}"
    return out if _locale == "en" else out.replace(".", ",")
