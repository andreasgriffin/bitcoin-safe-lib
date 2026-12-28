import re

from PyQt6.QtCore import QCoreApplication, QLocale
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication

from bitcoin_safe_lib.gui.qt.satoshis import format_number


def test_decimal_groups_follow_palette() -> None:
    app: QCoreApplication | None = QApplication.instance()
    if app is None:
        app = QApplication([])
    assert isinstance(app, QApplication)
    original = app.palette()
    try:
        for background, foreground in [("#efefef", "black"), ("#353535", "white"), ("#efefef", "black")]:
            palette = QPalette(original)
            palette.setColor(QPalette.ColorRole.Window, QColor(background))
            palette.setColor(QPalette.ColorRole.WindowText, QColor(foreground))
            app.setPalette(palette)
            text = format_number(1516185, color_formatting="rich")
            colors = [QColor(code).lightness() for code in re.findall(r'color="(#[0-9a-f]+)"', text)]
            assert len(colors) == 2
            if foreground == "white":
                assert 255 > colors[0] > colors[1] >= 165
            else:
                assert 0 < colors[0] < colors[1] <= 105
            assert re.sub("<[^>]+>", "", text) == format_number(1516185)
    finally:
        app.setPalette(original)


def test_bengali_amount_uses_local_digits_throughout() -> None:
    original = QLocale()
    try:
        QLocale.setDefault(QLocale("bn_BD"))
        assert format_number(125_000, include_decimal_spaces=False) == "০.০০১২৫০০০"
        assert format_number(-123_456_789) == "-১.২৩ ৪৫৬ ৭৮৯"
    finally:
        QLocale.setDefault(original)
