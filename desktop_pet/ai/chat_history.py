"""Role-local transcripts. Disk is authoritative, including across processes."""
import json
import os
import re
import stat
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from PyQt6.QtCore import QLockFile

from desktop_pet.core.config import HISTORY_DIR

MAX_MESSAGES = 500
CLEAR_CONFIRMATION = "清空当前角色所有服装共用的聊天记录及损坏备份，并取消当前请求？其他角色不受影响。此操作无法撤销。"


class HistoryError(Exception):
    pass


def _stem(role):
    if (not isinstance(role, str) or not re.fullmatch(r"[\w-]{1,80}", role)
            or re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", role, re.I)):
        raise HistoryError("角色标识无效。")
    # Avoid case aliases on Windows even for custom mixed-case role names.
    if role.isascii() and role == role.lower():
        return role
    return "~" + sha256(role.encode()).hexdigest()


def _safe(path, directory=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if (getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
            or not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode))
            or (not directory and info.st_nlink != 1)):
        raise HistoryError("历史路径不安全。")


def _write(path, data):
    _safe(path)
    temp = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False, mode="wb") as stream:
            temp = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def _message(item, role):
    if not isinstance(item, dict) or item.get("role") != role:
        return None
    text, stamp = item.get("content"), item.get("timestamp")
    if not isinstance(text, str) or not text.strip() or not isinstance(stamp, str):
        return None
    try:
        if datetime.fromisoformat(stamp).tzinfo is None:
            return None
        text.encode()
    except ValueError:
        return None
    result = dict(role=role, content=text, timestamp=stamp)
    pid, source = item.get("provider_id"), item.get("source_id")
    if isinstance(pid, str) and isinstance(source, str) and re.fullmatch("[0-9a-f]{64}", source):
        result.update(provider_id=pid, source_id=source)
    return result


class History:
    def __init__(self, directory=HISTORY_DIR):
        self.root = Path(directory).absolute()

    @contextmanager
    def _locked(self, role):
        stem = _stem(role)
        try:
            self.root.parent.mkdir(parents=True, exist_ok=True)
            _safe(self.root.parent, directory=True)
            self.root.mkdir(exist_ok=True)
            _safe(self.root, directory=True)
            path = self.root / (stem + ".json")
            lock_path = path.with_suffix(".lock")
            _safe(lock_path)
            lock = QLockFile(str(lock_path))
            lock.setStaleLockTime(0)
            if not lock.tryLock(0):
                raise HistoryError("其他实例正在更新记忆，请稍后重试。")
            try:
                _safe(path)
                yield path
            finally:
                lock.unlock()
        except (OSError, ValueError, RuntimeError):
            raise HistoryError("无法读写聊天记录，请检查用户目录。") from None

    def _save(self, path, messages, epoch):
        document = dict(version=1, epoch=epoch, messages=messages[-MAX_MESSAGES:])
        _write(path, json.dumps(document, ensure_ascii=False, indent=2).encode())

    def _load(self, path):
        if not path.exists():
            return [], ""
        raw = path.read_bytes()
        try:
            doc = json.loads(raw)
        except (ValueError, RecursionError):
            doc = None
        if isinstance(doc, dict) and type(doc.get("version")) is int and doc["version"] > 1:
            raise HistoryError("历史版本过新，未修改文件。")
        items = doc.get("messages") if isinstance(doc, dict) else doc
        epoch = doc.get("epoch", "") if isinstance(doc, dict) else ""
        if not isinstance(epoch, str) or not re.fullmatch(r"(?:[0-9a-f]{32})?", epoch):
            epoch = ""
        valid = []
        if isinstance(items, list):
            for first, second in zip(items, items[1:]):
                user = _message(first, "user")
                reply = _message(second, "assistant")
                if user and reply:
                    valid.extend((user, reply))
        if len(valid) > MAX_MESSAGES or doc != dict(version=1, epoch=epoch, messages=valid):
            _write(path.with_suffix(".corrupt-" + uuid4().hex + ".bak"), raw)
            self._save(path, valid, epoch)
        return valid[-MAX_MESSAGES:], epoch

    def snapshot(self, role):
        with self._locked(role) as path:
            return self._load(path)

    def append(self, role, question, answer, epoch, identity=(None, None)):
        with self._locked(role) as path:
            messages, current = self._load(path)
            if epoch != current:
                raise HistoryError("记忆已清空。")
            for kind, text in (("user", question), ("assistant", answer)):
                item = _message(dict(role=kind, content=text, provider_id=identity[0], source_id=identity[1],
                                     timestamp=datetime.now().astimezone().isoformat()), kind)
                if not item:
                    raise HistoryError("无效对话，未保存。")
                messages.append(item)
            self._save(path, messages, current)

    def clear(self, role):
        with self._locked(role) as path:
            for backup in self.root.iterdir():
                if re.fullmatch(re.escape(path.stem) + r"\.corrupt-[0-9a-f]{32}\.bak", backup.name):
                    _safe(backup)
                    backup.unlink()
            # A tombstone invalidates replies still in flight in other instances.
            self._save(path, [], uuid4().hex)
