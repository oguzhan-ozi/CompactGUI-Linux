"""Unprivileged btrfs primitives: detect, map, (re)compress and uncompress files."""
import ctypes
import ctypes.util
import errno
import fcntl
import os
import re
import signal
import struct
import threading
from dataclasses import dataclass

CHUNK = 128 * 1024  # btrfs compresses data in independent 128 KiB units
SECTOR = 4096

_FS_INFO = 0x8400941F
_SYNC = 0x9408
_DEFRAG_RANGE = 0x40309410
_DEDUPE_RANGE = 0xC0189436
_FIEMAP = 0xC020660B
_GETFLAGS = 0x80086601
_SETFLAGS = 0x40086602
_FL_NOCOMPRESS = 0x400
_FL_NOCOW = 0x800000

_FIEMAP_SYNC = 0x1  # flush the file first, or freshly written data would look uncompressed
_EXTENT_LAST = 0x1
_EXTENT_ENCODED = 0x8
_EXTENT_INLINE = 0x200
_EXTENT_SHARED = 0x2000

_COMPRESS, _START_IO, _LEVEL, _NOCOMPRESS = 1, 2, 4, 8
TYPES = {"zlib": 1, "lzo": 2, "zstd": 3}


def fsid(path):
    """Filesystem id if `path` is on btrfs, else None."""
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
    try:
        buf = bytearray(1024)
        fcntl.ioctl(fd, _FS_INFO, buf)
        return bytes(buf[16:32]).hex()
    except OSError:
        return None
    finally:
        os.close(fd)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
    try:
        fcntl.ioctl(fd, _SYNC)
    finally:
        os.close(fd)


def inode_flags(fd):
    buf = bytearray(8)
    fcntl.ioctl(fd, _GETFLAGS, buf)
    return struct.unpack_from("=I", buf)[0]


def is_nocow(fd):
    return bool(inode_flags(fd) & _FL_NOCOW)


def extents(fd, start=0, end=2**64 - 1):
    """(compressed bytes, shared bytes, shared places) of a file or a part of it.

    Bytes are in uncompressed terms; places are (position on disk, length) of the shared extents.
    """
    encoded = shared = 0
    places = []
    count = 512
    while True:
        buf = bytearray(struct.pack("=QQIIII", start, end - start, _FIEMAP_SYNC, 0, count, 0) + bytes(56 * count))
        fcntl.ioctl(fd, _FIEMAP, buf)
        mapped = struct.unpack_from("=I", buf, 20)[0]
        if not mapped:
            break
        for logical, physical, length, flags in struct.iter_unpack("=QQQ16xI12x", memoryview(buf)[32:32 + 56 * mapped]):
            inside = min(logical + length, end) - max(logical, start)  # extents may reach beyond the part
            if flags & _EXTENT_ENCODED and not flags & _EXTENT_INLINE:
                encoded += inside
            if flags & _EXTENT_SHARED:
                shared += inside
                places.append((physical, length))
        if flags & _EXTENT_LAST:
            break
        start = logical + length
        if start >= end:
            break
    return encoded, shared, places


def _defrag(fd, start, length, flags, compress):
    # extent_thresh = max: consider every extent, however large
    fcntl.ioctl(fd, _DEFRAG_RANGE,
                struct.pack("=QQQII4I", start, length, flags | _START_IO, 0xFFFFFFFF, compress, 0, 0, 0, 0))


def compress_range(fd, start, length, kind, level=None):
    flags, value = _COMPRESS, TYPES[kind]
    if level is not None:
        flags |= _LEVEL
        value |= (level & 0xFF) << 8
    _defrag(fd, start, length, flags, value)


def uncompress_range(fd, start, length):
    _defrag(fd, start, length, _NOCOMPRESS, 0)


def rewrite_uncompressed(path, step):
    """Uncompress on kernels without the NOCOMPRESS defrag flag by rewriting the same bytes.

    A write lease guarantees nobody else has the file open, so no concurrent write can be lost.
    `step(bytes_done)` is called between blocks and returns False to stop early.
    """
    fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        # The default lease-break signal, SIGIO, would kill the process; SIGURG is ignored by default.
        fcntl.fcntl(fd, fcntl.F_SETSIG, signal.SIGURG)
        fcntl.fcntl(fd, fcntl.F_SETLEASE, fcntl.F_WRLCK)
        st = os.fstat(fd)
        flags = inode_flags(fd)
        fcntl.ioctl(fd, _SETFLAGS, struct.pack("=q", flags | _FL_NOCOMPRESS))
        try:
            offset = 0
            while data := os.pread(fd, 4 << 20, offset):
                written = 0
                while written < len(data):
                    written += os.pwrite(fd, memoryview(data)[written:], offset + written)
                offset += len(data)
                if fcntl.fcntl(fd, fcntl.F_GETLEASE) != fcntl.F_WRLCK:
                    raise OSError(errno.EBUSY, os.strerror(errno.EBUSY), path)
                if not step(len(data)):
                    break
            os.fdatasync(fd)  # write back while the flag still forbids compression
        finally:
            fcntl.ioctl(fd, _SETFLAGS, struct.pack("=q", flags & ~_FL_NOCOMPRESS))
            os.utime(fd, ns=(st.st_atime_ns, st.st_mtime_ns))
    finally:
        os.close(fd)


