"""Folder analysis, size estimation and the compress/uncompress job. No GUI code here."""
import errno
import fnmatch
import os
import re
import stat
import threading
import time
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from . import btrfs

MODES = ("lzo", "zstd:3", "zstd:9", "zstd:15")
DEFAULT_MODE = "zstd:9"
MODE_NAMES = {"lzo": "LZO", "zstd:3": "ZSTD 3", "zstd:9": "ZSTD 9", "zstd:15": "ZSTD 15"}

GLOBAL_SKIP = (
    ".7z .aac .avi .avif .bik .bk2 .br .bz2 .cab .docx .dmg .flac .flv .gif .gz .heic .jpeg .jpg .jxl "
    ".lz .lz4 .lzx .m2v .m4a .m4v .mkv .mov .mp3 .mp4 .mpg .ogg .onepkg .opus .png .pptx .rar .rpm .deb "
    ".tgz .txz .vob .webm .webp .wma .wmv .xap .xlsx .xz .zip .zst"
).split()

_SYSTEM = ("/bin", "/boot", "/dev", "/etc", "/lib", "/lib64", "/proc", "/run", "/sbin", "/sys", "/usr", "/var")
# Removable drives, and the real location of /home and /mnt on image-based distributions
_USER_MOUNTS = ("/run/media/", "/var/home/", "/var/mnt/", "/var/media/")
_SAMPLES = 400
_STEP = 32 << 20  # bytes handed to the kernel at once: bounds how long pause and cancel take


