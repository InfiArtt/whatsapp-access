# WhatsApp Access add-on
# This file is covered by the GNU General Public License.

"""UI language for the add-on, independent of NVDA's own interface."""

import gettext as _gettext
from pathlib import Path

LANGUAGES = ("nvda", "en", "tr", "id")
_locale = Path(__file__).resolve().parents[2] / "locale"
_catalog = _gettext.NullTranslations()


def setLanguage(preference: str, nvdaLanguage: str) -> None:
	"""Load the selected catalogue once, before the NVDA commands and windows are created."""
	global _catalog
	language = preference if preference in LANGUAGES[1:] else nvdaLanguage
	language = language.replace("-", "_").split("_", 1)[0].lower()
	_catalog = _gettext.translation("nvda", _locale, languages=[language], fallback=True)


def gettext(message: str) -> str:
	return _catalog.gettext(message)
