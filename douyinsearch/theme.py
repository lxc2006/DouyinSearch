"""Material 3 dark color roles, type, and small desktop UI glyphs."""

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QComboBox, QLabel, QPushButton


PRIMARY = "#afc6ff"
ON_PRIMARY = "#102f60"
ON_SURFACE = "#e3e5ed"
MUTED = "#bdc4d3"


STYLES = """
QWidget { color: #e3e5ed; font-size: 14px; }
QMainWindow, QDialog, QWidget#workspace { background: #111318; }
QToolTip { background: #303641; color: #e3e5ed; border: 1px solid #515867; padding: 6px; }
QFrame#appBar { background: #1b1e26; border-bottom: 1px solid #30343e; }
QFrame#sidebar { background: #171a22; border: 1px solid #2a2f3a; border-radius: 20px; }
QFrame#section { background: #20242e; border: 1px solid #303643; border-radius: 14px; }
QFrame#empty, QFrame#videoCard { background: #1c2028; border: 1px solid #2d3441; border-radius: 16px; }
QFrame#videoCard:hover { border-color: #545e72; }
QFrame#footer { background: #191c24; border-top: 1px solid #2a2e37; }
QLabel[role="brand"] { font-family: Roboto; font-size: 22px; font-weight: 600; }
QLabel[role="heading"] { font-size: 24px; font-weight: 600; }
QLabel[role="subheading"] { font-size: 18px; font-weight: 600; }
QLabel[role="label"] { font-size: 13px; font-weight: 600; color: #d8dcea; }
QLabel[role="muted"] { font-size: 13px; color: #bdc4d3; }
QLabel[role="caption"] { font-size: 12px; color: #bdc4d3; }
QLabel[role="tag"] { font-size: 12px; color: #b6c8f2; }
QLabel[role="warning"] { font-size: 12px; color: #ffc998; }
QLabel[role="error"] { color: #ffb4ab; }
QLabel[role="status"] { background: #29354c; color: #d8e4ff; border-radius: 12px; padding: 4px 10px; font-size: 12px; }
QLabel[role="overlay"] { background: #181d28; color: #f0f2f9; border-radius: 8px; padding: 3px 7px; font-size: 11px; }
QLabel[role="reviewed"] { background: #2c493d; color: #b8f0cb; border-radius: 8px; padding: 3px 7px; font-size: 11px; }
QPushButton, QToolButton {
    background: transparent; color: #afc6ff; border: 1px solid transparent; border-radius: 18px;
    padding: 7px 13px; min-height: 20px; font-size: 13px; font-weight: 600;
}
QPushButton:hover, QToolButton:hover { background: #2b3344; }
QPushButton:pressed, QToolButton:pressed { background: #37425a; }
QPushButton:focus, QToolButton:focus { border-color: #afc6ff; }
QPushButton:disabled, QToolButton:disabled { color: #777d89; background: transparent; }
QPushButton[variant="filled"] { background: #afc6ff; color: #102f60; border-radius: 20px; min-height: 24px; }
QPushButton[variant="filled"]:hover { background: #c7d7ff; }
QPushButton[variant="filled"]:pressed { background: #94ace9; }
QPushButton[variant="filled"]:focus { border: 2px solid #e0e9ff; }
QPushButton[variant="filled"]:disabled { background: #333944; color: #858b98; }
QPushButton[variant="tonal"] { background: #29354c; color: #d8e4ff; }
QPushButton[variant="tonal"]:hover { background: #394763; }
QPushButton[variant="tonal"]:disabled { background: #242a36; color: #777d89; }
QPushButton[variant="outline"] { border: 1px solid #626a7c; color: #d5e0fa; }
QPushButton[variant="outline"]:focus { border-color: #afc6ff; }
QPushButton[variant="icon"] { padding: 4px; min-width: 28px; min-height: 28px; }
QPushButton[variant="play"] { background: #222d42; border: 1px solid #687697; border-radius: 20px; padding: 0; min-width: 36px; min-height: 36px; }
QPushButton[variant="play"]:hover, QPushButton[variant="play"]:focus { background: #3a4b69; border-color: #afc6ff; }
QPushButton[variant="play"]:disabled { background: #262a35; border-color: #434955; }
QToolButton[variant="section"] { text-align: left; border-radius: 12px; padding: 8px 12px; color: #e3e5ed; }
QLineEdit, QPlainTextEdit, QComboBox, QDateTimeEdit {
    background: #171b24; selection-background-color: #344978;
    border: 1px solid #626b7e; border-radius: 9px; padding: 6px 9px;
}
QLineEdit, QComboBox, QDateTimeEdit { min-height: 22px; }
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover, QDateTimeEdit:hover { border-color: #a9b2c6; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDateTimeEdit:focus { border: 1px solid #afc6ff; }
QLineEdit:disabled, QDateTimeEdit:disabled { border-color: #414755; color: #848b9a; }
QComboBox { padding-right: 24px; }
QComboBox::drop-down { border: 0; width: 22px; }
QComboBox QAbstractItemView { background: #272d3a; border: 1px solid #576177; selection-background-color: #3a4c73; padding: 3px; }
QCheckBox { spacing: 8px; font-size: 13px; }
QCheckBox:focus { color: #d8e4ff; }
QProgressBar { background: #29354c; border: 0; border-radius: 2px; min-height: 4px; max-height: 4px; }
QProgressBar::chunk { background: #afc6ff; border-radius: 2px; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 3px 1px; }
QScrollBar::handle:vertical { background: #535c6e; border-radius: 4px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: #71809a; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
"""