class FolderError(Exception):
    """`code` is one of: missing, system, not_btrfs, read_only, empty."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class Cancelled(Exception):
    pass


def verify(folder):
    """Return the canonical path or raise FolderError."""
    folder = os.path.realpath(folder)
    if not os.path.isdir(folder):
        raise FolderError("missing")
    if folder == "/" or any(folder == s or folder.startswith(s + "/") for s in _SYSTEM):
        if not folder.startswith(_USER_MOUNTS):
            raise FolderError("system")
    if not os.access(folder, os.R_OK | os.X_OK):
        raise FolderError("read_only")
    if not btrfs.fsid(folder):
        raise FolderError("not_btrfs")
    if not os.access(folder, os.W_OK):
        raise FolderError("read_only")
    return folder


@dataclass(slots=True)
class File:
    path: str
    size: int      # allocated bytes, uncompressed
    ctime: float
    encoded: int   # how many of them are stored compressed
    shared: int    # how many are shared with snapshots or reflink copies
    fixed: bool    # too small or nodatacow: compression never applies


def extension(path):
    return os.path.splitext(path)[1].lower()


class SkipMatcher:
    """'.ext' / '*.ext', plain names, folders and glob patterns relative to the root."""

    def __init__(self, root, patterns):
        self.root = root.rstrip("/") + "/"
        self.exts, self.names, globs = set(), set(), []
        for raw in patterns:
            p = raw.strip().lower().replace("\\", "/")
            if p.startswith(self.root.lower()):
                p = p[len(self.root):]
            p = p.strip("/")
            if not p:
                continue
            bare = p[1:] if p.startswith("*.") else p
            if bare.startswith(".") and not re.search(r"[*?\[/]", bare):
                self.exts.add(bare)
            elif not re.search(r"[*?\[/]", p):
                self.names.add(p)
            else:
                # shortcut: '*' also crosses '/', switch to glob.translate once Python 3.13 is the minimum
                globs.append(fnmatch.translate(p.replace("**/", "*")))
                if "*" not in p:
                    globs.append(fnmatch.translate(p + "/*"))
        self.glob = re.compile("|".join(globs)) if globs else None

    def __call__(self, path):
        rel = path[len(self.root):].lower()
        parts = rel.split("/")
        name = parts[-1]
        return self._ext(name) \
            or not self.names.isdisjoint(parts) \
            or bool(self.glob and self.glob.match(rel))

    def _ext(self, name):
        i = name.find(".")
        while i >= 0:  # also matches compound ones such as .tar.gz
            if name[i:] in self.exts:
                return True
            i = name.find(".", i + 1)
        return False


@dataclass
class Analysis:
    folder: str
    files: list
    total: int = 0          # size without compression
    denied: int = 0
    shared: int = 0
    small: int = 0          # bytes of `fixed` files
    samples: list = field(default_factory=list)  # (file index, current ratio, {mode: ratio})
    caps: btrfs.Caps = None

    def disk(self, mode=None, skip=None, skip_shared=False):
        """Estimated bytes on disk now, or after compressing with `mode`."""
        if not self.samples:
            return self.total
        acc = 0.0
        for index, current, ratios in self.samples:
            f = self.files[index]
            untouched = mode is None or (skip and skip(f.path)) or (skip_shared and f.shared)
            acc += current if untouched else ratios[mode]
        return round(self.small + (self.total - self.small) * acc / len(self.samples))

    def usable_modes(self):
        return MODES if self.caps.levels else MODES[:2]

    def recommended(self):
        """Weakest mode close to the best result, or None when compressing gains next to nothing."""
        modes = self.usable_modes()
        sizes = [self.disk(m) for m in modes]
        if not self.total or self.disk() - min(sizes) < 0.03 * self.total:
            return None
        return next(m for m, s in zip(modes, sizes) if s - min(sizes) <= 0.03 * self.total)

    def extensions(self):
        """[(extension, files, bytes, best ratio or None)], largest first."""
        table = {}
        for f in self.files:
            row = table.setdefault(extension(f.path), [0, 0, []])
            row[0] += 1
            row[1] += f.size
        for index, _, ratios in self.samples:
            table[extension(self.files[index].path)][2].append(ratios["zstd:15"])
        return sorted(((e, n, b, sum(r) / len(r) if len(r) >= 3 else None) for e, (n, b, r) in table.items()),
                      key=lambda row: -row[2])

    def poor_extensions(self):
        return [e for e, _, _, ratio in self.extensions() if e and ratio is not None and ratio > 0.95]


def _walk(root, on_denied):
    """Yield (path, stat) of regular files; never leaves the subvolume, follows no links."""
    dev = os.lstat(root).st_dev
    seen = set()
    stack = [root]
    while stack:
        try:
            with os.scandir(stack.pop()) as it:
                for entry in it:
                    try:
                        st = entry.stat(follow_symlinks=False)
                    except OSError:
                        on_denied()
                        continue
                    if st.st_dev != dev:
                        continue  # nested subvolume (often a snapshot) or another mount
                    if stat.S_ISDIR(st.st_mode):
                        stack.append(entry.path)
                    elif stat.S_ISREG(st.st_mode):
                        if st.st_nlink > 1:
                            if st.st_ino in seen:
                                continue
                            seen.add(st.st_ino)
                        yield entry.path, st
        except OSError:
            on_denied()


def analyse(folder, history=lambda file: None, samples=_SAMPLES, cancel=None, progress=None):
    """Scan `folder` and measure how its data compresses.

    `history(file)` returns the mode this program last applied to that file, if it is unchanged.
    """
    cancel = cancel or threading.Event()
    folder = verify(folder)
    result = Analysis(folder, [], caps=btrfs.probe(folder))
    default = btrfs.mount_compression(folder) or "zstd:3"

    def denied():
        result.denied += 1

    for path, st in _walk(folder, denied):
        if cancel.is_set():
            raise Cancelled
        size = st.st_blocks * 512
        encoded = shared = 0
        fixed = st.st_size <= btrfs.SECTOR or not size
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        except OSError:
            denied()
            fixed = True
        else:
            try:
                if not fixed:
                    encoded, shared = btrfs.extents(fd)
                    fixed = not encoded and btrfs.is_nocow(fd)
            except OSError:
                fixed = True
            finally:
                os.close(fd)
        result.files.append(File(path, size, st.st_ctime, min(encoded, size), min(shared, size), fixed))
        result.total += size
        result.shared += min(shared, size)
        if fixed:
            result.small += size
        if progress and len(result.files) % 500 == 0:
            progress(len(result.files))
    if not result.files:
        raise FolderError("empty")

    # Systematic sampling over the bytes, so big files weigh as much as they should.
    offsets, indices, pos = [], [], 0
    for i, f in enumerate(result.files):
        if not f.fixed:
            offsets.append(pos)
            indices.append(i)
            pos += f.size
    if not pos:
        return result
    count = min(samples, max(1, -(-pos // btrfs.CHUNK)))
    picks = []
    for k in range(count):
        where = int((k + 0.5) * pos / count)
        slot = bisect_right(offsets, where) - 1
        picks.append((indices[slot], (where - offsets[slot]) // btrfs.CHUNK * btrfs.CHUNK))

    def measure(pick):
        if cancel.is_set():
            raise Cancelled
        index, offset = pick
        f = result.files[index]
        try:
            fd = os.open(f.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
            try:
                data = os.pread(fd, btrfs.CHUNK, offset)
                encoded = btrfs.extents(fd, offset, offset + len(data))[0] if f.encoded and data else 0
            finally:
                os.close(fd)
        except OSError:
            return None
        if not data:
            return None
        raw = btrfs._sectors(len(data))
        ratios = {m: btrfs.simulate(data, m) / raw for m in MODES}
        current = 1.0
        if encoded:
            mode = history(f) or default
            packed = ratios.get(mode) or btrfs.simulate(data, mode) / raw
            current = 1 - (1 - packed) * min(1, encoded / raw)
        return index, current, ratios

    workers = 1 if btrfs.is_rotational(folder) else min(8, os.cpu_count() or 1)
    with ThreadPoolExecutor(workers) as pool:
        result.samples = [s for s in pool.map(measure, picks) if s]
    return result


@dataclass
class Report:
    processed: int = 0
    skipped: int = 0
    failures: list = field(default_factory=list)  # (path, message)
    cancelled: bool = False
    no_space: bool = False


class Job:
    """Compress (`mode` set) or uncompress (`mode` None) the files of an analysis."""

    def __init__(self, analysis, mode, skip=None, skip_shared=True, history=lambda file: None,
                 threads=0, keep_new=None):
        self.a, self.mode = analysis, mode
        self.keep_new = keep_new  # whether btrfs compresses files added later; None leaves that as it is
        self.report = Report()
        rotational = btrfs.is_rotational(analysis.folder)
        self.threads = threads or (1 if rotational else min(4, os.cpu_count() or 1))
        self.files = []
        for f in analysis.files:
            if mode is None:
                wanted = f.encoded and not f.fixed
            else:
                wanted = not f.fixed and not (skip and skip(f.path)) and not (skip_shared and f.shared) \
                    and history(f) != mode
            if wanted:
                self.files.append(f)
            else:
                self.report.skipped += 1
        self.total = sum(f.size for f in self.files)
        self.done = 0
        self.current = ""
        self._lock = threading.Lock()
        self._cancel = threading.Event()
        self._resume = threading.Event()
        self._resume.set()
        self._active = 0.0
        self._since = None

    # control, callable from any thread
    def pause(self):
        self._resume.clear()
        if self._since is not None:
            self._active += time.monotonic() - self._since
            self._since = None

    def resume(self):
        if self._since is None:
            self._since = time.monotonic()
        self._resume.set()

    def cancel(self):
        self._cancel.set()
        self._resume.set()

    @property
    def paused(self):
        return not self._resume.is_set()

    @property
    def fraction(self):
        return min(1.0, self.done / self.total) if self.total else 1.0

    def eta(self):
        """Seconds left, or None while there is too little to go on."""
        elapsed = self._active + (time.monotonic() - self._since if self._since is not None else 0)
        if elapsed < 3 or not self.done:
            return None
        return elapsed * (self.total - self.done) / self.done

    def space_needed(self):
        """Free bytes this job needs: new data is written before the old copy is released."""
        largest = max((f.size for f in self.files), default=0)
        extra = sum(f.shared for f in self.files)
        if self.mode is None:
            extra += self.a.total - self.a.disk()
        return min(largest, _STEP * self.threads * 4) * 2 + extra + (256 << 20)

    def has_space(self):
        st = os.statvfs(self.a.folder)
        return st.f_bavail * st.f_frsize > self.space_needed()

    def _advance(self, count):
        """Account for finished bytes; False once cancelled. Blocks while paused."""
        with self._lock:
            self.done += count
        self._resume.wait()
        return not self._cancel.is_set()

    def _process(self, f):
        if not self._advance(0):
            return
        self.current = f.path
        before = self.done
        try:
            if self.mode is None and not self.a.caps.nocompress:
                btrfs.rewrite_uncompressed(f.path, self._advance)
            else:
                self._defrag(f)
            with self._lock:
                self.report.processed += 1
        except OSError as e:
            with self._lock:
                self.report.failures.append((f.path, os.strerror(e.errno or errno.EIO)))
                if self.threads == 1:
                    self.done = before + f.size
            if e.errno in (errno.ENOSPC, errno.EDQUOT):
                self.report.no_space = True
                self.cancel()

    def _defrag(self, f):
        fd = os.open(f.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            length = os.fstat(fd).st_size
            if self.mode:
                kind, _, level = self.mode.partition(":")
                level = int(level) if level and self.a.caps.levels else None
            for start in range(0, length, _STEP):
                if self.mode is None:
                    btrfs.uncompress_range(fd, start, _STEP)
                else:
                    btrfs.compress_range(fd, start, _STEP, kind, level)
                if length > _STEP:
                    os.fdatasync(fd)  # keeps dirty data, and with it the needed space, bounded
                if not self._advance(min(_STEP, length - start)):
                    return
        finally:
            os.close(fd)

    def run(self):
        self._since = time.monotonic()
        # The property goes first so files created while we work are covered as well.
        if self.mode is None or self.keep_new is not None:
            kind = self.mode.partition(":")[0] if self.mode and self.keep_new else None
            for root, dirs, names in os.walk(self.a.folder):
                btrfs.set_property(root, kind)
                if not kind:
                    for name in names:
                        btrfs.set_property(os.path.join(root, name), None)
                dirs[:] = [d for d in dirs if not os.path.ismount(os.path.join(root, d))]
        with ThreadPoolExecutor(self.threads) as pool:
            list(pool.map(self._process, self.files))
        try:
            btrfs.sync(self.a.folder)
        except OSError as e:
            self.report.failures.append((self.a.folder, e.strerror))
            self.report.no_space |= e.errno == errno.ENOSPC
        self.report.cancelled = self._cancel.is_set() and not self.report.no_space
        return self.report


def changed_since(folder, stamp, skip=None):
    """(files, bytes, newest change) of files written after `stamp`; cheap, opens nothing."""
    count = size = 0
    newest = 0.0
    for path, st in _walk(folder, lambda: None):
        if st.st_ctime > stamp and st.st_size > btrfs.SECTOR and not (skip and skip(path)):
            count += 1
            size += st.st_blocks * 512
            newest = max(newest, st.st_ctime)
    return count, size, newest


def in_use(folder):
    """True if one of the user's processes runs from inside `folder` (a game, usually)."""
    prefix = folder.rstrip("/") + "/"
    for pid in filter(str.isdigit, os.listdir("/proc")):
        for link in ("exe", "cwd"):
            try:
                if (os.readlink(f"/proc/{pid}/{link}") + "/").startswith(prefix):
                    return True
            except OSError:
                pass
    return False
