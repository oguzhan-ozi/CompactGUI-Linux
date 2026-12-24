"""Interface language: follows the system, or the one chosen in Preferences."""
import gettext
import os

LANGUAGES = {
    "en": "English", "tr": "Türkçe", "fr": "Français", "es": "Español", "pt": "Português",
    "de": "Deutsch", "zh": "中文", "ja": "日本語", "hi": "हिन्दी",
}
LOCALE_DIR = os.path.join(os.path.dirname(__file__), "locale")

_translation = gettext.NullTranslations()


def setup(language=""):
    """Call before GTK is imported: `language` also applies to GTK's own strings."""
    global _translation
    if language:
        os.environ["LANGUAGE"] = language
    _translation = gettext.translation("compactgui", LOCALE_DIR, fallback=True)


def _(message):
    return _translation.gettext(message)


def ngettext(singular, plural, n):
    return _translation.ngettext(singular, plural, n)