def dedupe(source, target, length, step, source_start=0, target_start=0):
    """Let two open files, or parts of them, share their storage. The kernel locks and compares them byte by byte itself.

    Returns False if they differ or `step()` asks to stop.
    """
    offset = 0
    while offset < length:
        count = min(16 << 20, length - offset)
        buf = bytearray(struct.pack("=QQHHIqQQiI", source_start + offset, count, 1, 0, 0,
                                    target, target_start + offset, 0, 0, 0))
        fcntl.ioctl(source, _DEDUPE_RANGE, buf)
        done, status = struct.unpack_from("=Qi", buf, 40)
        if status < 0:
            raise OSError(-status, os.strerror(-status))
        if status or not done or not step():
            return False
        offset += done
    return True


def set_property(path, kind):
    """Make the kernel compress data written here from now on (kind=None removes the property)."""
    try:
        if kind:
            os.setxattr(path, "btrfs.compression", kind.encode(), follow_symlinks=False)
        elif "btrfs.compression" in os.listxattr(path, follow_symlinks=False):
            os.removexattr(path, "btrfs.compression", follow_symlinks=False)
    except OSError:
        pass  # best effort: an extra on top of the compression itself


@dataclass(frozen=True)
class Caps:
    levels: bool       # defrag accepts a compression level (Linux 6.15+)
    nocompress: bool   # defrag can uncompress


def probe(folder):
    """Find out what this kernel really does, using an anonymous file that never becomes visible."""
    fd = os.open(folder, os.O_TMPFILE | os.O_RDWR | os.O_CLOEXEC, 0o600)
    try:
        fcntl.ioctl(fd, _SETFLAGS, struct.pack("=q", inode_flags(fd) & ~_FL_NOCOW))
        os.write(fd, b"compactgui" * 26215)
        os.fsync(fd)
        try:
            compress_range(fd, 0, 2**64 - 1, "zstd", 3)
            levels = True
        except OSError:
            levels = False
            compress_range(fd, 0, 2**64 - 1, "zstd")
        os.fsync(fd)
        try:
            uncompress_range(fd, 0, 2**64 - 1)
            os.fsync(fd)
            nocompress = extents(fd)[0] == 0
        except OSError:
            nocompress = False
        return Caps(levels, nocompress)
    finally:
        os.close(fd)


def mount_of(path):
    """(mount point, options, source) of the filesystem holding `path`."""
    path = os.path.realpath(path)
    best = ("/", "", "")
    with open("/proc/self/mountinfo", encoding="utf-8", errors="surrogateescape") as f:
        for line in f:
            left, _, right = line.partition(" - ")
            point = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), left.split()[4])
            if path == point or path.startswith(point.rstrip("/") + "/"):
                if len(point) >= len(best[0]):
                    fields = right.split()
                    best = (point, left.split()[5] + "," + fields[2], fields[1])
    return best


def mount_compression(path):
    """Mode the mount options apply to newly written files, e.g. 'zstd:3', or None."""
    m = re.search(r"\bcompress(?:-force)?=(\w+)(?::(-?\d+))?", mount_of(path)[1])
    if not m or m[1] == "no":
        return None
    return m[1] + ":" + (m[2] or "3") if m[1] == "zstd" else m[1]


def is_rotational(path):
    dev = os.path.realpath(mount_of(path)[2])
    try:
        node = os.path.realpath("/sys/class/block/" + os.path.basename(dev))
        if not os.path.exists(node + "/queue"):
            node = os.path.dirname(node)  # partition -> disk
        with open(node + "/queue/rotational") as f:
            return f.read().strip() == "1"
    except OSError:
        return False


# --- size simulation -------------------------------------------------------------------------

_zstd = ctypes.CDLL(ctypes.util.find_library("zstd") or "libzstd.so.1")
_zstd.ZSTD_createCCtx.restype = ctypes.c_void_p
_zstd.ZSTD_compressCCtx.restype = ctypes.c_size_t
_zstd.ZSTD_compressCCtx.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                    ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int]
_tls = threading.local()


def _zstd_size(data, level):
    if not hasattr(_tls, "ctx"):
        _tls.ctx = _zstd.ZSTD_createCCtx()
        _tls.out = ctypes.create_string_buffer(CHUNK * 2)
    return _zstd.ZSTD_compressCCtx(_tls.ctx, _tls.out, len(_tls.out), data, len(data), level)


def _sectors(n):
    return (n + SECTOR - 1) // SECTOR * SECTOR


def simulate(data, mode):
    """Bytes one 128 KiB chunk occupies on disk after btrfs compresses it with `mode`."""
    kind, _, level = mode.partition(":")
    if mode == "mai":
        kind, level = "zstd", "15"
    if kind == "zstd":
        size = _zstd_size(data, int(level or 3))
    else:
        # The kernel's LZO compresses every 4 KiB on its own; zstd -3 on such pieces lands
        # within 1.5 % of it (measured), which avoids a dependency on liblzo2.
        size = sum(_zstd_size(data[i:i + SECTOR], -3) for i in range(0, len(data), SECTOR))
    return min(_sectors(size), _sectors(len(data)))
