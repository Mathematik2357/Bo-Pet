import logging
import sys
from datetime import datetime
from enum import Enum, auto
from math import ceil, pi, sin
from random import choice, random
from sqlite3 import Error as GreetingStorageError
from time import monotonic

from desktop_pet.services.quick_launch import QuickLaunch
from desktop_pet.core.i18n import bind, language, tr
from PyQt6.QtCore import (
    QEvent, QObject, QEasingCurve,
    QParallelAnimationGroup,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect, QSize, QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QAction, QKeySequence, QColor,
    QCursor,
    QFont,
    QIcon,
    QImageReader,
    QLinearGradient,
    QMovie,
    QPainter,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QScrollArea, QTabWidget, QVBoxLayout,
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMenu, QComboBox,
    QMessageBox,
    QSlider,
    QSpinBox,
    QSystemTrayIcon,
    QWidget,
)

from desktop_pet.core.asset_catalog import AssetCatalog
from desktop_pet.ui.bubble import BubbleWidget
from desktop_pet.pet.character_sprite import _alpha_bounds, _read_png, paint_sprite
from desktop_pet.ai.ai_client import AIClient
from desktop_pet.ai.chat_session import ChatSession
from desktop_pet.ui.chat_window import ChatWindow
from desktop_pet.ui.ai_settings import AISettings
from desktop_pet.core.config import CONFIG_PATH, LOG_PATH, GREETING_PATH, OPACITY_RANGE, SCALE_RANGE, SOUND_VOLUME_RANGE, load_config, save_config
from desktop_pet.services.cpu_monitor import CpuMonitor
from desktop_pet.core.dialogues import claim_hourly_greeting, load_role_dialogues
from desktop_pet.services.pomodoro import DurationDialog, PomodoroTimer
from desktop_pet.core.resource_paths import DEFAULT_SKIN, is_asset_key, is_regular_asset
from desktop_pet.services.sound_effects import SoundEffects

if sys.platform == "win32":
    from desktop_pet.platforms.windows.windows_fullscreen import is_foreground_fullscreen


logger = logging.getLogger(__name__)


def configure_windowed_logging():
    if sys.stderr is not None:
        return

    try:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(LOG_PATH, encoding="utf-8")
    except OSError:
        return
    logging.basicConfig(handlers=[handler], format="%(asctime)s %(levelname)s %(message)s")


def report_asset_error(path, reason):
    logger.warning("无法加载素材 %s：%s", path, reason)


def load_movie(path, size, loop_count, parent):
    try:
        with path.open("rb") as stream:
            if stream.read(6) not in (b"GIF87a", b"GIF89a"):
                raise ValueError("GIF 文件头无效")
            stream.seek(-1, 2)
            if stream.read(1) != b";":
                raise ValueError("缺少 GIF 结束标记，文件可能被截断")

        reader = QImageReader(str(path), b"gif")
        frame_count = reader.imageCount()
        if frame_count < 2:
            raise ValueError(f"GIF 动画帧不足（{frame_count} 帧）")
        for _ in range(frame_count):
            if reader.read().isNull():
                raise ValueError(reader.errorString())
        if reader.loopCount() != loop_count:
            raise ValueError("待机素材须无限循环，点击素材须只播放一次")
    except (OSError, ValueError) as error:
        report_asset_error(path, error)
        return None

    movie = QMovie(str(path), b"gif", parent)
    movie.setCacheMode(QMovie.CacheMode.CacheAll)
    movie.setScaledSize(size)
    if not movie.isValid():
        report_asset_error(path, movie.lastErrorString())
        movie.deleteLater()
        return None
    return movie


def draw_circle(painter, bounds):
    gradient = QLinearGradient(bounds.topLeft(), bounds.bottomRight())
    gradient.setColorAt(0.0, QColor("#FF8A65"))
    gradient.setColorAt(1.0, QColor("#A855F7"))

    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawEllipse(bounds)


def create_tray_icon(directories, current_sprite=None):
    for directory in directories:
        path = directory / "tray_icon.png"
        if is_regular_asset(path):
            try:
                image = _read_png(path)
                _alpha_bounds(image)
                return QIcon(QPixmap.fromImage(image))
            except (OSError, ValueError) as error:
                report_asset_error(path, str(error))

    # Prefer the same character's default outfit even when another is worn.
    for directory in directories:
        skins = directory / "skins"
        default = skins / DEFAULT_SKIN
        try:
            if any(d.is_symlink() or d.is_junction() for d in (skins, default)):
                continue
            image = _read_png(default / "character.png")
            return _portrait_icon(image, _alpha_bounds(image))
        except (OSError, ValueError):
            continue
    if current_sprite is not None:
        return _portrait_icon(current_sprite.base, current_sprite.base_bounds)

    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    draw_circle(painter, QRectF(3, 3, 58, 58))
    painter.end()
    return QIcon(pixmap)


