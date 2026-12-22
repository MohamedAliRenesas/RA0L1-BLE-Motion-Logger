"""Header bar: chip logo and board name, motion state, Bluetooth link indicator."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ra0l1_viewer.models import MotionTracker
from ra0l1_viewer.ui import theme

LINK_TOOLTIP = (
    "Receiving: adverts from the board arrived in the last 5 s.\n"
    "No signal: nothing heard for 5 s, or nothing yet since the viewer started.\n"
    "No BLE connection is ever opened: the board only advertises."
)
MOTION_TOOLTIP = (
    "In motion: the IMU's wake-on-motion is firing, or the LED is still fading\n"
    "(up to about 2 s after the last motion).\n"
    "Still: the board has sent its resting orientation and entered Software\n"
    "Standby. The DA14531 keeps advertising throughout.\n"
    "A slow tilt doesn't wake the IMU, so it shows as still.\n"
    "\n"
    "Payload v1: the board sends its motion state in every advert.\n"
    "Payload v0: worked out here. In motion while the payload changes, still once\n"
    "it has repeated unchanged for 1 s."
)


CHIP_COLOR = theme.AXIS_COLORS["z"]
CHIP_DESIGN_SIZE = 44.0  # the header size; other sizes are this drawing scaled
ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)  # what Windows picks from


def paint_chip(p: QPainter, size: float, color: QColor) -> None:
    """Draw the MCU chip (pins on four sides, body, die, pin-1 dot) in a size x size square.

    Drawn at CHIP_DESIGN_SIZE and scaled, so the header logo and the window and
    .exe icons at any size are the same picture.
    """
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / CHIP_DESIGN_SIZE, size / CHIP_DESIGN_SIZE)

    s = CHIP_DESIGN_SIZE
    pin_len = s * 0.16
    body = QRectF(pin_len, pin_len, s - 2 * pin_len, s - 2 * pin_len)
    n = 4  # pins per side
    slot = body.width() / n
    pin_w = slot * 0.45

    # Pins: n per side, centred in equal slots along the body edge.
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    for i in range(n):
        c = body.left() + (i + 0.5) * slot - pin_w / 2  # same offsets work for x and y
        p.drawRoundedRect(QRectF(c, 0, pin_w, pin_len + 2), 1, 1)  # top
        p.drawRoundedRect(QRectF(c, s - pin_len - 2, pin_w, pin_len + 2), 1, 1)  # bottom
        p.drawRoundedRect(QRectF(0, c, pin_len + 2, pin_w), 1, 1)  # left
        p.drawRoundedRect(QRectF(s - pin_len - 2, c, pin_len + 2, pin_w), 1, 1)  # right

    # Package body.
    p.setBrush(QColor(theme.PANEL))
    p.setPen(QPen(color, 2))
    p.drawRoundedRect(body, 4, 4)

    # Die: a tinted inner square.
    die_color = QColor(color)
    die_color.setAlpha(70)
    inset = body.width() * 0.27
    p.setBrush(die_color)
    p.setPen(QPen(color, 1.2))
    p.drawRoundedRect(body.adjusted(inset, inset, -inset, -inset), 2, 2)

    # Pin-1 marker.
    r = body.width() * 0.07
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawEllipse(body.topLeft() + (body.bottomRight() - body.topLeft()) * 0.16, r, r)
    p.restore()


def chip_pixmap(size: int, color: str = CHIP_COLOR) -> QPixmap:
    """The chip on a transparent size x size pixmap. Needs a QGuiApplication."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    paint_chip(p, size, QColor(color))
    p.end()
    return pm


def chip_icon(color: str = CHIP_COLOR) -> QIcon:
    """Window and taskbar icon: one pixmap per size, so Qt never has to scale a bitmap."""
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(chip_pixmap(size, color))
    return icon


class ChipIcon(QWidget):
    """The chip logo as a widget, drawn in code so there's no image file to ship."""

    def __init__(self, size: int = 44, color: str = CHIP_COLOR, parent: QWidget | None = None):
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedSize(size, size)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        paint_chip(p, float(self.width()), self._color)
        p.end()


class StatusPill(QFrame):
    """Rounded pill with a coloured dot and text."""

    def __init__(self, tooltip: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("statusPill")
        self.setToolTip(tooltip)
        self._dot = QLabel()
        self._dot.setFixedSize(12, 12)
        self._text = QLabel()
        self._text.setObjectName("pillText")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 6, 16, 6)
        layout.setSpacing(9)
        layout.addWidget(self._dot)
        layout.addWidget(self._text)
        self._shown: tuple[str, str] | None = None

    def text(self) -> str:
        return self._text.text()

    def show_state(self, text: str, color: str) -> None:
        if (text, color) == self._shown:
            return  # restyle only on change (called every frame)
        self._shown = (text, color)
        self._dot.setStyleSheet(f"background: {color}; border-radius: 6px;")
        self._text.setText(text)
        self._text.setStyleSheet(f"color: {color};")


class HeaderBar(QFrame):
    """Top banner: logo and name (left), motion state (centre), Bluetooth link (right)."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("header")

        title = QLabel("RA0L1")
        title.setObjectName("headerTitle")
        subtitle = QLabel("BLE motion viewer")
        subtitle.setObjectName("headerSubtitle")
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(title)
        titles.addWidget(subtitle)
        brand = QHBoxLayout()
        brand.setSpacing(14)
        brand.addWidget(ChipIcon())
        brand.addLayout(titles)

        self.motion_pill = StatusPill(MOTION_TOOLTIP)
        self.link_pill = StatusPill(LINK_TOOLTIP)

        # Three columns; the outer two stretch equally, so the motion pill sits
        # in the true centre whatever the widths of the left and right blocks.
        grid = QGridLayout(self)
        grid.setContentsMargins(14, 10, 14, 10)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(2, 1)
        grid.addLayout(brand, 0, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(self.motion_pill, 0, 1, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(self.link_pill, 0, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.set_status(receiving=False, motion=MotionTracker.UNKNOWN)

    def set_status(self, receiving: bool, motion: str) -> None:
        """Called every frame by the main window; restyles only when something changes."""
        if receiving:
            self.link_pill.show_state("Receiving", theme.OK)
        else:
            self.link_pill.show_state("No signal", theme.ERROR)

        # Motion only means something while adverts are arriving.
        if receiving and motion == MotionTracker.MOVING:
            self.motion_pill.show_state("In motion", theme.MOTION)
            self.motion_pill.setVisible(True)
        elif receiving and motion == MotionTracker.STILL:
            self.motion_pill.show_state("Still (Software Standby)", theme.STANDBY)
            self.motion_pill.setVisible(True)
        else:
            self.motion_pill.setVisible(False)
