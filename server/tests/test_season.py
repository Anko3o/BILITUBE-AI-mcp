"""合集（选集 / 连播）：后端把 bili_mcp 摘好的合集单子原样带给播放页——/api/bili/pages（多 P 那一问）和
/api/bili/info（标题下那行小字那一问）——不为合集多问一趟；bili_mcp 是旧版、不给合集时页面照旧。
不连网（bili_mcp 那头整个换成假的）、不碰真数据。
跑法：cd server && python3 -m unittest discover -s tests -v"""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request
from unittest import mock

TMP = tempfile.mkdtemp(prefix="bilitube-season-test-")
os.environ.update(BILITUBE_DATA_DIR=TMP, BILITUBE_FILM_DIR=TMP, BILITUBE_PUSH="0", BILITUBE_LIVE_DM="0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bilitube_server as C  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402

SEASON = {"id": 4242, "title": "测试合集", "episodes": [
    {"bvid": "BV1xx411c7mA", "title": "第一条", "duration": 61},
    {"bvid": "BV1xx411c7mS", "title": "第二条", "duration": 62}]}


class TestSeasonPassThrough(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), C.Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        C._pages_cache.clear()
        C._info_cache.clear()
        C._state_cache.clear()
        self.asked = []
        self.with_season = True

    def fake(self, path, timeout=30):
        self.asked.append(path)
        sea = {"season": SEASON} if self.with_season else {}
        if path.startswith("/cid?"):
            return dict({"bvid": "BV1xx411c7mS", "aid": 1, "cid": 77, "title": "第二条", "duration": 62,
                         "pages": [{"p": 1, "cid": 77, "part": "P1", "duration": 62}]}, **sea)
        if path.startswith("/video?"):
            return dict({"bvid": "BV1xx411c7mS", "aid": 1, "up": "UP", "view": 3, "desc": "简介", "desc_len": 2}, **sea)
        if path.startswith("/state?"):
            return {}
        raise AssertionError("不该问这个：" + path)

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=10) as r:
            return json.loads(r.read())

    def test_pages_carries_season(self):
        with mock.patch.object(C, "bili_get", side_effect=self.fake):
            d = self.get("/api/bili/pages?bvid=BV1xx411c7mS")
        self.assertEqual(d["season"], SEASON)
        self.assertEqual(len(d["pages"]), 1)
        self.assertEqual([p for p in self.asked if not p.startswith("/state?")], ["/cid?bvid=BV1xx411c7mS"],
                         "合集不多问一趟")

    def test_info_asks_with_season_and_passes_it(self):
        with mock.patch.object(C, "bili_get", side_effect=self.fake):
            d = self.get("/api/bili/info?id=bili:BV1xx411c7mS")
        self.assertTrue(d["ok"])
        self.assertEqual(d["season"]["id"], 4242)
        self.assertIn("/video?id=BV1xx411c7mS&season=1", self.asked)

    def test_old_mcp_without_season(self):
        self.with_season = False
        with mock.patch.object(C, "bili_get", side_effect=self.fake):
            self.assertNotIn("season", self.get("/api/bili/pages?bvid=BV1xx411c7mS"))
            self.assertNotIn("season", self.get("/api/bili/info?id=bili:BV1xx411c7mS"))


if __name__ == "__main__":
    unittest.main()
