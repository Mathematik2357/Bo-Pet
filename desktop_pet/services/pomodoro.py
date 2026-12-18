from math import ceil
from time import monotonic

from desktop_pet.core.i18n import bind, language, tr
from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from desktop_pet.core.config import POMODORO_RANGE


class CountdownLabel(QLabel):
    GAP = 6

    def __init__(self, pet):
        super().__init__(
            "",
            pet,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        language.changed.connect(self.translate_countdown)
        self.translate_countdown()
        self.setStyleSheet(
            "QLabel { background-color: #253845; color: white; "
            "border-radius: 9px; padding: 4px 10px; font-weight: bold; }"
        )

    def translate_countdown(self):
        self.setAccessibleName(tr("番茄钟倒计时"))

    def show_remaining(self, seconds):
        minutes, seconds = divmod(seconds, 60)
        text = f"{minutes:02d}:{seconds:02d}"
        if text != self.text():
            self.setText(text)
            self.adjustSize()
        elif self.isVisible():
            return
        self.follow_pet()
        if not self.isVisible():
            self.show()

    def follow_pet(self):
        pet = self.parentWidget()
        if not self.text() or not pet.isVisible():
            return

        bounds = pet.frameGeometry()
        center = bounds.center()
        screen = QApplication.screenAt(center) or pet.screen()
        area = screen.availableGeometry()
        left, right = area.left(), area.right() + 1 - self.width()
        top, bottom = area.top(), area.bottom() + 1 - self.height()
        x = center.x() - self.width() // 2
        y = bounds.bottom() + 1 + self.GAP
        if y > bottom:
            y = bounds.bottom() + 1 - self.height() - self.GAP
            beside_right = bounds.right() + 1 + self.GAP
            beside_left = bounds.left() - self.width() - self.GAP
            if beside_right <= right:
                x = beside_right
            elif beside_left >= left:
                x = beside_left
        self.move(max(left, min(x, right)), max(top, min(y, bottom)))


class PomodoroTimer(QObject):
    availability_changed = pyqtSignal(bool)
    NOTICE_WINDOW_SECONDS = 60

    def __init__(self, pet, *, show_rest, try_jump, clock=monotonic):
        super().__init__(pet)
        self._pet = pet
        self._show_rest = show_rest
        self._try_jump = try_jump
        self._clock = clock
        self._countdown = CountdownLabel(pet)
        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self.sync)
        self._deadline = None
        self._notice_until = None
        self._jump_pending = False
        self._was_visible = pet.isVisible()
        self._last_available = False

    @property
    def stop_available(self):
        return self._deadline is not None or self._notice_until is not None or self._jump_pending

    def start(self, minutes):
        self._deadline = self._clock() + minutes * 60
        self._notice_until = None
        self._jump_pending = False
        self.sync()

    def stop(self):
        self._deadline = None
        self._notice_until = None
        self._jump_pending = False
        self._countdown.hide()
        self._countdown.clear()
        self._refresh_controls()

    def sync(self):
        now = self._clock()
        visible = self._pet.isVisible()
        was_visible = self._was_visible
        self._was_visible = visible

        if self._deadline is not None and now >= self._deadline:
            # A visible pet can notify as soon as the event loop handles the deadline.
            # For a hidden pet, the recovery window starts at the original deadline.
            self._notice_until = (
                now if visible and was_visible else self._deadline + self.NOTICE_WINDOW_SECONDS
            )
            self._deadline = None

        if self._deadline is not None and visible:
            # Ignore float noise around whole seconds when rounding the display up.
            remaining = max(1, ceil(round(self._deadline - now, 6)))
            self._countdown.show_remaining(remaining)
        else:
            self._countdown.hide()
            if self._deadline is None and self._countdown.text():
                self._countdown.clear()

        if self._notice_until is not None:
            if now > self._notice_until:
                self._notice_until = None
            elif visible:
                self._notice_until = None
                self._jump_pending = True
                self._show_rest()

        if self._jump_pending and visible:
            self._jump_pending = False
            if not self._try_jump():
                self._jump_pending = True

        self._refresh_controls()

    def _refresh_controls(self):
        available = self.stop_available
        if available and not self._timer.isActive():
            self._timer.start()
        elif not available:
            self._timer.stop()

        if available != self._last_available:
            self._last_available = available
            self.availability_changed.emit(available)

    def follow_pet(self):
        if self._countdown.isVisible():
            self._countdown.follow_pet()


class DurationDialog(QDialog):
    def __init__(self, start_focus):
        super().__init__(flags=Qt.WindowType.Window)
        self.setWindowTitle("设置专注时长")
        self._start_focus = start_focus

        self._slider = QSlider(Qt.Orientation.Horizontal, self)
        self._slider.setRange(*POMODORO_RANGE)
        self._slider.setSingleStep(1)
        self._slider.setAccessibleName("专注时长")

        self._minus = QPushButton("−", self)
        self._minus.setAccessibleName("减少一分钟")
        self._plus = QPushButton("+", self)
        self._plus.setAccessibleName("增加一分钟")
        self._value = QLabel(self)
        self._value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._value.setMinimumWidth(64)

        start = QPushButton("开始专注", self)
        start.setDefault(True)
        start.clicked.connect(self._commit)
        self._slider.valueChanged.connect(self._show_value)
        self._minus.clicked.connect(lambda: self._slider.setValue(self._slider.value() - 1))
        self._plus.clicked.connect(lambda: self._slider.setValue(self._slider.value() + 1))

        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(self._minus)
        buttons.addWidget(self._value)
        buttons.addWidget(self._plus)
        buttons.addStretch()

        layout = QVBoxLayout(self)
        layout.addWidget(self._slider)
        layout.addLayout(buttons)
        layout.addWidget(start)
        self.setMinimumWidth(240)
        bind(self)
        language.changed.connect(self._refresh_minutes)
        self._refresh_minutes()

    def _refresh_minutes(self):
        self._show_value(self._slider.value())

    def show_for(self, minutes):
        if not self.isVisible():
            self._slider.setValue(minutes)
            self.show()
            self._slider.setFocus()
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()

    def _show_value(self, minutes):
        self._value.setText(str(minutes) + tr(" 分钟"))
        self._minus.setEnabled(minutes > self._slider.minimum())
        self._plus.setEnabled(minutes < self._slider.maximum())

    def _commit(self):
        minutes = self._slider.value()
        self.accept()
        self._start_focus(minutes)

