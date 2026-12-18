import logging
from functools import partial

import psutil
from PyQt6.QtCore import QObject, QTimer, pyqtSignal


logger = logging.getLogger(__name__)


class CpuMonitor(QObject):
    high_load_changed = pyqtSignal(bool)

    INTERVAL_MS = 10_000
    THRESHOLD = 80.0
    REQUIRED_SAMPLES = 3

    def __init__(self, parent=None, *, sampler=None):
        super().__init__(parent)
        self.high_load = False
        self._consecutive_high = 0
        self._uses_psutil = sampler is None
        self._sampler = partial(psutil.cpu_percent, interval=None) if sampler is None else sampler
        self._timer = QTimer(self)
        self._timer.setInterval(self.INTERVAL_MS)
        self._timer.timeout.connect(self.sample)

    def start(self):
        if self._timer.isActive():
            return
        if self._uses_psutil:
            # The first nonblocking reading establishes the measurement baseline.
            self._read_cpu()
        self._timer.start()

    def stop(self):
        self._timer.stop()
        self._consecutive_high = 0

    def _read_cpu(self):
        try:
            return self._sampler()
        except (OSError, psutil.Error) as error:
            logger.warning("无法读取 CPU 使用率：%s", error)
            return None

    def sample(self):
        usage = self._read_cpu()
        if usage is None:
            self._consecutive_high = 0
            return

        if usage > self.THRESHOLD:
            self._consecutive_high = min(self._consecutive_high + 1, self.REQUIRED_SAMPLES)
            high_load = self.high_load or self._consecutive_high == self.REQUIRED_SAMPLES
        else:
            self._consecutive_high = 0
            high_load = False
        if high_load != self.high_load:
            self.high_load = high_load
            self.high_load_changed.emit(high_load)

