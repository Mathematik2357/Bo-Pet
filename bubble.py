from PyQt6.QtCore import QPointF, QPropertyAnimation, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPolygonF
from PyQt6.QtWidgets import QApplication, QWidget


class BubbleWidget(QWidget):
    dismissed = pyqtSignal()

    HOLD_MS = 3000
    FADE_MS = 250
    MAX_TEXT_WIDTH = 240
    PADDING_X = 14
    PADDING_Y = 9
    ARROW_HEIGHT = 8
    ARROW_HALF_WIDTH = 7
    CORNER_RADIUS = 12
    PET_GAP = 5
    TEXT_FLAGS = int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap | Qt.TextFlag.TextWrapAnywhere)

    def __init__(self, pet):
        super().__init__(
            pet,
            flags=(
                Qt.WindowType.Tool
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.WindowTransparentForInput
                | Qt.WindowType.WindowDoesNotAcceptFocus
            ),
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._text = ""
        self._layout_width = None
        self._below = False
        self._arrow_x = 0

        self._hold = QTimer(self)
        self._hold.setSingleShot(True)
        self._hold.setTimerType(Qt.TimerType.PreciseTimer)
        self._hold.timeout.connect(self._begin_fade)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(self.FADE_MS)
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self.dismiss)

    def say(self, text, *, hold_ms=HOLD_MS):
        text = text.strip()
        if not text or not self.parentWidget().isVisible():
            return False

        self._hold.stop()
        self._fade.stop()
        self._text = text
        self._layout_width = None
        self.setWindowOpacity(1.0)
        self.follow_pet()
        self.show()
        self.update()
        self._hold.start(hold_ms)
        return True

    def translate_line(self, old, new):
        if self._text in old and new:
            self.replace_text(new[old.index(self._text) % len(new)])

    def replace_text(self, text):
        """Update a visible translation without restarting its hold or fade."""
        if self._text and text:
            self._text = text
            self._layout_width = None
            self.follow_pet()
            self.update()

    def dismiss(self):
        self._hold.stop()
        self._fade.stop()
        had_text = bool(self._text)
        self._text = ""
        self.hide()
        if had_text:
            self.dismissed.emit()

    def _begin_fade(self):
        self._fade.setStartValue(self.windowOpacity())
        self._fade.start()

    def _fit_text(self, area_width):
        text_limit = min(self.MAX_TEXT_WIDTH, max(1, area_width - 2 * self.PADDING_X))
        if text_limit == self._layout_width:
            return
        self._layout_width = text_limit

        metrics = self.fontMetrics()
        natural_width = max(metrics.horizontalAdvance(line) for line in self._text.splitlines())
        text_width = min(text_limit, max(24, natural_width + 2))
        text_bounds = metrics.boundingRect(QRect(0, 0, text_width, 10000), self.TEXT_FLAGS, self._text)
        self.resize(
            text_width + 2 * self.PADDING_X,
            text_bounds.height() + 2 * self.PADDING_Y + self.ARROW_HEIGHT,
        )

    def follow_pet(self):
        if not self._text:
            return
        pet = self.parentWidget()
        if not pet.isVisible():
            self.dismiss()
            return

        bounds = pet.frameGeometry()
        center = bounds.center()
        screen = QApplication.screenAt(center) or pet.screen()
        area = screen.availableGeometry()
        self._fit_text(area.width())

        x = max(area.left(), min(center.x() - self.width() // 2, area.right() + 1 - self.width()))
        above = bounds.top() - self.PET_GAP - self.height()
        below = above < area.top()
        y = bounds.bottom() + 1 + self.PET_GAP if below else above
        y = max(area.top(), min(y, area.bottom() + 1 - self.height()))
        margin = self.CORNER_RADIUS + self.ARROW_HALF_WIDTH
        arrow_x = max(margin, min(center.x() - x, self.width() - margin))
        if (below, arrow_x) != (self._below, self._arrow_x):
            self._below = below
            self._arrow_x = arrow_x
            self.update()
        self.move(x, y)

    def paintEvent(self, event):
        if not self._text:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        body = QRectF(
            0,
            self.ARROW_HEIGHT if self._below else 0,
            self.width(),
            self.height() - self.ARROW_HEIGHT,
        )
        join_y = body.top() + 1 if self._below else body.bottom() - 1
        tip_y = 0 if self._below else self.height() - 1
        triangle = QPolygonF([
            QPointF(self._arrow_x - self.ARROW_HALF_WIDTH, join_y),
            QPointF(self._arrow_x + self.ARROW_HALF_WIDTH, join_y),
            QPointF(self._arrow_x, tip_y),
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawRoundedRect(body, self.CORNER_RADIUS, self.CORNER_RADIUS)
        painter.drawPolygon(triangle)

        painter.setPen(QColor("#20242B"))
        text_rect = body.adjusted(self.PADDING_X, self.PADDING_Y, -self.PADDING_X, -self.PADDING_Y)
        painter.drawText(text_rect.toRect(), self.TEXT_FLAGS, self._text)
