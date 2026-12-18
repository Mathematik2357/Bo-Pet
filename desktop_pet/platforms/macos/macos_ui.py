"""Cocoa integration installed before showing the first window."""
import ctypes as ct
import logging
import sys
from functools import lru_cache
from time import time

from PyQt6.QtCore import QEvent, QObject, Qt, QTimer
from PyQt6.QtWidgets import QMenuBar


@lru_cache(maxsize=1)
def _space_bridge():
    # Cocoa's WId is an NSView. Never retain native handles across Qt events.
    objc = ct.CDLL("/usr/lib/libobjc.A.dylib")
    ptr = ct.c_void_p
    selector = objc.sel_registerName
    selector.argtypes, selector.restype = [ct.c_char_p], ptr
    get_class = objc.objc_getClass
    get_class.argtypes, get_class.restype = [ct.c_char_p], ptr

    def message(result, *args):
        return ct.CFUNCTYPE(result, ptr, ptr, *args)(("objc_msgSend", objc))

    is_kind = message(ct.c_bool, ptr)
    window = message(ptr)
    behavior = message(ct.c_ulong)
    apply = message(None, ct.c_ulong)

    has_shadow = message(ct.c_bool)
    set_shadow = message(None, ct.c_bool)
    invalidate = message(None)

    def join(view, *, shadowless=False, inspect_only=False):
        if not view or not is_kind(view, selector(b"isKindOfClass:"), get_class(b"NSView")):
            raise ValueError
        native = window(view, selector(b"window"))
        if not native:
            return
        flags = behavior(native, selector(b"collectionBehavior"))
        if inspect_only:
            return flags, has_shadow(native, selector(b"hasShadow"))
        updated = space_flags(flags)
        if updated != flags:
            apply(native, selector(b"setCollectionBehavior:"), updated)
        if shadowless:
            suppress_shadow(lambda: has_shadow(native, selector(b"hasShadow")),
                            lambda value: set_shadow(native, selector(b"setHasShadow:"), value),
                            lambda: invalidate(native, selector(b"invalidateShadow")))
        return behavior(native, selector(b"collectionBehavior"))
    return join


def suppress_shadow(read, write, invalidate):
    if read():
        write(False)
        invalidate()
    if read():
        raise RuntimeError("hasShadow still enabled")


def space_flags(flags):
    # NSWindowCollectionBehaviorCanJoinAllSpaces / MoveToActiveSpace
    return (flags & ~(1 << 1)) | 1


class SpaceWatcher(QObject):
    def __init__(self, app, pet):
        super().__init__(pet)
        self.windows = (pet, pet._bubble, pet._pomodoro._countdown)
        self.timer = QTimer(self, singleShot=True, interval=0)
        self.timer.timeout.connect(self.sync)
        self.warned = False
        for widget in self.windows:
            widget.installEventFilter(self)
        app.applicationStateChanged.connect(self.schedule)
        # A suspended event loop misses timer ticks. Recheck only after a gap.
        self.last_tick = time()
        self.clock = QTimer(self, interval=2000)
        self.clock.timeout.connect(self.check_resume)
        self.clock.start()
        self.schedule()

    def check_resume(self):
        now = time()
        if now - self.last_tick > 4:
            self.schedule()
        self.last_tick = now

    def schedule(self, *_):
        self.timer.start()

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.WinIdChange, QEvent.Type.Show, QEvent.Type.PlatformSurface,
                            QEvent.Type.DevicePixelRatioChange, QEvent.Type.WindowStateChange):
            self.schedule()
            if event.type() == QEvent.Type.DevicePixelRatioChange:
                obj.update()
        return False

    def sync(self):
        for widget in self.windows:
            if not widget.isVisible():
                continue
            try:
                _space_bridge()(int(widget.winId()), shadowless=widget is self.windows[0])
            except Exception as exc:
                if not self.warned:
                    logging.getLogger(__name__).warning("Spaces unavailable (%s)", type(exc).__name__)
                    self.warned = True


class DisplayWatcher(QObject):
    def __init__(self, app, pet):
        super().__init__(pet)
        self.pet = pet
        self.area = pet._work_area()
        self.timer = QTimer(self, singleShot=True, interval=120)
        self.timer.timeout.connect(self.reflow)
        for screen in app.screens():
            self.watch(screen)
        app.screenAdded.connect(self.watch)
        app.screenRemoved.connect(self.schedule)
        pet.installEventFilter(self)
        pet.winId()
        pet.windowHandle().screenChanged.connect(self.schedule)

    def watch(self, screen):
        screen.availableGeometryChanged.connect(self.schedule)
        screen.geometryChanged.connect(self.schedule)
        screen.logicalDotsPerInchChanged.connect(self.schedule)
        self.schedule()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.DevicePixelRatioChange:
            self.schedule()
            if event.type() == QEvent.Type.DevicePixelRatioChange:
                obj.update()
        return False

    def schedule(self, *_):
        self.timer.start()

    def reflow(self):
        p = self.pet
        if hasattr(p, 'spaces'):
            p.spaces.schedule()
        if p._press_position is not None or p._jump_origin is not None:
            self.schedule()
            return
        if p._sprite:
            p._sprite._scaled_frames.clear()
        p.update()
        area = p._work_area()
        if area != self.area or not area.contains(p.geometry()):
            grounded = not p.free_walk() and (
                p.y() == p._floor_y(self.area) or p.state.name == "WALKING"
            )
            falling = p.state.name == "FALLING"
            if falling:
                p._stop_fall()
            self.area = p._move_within_screen(p.pos(), area.center())
            if grounded:
                p.move(p.x(), p._floor_y(self.area))
            elif falling and p.gravity_enabled:
                p._fall_to_bottom(self.area)
            p._walk_x = float(p.x())
            p._sync_behavior_timers()
        p._bubble.follow_pet()
        p._pomodoro.follow_pet()


def install(app, pet, menus):
    # Tool panels normally disappear when Cocoa deactivates the application.
    for widget in app.topLevelWidgets():
        if widget.windowType() == Qt.WindowType.Tool and widget.testAttribute(
                Qt.WidgetAttribute.WA_ShowWithoutActivating):
            widget.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
    pet.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus)
    app.setApplicationName("DesktopPet")
    app.desktop_menu = QMenuBar()
    menus.build(app.desktop_menu.addMenu("桌宠"), application=True)
    if sys.platform == "darwin" and app.platformName() == "cocoa":
        pet.spaces = SpaceWatcher(app, pet)
    pet.display_watcher = DisplayWatcher(app, pet)
    def stop_timers():
        for owner in (pet, menus.settings, menus.chat, menus.duration):
            for timer in owner.findChildren(QTimer):
                timer.stop()

    app.aboutToQuit.connect(stop_timers)