def _portrait_icon(image, bounds):
    # Center the square on the upper silhouette, ignoring full-body padding.
    side = max(1, round(bounds.height() * 0.53))
    upper = bounds.adjusted(0, 0, 0, side - bounds.height())
    center = upper.left() + _alpha_bounds(image.copy(upper)).center().x()
    head = image.copy(center - side // 2, bounds.top(), side, side)
    return QIcon(QPixmap.fromImage(head.scaledToWidth(64, Qt.TransformationMode.SmoothTransformation)))


class FloatingHeart(QLabel):
    def __init__(self, pet):
        super().__init__(
            "❤️",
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
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFont(QFont("Apple Color Emoji" if sys.platform == "darwin" else "Segoe UI Emoji", 28))
        self.setStyleSheet("color: #E84465;")
        self.setFixedSize(64, 64)

        self._animation = QParallelAnimationGroup(self)
        self._rise = QPropertyAnimation(self, b"pos")
        self._rise.setDuration(780)
        self._rise.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.addAnimation(self._rise)

        fade = QPropertyAnimation(self, b"windowOpacity")
        fade.setDuration(780)
        fade.setStartValue(1.0)
        fade.setKeyValueAt(0.35, 1.0)
        fade.setEndValue(0.0)
        self._animation.addAnimation(fade)
        self._animation.finished.connect(self.hide)

    def float_above(self, anchor, area):
        self.stop()
        centered_x = anchor.x() - self.width() // 2
        x = max(area.left(), min(centered_x, area.right() + 1 - self.width()))
        above_pet_y = anchor.y() - self.height() // 2
        start_y = min(max(above_pet_y, area.top() + 48), area.bottom() + 1 - self.height())
        start = QPoint(x, start_y)
        self._rise.setStartValue(start)
        self._rise.setEndValue(QPoint(x, max(area.top(), start_y - 60)))
        self.move(start)
        self.setWindowOpacity(1.0)
        self.show()
        self._animation.start()

    def stop(self):
        self._animation.stop()
        self.hide()


class State(Enum):
    IDLE = auto()
    SLEEPING = auto()
    WALKING = auto()
    DRAGGING = auto()
    FALLING = auto()


class FallAnimation(QPropertyAnimation):
    first_contact = pyqtSignal()

    def __init__(self, pet):
        super().__init__(pet, b"pos", pet)
        self.setEasingCurve(QEasingCurve.Type.OutBounce)
        self._contact_reported = False

    def updateState(self, new_state, old_state):
        if old_state == self.State.Stopped and new_state == self.State.Running:
            self._contact_reported = False
        super().updateState(new_state, old_state)

    def updateCurrentTime(self, current_time):
        super().updateCurrentTime(current_time)
        if self._contact_reported or self.state() != self.State.Running:
            return
        # OutBounce first reaches the end at 4/11 of its duration. A frame can
        # skip over that peak, while QPoint rounding can reach the floor earlier.
        if (
            current_time * 11 >= self.duration() * 4
            or self.currentValue().y() >= self.endValue().y()
        ):
            self._contact_reported = True
            self.first_contact.emit()


class DesktopPet(QWidget):
    character_changed = pyqtSignal()
    skin_changed = pyqtSignal()
    focus_changed = pyqtSignal()

    BASE_SIZE = 300
    DRAG_THRESHOLD_SQUARED = 5 ** 2
    ANIMATION_RANGE = 16
    SLEEP_DELAY = 180
    WALK_CHECK_MS = 15_000
    WALK_DURATION = 5
    WALK_SPEED = 44
    WALK_FRAME_SECONDS = 0.275
    SINGLE_FRAME_BOB_SECONDS = 0.55
    WALK_BOB_PX = 2.5

    def __init__(self, settings, *, catalog=None):
        super().__init__(
            flags=(
                Qt.WindowType.Tool
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | (Qt.WindowType.NoDropShadowWindowHint if sys.platform == "darwin" else Qt.WindowType.Widget)
            )
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("桌面宠物")
        self.setMouseTracking(True)

        self._user_visible = True
        self._fullscreen_active = False
        self.scale_percent = settings.scale_percent
        self.opacity_percent = settings.opacity_percent
        self.affection = settings.affection
        self.auto_sleep_enabled = settings.auto_sleep_enabled
        self.auto_walk_enabled = settings.auto_walk_enabled
        self.walk_at_current_height = settings.walk_at_current_height
        self.context_menu = None
        self._menus_open = set()
        self._walk_paused_at = None
        self.gravity_enabled = settings.gravity_enabled
        self.hourly_greeting_enabled = settings.hourly_greeting_enabled
        self.sound_enabled = settings.sound_enabled
        self.sound_volume = settings.sound_volume
        self._bubble = None
        self._pomodoro = None
        self.pomodoro_minutes = settings.pomodoro_minutes
        self._cpu_high_load = False
        self.state = State.IDLE
        self._gravity_drop_pending = False
        self.catalog = catalog if catalog is not None else AssetCatalog()
        self._active_animation = None
        self._pose = None
        self.setWindowOpacity(self.opacity_percent / 100)

        if settings.x is None or settings.y is None:
            area = QApplication.primaryScreen().availableGeometry()
            half_size = self._side_length(area) // 2
            position = area.center() - QPoint(half_size, half_size)
        else:
            position = QPoint(settings.x, settings.y)
        self._move_within_screen(position)

        self._press_position = None
        self._press_window_position = self.pos()
        self._double_click = False
        self._single_click_timer = QTimer(self)
        self._single_click_timer.setSingleShot(True)
        self._single_click_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._single_click_timer.timeout.connect(self._report_single_click)

        self._jump_origin = None
        self._jump = QPropertyAnimation(self, b"pos", self)
        self._jump.setDuration(320)
        self._jump.setEasingCurve(QEasingCurve.Type.InQuad)
        self._jump.finished.connect(self._finish_jump)
        self._fall = FallAnimation(self)
        self._fall.finished.connect(self._finish_fall)
        self._heart = FloatingHeart(self)

        self._circle_offset = 0
        self._circle_step = 1
        self._animation_timer = QTimer(self)
        self._animation_timer.setInterval(40)
        self._animation_timer.timeout.connect(self._advance_animation)

        self._bounce_progress = 0.0
        self._movie_size = self.size()
        self._movies = {}
        self._skin_by_character = dict(settings.skin_by_character)
        self.current_character, self.current_skin, self._sprite = self.catalog.startup_selection(
            settings.current_character, settings.current_skin
        )
        self.character_directories = self.catalog.role_directories(self.current_character)
        if self._sprite is None:
            self._load_gif_animations()
        self._dialogues = load_role_dialogues(self.character_directories)
        language.changed.connect(self._reload_language)
        self._sound_effects = self._make_sounds(self.character_directories)
        self._fall.first_contact.connect(self._play_drop_sound)

        self._sprite_bounce = QVariantAnimation(self)
        self._sprite_bounce.setDuration(440)
        self._sprite_bounce.setStartValue(0.0)
        self._sprite_bounce.setEndValue(1.0)
        self._sprite_bounce.valueChanged.connect(self._update_bounce)
        self._sprite_bounce.finished.connect(self._finish_click_animation)

        self._fallback_click_timer = QTimer(self)
        self._fallback_click_timer.setSingleShot(True)
        self._fallback_click_timer.setInterval(600)
        self._fallback_click_timer.timeout.connect(self._finish_click_animation)

        self._last_interaction = monotonic()
        self._pointer_position = QCursor.pos()
        self._sleep_timer = QTimer(self)
        self._sleep_timer.setSingleShot(True)
        self._sleep_timer.timeout.connect(self._check_sleep)

        self._walk_check = QTimer(self)
        self._walk_check.setSingleShot(True)
        self._walk_check.setInterval(self.WALK_CHECK_MS)
        self._walk_check.timeout.connect(self._maybe_start_walk)

        self._walk_timer = QTimer(self)
        self._walk_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._walk_timer.setInterval(16)
        self._walk_timer.timeout.connect(self._advance_walk)
        self._walk_direction = 1
        self._walk_frame_index = 0
        self._walk_offset = 0.0
        self._walk_has_second_frame = False

        self._queued_ai = []
        self._bubble = BubbleWidget(self)
        self._bubble_source = None
        self._bubble.dismissed.connect(self._clear_bubble_source)
        self._pomodoro = PomodoroTimer(
            self, show_rest=self._show_rest_reminder, try_jump=self._try_rest_jump
        )
        self._cpu_monitor = CpuMonitor(self)
        self._cpu_monitor.high_load_changed.connect(self._set_cpu_load)
        self._cpu_monitor.start()
        self._last_hourly_slot = None
        self._greeting_timer = QTimer(self)
        self._greeting_timer.setInterval(1000)
        self._greeting_timer.timeout.connect(self._check_hourly_greeting)

    def _make_sounds(self, directories):
        return SoundEffects(
            character_directories=directories,
            enabled=self.sound_enabled,
            volume=self.sound_volume,
            parent=self,
        )

    def switch_skin(self, skin):
        return self.switch_character(self.current_character, skin)

    def switch_character(self, character, skin=None):
        """Resolve remembered outfits only for role requests, never explicit skin requests."""
        if not is_asset_key(character):
            return False
        self.catalog.refresh()
        role = self.catalog.characters.get(character)
        if role is None:
            return False
        if skin is None:
            skin = self._skin_by_character.get(character)
            if skin not in role.skins:
                skin = DEFAULT_SKIN if DEFAULT_SKIN in role.skins else next(iter(role.skins))
        if not is_asset_key(skin):
            return False
        target = self.catalog.load_sprite(character, skin)
        if target is None:
            return False

        changing_role = character != self.current_character
        if changing_role:
            directories = self.catalog.characters[character].directories
            dialogues = load_role_dialogues(directories)
            sounds = self._make_sounds(directories)

        # Decode any active pose before committing. Inactive poses load on demand.
        walking = self.state is State.WALKING
        two_frames = walking and target.has_second_walk_frame
        target.frame(self._pose)
        if self._cpu_high_load:
            target.frame("sweat")

        remembered = self._skin_by_character.copy()
        if self._sprite is not None:
            remembered[self.current_character] = self.current_skin
        remembered[character] = skin
        try:
            save_config(current_character=character, current_skin=skin, skin_by_character=remembered)
        except (OSError, ValueError) as error:
            if changing_role:
                sounds.deleteLater()
            logger.warning("无法保存角色和服装：%s", error)
            return False

        was_placeholder = self._sprite is None
        self._skin_by_character = remembered
        self.current_character, self.current_skin, self._sprite = character, skin, target
        if was_placeholder:
            self._stop_animation()
            for movie in self._movies.values():
                if movie is not None:
                    movie.stop()
                    movie.deleteLater()
            self._movies.clear()
            self._start_animation("idle")
        if walking:
            self._walk_has_second_frame = two_frames
            if not two_frames:
                self._walk_frame_index = 0
        if changing_role:
            self._single_click_timer.stop()
            self._queued_ai.clear()
            self._bubble.dismiss()
            self._sound_effects.shutdown()
            sounds.set_preview_muted(self._sound_effects.preview_muted)
            self._sound_effects.deleteLater()
            self.character_directories = directories
            self._dialogues = dialogues
            self._sound_effects = sounds
            self._sync_greeting_timer()
            self.character_changed.emit()
        else:
            self.skin_changed.emit()
        self.update()
        return True

    def _load_gif_animations(self):
        for name, loop_count in (("idle", -1), ("click", 0)):
            self._movies[name] = None
            for directory in self.character_directories:
                path = directory / f"{name}.gif"
                if is_regular_asset(path):
                    movie = load_movie(path, self._movie_size, loop_count, self)
                    if movie is not None:
                        self._movies[name] = movie
                        break
        for name, movie in self._movies.items():
            if movie is not None:
                movie.frameChanged.connect(lambda _frame: self.update())
                movie.error.connect(lambda _error, key=name: self._movie_failed(key))
        click_movie = self._movies["click"]
        if click_movie is not None:
            click_movie.finished.connect(lambda: self._finish_click_animation(click_movie))

    def _update_bounce(self, progress):
        self._bounce_progress = progress
        self.update()

    def _side_length(self, area):
        requested = self.BASE_SIZE * self.scale_percent // 100
        return min(requested, area.width(), area.height())

    def _move_within_screen(self, position, screen_point=None):
        anchor = position if screen_point is None else screen_point
        screen = QApplication.screenAt(anchor) or self.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        side = self._side_length(area)
        if self.width() != side or self.height() != side:
            self.setFixedSize(side, side)
        x = max(area.left(), min(position.x(), area.right() - side + 1))
        y = max(area.top(), min(position.y(), area.bottom() - side + 1))
        self.move(x, y)
        return area

    def _work_area(self):
        return (self.screen() or QApplication.primaryScreen()).availableGeometry()

    def _floor_y(self, area):
        return area.bottom() + 1 - self.height()

    def _set_state(self, state):
        if self.state is state:
            return
        if self.state is State.WALKING:
            self._walk_timer.stop()
            self._walk_paused_at = None
            self._walk_frame_index = 0
            self._walk_offset = 0.0
            self._walk_has_second_frame = False
        self.state = state
        if state is not State.IDLE and self._active_animation == "click":
            self._start_animation("idle")
        self._set_pose({
            State.SLEEPING: "sleep",
            State.WALKING: "walk",
            State.DRAGGING: "drag",
        }.get(state))
        self._sync_behavior_timers()

    def _record_mouse_activity(self, position=None):
        if position is not None:
            point = position.toPoint()
            if point == self._pointer_position:
                return
            self._pointer_position = point
        self._last_interaction = monotonic()
        self._sync_behavior_timers()

    def _can_sleep(self):
        return (
            self.auto_sleep_enabled and self.isVisible()
            and self.state in (State.IDLE, State.WALKING)
            and self._press_position is None and self._jump_origin is None
        )

    def free_walk(self):
        return not self.gravity_enabled and self.walk_at_current_height

    def _walk_height_allowed(self, area):
        distance = self._floor_y(area) - self.y()
        return area.top() <= self.y() and 0 <= distance and (
            self.free_walk() or distance <= (0 if self.gravity_enabled else 4)
        )

    def _can_walk(self):
        if not (
            self.auto_walk_enabled and not self._menus_open and self.isVisible() and self.state is State.IDLE
            and self._press_position is None and self._jump_origin is None
        ):
            return False
        area = self._work_area()
        return self._walk_height_allowed(area) and self.width() < area.width()

    def _sync_behavior_timers(self):
        if self._can_sleep():
            remaining = self.SLEEP_DELAY - (monotonic() - self._last_interaction)
            self._sleep_timer.start(max(1, ceil(remaining * 1000)))
        else:
            self._sleep_timer.stop()

        if self._can_walk():
            if not self._walk_check.isActive():
                self._walk_check.start()
        else:
            self._walk_check.stop()

    def _check_sleep(self):
        if self._can_sleep() and monotonic() - self._last_interaction >= self.SLEEP_DELAY:
            self._set_state(State.SLEEPING)
        else:
            self._sync_behavior_timers()

    def _maybe_start_walk(self):
        self._check_sleep()
        if not self._can_walk() or self._single_click_timer.isActive() or random() >= 0.5:
            return
        self._pointer_position = QCursor.pos()
        self._walk_direction = choice((-1, 1))
        self._walk_x = float(self.x())
        self._walk_has_second_frame = self._sprite is not None and self._sprite.has_second_walk_frame
        self._walk_started = self._walk_last_step = monotonic()
        self._set_state(State.WALKING)
        self._walk_timer.start()

    def _advance_walk(self):
        if self.state is not State.WALKING or self._menus_open:
            return
        now = monotonic()
        area = self._work_area()
        right = area.right() + 1 - self.width()
        if (
            not self.auto_walk_enabled or not self.isVisible()
            or not self._walk_height_allowed(area) or right <= area.left()
            or now - self._walk_started >= self.WALK_DURATION
        ):
            self._set_state(State.IDLE)
            self.save_state()
            return

        elapsed = now - self._walk_last_step
        self._walk_last_step = now
        x = self._walk_x + self._walk_direction * self.WALK_SPEED * elapsed
        self._walk_x = max(area.left(), min(x, right))
        if x <= area.left() or x >= right:
            direction = 1 if x <= area.left() else -1
            if direction != self._walk_direction:
                self._walk_direction = direction
        self.move(round(self._walk_x), self.y())
        self._update_walk_gait(now - self._walk_started)
        self.update()

    def _update_walk_gait(self, elapsed):
        period = self.WALK_FRAME_SECONDS if self._walk_has_second_frame else self.SINGLE_FRAME_BOB_SECONDS
        step, phase = divmod(elapsed / period, 1)
        frame = int(step) % 2 if self._walk_has_second_frame else 0
        if frame != self._walk_frame_index:
            self._walk_frame_index = frame
            self._walk_offset = 0.0
        else:
            self._walk_offset = -self.WALK_BOB_PX * sin(pi * phase) ** 2

    def _fall_to_bottom(self, area):
        start = self.pos()
        bottom = self._floor_y(area)
        distance = bottom - start.y()
        if not self.gravity_enabled or distance <= 0:
            if self.state is State.DRAGGING:
                self._set_state(State.IDLE)
            self.save_state()
            return

        self._set_state(State.FALLING)
        self._fall.setDuration(min(750, 260 + distance // 2))
        self._fall.setStartValue(start)
        self._fall.setEndValue(QPoint(start.x(), bottom))
        self._fall.start()

    def _play_drop_sound(self):
        if self.state is State.FALLING and self.isVisible():
            self._sound_effects.play("drop")

    def _finish_fall(self):
        if self.state is State.FALLING:
            self._set_state(State.IDLE)
            self.save_state()
            self._check_sleep()

    def _stop_fall(self):
        if self.state is State.FALLING:
            self._fall.stop()
            self._set_state(State.IDLE)
            self.save_state()

    def set_auto_sleep_enabled(self, enabled):
        self.auto_sleep_enabled = enabled
        if not enabled and self.state is State.SLEEPING:
            self._set_state(State.IDLE)
        self._sync_behavior_timers()
        self._save_preferences(auto_sleep_enabled=enabled)

    def set_auto_walk_enabled(self, enabled):
        self.auto_walk_enabled = enabled
        if not enabled and self.state is State.WALKING:
            self._set_state(State.IDLE)
            self.save_state()
        self._sync_behavior_timers()
        self._save_preferences(auto_walk_enabled=enabled)

    def set_walk_at_current_height(self, enabled):
        self.walk_at_current_height = enabled
        if self.state is State.WALKING and not self._walk_height_allowed(self._work_area()):
            self._set_state(State.IDLE)
            self.save_state()
        self._sync_behavior_timers()
        self._save_preferences(walk_at_current_height=enabled)

    def set_gravity_enabled(self, enabled):
        if self.gravity_enabled == enabled:
            return
        self.gravity_enabled = enabled
        self._save_preferences(gravity_enabled=enabled)
        if not enabled:
            self._gravity_drop_pending = False
            self._stop_fall()
        elif self._press_position is not None or self._jump_origin is not None:
            self._gravity_drop_pending = True
        else:
            self._fall_to_bottom(self._work_area())
        self._sync_behavior_timers()

    def set_sound_enabled(self, enabled):
        self.sound_enabled = enabled
        self._sound_effects.set_enabled(enabled)
        self._save_preferences(sound_enabled=enabled)

    def set_sound_volume(self, volume):
        if volume != self.sound_volume:
            self.sound_volume = volume
            self._sound_effects.set_volume(volume)
            self._save_preferences(sound_volume=volume)
        self._sound_effects.set_preview_muted(False)
        self._sound_effects.play("click")

    def set_hourly_greeting_enabled(self, enabled):
        if self.hourly_greeting_enabled == enabled:
            return
        self.hourly_greeting_enabled = enabled
        self._save_preferences(hourly_greeting_enabled=enabled)
        if not enabled and self._bubble_source == "hourly":
            self._bubble.dismiss()
        self._sync_greeting_timer()

    def _reload_language(self):
        previous = self._dialogues
        self._dialogues = load_role_dialogues(self.character_directories)
        source = self._bubble_source
        event = {"focus": "pomodoro_start", "cpu": "cpu_high", "rest": "pomodoro_end"}.get(source)
        if event:
            self._bubble.replace_text(self._dialogues.line(event, minutes=self.pomodoro_minutes))
        elif source == "ai":
            self._bubble.replace_text(self._preview(self._ai_text))
        elif source == "click":
            self._bubble.translate_line(previous.click_lines, self._dialogues.click_lines)
        elif source == "hourly" and self._last_hourly_slot:
            slot = self._last_hourly_slot[1]
            self._bubble.translate_line(previous.scheduled_greetings.get(slot, ()),
                                        self._dialogues.scheduled_greetings.get(slot, ()))
        self._sync_greeting_timer()

    def _sync_greeting_timer(self):
        if self.hourly_greeting_enabled and self.isVisible() and self._dialogues.scheduled_greetings:
            self._greeting_timer.start()
            self._check_hourly_greeting()
        else:
            self._greeting_timer.stop()

    def _check_hourly_greeting(self):
        if not self.hourly_greeting_enabled or not self.isVisible():
            return

        now = datetime.now()
        slot = now.strftime("%H:%M")
        lines = self._dialogues.scheduled_greetings.get(slot)
        key = (now.date().isoformat(), slot)
        if not lines or key == self._last_hourly_slot:
            return
        if self._bubble.isVisible() and self._bubble_source != "hourly":
            return

        try:
            first_play = claim_hourly_greeting(GREETING_PATH, *key)
        except (OSError, GreetingStorageError) as error:
            logger.warning("无法保存整点问候记录：%s", error)
            return
        self._last_hourly_slot = key
        if first_play:
            self._say(choice(lines), "hourly")

    def clear_ai_bubbles(self):
        self._queued_ai.clear()
        if self._bubble_source == "ai":
            self._bubble.dismiss()

    def show_ai_reply(self, text):
        if not self.isVisible():
            return
        text = " ".join(text.split())
        if self._bubble_source == "rest":
            self._queued_ai.append(text)
            return
        self._say(self._preview(text), "ai", hold_ms=min(8000, 5000 + 40 * len(text)))
        if self._bubble_source == "ai":
            self._ai_text = text

    @staticmethod
    def _preview(text):
        limit = 50 if any("\u3400" <= c <= "\u9fff" for c in text) else 108
        if len(text) > limit:
            text = text[:limit].rstrip() + tr("… 打开聊天查看全文")
        return text

    def _say(self, text, source, *, hold_ms=BubbleWidget.HOLD_MS):
        priority = {"hourly": 1, "cpu": 2, "click": 3, "focus": 3, "ai": 4, "rest": 5}
        if priority.get(self._bubble_source, 0) > priority[source]:
            return
        if self._bubble.say(text, hold_ms=hold_ms):
            self._bubble_source = source

    def _clear_bubble_source(self):
        self._ai_text = ""
        if self._bubble_source == "rest":
            self.update()
        self._bubble_source = None
        if self._queued_ai:
            self.show_ai_reply(self._queued_ai.pop(0))

    def _show_rest_reminder(self):
        self._say(self._dialogues.line("pomodoro_end"), "rest", hold_ms=4000)
        self.update()

    def _try_rest_jump(self):
        if (
            not self.isVisible()
            or self._press_position is not None
            or self.state in (State.DRAGGING, State.FALLING)
            or self._jump_origin is not None
        ):
            return False
        if self.state is State.WALKING:
            self._set_state(State.IDLE)
        self._start_jump()
        return True

    def _set_cpu_load(self, high):
        self._cpu_high_load = high
        if high:
            self._say(self._dialogues.line("cpu_high"), "cpu")
        self.update()

    def _dismiss_rest_reminder(self):
        if self._bubble_source in ("focus", "rest"):
            self._bubble.dismiss()

    def start_focus(self, minutes):
        self._dismiss_rest_reminder()
        if minutes != self.pomodoro_minutes:
            self.pomodoro_minutes = minutes
            self._save_preferences(pomodoro_minutes=minutes)
        self._pomodoro.start(minutes)
        self.focus_changed.emit()
        self._say(self._dialogues.line("pomodoro_start", minutes=minutes), "focus")

    def stop_focus(self):
        self._pomodoro.stop()
        self._dismiss_rest_reminder()

    def _apply_pending_gravity(self):
        if self._gravity_drop_pending and self._press_position is None and self._jump_origin is None:
            self._gravity_drop_pending = False
            self._fall_to_bottom(self._work_area())

    def set_appearance(self, scale_percent, opacity_percent):
        if self.opacity_percent != opacity_percent:
            self.opacity_percent = opacity_percent
            self.setWindowOpacity(opacity_percent / 100)
        if self.scale_percent == scale_percent:
            return
        self._stop_fall()
        if self.state is State.WALKING:
            self._set_state(State.IDLE)
        self._finish_jump(apply_gravity=False)
        self._heart.stop()
        self.scale_percent = scale_percent
        self._move_within_screen(self.pos())
        self._apply_pending_gravity()
        self._sync_behavior_timers()

    @staticmethod
    def _save_preferences(**changes):
        try:
            save_config(**changes)
        except (OSError, ValueError) as error:
            logger.warning("无法保存桌宠配置：%s", error)

    def save_state(self):
        position = self.pos() if self._jump_origin is None else self._jump_origin
        self._save_preferences(
            x=position.x(),
            y=position.y(),
            scale_percent=self.scale_percent,
            opacity_percent=self.opacity_percent,
            affection=self.affection,
        )

    def showEvent(self, event):
        super().showEvent(event)
        self._move_within_screen(self.pos())
        self._start_animation("idle")
        self._check_sleep()
        self._pomodoro.sync()
        self._sync_greeting_timer()

    def hideEvent(self, event):
        self._pomodoro.sync()
        self._greeting_timer.stop()
        self._queued_ai.clear()
        self._bubble.dismiss()
        self._gravity_drop_pending = False
        self._stop_fall()
        self._stop_animation()
        self._finish_jump()
        self._heart.stop()
        self._flush_pending_click(play_animation=False)
        if self._double_click:
            self._report_single_click(play_animation=False)
            self._double_click = False
        self._press_position = None
        self._set_state(State.IDLE)
        self._set_pose(None)
        self._sleep_timer.stop()
        self._walk_check.stop()
        super().hideEvent(event)

    def moveEvent(self, event):
        super().moveEvent(event)
        if self._bubble is not None:
            self._bubble.follow_pet()
        if self._pomodoro is not None:
            self._pomodoro.follow_pet()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._bubble is not None:
            self._bubble.follow_pet()
        if self._pomodoro is not None:
            self._pomodoro.follow_pet()
        if (
            self._active_animation is not None
            and self._sprite is None
            and self._movie_size != event.size()
        ):
            self._start_animation("idle")

    def _start_animation(self, name):
        self._stop_animation()
        if not self.isVisible():
            return

        self._active_animation = name
        if self._sprite is not None:
            if name == "click":
                self._sprite_bounce.start()
            self.update()
            return

        if self._movie_size != self.size():
            self._movie_size = self.size()
            for movie in self._movies.values():
                if movie is not None:
                    # Reopen the source to discard frames cached at the previous size.
                    movie.setFileName(movie.fileName())
                    movie.setScaledSize(self._movie_size)

        movie = self._movies.get(name)
        if movie is not None:
            movie.start()
        else:
            self._animation_timer.start()
            if name == "click":
                self._fallback_click_timer.start()
        self.update()

    def _stop_animation(self):
        movie = self._movies.get(self._active_animation)
        self._active_animation = None
        self._sprite_bounce.stop()
        self._bounce_progress = 0.0
        if movie is not None:
            movie.stop()
        self._animation_timer.stop()
        self._fallback_click_timer.stop()

    def _finish_click_animation(self, movie=None):
        if self._active_animation == "click" and (
            movie is None or movie is self._movies.get("click")
        ):
            self._start_animation("idle")

    def _movie_failed(self, name):
        movie = self._movies.get(name)
        if movie is None:
            return
        report_asset_error(movie.fileName(), movie.lastErrorString())
        self._movies[name] = None
        movie.stop()
        movie.deleteLater()
        if name == self._active_animation:
            self._start_animation(name)

    def _advance_animation(self):
        self._circle_offset += self._circle_step
        if abs(self._circle_offset) == self.ANIMATION_RANGE:
            self._circle_step *= -1
        self.update()

    def _display_pose(self):
        if (
            self._cpu_high_load
            and self.state not in (State.DRAGGING, State.FALLING)
            and self._bubble_source != "rest"
            and self._jump_origin is None
        ):
            return "sweat"
        if self.state is State.WALKING and self._walk_frame_index:
            return "walk_2"
        return self._pose

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            self.paint_frame(painter)
        finally:
            painter.end()

    def paint_frame(self, painter):
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(self.rect(), Qt.GlobalColor.transparent)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        if self._sprite is not None:
            action = self._display_pose()
            walking = self.state is State.WALKING and action != "sweat"
            paint_sprite(
                painter, self._sprite, QRectF(self.rect()), self._bounce_progress,
                action=action,
                mirrored=walking and self._walk_direction < 0,
                y_offset=self._walk_offset if walking else 0.0,
            )
            return

        movie = self._movies.get(self._active_animation)
        if movie is not None:
            frame = movie.currentPixmap()
            if not frame.isNull():
                painter.drawPixmap(self.rect(), frame)
                return

        factor = self.width() / self.BASE_SIZE
        inset = 24 * factor
        bounds = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)
        bounds.translate(self._circle_offset * factor, 0)

        draw_circle(painter, bounds)

    def _set_pose(self, name):
        if name == self._pose:
            return
        self._pose = name
        if name == "drag" and self._sprite is not None:
            self._start_animation("idle")
        self.update()

    def enterEvent(self, event):
        super().enterEvent(event)
        if not self._menus_open:
            self._record_mouse_activity(event.globalPosition())
        if self.state is State.IDLE:
            self._set_pose("hover")

    def leaveEvent(self, event):
        super().leaveEvent(event)
        if self.state is State.IDLE:
            self._set_pose(None)

    def menu_visible(self, menu, visible):
        if visible:
            self._menus_open.add(menu)
            self._single_click_timer.stop()
            if self.state is State.WALKING and self._walk_paused_at is None:
                self._walk_paused_at = monotonic()
                self._walk_timer.stop()
        else:
            self._menus_open.discard(menu)
            if not self._menus_open and self._walk_paused_at is not None:
                now = monotonic()
                self._walk_started += now - self._walk_paused_at
                self._walk_paused_at = None
                self._walk_last_step = now
                self._check_sleep()
                if self.state is State.WALKING:
                    if self.auto_walk_enabled and self.isVisible() and self._walk_height_allowed(self._work_area()):
                        self._walk_timer.start()
                    else:
                        self._set_state(State.IDLE)
        self._sync_behavior_timers()

    def contextMenuEvent(self, event):
        event.accept()
        menu = self.context_menu
        if menu is None or menu.isVisible() or self._press_position is not None:
            return
        point = event.pos()
        if not self.rect().contains(point):
            return
        # Test the currently painted pose, including mirroring and bob.
        pixel = self.grab(QRect(point, QSize(1, 1))).toImage()
        if not pixel.isNull() and pixel.pixelColor(0, 0).alpha():
            menu.popup(event.globalPos())

    @staticmethod
    def _physical_control(modifiers):
        if sys.platform != "darwin":
            return False
        swapped = not QApplication.testAttribute(Qt.ApplicationAttribute.AA_MacDontSwapCtrlAndMeta)
        key = Qt.KeyboardModifier.MetaModifier if swapped else Qt.KeyboardModifier.ControlModifier
        return bool(modifiers & key)

    def _left_press(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self._physical_control(event.modifiers()):
            if event.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.LeftButton):
                self._single_click_timer.stop()
            event.ignore()
            return False
        self._stop_fall()
        self._wake_for_press()
        return True

    def mousePressEvent(self, event):
        if self._left_press(event):
            self._flush_pending_click()
            self._begin_press(event)

    def mouseDoubleClickEvent(self, event):
        if not self._left_press(event):
            return
        double_click = self._single_click_timer.isActive()
        self._single_click_timer.stop()
        self._begin_press(event, double_click)

    def _wake_for_press(self):
        self._record_mouse_activity()
        if self.state in (State.SLEEPING, State.WALKING):
            self._set_state(State.IDLE)

    def _begin_press(self, event, double_click=False):
        self._press_position = event.globalPosition()
        self._finish_jump()
        self._press_window_position = self.pos()
        self._double_click = double_click
        self._sync_behavior_timers()
        event.accept()

    def mouseMoveEvent(self, event):
        if self._menus_open or event.buttons() & Qt.MouseButton.RightButton or (
                event.buttons() and self._press_position is None):
            return
        self._record_mouse_activity(event.globalPosition())
        if self._press_position is None or not (event.buttons() & Qt.MouseButton.LeftButton):
            super().mouseMoveEvent(event)
            return

        position = event.globalPosition()
        offset = position - self._press_position
        if QPointF.dotProduct(offset, offset) > self.DRAG_THRESHOLD_SQUARED:
            self._set_state(State.DRAGGING)
        if self.state is State.DRAGGING:
            self._move_within_screen(
                self._press_window_position + offset.toPoint(), position.toPoint()
            )
        event.accept()

    def mouseReleaseEvent(self, event):
        if self._press_position is None or event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return

        position = event.globalPosition()
        offset = position - self._press_position
        distance_squared = QPointF.dotProduct(offset, offset)
        double_click = self._double_click
        was_dragging = self.state is State.DRAGGING
        self._record_mouse_activity()
        self._press_position = None
        self._double_click = False

        if distance_squared > self.DRAG_THRESHOLD_SQUARED:
            area = self._move_within_screen(
                self._press_window_position + offset.toPoint(), position.toPoint()
            )
            self._gravity_drop_pending = False
            self._fall_to_bottom(area)
        else:
            if was_dragging:
                self._move_within_screen(self._press_window_position)
                self._set_state(State.IDLE)
            self._set_pose(None)
        if distance_squared < self.DRAG_THRESHOLD_SQUARED:
            if double_click:
                self._play_interaction()
            else:
                self._single_click_timer.start(QApplication.doubleClickInterval())
        elif double_click:
            self._report_single_click()
        self._apply_pending_gravity()
        self._sync_behavior_timers()
        event.accept()

    def _report_single_click(self, play_animation=True):
        if play_animation and self.isVisible() and self.state is State.IDLE:
            self._sound_effects.play("click")
            self._start_animation("click")
            if self._dialogues.click_lines:
                self._say(choice(self._dialogues.click_lines), "click")

    def _flush_pending_click(self, play_animation=True):
        if self._single_click_timer.isActive():
            self._single_click_timer.stop()
            self._report_single_click(play_animation)

    def _play_interaction(self):
        self.affection += 1
        self.save_state()
        origin = self._start_jump()
        self._heart.float_above(
            QPoint(origin.x() + self.width() // 2, origin.y()), self.screen().availableGeometry()
        )

    def _start_jump(self):
        origin = self.pos()
        area = self.screen().availableGeometry()
        peak = QPoint(origin.x(), max(area.top(), origin.y() - 36))
        self._jump_origin = origin
        self._sync_behavior_timers()
        self._jump.setStartValue(peak)
        self._jump.setEndValue(origin)
        self.move(peak)
        self._jump.start()
        self.update()
        return origin

    def _finish_jump(self, *, apply_gravity=True):
        if self._jump_origin is not None:
            origin = self._jump_origin
            self._jump_origin = None
            self._jump.stop()
            self._move_within_screen(origin)
            if apply_gravity:
                self._apply_pending_gravity()
            self._sync_behavior_timers()
            self.update()

    def set_fullscreen_active(self, active):
        self._fullscreen_active = active
        self._sync_visibility()

    def toggle_visibility(self):
        self._user_visible = not self._user_visible
        self._sync_visibility()

    def _sync_visibility(self):
        visible = self._user_visible and not self._fullscreen_active
        if visible != self.isVisible():
            self.setVisible(visible)


class SelectionMenu(QMenu):
    def __init__(self, title, pet, parent):
        super().__init__(title, parent)
        self._pet = pet
        self.aboutToShow.connect(self.refresh)
        self.triggered.connect(self._select)
        self._populate()

    def refresh(self):
        self._pet.catalog.refresh()
        self._populate()

    def _populate(self):
        self.clear()
        for key, item in self._entries().items():
            action = self.addAction(tr(item.name).replace("&", "&&"))
            action.setMenuRole(QAction.MenuRole.NoRole)
            action.setData(key)
            action.setCheckable(True)
        self._mark_current()

    def _mark_current(self):
        for entry in self.actions():
            entry.setChecked(entry.data() == self._current())

    def _select(self, action):
        key = action.data()
        if key != self._current() and not self._switch(key):
            logger.warning("%s失败，保留当前选择：%s", self.title(), key)
        self._mark_current()


class CharacterMenu(SelectionMenu):
    def __init__(self, pet, parent):
        super().__init__("切换角色", pet, parent)
        pet.character_changed.connect(self._mark_current)

    def _entries(self):
        return self._pet.catalog.characters

    def _current(self):
        return self._pet.current_character

    def _switch(self, key):
        return self._pet.switch_character(key)


class SkinMenu(SelectionMenu):
    def __init__(self, pet, parent):
        super().__init__("换装", pet, parent)
        pet.character_changed.connect(self._populate)
        pet.skin_changed.connect(self._mark_current)

    def _entries(self):
        character = self._pet.catalog.characters.get(self._pet.current_character)
        return character.skins if character else {}

    def _current(self):
        return self._pet.current_skin

    def _switch(self, key):
        return self._pet.switch_skin(key)


class WindowBounds(QObject):
    """Fit a normal window after Qt knows its frame and target screen."""
    def __init__(self, widget):
        super().__init__(widget)
        self.widget = widget
        self.handle = None
        self.timer = QTimer(self, singleShot=True, interval=0)
        self.timer.timeout.connect(self.fit)
        widget.installEventFilter(self)
        app = QApplication.instance()
        for screen in app.screens():
            self.watch(screen)
        app.screenAdded.connect(self.watch)
        app.screenRemoved.connect(self.schedule)

    def watch(self, screen):
        screen.availableGeometryChanged.connect(self.schedule)
        screen.logicalDotsPerInchChanged.connect(self.schedule)

    def schedule(self, *_):
        if self.widget.isVisible():
            self.timer.start()

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.Show, QEvent.Type.WinIdChange,
                            QEvent.Type.DevicePixelRatioChange, QEvent.Type.WindowStateChange):
            self.timer.start()
        return False

    def fit(self, area=None):
        w = self.widget
        if not w.isVisible() or w.isMinimized() or w.isMaximized() or w.isFullScreen():
            return
        handle = w.windowHandle()
        if handle is not None and handle is not self.handle:
            self.handle = handle
            handle.screenChanged.connect(self.schedule)
        if area is None:
            area = w.screen().availableGeometry()
        if not area.isValid():
            return
        frame = w.frameGeometry()
        border = frame.size() - w.size()
        if frame.width() > area.width() or frame.height() > area.height():
            w.resize(w.size().boundedTo(area.size() - border))
            frame = w.frameGeometry()
        x = max(area.left(), min(frame.x(), area.right() + 1 - frame.width()))
        y = max(area.top(), min(frame.y(), area.bottom() + 1 - frame.height()))
        if frame.topLeft() != QPoint(x, y):
            w.move(x, y)


class PetMenus:
    """One set of commands, separate native menus for each surface."""
    def __init__(self, app, pet, settings, chat):
        self.app, self.pet = app, pet
        self.settings, self.chat = settings, chat
        self.duration = DurationDialog(pet.start_focus)
        self.affection = QMessageBox()
        self.affection.setWindowModality(Qt.WindowModality.NonModal)
        self.affection.setWindowFlags(Qt.WindowType.Window)
        self.affection.setWindowTitle("桌宠好感度")
        self.affection.setStandardButtons(QMessageBox.StandardButton.Ok)
        self.affection.button(QMessageBox.StandardButton.Ok).setText("确定")
        self.bounds = [WindowBounds(w) for w in (chat, settings, self.duration, self.affection)]
        self.entries = []
        self.labels = []
        self.tray = self.build()
        pet.context_menu = self.build()
        pet.focus_changed.connect(self.refresh)
        pet._pomodoro.availability_changed.connect(self.refresh)
        app.aboutToQuit.connect(self.close)

        language.changed.connect(self.translate)
        self.translate()

    def translate(self):
        self.refresh()
        for menu, _, _ in self.entries:
            if menu.title():
                menu.setTitle(tr("桌宠"))
            for submenu in menu.findChildren(SelectionMenu):
                submenu._populate()
        self.affection.setWindowTitle(tr("桌宠好感度"))
        self.affection.button(QMessageBox.StandardButton.Ok).setText(tr("确定"))
        self.affection.setText(tr("当前好感度：") + str(self.pet.affection))

    def show_affection(self):
        self.affection.setText(tr("当前好感度：") + str(self.pet.affection))
        self.affection.showNormal()
        self.affection.raise_()
        self.affection.activateWindow()

    def build(self, menu=None, *, application=False):
        menu = QMenu() if menu is None else menu
        p = self.pet
        menu.addAction("显示/隐藏", p.toggle_visibility)
        menu.addAction("跟我聊天", self.chat.open_chat)
        self.settings.quick.attach(menu.addMenu("快捷启动"), self.settings.show_quick)
        menu.addAction("设置", self.settings.show_settings)
        menu.addMenu(CharacterMenu(p, menu))
        menu.addMenu(SkinMenu(p, menu))
        menu.addAction("查看好感度", self.show_affection)
        focus = menu.addMenu("番茄钟")
        start = focus.addAction("", lambda: p.start_focus(p.pomodoro_minutes))
        focus.addAction("设置时长（10–60 分钟）…", lambda: self.duration.show_for(p.pomodoro_minutes))
        stop = focus.addAction("停止专注", p.stop_focus)
        quit_action = menu.addAction("退出", self.app.quit)
        for group in (menu, focus):
            for action in group.actions():
                action.setMenuRole(QAction.MenuRole.NoRole)
                if action is not start:
                    self.labels.append((action, action.text()))
        if application:
            menu.setTitle(tr("桌宠"))
            quit_action.setMenuRole(QAction.MenuRole.QuitRole)
            quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        self.entries.append((menu, start, stop))
        menu.aboutToShow.connect(lambda: p.menu_visible(menu, True))
        menu.aboutToHide.connect(lambda: p.menu_visible(menu, False))
        menu.aboutToShow.connect(self.refresh)
        self.refresh()
        return menu

    def refresh(self, *_):
        for action, source in self.labels:
            label = tr(source)
            if action.text() != label:
                action.setText(label)
        for _, start, stop in self.entries:
            start.setText(tr("开始专注（{minutes} 分钟）", minutes=self.pet.pomodoro_minutes))
            stop.setEnabled(self.pet._pomodoro.stop_available)

    def close(self):
        for window in (self.settings, self.chat, self.duration, self.affection):
            window.close()


class SettingsDialog(QDialog):
    def __init__(self, pet, client):
        super().__init__(flags=Qt.WindowType.Window)
        self.setWindowTitle("桌宠设置")
        self._pet = pet

        self._scale = QSpinBox()
        self._scale.setRange(*SCALE_RANGE)
        self._scale.setSuffix(" %")

        self._opacity = QSpinBox()
        self._opacity.setRange(*OPACITY_RANGE)
        self._opacity.setSuffix(" %")

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("保存")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        self.tabs = tabs = QTabWidget()
        self.quick = QuickLaunch()
        general = QWidget()
        self.ai = AISettings(client)
        for title, page in (("桌宠设置", general), ("AI 对话设置", self.ai), ("快捷启动", self.quick)):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            tabs.addTab(scroll, title)
            if page is self.quick:
                self.quick_tab = scroll
        QVBoxLayout(self).addWidget(tabs)
        area = self.screen().availableGeometry()
        self.resize(min(520, area.width() - 32), min(520, area.height() - 72))
        form = QFormLayout(general)
        self.locale_box = QComboBox()
        self.locale_box.addItem("简体中文", "zh_CN")
        self.locale_box.addItem("English", "en_US")
        self.locale_box.setCurrentIndex(self.locale_box.findData(language.code))
        self.locale_box.currentIndexChanged.connect(self.change_language)
        form.addRow("界面语言 / Language", self.locale_box)
        form.addRow("缩放比例", self._scale)
        form.addRow("不透明度", self._opacity)
        for label, value, setter in (
            ("允许自动睡觉", pet.auto_sleep_enabled, pet.set_auto_sleep_enabled),
            ("允许闲置散步", pet.auto_walk_enabled, pet.set_auto_walk_enabled),
            ("关闭重力时允许在当前位置散步", pet.walk_at_current_height, pet.set_walk_at_current_height),
            ("开启物理重力（关闭可自由摆放）", pet.gravity_enabled, pet.set_gravity_enabled),
            ("开启整点问候", pet.hourly_greeting_enabled, pet.set_hourly_greeting_enabled),
            ("开启音效", pet.sound_enabled, pet.set_sound_enabled),
        ):
            checkbox = QCheckBox(label)
            checkbox.setChecked(value)
            checkbox.toggled.connect(setter)
            form.addRow(checkbox)

        self._sound_volume_slider = QSlider(Qt.Orientation.Horizontal)
        self._sound_volume_slider.setRange(*SOUND_VOLUME_RANGE)
        self._sound_volume_slider.setValue(pet.sound_volume)
        self._sound_volume_label = QLabel(f"{pet.sound_volume}%")
        self._sound_volume_label.setMinimumWidth(self.fontMetrics().horizontalAdvance("200%") + 4)
        self._sound_volume_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        volume_label = QLabel("音效音量")
        volume_label.setBuddy(self._sound_volume_slider)
        volume_row = QHBoxLayout()
        volume_row.addWidget(self._sound_volume_slider, 1)
        volume_row.addWidget(self._sound_volume_label)
        form.addRow(volume_label, volume_row)
        form.addRow(buttons)

        self._sound_volume_timer = QTimer(self)
        self._sound_volume_timer.setSingleShot(True)
        self._sound_volume_timer.setInterval(180)
        self._sound_volume_timer.timeout.connect(self._commit_sound_volume)
        self._sound_volume_slider.valueChanged.connect(self._update_sound_volume)
        self._sound_volume_slider.sliderPressed.connect(self._sound_volume_timer.stop)
        self._sound_volume_slider.sliderReleased.connect(self._commit_sound_volume)

        bind(self, (self.ai.source, self.ai.status, self.ai.test_button, self.ai.compatibility))
        language.changed.connect(self.ai.retranslate)
        self.ai.retranslate()

    def change_language(self):
        code = self.locale_box.currentData()
        try:
            save_config(language=code)
        except (OSError, ValueError):
            self.locale_box.blockSignals(True)
            self.locale_box.setCurrentIndex(self.locale_box.findData(language.code))
            self.locale_box.blockSignals(False)
            QMessageBox.warning(self, tr("设置"), tr("保存失败，请检查配置文件权限。"))
            return
        language.use(code)

    def _update_sound_volume(self, volume):
        self._sound_volume_label.setText(f"{volume}%")
        self._pet._sound_effects.set_preview_muted(volume == 0)
        if not self._sound_volume_slider.isSliderDown():
            self._sound_volume_timer.start()

    def _commit_sound_volume(self):
        self._sound_volume_timer.stop()
        self._pet.set_sound_volume(self._sound_volume_slider.value())

    def done(self, result):
        self.ai.discard()
        if self._sound_volume_slider.isSliderDown():
            self._sound_volume_slider.setSliderDown(False)
        elif self._sound_volume_timer.isActive():
            self._commit_sound_volume()
        super().done(result)

    def show_quick(self):
        self.tabs.setCurrentWidget(self.quick_tab)
        self.show_settings()

    def show_settings(self):
        if not self.isVisible():
            self.ai.reload()
            self._scale.setValue(self._pet.scale_percent)
            self._opacity.setValue(self._pet.opacity_percent)
            self.show()
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()

    def accept(self):
        self._pet.set_appearance(self._scale.value(), self._opacity.value())
        self._pet.save_state()
        super().accept()


def main():
    phase = None
    if len(sys.argv) == 3 and sys.argv[1] == "--self-check":
        import os
        import re
        import tempfile
        from pathlib import Path
        phase = sys.argv[2]
        root = CONFIG_PATH.parent
        if (phase not in ("clean", "restart", "extension", "restore")
                or not os.environ.get("DESKTOPPET_DATA_DIR")
                or root.parent != Path(tempfile.gettempdir()).resolve()
                or not re.fullmatch(r"DesktopPet-check-[a-f0-9]{32}", root.name)):
            return 2
        if phase == "clean":
            root.mkdir(exist_ok=False)
        elif not (root / "checks.txt").is_file():
            return 2
        os.environ.pop("DEEPSEEK_API_KEY", None)
    configure_windowed_logging()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    settings = load_config()
    language.use(settings.language)
    pet = DesktopPet(settings)
    ai_client = AIClient(app, mock=bool(phase))
    pet.chat = ChatSession(pet, ai_client)
    settings_dialog = SettingsDialog(pet, ai_client)
    chat_window = ChatWindow(pet.chat)
    settings_dialog.ai.saved.connect(chat_window.settings_changed)
    menus = PetMenus(app, pet, settings_dialog, chat_window)

    # Explicit opt-in. Capture only our Qt widget, never the desktop.
    import os
    if os.getenv("DESKTOPPET_FRAME_DIAGNOSTICS") == "1":
        from PyQt6.QtGui import QAction
        capture = QAction("Qt PNG", pet)
        def capture_frame():
            import tempfile
            try:
                with tempfile.NamedTemporaryFile(dir=CONFIG_PATH.parent, prefix="qt-frame-",
                                                 suffix=".png", delete=False) as out:
                    path = out.name
                if not pet.grab().save(path):
                    logger.warning("Qt PNG export failed")
            except OSError:
                logger.warning("Qt PNG export unavailable")
        capture.triggered.connect(capture_frame)
        pet.context_menu.addAction(capture)

    tray = QSystemTrayIcon(app)

    def refresh_tray_icon():
        icon = create_tray_icon(pet.catalog.role_directories(pet.current_character), pet._sprite)
        tray.setIcon(icon)
        chat_window.set_identity(icon)

    refresh_tray_icon()
    pet.character_changed.connect(refresh_tray_icon)
    pet.skin_changed.connect(refresh_tray_icon)
    language.changed.connect(lambda: tray.setToolTip(tr("桌面宠物")))
    tray.setToolTip(tr("桌面宠物"))
    if sys.platform == "darwin":
        from desktop_pet.platforms.macos.macos_ui import install
        install(app, pet, menus)
    tray.setContextMenu(menus.tray)
    app.aboutToQuit.connect(lambda: pet._sound_effects.shutdown())
    app.aboutToQuit.connect(pet.save_state)
    app.aboutToQuit.connect(tray.hide)

    def refresh_fullscreen():
        pet.set_fullscreen_active(is_foreground_fullscreen())

    fullscreen_timer = QTimer(app)
    fullscreen_timer.setInterval(400)
    fullscreen_timer.timeout.connect(refresh_fullscreen)

    tray.show()
    if pet._sprite is None:
        message = "找不到可用的角色主图。请检查 assets/hatsune/skins/default/character.png 是否存在、可解码且包含可见像素。"
        logger.error(message)
        asset_warning = QMessageBox(QMessageBox.Icon.Warning, tr("桌宠素材加载失败"), tr(message))
        asset_warning.show()
    if phase:
        from desktop_pet.diagnostics import run
        pet.show()
        QTimer.singleShot(0, lambda: run(app, pet, chat_window, settings_dialog, tray, phase))
    elif sys.platform == "win32":
        refresh_fullscreen()
        fullscreen_timer.start()
    else:
        pet.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
