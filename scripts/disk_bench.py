"""Honest disk speed test: unbuffered sequential + random IO via ctypes.

Bypasses the OS page cache so numbers reflect the actual NVMe media:
  - sequential write: FILE_FLAG_WRITE_THROUGH
  - sequential read:  FILE_FLAG_NO_BUFFERING
  - 4K random read:   FILE_FLAG_NO_BUFFERING, random 4K-aligned offsets
Test files are created, measured, and deleted again.
"""

from __future__ import annotations

import ctypes
import os
import random
import time
from ctypes import byref, c_uint32

k32 = ctypes.WinDLL("kernel32", use_last_error=True)

# 64-bit safe signatures (default ctypes would truncate pointers to 32-bit ints)
k32.CreateFileW.argtypes = [
    ctypes.c_wchar_p,
    ctypes.c_uint32,
    ctypes.c_uint32,
    ctypes.c_void_p,
    ctypes.c_uint32,
    ctypes.c_uint32,
    ctypes.c_void_p,
]
k32.CreateFileW.restype = ctypes.c_void_p
k32.WriteFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(c_uint32), ctypes.c_void_p]
k32.ReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(c_uint32), ctypes.c_void_p]
k32.SetFilePointerEx.argtypes = [ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_uint32]
k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
k32.VirtualAlloc.restype = ctypes.c_void_p
k32.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32]
k32.CloseHandle.argtypes = [ctypes.c_void_p]
k32.FlushFileBuffers.argtypes = [ctypes.c_void_p]

INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
OPEN_EXISTING = 3
CREATE_ALWAYS = 2
FILE_ATTRIBUTE_NORMAL = 0x80
FILE_FLAG_WRITE_THROUGH = 0x80000000
FILE_FLAG_NO_BUFFERING = 0x20000000
MEM_COMMIT_RESERVE = 0x3000
PAGE_READWRITE = 0x04

CHUNK = 8 * 1024 * 1024  # 8 MiB, sector-aligned
SIZE = 1024 * 1024 * 1024  # 1 GiB test file
RAND_ITERS = 2000  # 4K random reads


def create_file(path: str, write: bool, flags: int) -> int:
    h = k32.CreateFileW(
        path,
        GENERIC_WRITE if write else GENERIC_READ,
        FILE_SHARE_READ,
        None,
        CREATE_ALWAYS if write else OPEN_EXISTING,
        flags | FILE_ATTRIBUTE_NORMAL,
        None,
    )
    if h == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    return h


def alloc_aligned(size: int) -> int:
    buf = k32.VirtualAlloc(None, size, MEM_COMMIT_RESERVE, PAGE_READWRITE)
    if not buf:
        raise ctypes.WinError(ctypes.get_last_error())
    return buf


def write_file(h: int, buf: int, size: int) -> float:
    done = 0
    t0 = time.perf_counter()
    written = c_uint32(0)
    while done < size:
        n = min(CHUNK, size - done)
        ok = k32.WriteFile(h, buf, n, byref(written), None)
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())
        done += n
    k32.FlushFileBuffers(h)
    return time.perf_counter() - t0


def read_file(h: int, buf: int, size: int) -> float:
    done = 0
    t0 = time.perf_counter()
    got = c_uint32(0)
    while done < size:
        n = min(CHUNK, size - done)
        ok = k32.ReadFile(h, buf, n, byref(got), None)
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())
        done += n
    return time.perf_counter() - t0


def random_read(h: int, buf: int, size: int, iters: int) -> tuple[float, int]:
    got = c_uint32(0)
    t0 = time.perf_counter()
    for _ in range(iters):
        off = random.randrange(0, size - 4096) & ~4095
        k32.SetFilePointerEx(h, off, None, 0)
        ok = k32.ReadFile(h, buf, 4096, byref(got), None)
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())
    return time.perf_counter() - t0, iters


def bench_drive(letter: str, path: str) -> dict:
    # fill buffer with random data (no compression artifacts)
    buf = alloc_aligned(CHUNK)
    data = os.urandom(CHUNK)
    ctypes.memmove(buf, data, CHUNK)

    # sequential write (write-through)
    h = create_file(path, True, FILE_FLAG_WRITE_THROUGH)
    try:
        w_secs = write_file(h, buf, SIZE)
    finally:
        k32.CloseHandle(h)

    # sequential read (no buffering)
    h = create_file(path, False, FILE_FLAG_NO_BUFFERING)
    try:
        r_secs = read_file(h, buf, SIZE)
        # 4K random read (no buffering)
        small = alloc_aligned(4096)
        rr_secs, iters = random_read(h, small, SIZE, RAND_ITERS)
    finally:
        k32.CloseHandle(h)

    k32.VirtualFree(buf, 0, 0x8000)  # MEM_RELEASE
    os.remove(path)
    return {
        "drive": letter,
        "seq_write_mibs": round(SIZE / w_secs / 1024 / 1024, 1),
        "seq_read_mibs": round(SIZE / r_secs / 1024 / 1024, 1),
        "rand4k_read_mibs": round(iters * 4096 / rr_secs / 1024 / 1024, 1),
        "rand4k_read_iops": round(iters / rr_secs),
    }


if __name__ == "__main__":
    import sys

    # Usage: python disk_bench.py [C: F:] — defaults to C: and F:.
    # Creates a 1 GiB test file on each drive, measures it, deletes it again.
    drives = sys.argv[1:] or ["C:", "F:"]
    results = []
    for d in drives:
        if not os.path.exists(d + os.sep):
            print(f"{d} not present — skipping")
            continue
        results.append(bench_drive(d, f"{d}\\disktest.bin"))
    for r in results:
        print(
            f"{r['drive']}  seq write {r['seq_write_mibs']:>7} MiB/s | "
            f"seq read {r['seq_read_mibs']:>7} MiB/s | "
            f"4K rand read {r['rand4k_read_mibs']:>6} MiB/s ({r['rand4k_read_iops']:,} IOPS)"
        )
