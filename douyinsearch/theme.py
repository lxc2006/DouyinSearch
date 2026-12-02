"""Material 3 light color roles, type, and small desktop UI glyphs."""

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QComboBox, QLabel, QPushButton


SURFACE = "#f8fafd"
SURFACE_CONTAINER = "#edf2fa"
ON_SURFACE = "#202124"
MUTED = "#4f5b6b"
PRIMARY = "#0b57d0"
ON_PRIMARY = "#ffffff"
PRIMARY_CONTAINER = "#d3e3fd"
ON_PRIMARY_CONTAINER = "#0842a0"
OUTLINE = "#747d89"
OUTLINE_VARIANT = "#d7dfea"
DISABLED = "#687385"
DISABLED_CONTAINER = "#e3e8ef"


STYLES = f"""
QWidget {{ color: {ON_SURFACE}; font-size: 14px; }}
QMainWindow, QDialog, QWidget#workspace {{ background: {SURFACE}; }}
QToolTip {{ background: {SURFACE_CONTAINER}; color: {ON_SURFACE}; border: 1px solid {OUTLINE}; padding: 6px; }}
QFrame#appBar {{ background: {SURFACE_CONTAINER}; border-bottom: 1px solid {OUTLINE_VARIANT}; }}
QFrame#sidebar {{ background: #f1f5fb; border: 1px solid {OUTLINE_VARIANT}; border-radius: 20px; }}
QFrame#section {{ background: #ffffff; border: 1px solid {OUTLINE_VARIANT}; border-radius: 14px; }}
QFrame#empty, QFrame#videoCard {{ background: #ffffff; border: 1px solid {OUTLINE_VARIANT}; border-radius: 16px; }}
QFrame#emptyIcon {{ background: {PRIMARY_CONTAINER}; border-radius: 22px; }}
QFrame#videoCard:hover {{ border-color: #9fb3d1; }}
QFrame#footer {{ background: {SURFACE_CONTAINER}; border-top: 1px solid {OUTLINE_VARIANT}; }}
QLabel[role="brand"] {{ font-family: Roboto; font-size: 22px; font-weight: 600; }}
QLabel[role="heading"] {{ font-size: 24px; font-weight: 600; }}
QLabel[role="subheading"] {{ font-size: 18px; font-weight: 600; }}
QLabel[role="label"] {{ font-size: 13px; font-weight: 600; color: {ON_SURFACE}; }}
QLabel[role="muted"] {{ font-size: 13px; color: {MUTED}; }}
QLabel[role="caption"] {{ font-size: 12px; color: {MUTED}; }}
QLabel[role="tag"] {{ font-size: 12px; color: {PRIMARY}; }}
QLabel[role="warning"] {{ font-size: 12px; color: #754a12; }}
QLabel[role="error"] {{ color: #b3261e; }}
QLabel[role="status"] {{
    background: {PRIMARY_CONTAINER}; color: {ON_PRIMARY_CONTAINER}; border-radius: 12px;
    padding: 4px 10px; font-size: 12px;
}}
QLabel[role="overlay"] {{
    background: #ffffff; color: {ON_SURFACE}; border: 1px solid {OUTLINE_VARIANT};
    border-radius: 8px; padding: 3px 7px; font-size: 11px;
}}
QLabel[role="reviewed"] {{
    background: #c4eed0; color: #14572c; border-radius: 8px; padding: 3px 7px; font-size: 11px;
}}
QPushButton, QToolButton {{
    background: transparent; color: {PRIMARY}; border: 1px solid transparent; border-radius: 18px;
    padding: 7px 13px; min-height: 20px; font-size: 13px; font-weight: 600;
}}
QPushButton:hover, QToolButton:hover {{ background: #e8f0fe; }}
QPushButton:pressed, QToolButton:pressed {{ background: {PRIMARY_CONTAINER}; }}
QPushButton:focus, QToolButton:focus {{ border-color: {PRIMARY}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {DISABLED}; background: transparent; }}
QPushButton[variant="filled"] {{ background: {PRIMARY}; color: {ON_PRIMARY}; border-radius: 20px; min-height: 24px; }}
QPushButton[variant="filled"]:hover {{ background: #0a4fbe; }}
QPushButton[variant="filled"]:pressed {{ background: {ON_PRIMARY_CONTAINER}; }}
QPushButton[variant="filled"]:focus {{ border: 2px solid #052d70; }}
QPushButton[variant="filled"]:disabled {{ background: {DISABLED_CONTAINER}; color: {DISABLED}; }}
QPushButton[variant="tonal"] {{ background: {PRIMARY_CONTAINER}; color: {ON_PRIMARY_CONTAINER}; }}
QPushButton[variant="tonal"]:hover {{ background: #c5d9f8; }}
QPushButton[variant="tonal"]:disabled {{ background: {DISABLED_CONTAINER}; color: {DISABLED}; }}
QPushButton[variant="outline"] {{ border: 1px solid {OUTLINE}; color: {PRIMARY}; }}
QPushButton[variant="outline"]:focus {{ border-color: {PRIMARY}; }}
QPushButton[variant="outline"]:disabled {{ border-color: {OUTLINE_VARIANT}; color: {DISABLED}; }}
QPushButton[variant="icon"] {{ padding: 4px; min-width: 28px; min-height: 28px; }}
QPushButton[variant="play"] {{
    background: #ffffff; border: 1px solid {OUTLINE}; border-radius: 18px; padding: 0;
    min-width: 36px; min-height: 36px;
}}
QPushButton[variant="play"]:hover, QPushButton[variant="play"]:focus {{
    background: {PRIMARY_CONTAINER}; border-color: {PRIMARY};
}}
QPushButton[variant="play"]:disabled {{ background: {DISABLED_CONTAINER}; border-color: {OUTLINE_VARIANT}; }}
QToolButton[variant="section"] {{ text-align: left; border-radius: 12px; padding: 8px 12px; color: {ON_SURFACE}; }}
QLineEdit, QPlainTextEdit, QComboBox, QDateTimeEdit {{
    background: #ffffff; selection-background-color: {PRIMARY_CONTAINER}; selection-color: {ON_PRIMARY_CONTAINER};
    border: 1px solid {OUTLINE}; border-radius: 9px; padding: 6px 9px;
}}
QLineEdit, QComboBox, QDateTimeEdit {{ min-height: 22px; }}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover, QDateTimeEdit:hover {{ border-color: {MUTED}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDateTimeEdit:focus {{ border: 1px solid {PRIMARY}; }}
QLineEdit:disabled, QDateTimeEdit:disabled {{ border-color: {OUTLINE_VARIANT}; color: {DISABLED}; }}
QComboBox {{ padding-right: 24px; }}
QComboBox::drop-down {{ border: 0; width: 22px; }}
QComboBox QAbstractItemView {{
    background: #ffffff; border: 1px solid {OUTLINE}; padding: 3px;
    selection-background-color: {PRIMARY_CONTAINER}; selection-color: {ON_PRIMARY_CONTAINER};
}}
QCheckBox {{ spacing: 8px; font-size: 13px; }}
QCheckBox:focus {{ color: {PRIMARY}; }}
QProgressBar {{ background: {PRIMARY_CONTAINER}; border: 0; border-radius: 2px; min-height: 4px; max-height: 4px; }}
QProgressBar::chunk {{ background: {PRIMARY}; border-radius: 2px; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 3px 1px; }}
QScrollBar::handle:vertical {{ background: #a8b5c8; border-radius: 4px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: #8292a9; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""


def apply_theme(app) -> None:
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyle("Fusion")
    palette = QPalette()
    for role, color in (
        (QPalette.Window, SURFACE),
        (QPalette.Base, "#ffffff"),
        (QPalette.AlternateBase, SURFACE_CONTAINER),
        (QPalette.Button, SURFACE_CONTAINER),
        (QPalette.Text, ON_SURFACE),
        (QPalette.WindowText, ON_SURFACE),
        (QPalette.ButtonText, ON_SURFACE),
        (QPalette.ToolTipBase, SURFACE_CONTAINER),
        (QPalette.ToolTipText, ON_SURFACE),
        (QPalette.PlaceholderText, DISABLED),
        (QPalette.Highlight, PRIMARY_CONTAINER),
        (QPalette.HighlightedText, ON_PRIMARY_CONTAINER),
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
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.NoSubpixelAntialias)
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
            painter.setBrush(QColor(PRIMARY))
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
        painter.setBrush(QColor(PRIMARY_CONTAINER))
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
