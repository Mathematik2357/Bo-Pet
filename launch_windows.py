"""Windows shell interfaces. Only fixed app identities, never command strings."""
import ctypes as c
from contextlib import contextmanager
from uuid import UUID

P = c.c_void_p
W = c.c_wchar_p
D = c.c_uint32
CODEX = "OpenAI.Codex_2p2nqsd0c76g0!App"


def guid(value):
    return (c.c_ubyte * 16).from_buffer_copy(UUID(value).bytes_le)


def call(obj, index, types=(), *args):
    slot = c.cast(obj, c.POINTER(c.POINTER(P)))[0][index]
    hr = c.WINFUNCTYPE(c.c_int32, P, *types)(slot)(obj, *args)
    if hr < 0:
        raise OSError("Shell operation failed")


@contextmanager
def instance(clsid, iid):
    ole = c.WinDLL("ole32")
    init = ole.CoInitializeEx
    init.argtypes, init.restype = [P, D], c.c_int32
    done = ole.CoUninitialize
    done.argtypes, done.restype = [], None
    hr = init(None, 2)
    if hr < 0 and hr != -2147417850:  # RPC_E_CHANGED_MODE means COM already initialized.
        raise OSError
    obj = P()
    try:
        create = ole.CoCreateInstance
        create.argtypes = [P, P, D, P, c.POINTER(P)]
        create.restype = c.HRESULT
        create(guid(clsid), None, 1, guid(iid), c.byref(obj))
        yield obj
    finally:
        if obj:
            call(obj, 2)
        if hr >= 0:
            done()


def read_link(path):
    with instance("00021401-0000-0000-c000-000000000046",
                  "000214f9-0000-0000-c000-000000000046") as link:
        persist = P()
        call(link, 0, (P, P), guid("0000010b-0000-0000-c000-000000000046"), c.byref(persist))
        try:
            call(persist, 5, (W, D), str(path), 0)
        finally:
            call(persist, 2)
        # IPersistFile.Load only. Never resolve, invoke or update the .lnk.
        buf = c.create_unicode_buffer(32768)
        call(link, 3, (W, c.c_int, P, D), buf, len(buf), None, 4)
        target = buf.value
        buf.value = ""
        call(link, 10, (W, c.c_int), buf, len(buf))
        args = buf.value
        buf.value = ""
        call(link, 8, (W, c.c_int), buf, len(buf))
        return target, args, buf.value


def installed():
    family = CODEX.split("!")[0]
    count, size = D(), D()
    get = c.WinDLL("kernel32").GetPackagesByPackageFamily
    get.argtypes = [W, c.POINTER(D), P, c.POINTER(D), W]
    get.restype = c.c_int32
    return get(family, c.byref(count), None, c.byref(size), None) == 122 and count.value > 0


def activate_codex():
    with instance("45BA127D-10A8-46EA-8AB7-56EA9078943C",
                  "2e941141-7f97-4756-ba1d-9decde894a3d") as manager:
        pid = D()
        call(manager, 3, (W, W, D, P), CODEX, None, 0, c.byref(pid))
    return True
