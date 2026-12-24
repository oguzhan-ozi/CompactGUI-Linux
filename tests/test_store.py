import json
import os
import tempfile
import time
import unittest

from compactgui import engine, steam, store


class StoreTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def test_round_trip_and_bad_values(self):
        s = store.Store(self.dir)
        s["mode"] = "lzo"
        s.folders["/g"] = {"name": "g"}
        s.save()
        data = json.load(open(s.path))
        data["settings"].update(threads="many", unknown=1)
        json.dump(data, open(s.path, "w"))
        again = store.Store(self.dir)
        self.assertEqual((again["mode"], again["threads"], again.folders), ("lzo", 0, {"/g": {"name": "g"}}))
        self.assertNotIn("unknown", again.settings)

    def test_damaged_file_is_kept(self):
        with open(self.dir + "/state.json", "w") as f:
            f.write("{oops")
        self.assertEqual(store.Store(self.dir).settings, store.DEFAULTS)
        self.assertTrue(os.path.exists(self.dir + "/state.json.broken"))

    def test_history_uses_nearest_parent(self):
        s = store.Store(self.dir)
        s.folders["/g"] = {"mode": "zstd:9", "stamp": 100, "skip": [".mp4"], "skip_shared": True}
        done = s.history("/g/sub")
        file = lambda path, ctime, shared=0: engine.File(path, 1, ctime, 0, shared, False)
        self.assertEqual(done(file("/g/sub/a.pak", 50)), "zstd:9")
        self.assertIsNone(done(file("/g/sub/a.pak", 150)))
        self.assertIsNone(done(file("/g/sub/a.mp4", 50)))
        self.assertIsNone(done(file("/g/sub/a.pak", 50, shared=1)))
        self.assertIsNone(s.history("/other")(file("/other/a", 1)))

    def test_database(self):
        with open(self.dir + "/database.json", "w") as f:
            json.dump([{"SteamID": 1, "GameName": "A", "CompressionResults": [
                {"CompType": 3, "BeforeBytes": 100, "AfterBytes": 40, "TotalResults": 5}]}, {"broken": 1}], f)
        self.assertEqual(store.load_database(self.dir), [("A", 1, [None, None, None, 0.6], 5)])

    def test_steam(self):
        root, second = self.dir + "/Steam", self.dir + "/disk 2"
        for library, appid, name in ((root, 1, 'Say \\"Hi\\"'), (second, 2, "Two")):
            os.makedirs(f"{library}/steamapps/common/game{appid}")
            with open(f"{library}/steamapps/appmanifest_{appid}.acf", "w") as f:
                f.write(f'"AppState"\n{{\n "appid" "{appid}"\n "name" "{name}"\n "StateFlags" "{4 if appid == 1 else 1026}"\n'
                        f' "installdir" "game{appid}"\n "UserConfig" {{ "name" "other" }}\n}}')
        with open(second + "/steamapps/appmanifest_3.acf", "w") as f:
            f.write("not installed any more")
        with open(root + "/steamapps/libraryfolders.vdf", "w") as f:
            f.write(f'"libraryfolders" {{ "0" {{ "path" "{root}" }} "1" {{ "path" "{second}" }} }}')
        os.makedirs(root + "/appcache/librarycache/1/abc")
        open(root + "/appcache/librarycache/1/abc/header.jpg", "w").close()
        one, two = steam.games([root, root])
        self.assertEqual((one.name, one.appid, one.busy, one.cover[-10:]), ('Say "Hi"', 1, False, "header.jpg"))
        self.assertEqual((two.name, two.busy, two.path), ("Two", True, second + "/steamapps/common/game2"))
        self.assertEqual(steam.games([self.dir + "/nothing"]), [])


try:
    from compactgui.model import next_run
except (ImportError, ValueError):
    next_run = None


@unittest.skipUnless(next_run, "needs PyGObject")
class Schedule(unittest.TestCase):
    def test_next_run(self):
        at = lambda day, hour: time.mktime((2026, 12, day, hour, 0, 0, 0, 0, -1))
        self.assertEqual(next_run(at(10, 15), 1, 180), at(11, 3))
        self.assertEqual(next_run(at(10, 1), 1, 180), at(10, 3))
        self.assertEqual(next_run(at(30, 4), 7, 180), time.mktime((2027, 1, 6, 3, 0, 0, 0, 0, -1)))
