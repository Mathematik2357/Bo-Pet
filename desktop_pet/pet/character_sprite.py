import logging
from math import pi, sin, tau

from PyQt6.QtCore import QRect, QRectF, Qt
from PyQt6.QtGui import QImage, QImageReader, QPainter

from desktop_pet.core.resource_paths import is_asset_key, is_regular_asset


logger = logging.getLogger(__name__)
_ALPHA_THRESHOLD = bytes([0] * 128 + [255] * 128)


def _read_png(path):
    if not is_regular_asset(path):
        raise ValueError("PNG 文件不存在或不可用")
    reader = QImageReader(str(path), b"png")
    reader.setAutoDetectImageFormat(False)
    image = reader.read()
    if image.isNull():
        raise ValueError(reader.errorString())
    return image


def _alpha_bounds(image):
    alpha = image.convertToFormat(QImage.Format.Format_Alpha8)
    stride = alpha.bytesPerLine()
    pixels = alpha.constBits().asstring(alpha.sizeInBytes())
    mask = pixels.translate(_ALPHA_THRESHOLD)
    bounds = _mask_bounds(mask, alpha.width(), alpha.height(), stride)
    if bounds.isEmpty():
        # Alpha8 rows can have padding bytes. Only logical pixels count as visible.
        mask = pixels.translate(bytes([0] + [255] * 255))
        bounds = _mask_bounds(mask, alpha.width(), alpha.height(), stride)
    if bounds.isEmpty():
        raise ValueError("PNG 没有可见的角色像素")
    return bounds


def _mask_bounds(mask, width, height, stride):
    left = width
    right = 0
    top = height
    bottom = 0
    for y in range(height):
        start = y * stride
        row = mask[start:start + width]
        first = row.find(b"\xff")
        if first >= 0:
            left = min(left, first)
            right = max(right, row.rfind(b"\xff") + 1)
            top = min(top, y)
            bottom = y + 1

    return QRect(left, top, right - left, bottom - top)


class SkinSprite:
    def __init__(self, path):
        self.directory = path.parent
        self.base = _read_png(path)
        self.base_bounds = _alpha_bounds(self.base)
        self._actions_dir = path.parent / "actions"
        self._frames = {}
        self._scaled_frames = {}

    def frame(self, action):
        if not is_asset_key(action):
            return self.base
        if action not in self._frames:
            path = self._actions_dir / f"{action}.png"
            image = self.frame("walk") if action == "walk_2" else self.base
            if action == "walk_2" and image is self.base:
                return self.base
            if (
                not self._actions_dir.is_symlink()
                and not self._actions_dir.is_junction()
                and is_regular_asset(path)
            ):
                try:
                    candidate = _read_png(path)
                    if not candidate.hasAlphaChannel() or not _alpha_bounds(candidate).isValid():
                        raise ValueError("动作图须含透明通道和可见像素")
                    image = candidate
                except (OSError, ValueError) as error:
                    logger.warning("无法加载素材 %s：%s", path, error)
            self._frames[action] = image
        return self._frames[action]

    @property
    def has_second_walk_frame(self):
        walk = self.frame("walk")
        return walk is not self.base and self.frame("walk_2") is not walk

    def scaled_frame(self, image, width, height, dpr, *, cache=True):
        # Keep the most recent display size for each decoded pose.
        source = image.cacheKey()
        size = (width, height, dpr)
        cached = self._scaled_frames.get(source) if cache else None
        if cached is not None and cached[0] == size:
            return cached[1]
        sampled = image.scaled(
            width, height, Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        if cache:
            self._scaled_frames[source] = (size, sampled)
        return sampled


def paint_sprite(painter, sprite, viewport, progress=0.0, *, action=None, mirrored=False, y_offset=0.0):
    # Only the main image sets the display scale and foot anchor.
    bounds = sprite.base_bounds
    scale = min(
        viewport.width() * 0.87 / bounds.width(),
        viewport.height() * 0.825 / bounds.height(),
    )
    bend = sin(tau * progress) * sin(pi * progress) ** 2 * (1 - progress)
    scale *= 1 - 0.15 * bend
    anchor_x = bounds.x() + bounds.width() / 2
    anchor_y = bounds.y() + bounds.height()
    footline = viewport.y() + viewport.height() * 0.925 + y_offset

    # Normalize the entire action canvas. Its individual alpha bounds never affect placement.
    image = sprite.frame(action)
    canvas_width = sprite.base.width()
    canvas_height = sprite.base.height()
    fit = min(canvas_width / image.width(), canvas_height / image.height())
    frame_width = image.width() * fit
    frame_height = image.height() * fit
    inset_x = (canvas_width - frame_width) / 2
    inset_y = canvas_height - frame_height
    target = QRectF(
        viewport.center().x() + (inset_x - anchor_x) * scale,
        footline + (inset_y - anchor_y) * scale,
        frame_width * scale,
        frame_height * scale,
    )

    # Downsample from the full PNG at the destination device pixel size.
    dpr = painter.device().devicePixelRatioF()
    sampled = sprite.scaled_frame(
        image, max(1, round(target.width() * dpr)),
        max(1, round(target.height() * dpr)), dpr,
        cache=progress == 0.0,
    )
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    if mirrored:
        painter.save()
        painter.translate(2 * viewport.center().x(), 0)
        painter.scale(-1, 1)
    painter.drawImage(target, sampled, QRectF(sampled.rect()))
    if mirrored:
        painter.restore()
