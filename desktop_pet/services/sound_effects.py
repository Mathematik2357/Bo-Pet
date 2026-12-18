import re
import sys
import wave
from array import array
from hashlib import sha256
from math import copysign, tanh
from pathlib import Path
from random import choice
from tempfile import TemporaryDirectory

from PyQt6.QtCore import QObject, QProcess, QTimer


_PCM_SCALE = 32768
_LIMITER_KNEE = 0.85
_LIMITER_MARGIN = 0.98 - _LIMITER_KNEE


def _wave_identity(path):
    """Validate PCM data and recognize duplicate sounds even with different WAV metadata."""
    try:
        with wave.open(str(path), "rb") as stream:
            params = stream.getparams()
            if (
                params.sampwidth != 2 or params.comptype != "NONE"
                or not params.nframes or not params.framerate
            ):
                return None
            digest = sha256()
            remaining = params.nframes
            block_size = max(1, 8192 // (params.nchannels * params.sampwidth))
            while remaining:
                frames = min(remaining, block_size)
                data = stream.readframes(frames)
                if len(data) != frames * params.nchannels * params.sampwidth:
                    return None
                digest.update(data)
                remaining -= frames
            return params.framerate, params.nchannels, digest.digest()
    except (OSError, EOFError, ValueError, wave.Error):
        return None


def _write_scaled_wave(source, output, volume):
    with wave.open(str(source), "rb") as wav:
        if wav.getsampwidth() != 2 or wav.getcomptype() != "NONE":
            raise wave.Error("Expected 16-bit PCM")
        params = wav.getparams()
        samples = array("h", wav.readframes(params.nframes))

    needs_byteswap = sys.byteorder == "big"
    if needs_byteswap:
        samples.byteswap()

    gain = volume / 100.0
    if volume < 100:
        gain **= 1.6
    for index, sample in enumerate(samples):
        scaled = sample * gain
        magnitude = abs(scaled) / _PCM_SCALE
        if volume > 100 and magnitude > _LIMITER_KNEE:
            limited = _LIMITER_KNEE + _LIMITER_MARGIN * tanh(
                (magnitude - _LIMITER_KNEE) / _LIMITER_MARGIN
            )
            scaled = copysign(limited * _PCM_SCALE, scaled)
        samples[index] = max(-32768, min(32767, round(scaled)))

    if needs_byteswap:
        samples.byteswap()
    with wave.open(str(output), "wb") as wav:
        wav.setparams(params)
        wav.writeframes(samples.tobytes())


class SoundEffects(QObject):
    """Play short WAV effects and keep scaled variants in an instance-local cache."""

    def __init__(
        self, character_directory=None, *, character_directories=None, enabled=True, volume=100, parent=None
    ):
        super().__init__(parent)
        if character_directories is None:
            character_directories = (character_directory,) if character_directory is not None else ()
        self._character_directories = tuple(character_directories)
        self._wave_ids = {}
        self._last_sound = {}
        self._enabled = enabled
        self._volume = volume
        self._preview_muted = False
        self._process = None
        self._pending_path = None
        self._mac_stop_requested = False
        self._cache_directory = None
        self._scaled_paths = {}
        self._closed = False

    def set_enabled(self, enabled):
        self._enabled = enabled
        if not enabled:
            self.stop()

    def set_volume(self, volume):
        self._volume = volume
        if not volume:
            self.stop()

    @property
    def preview_muted(self):
        return self._preview_muted

    def set_preview_muted(self, muted):
        if muted != self._preview_muted:
            self._preview_muted = muted
            if muted:
                self.stop()

    def _sounds_in(self, directory, name):
        try:
            role = Path(directory)
            folder = role / "sounds"
            if role.is_symlink() or role.is_junction() or folder.is_symlink() or folder.is_junction():
                return ()
            paths = sorted(folder.iterdir(), key=lambda path: (len(path.name), path.name))
        except (OSError, TypeError, ValueError):
            return ()

        sounds = {}
        for path in paths:
            if not re.fullmatch(rf"{name}(?:_[0-9]+)?\.wav", path.name, re.IGNORECASE):
                continue
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                source = path.resolve(strict=True)
                info = source.stat()
            except (OSError, RuntimeError, ValueError):
                continue
            fingerprint = (info.st_mtime_ns, info.st_size)
            cached = self._wave_ids.get(source)
            if cached is None or cached[0] != fingerprint:
                cached = (fingerprint, _wave_identity(source))
                self._wave_ids[source] = cached
            if cached[1] is not None:
                sounds.setdefault(cached[1], source)
        return tuple(sounds.values())

    def _choose_sound(self, name):
        for directory in self._character_directories:
            paths = self._sounds_in(directory, name)
            if not paths:
                continue
            previous = self._last_sound.get(name)
            if len(paths) <= 2:
                return paths[-1] if previous == paths[0] else paths[0]
            return choice([path for path in paths if path != previous])
        return None

    def play(self, name):
        if (
            self._closed or not self._enabled or not self._volume or self._preview_muted
            or name not in ("click", "drop")
            or sys.platform not in ("win32", "darwin")
        ):
            return

        try:
            source = self._choose_sound(name)
            if source is None:
                return
            path = source if self._volume == 100 else self._scaled_path(source)

            if sys.platform == "win32":
                import winsound

                winsound.PlaySound(
                    str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
                )
            else:
                self._play_mac(str(path))
            self._last_sound[name] = source
        except (ImportError, OSError, EOFError, RuntimeError, TypeError, ValueError, wave.Error):
            # Missing assets, malformed WAVs and unavailable players are optional.
            pass

    def _scaled_path(self, source):
        info = source.stat()
        key = (source, info.st_mtime_ns, info.st_size, self._volume)
        path = self._scaled_paths.get(key)
        if path is not None and path.is_file():
            return path

        if self._cache_directory is None:
            self._cache_directory = TemporaryDirectory(prefix="DesktopPet-audio-", ignore_cleanup_errors=True)
        if path is None:
            path = Path(self._cache_directory.name) / f"{len(self._scaled_paths)}.wav"
        _write_scaled_wave(source, path, self._volume)
        self._scaled_paths[key] = path
        return path

    def stop(self):
        try:
            if sys.platform == "win32":
                import winsound

                winsound.PlaySound(None, 0)
            elif sys.platform == "darwin":
                self._pending_path = None
                self._stop_mac_process()
        except (ImportError, OSError, RuntimeError, ValueError):
            pass

    def shutdown(self):
        if self._closed:
            return
        self._closed = True
        self.stop()
        try:
            if self._process is not None and self._process.state() != QProcess.ProcessState.NotRunning:
                # Reap a killed child before releasing the WAV files it may still hold.
                self._process.waitForFinished(1000)
        finally:
            if self._cache_directory is not None:
                try:
                    self._cache_directory.cleanup()
                except OSError:
                    pass
                self._cache_directory = None
            self._scaled_paths.clear()
            self._wave_ids.clear()
            self._last_sound.clear()

    def _play_mac(self, path):
        if self._process is None:
            self._process = QProcess(self)
            self._process.setStandardOutputFile(QProcess.nullDevice())
            self._process.setStandardErrorFile(QProcess.nullDevice())
            self._process.started.connect(self._mac_started)
            self._process.stateChanged.connect(self._mac_state_changed)

        self._pending_path = path
        if self._process.state() == QProcess.ProcessState.NotRunning:
            self._start_mac_pending()
        else:
            self._stop_mac_process()

    def _start_mac_pending(self):
        if self._pending_path is None or self._process.state() != QProcess.ProcessState.NotRunning:
            return

        path, self._pending_path = self._pending_path, None
        self._mac_stop_requested = False
        try:
            self._process.start("/usr/bin/afplay", [path])
        except (OSError, RuntimeError, TypeError, ValueError):
            pass

    def _stop_mac_process(self):
        if self._process is not None and self._process.state() != QProcess.ProcessState.NotRunning:
            self._mac_stop_requested = True
            self._process.kill()

    def _mac_started(self):
        # A mute or replacement can arrive while QProcess is still starting.
        if self._mac_stop_requested:
            self._stop_mac_process()

    def _mac_state_changed(self, state):
        if state == QProcess.ProcessState.NotRunning and self._pending_path is not None:
            # Wait until the previous QProcess state transition finishes before reusing it.
            QTimer.singleShot(0, self._start_mac_pending)
