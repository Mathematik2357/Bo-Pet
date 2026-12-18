"""Generic passwords via Security.framework. No subprocess or plaintext files."""
import ctypes as ct
import os
import sys
from contextlib import ExitStack
from functools import lru_cache

SERVICE = "io.desktoppet.DesktopPet.ai"
P = ct.c_void_p


@lru_cache(maxsize=1)
def _frameworks():
    cf = ct.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    sec = ct.CDLL("/System/Library/Frameworks/Security.framework/Security")
    for lib, name, result, args in (
        (cf, "CFDictionaryCreateMutable", P, [P, ct.c_long, P, P]),
        (cf, "CFDictionarySetValue", None, [P, P, P]),
        (cf, "CFStringCreateWithCString", P, [P, ct.c_char_p, ct.c_uint32]),
        (cf, "CFDataCreate", P, [P, ct.c_char_p, ct.c_long]),
        (cf, "CFDataGetLength", ct.c_long, [P]),
        (cf, "CFDataGetBytePtr", P, [P]),
        (cf, "CFRelease", None, [P]),
        (sec, "SecItemAdd", ct.c_int32, [P, ct.POINTER(P)]),
        (sec, "SecItemCopyMatching", ct.c_int32, [P, ct.POINTER(P)]),
        (sec, "SecItemDelete", ct.c_int32, [P]),
    ):
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = result, args
    return cf, sec


def item(operation, account, secret=None):
    if sys.platform != "darwin" or os.environ.get("DESKTOPPET_DATA_DIR"):
        raise OSError("Native credentials disabled for this profile")
    cf, sec = _frameworks()
    with ExitStack() as stack:
        def own(ptr):
            if not ptr:
                raise OSError
            stack.callback(cf.CFRelease, ptr)
            return ptr

        def string(value):
            return own(cf.CFStringCreateWithCString(None, value.encode(), 0x08000100))

        # Non-retaining dictionary. All keys are framework constants and all
        # created values outlive the query, including on denial/cancellation.
        query = own(cf.CFDictionaryCreateMutable(None, 0, None, None))

        def put(name, value):
            cf.CFDictionarySetValue(query, P.in_dll(sec, name), value)

        put("kSecClass", P.in_dll(sec, "kSecClassGenericPassword"))
        put("kSecAttrService", string(SERVICE))
        put("kSecAttrAccount", string(account))
        if operation == "add":
            raw = secret.encode()
            put("kSecValueData", own(cf.CFDataCreate(None, raw, len(raw))))
            status = sec.SecItemAdd(query, None)
        elif operation == "delete":
            status = sec.SecItemDelete(query)
            if status == -25300:  # errSecItemNotFound
                return
        elif operation == "read":
            put("kSecReturnData", P.in_dll(cf, "kCFBooleanTrue"))
            result = P()
            status = sec.SecItemCopyMatching(query, ct.byref(result))
            if status == 0:
                data = own(result.value)
                return ct.string_at(cf.CFDataGetBytePtr(data), cf.CFDataGetLength(data)).decode()
        else:
            raise ValueError
        if status:
            raise OSError("Keychain operation failed")
