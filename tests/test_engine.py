"""Runs against the real filesystem: set CGUI_TEST_DIR to a btrfs folder (default: this checkout)."""
import faulthandler
import fcntl
import functools
import glob
import hashlib
import os
import random
import shutil
import struct
import subprocess
import tempfile
import time
import unittest
from unittest import mock

from compactgui import btrfs, engine

BASE = os.environ.get("CGUI_TEST_DIR", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ON_BTRFS = bool(btrfs.fsid(BASE))


@functools.cache
def text(size, seed=1):
    r = random.Random(seed)
    words = [bytes(r.choices(b"abcdefghijklmnopqrstuvwxyz", k=r.randint(3, 9))) for _ in range(150)]
    out = bytearray()
    while len(out) < size:
        out += b" ".join(r.choices(words, k=2000)) + b"\n"
    return bytes(out[:size])


def used(path):
    """Data bytes in use on the whole filesystem, as the kernel accounts them."""
    btrfs.sync(path)
    fd = os.open(path, os.O_RDONLY)
    buf = bytearray(struct.pack("=QQ", 32, 0) + bytes(24 * 32))
    fcntl.ioctl(fd, 0xC0109414, buf)
    os.close(fd)
    n = struct.unpack_from("=Q", buf, 8)[0]
    rows = (struct.unpack_from("=QQQ", buf, 16 + 24 * i) for i in range(n))
    return sum(u for f, _, u in rows if f & 1)


class Pure(unittest.TestCase):
    def test_skip_patterns(self):
        m = engine.SkipMatcher("/g", [".mp4", "*.TXT", "Thumbs.db", "movies/*.bin", "data/raw", ".tar.gz", "/g/abs/x.dat", " "])
        for p in ("a.mp4", "d/B.MP4", "x.txt", "q/thumbs.DB", "movies/a.bin", "data/raw/z.pak", "a.tar.gz", "abs/x.dat"):
            self.assertTrue(m("/g/" + p), p)
        for p in ("a.mp", "mp4", "other/a.bin", "data/rawish/z", "a.gz", "abs/y.dat"):
            self.assertFalse(m("/g/" + p), p)
        self.assertFalse(engine.SkipMatcher("/g", [])("/g/a.mp4"))

    def test_verify(self):
        for path, code in (("/", "system"), ("/usr/share", "system"), ("/proc/self", "system"), ("/nope", "missing")):
            with self.assertRaises(engine.FolderError) as e:
                engine.verify(path)
            self.assertEqual(e.exception.code, code)

    def test_simulate_bounds(self):
        noise = os.urandom(btrfs.CHUNK)
        for mode in engine.MODES:
            self.assertEqual(btrfs.simulate(noise, mode), btrfs.CHUNK)
            self.assertEqual(btrfs.simulate(bytes(btrfs.CHUNK), mode), btrfs.SECTOR)


@unittest.skipUnless(ON_BTRFS, "needs btrfs")
class OnDisk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        print(f"\nLinux {os.uname().release}: {btrfs.probe(BASE)}", flush=True)

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix=".cgui-test-", dir=BASE)
        self.addCleanup(shutil.rmtree, self.dir)
        faulthandler.dump_traceback_later(90, exit=True)  # a hanging ioctl should name itself
        self.addCleanup(faulthandler.cancel_dump_traceback_later)

    def put(self, name, data):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def fill(self):
        self.put("text.pak", text(40 << 20))
        self.put("sub/ünï code\n.bin", text(3 << 20, 2))
        self.put("video.mp4", os.urandom(6 << 20))
        self.put("tiny.cfg", b"x" * 900)
        self.put("empty", b"")
        os.link(self.dir + "/text.pak", self.dir + "/hardlink.pak")
        os.symlink("/usr", self.dir + "/link")
        btrfs.sync(self.dir)

    def digest(self):
        out = {}
        for root, _, names in os.walk(self.dir):
            for n in names:
                p = os.path.join(root, n)
                if not os.path.islink(p):
                    with open(p, "rb") as f:
                        out[p] = (hashlib.md5(f.read()).hexdigest(), os.stat(p).st_mtime_ns, oct(os.stat(p).st_mode))
        return out

    def analyse(self):
        return engine.analyse(self.dir, samples=40)

    def run_job(self, mode, **kw):
        a = self.analyse()
        job = engine.Job(a, mode, **kw)
        report = job.run()
        self.assertEqual(report.failures, [])
        return job, report, self.analyse()

    def test_round_trip_keeps_everything(self):
        self.fill()
        before = self.digest()
        a = self.analyse()
        self.assertEqual(sum(f.size > 0 for f in a.files), 4)  # hard link counted once, symlink not followed
        self.assertIn(".mp4", a.poor_extensions())
        for mode in a.usable_modes():
            job, report, after = self.run_job(mode, skip=engine.SkipMatcher(self.dir, [".mp4"]))
            self.assertEqual(report.processed, 2)
            self.assertAlmostEqual(job.fraction, 1.0, places=2)
            self.assertEqual(self.digest(), before)
            self.assertGreater(sum(f.encoded for f in after.files), 42 << 20)
        _, _, after = self.run_job(None)
        self.assertEqual(sum(f.encoded for f in after.files if not f.fixed), 0)
        self.assertEqual(self.digest(), before)

    def test_estimate_matches_disk(self):
        with open(max(glob.glob("/usr/lib/*.so*") + glob.glob("/usr/lib/*/*.so*"), key=os.path.getsize), "rb") as f:
            self.put("a.pak", f.read(60 << 20) + text(40 << 20) + os.urandom(20 << 20))
        self.run_job(None)
        time.sleep(1)
        base = used(self.dir)
        a = engine.analyse(self.dir)
        mode = a.usable_modes()[-1]
        engine.Job(a, mode).run()
        time.sleep(1)
        real = a.total - (base - used(self.dir))
        self.assertLess(abs(a.disk(mode) - real), 0.06 * a.total, (a.disk(mode), real))
        after = engine.analyse(self.dir, history=lambda f: mode)
        self.assertLess(abs(after.disk() - real), 0.06 * a.total, (after.disk(), real))

    def test_uncompress_fallback_for_older_kernels(self):
        self.fill()
        before = self.digest()
        self.run_job("zstd:3")
        a = self.analyse()
        a.caps = btrfs.Caps(levels=False, nocompress=False)
        self.assertEqual(engine.Job(a, None).run().failures, [])
        self.assertEqual(sum(f.encoded for f in self.analyse().files if not f.fixed), 0)
        self.assertEqual(self.digest(), before)

    def test_read_only_files_are_compressed_and_stay_read_only(self):
        p = self.put("locked.dll", text(2 << 20))
        os.chmod(p, 0o555)
        before = self.digest()
        _, _, after = self.run_job("zstd:3")
        self.assertGreater(after.files[0].encoded, 0)
        after.caps = btrfs.Caps(levels=False, nocompress=False)  # the rewriting fallback as well
        self.assertEqual(engine.Job(after, None).run().failures, [])
        self.assertEqual(self.analyse().files[0].encoded, 0)
        self.assertEqual(self.digest(), before)

    def test_fallback_leaves_open_files_alone(self):
        p = self.put("busy.pak", text(1 << 20))
        self.run_job("zstd:3")
        a = self.analyse()
        a.caps = btrfs.Caps(levels=False, nocompress=False)
        with open(p, "rb"):
            self.assertEqual(len(engine.Job(a, None).run().failures), 1)

    def test_shared_files_are_skipped(self):
        p = self.put("a.pak", text(2 << 20))
        subprocess.run(["cp", "--reflink=always", p, p + "2"], check=True)
        a = self.analyse()
        self.assertEqual(a.shared, a.total)
        self.assertEqual(engine.Job(a, "zstd:3").files, [])
        both = engine.Job(a, "zstd:3", skip_shared=False)
        self.assertEqual(len(both.files), 2)
        self.assertGreaterEqual(both.space_needed(), a.total)

    def test_identical_files_are_stored_once(self):
        data = text(6 << 20)
        for name in ("a.pak", "sub/b.pak", "sub/c.pak"):
            self.put(name, data)
        self.put("near.pak", data[:1 << 20] + b"X" + data[(1 << 20) + 1:])  # differs where the hint does not look
        self.put("movie.mp4", os.urandom(4 << 20))
        with open(self.dir + "/movie.mp4", "rb") as f:
            self.put("sub/movie.mp4", f.read())
        self.run_job(None)
        before = self.digest()
        a = self.analyse()
        self.assertEqual(a.internal, 0)
        self.assertGreaterEqual(a.duplicates(), 16 << 20)
        skip = engine.SkipMatcher(self.dir, [".mp4"])
        _, _, after = self.run_job("zstd:3", skip=skip, dedupe=True)
        self.assertEqual(self.digest(), before)
        copied = {os.path.relpath(f.path, self.dir): f.copied for f in after.files}
        self.assertEqual(sum(c >= 4 << 20 for c in copied.values()), 3, copied)
        self.assertEqual(copied["near.pak"], 0)
        self.assertEqual(after.duplicates(), 6 << 20)  # near.pak: the hint is wrong, the kernel was not
        self.assertEqual(engine.Job(after, "zstd:9").files[1:], [])  # only near.pak has storage of its own, if any
        self.assertLess(after.disk(), 0.5 * after.total)
        # Changing one copy must not touch the others, and uncompressing separates them again.
        self.put("sub/b.pak", b"changed")
        with open(self.dir + "/a.pak", "rb") as f:
            self.assertEqual(f.read(), data)
        self.run_job(None)
        with open(self.dir + "/sub/c.pak", "rb") as f:
            self.assertEqual(f.read(), data)

    def test_mai_finds_repeats_and_leaves_hopeless_files_alone(self):
        shared, r = text(4 << 20), random.Random(9)
        noisy = b"".join(r.randbytes(8) + b"compactg" for _ in range(500_000))
        self.put("one.pak", noisy[:2 << 20] + shared)
        self.put("two.pak", noisy[2 << 20:3 << 20] + shared + noisy[3 << 20:4 << 20])
        hopeless = self.put("movie.bin", os.urandom(6 << 20))
        self.put("shrinks.mp4", text(3 << 20, 7))  # the name says video, the content does not
        self.run_job(None)
        before, untouched = self.digest(), os.stat(hopeless).st_ctime_ns
        job = engine.Job(self.analyse(), "mai", dedupe=True)
        self.assertEqual(job.run().failures, [])
        after = self.analyse()
        self.assertEqual(self.digest(), before)
        self.assertEqual(os.stat(hopeless).st_ctime_ns, untouched)
        files = {os.path.basename(f.path): f for f in after.files}
        self.assertEqual(files["movie.bin"].encoded, 0)
        self.assertGreater(files["shrinks.mp4"].encoded, 2 << 20)
        self.assertGreaterEqual(files["one.pak"].copied + files["two.pak"].copied, 4 << 20)
        again = engine.Job(after, "mai", dedupe=True, history=lambda f: "mai")
        self.assertEqual(again.files, [])

    def test_cancel_and_pause(self):
        self.put("big.pak", text(8 << 20) * 40)
        before = self.digest()
        job = engine.Job(self.analyse(), "zstd:3", threads=1)
        original = btrfs.compress_range
        with mock.patch.object(btrfs, "compress_range", lambda *a: (original(*a), job.cancel())):
            self.assertTrue(job.run().cancelled)
        self.assertLess(job.fraction, 0.5)
        self.assertEqual(self.digest(), before)

    def test_no_space_stops(self):
        for i in range(20):
            self.put(f"{i}.pak", text(1 << 20, i))
        job = engine.Job(self.analyse(), "zstd:3", threads=1)
        with mock.patch.object(btrfs, "compress_range", side_effect=OSError(28, "full")):
            report = job.run()
        self.assertTrue(report.no_space and not report.cancelled)
        self.assertEqual(len(report.failures), 1)

    def test_new_files_property(self):
        self.put("sub/a.pak", text(1 << 20))
        self.run_job("zstd:3", keep_new=True)
        p = self.put("sub/new.pak", text(1 << 20, 5))
        self.assertEqual(os.getxattr(p, "btrfs.compression"), b"zstd")
        self.run_job("zstd:3")
        self.assertIn("btrfs.compression", os.listxattr(self.dir + "/sub"))
        self.run_job("zstd:3", keep_new=False)
        self.assertNotIn("btrfs.compression", os.listxattr(self.dir + "/sub"))
        self.run_job("zstd:3", keep_new=True)
        self.run_job(None)
        self.assertNotIn("btrfs.compression", os.listxattr(p) + os.listxattr(self.dir + "/sub"))

    def test_history_skips_done_files(self):
        self.put("a.pak", text(1 << 20))
        self.run_job("zstd:3")
        stamp = time.time()
        a = self.analyse()
        done = lambda f: "zstd:3" if f.ctime <= stamp else None
        self.assertEqual(engine.Job(a, "zstd:3", history=done).files, [])
        self.assertEqual(len(engine.Job(a, "zstd:9", history=done).files), 1)
        self.assertEqual(engine.changed_since(self.dir, stamp)[0], 0)
        time.sleep(0.02)
        self.put("a.pak", text(1 << 20, 3))
        self.assertEqual(engine.changed_since(self.dir, stamp)[0], 1)

    def test_nocow_is_left_alone(self):
        p = os.path.join(self.dir, "vm.img")
        fd = os.open(p, os.O_CREAT | os.O_RDWR)
        fcntl.ioctl(fd, btrfs._SETFLAGS, struct.pack("=q", btrfs._FL_NOCOW))
        os.write(fd, text(1 << 20))
        os.fsync(fd)
        os.close(fd)
        self.assertEqual(engine.Job(self.analyse(), "zstd:3").files, [])


if __name__ == "__main__":
    unittest.main()