def apply_theme(app) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    for role, color in (
        (QPalette.Window, "#111318"),
        (QPalette.Base, "#171b24"),
        (QPalette.AlternateBase, "#20242e"),
        (QPalette.Button, "#20242e"),
        (QPalette.Text, ON_SURFACE),
        (QPalette.WindowText, ON_SURFACE),
        (QPalette.ButtonText, ON_SURFACE),
        (QPalette.PlaceholderText, "#9ca5b8"),
        (QPalette.Highlight, "#344978"),
        (QPalette.HighlightedText, "#e3eaff"),
        (QPalette.Link, PRIMARY),
    ):
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    assets = Path(__file__).with_name("assets")
    families = []
    for file in ("NotoSansSC.ttf", "Roboto.ttf"):
        font_id = QFontDatabase.addApplicationFont(str(assets / file))
        if font_id >= 0:
            families.extend(QFontDatabase.applicationFontFamilies(font_id))
    font = QFont()
    font.setFamilies([*families, "Microsoft YaHei UI"])
    font.setPointSize(10)
    app.setFont(font)
    app.setStyleSheet(STYLES)


class ComboBox(QComboBox):
    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(MUTED), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        x, y = self.width() - 14, self.height() / 2
        painter.drawLine(QPointF(x - 4, y - 2), QPointF(x, y + 2))
        painter.drawLine(QPointF(x, y + 2), QPointF(x + 4, y - 2))


def label(text: str, role: str = "") -> QLabel:
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    if role:
        widget.setProperty("role", role)
    return widget


def icon(name: str, color: str = PRIMARY, size: int = 20) -> QIcon:
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 24, size / 24)
    painter.setPen(QPen(QColor(color), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))

    def line(*points) -> None:
        path = QPainterPath(QPointF(*points[0]))
        for point in points[1:]:
            path.lineTo(QPointF(*point))
        painter.drawPath(path)

    if name in ("search", "brand"):
        if name == "brand":
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#afc6ff"))
            painter.drawRoundedRect(QRectF(0, 0, 24, 24), 7, 7)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(ON_PRIMARY), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawEllipse(QRectF(5, 4.5, 10.5, 10.5))
        line((14.3, 14.4), (19.6, 19.7))
        if name == "brand":
            line((9, 7.8), (12, 9.8), (9, 11.8), (9, 7.8))
    elif name == "play":
        painter.setBrush(QColor(color))
        line((8.3, 5.6), (18.2, 12), (8.3, 18.4), (8.3, 5.6))
    elif name == "pause":
        line((9, 6), (9, 18))
        line((15, 6), (15, 18))
    elif name == "stop":
        painter.drawRoundedRect(QRectF(6, 6, 12, 12), 2, 2)
    elif name == "filter":
        line((4, 6), (20, 6))
        line((4, 12), (20, 12))
        line((4, 18), (20, 18))
        painter.setBrush(QColor("#29354c"))
        for x, y in ((9, 6), (15, 12), (10, 18)):
            painter.drawEllipse(QPointF(x, y), 2, 2)
    elif name == "sidebar":
        painter.drawRoundedRect(QRectF(3.5, 5, 17, 14), 2, 2)
        line((9.5, 5), (9.5, 19))
    elif name == "external":
        line((14, 4), (20, 4), (20, 10))
        line((12, 12), (20, 4))
        line((10, 5), (5, 5), (5, 19), (19, 19), (19, 14))
    elif name == "prev":
        line((14, 6), (8, 12), (14, 18))
    elif name == "next":
        line((10, 6), (16, 12), (10, 18))
    elif name == "down":
        line((6, 10), (12, 16), (18, 10))
    elif name == "check":
        line((5, 12.5), (10, 17), (19, 7))
    elif name == "video":
        painter.drawRoundedRect(QRectF(3.5, 5, 17, 14), 3, 3)
        line((10, 8.5), (15, 12), (10, 15.5), (10, 8.5))
    painter.end()
    return QIcon(pixmap)


def button(text: str, variant: str = "", glyph: str = "") -> QPushButton:
    widget = QPushButton(text)
    if variant:
        widget.setProperty("variant", variant)
    if glyph:
        widget.setIcon(icon(glyph, ON_PRIMARY if variant == "filled" else PRIMARY))
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    return widget
