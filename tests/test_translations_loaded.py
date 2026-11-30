import re

from conftest import PACKAGE_DIR

IMPORT = re.compile(r"^from \.localization import gettext as _$", re.MULTILINE)


def test_every_module_with_translatable_strings_loads_the_add_on_translations():
    # Modules use the add-on's chosen language, independent of NVDA's own gettext.
    missing = [
        path.name
        for path in sorted(PACKAGE_DIR.glob("*.py"))
        if re.search(r"\b_\(", path.read_text(encoding="utf-8"))
        and not IMPORT.search(path.read_text(encoding="utf-8"))
    ]
    assert missing == []
