"""
合集（ugc_season）的离线测试：从 view 回信里摘合集单子、只在 bilitube 后端要的时候带上、分 P 列表顺手带上，
而且不为合集多问 B 站一趟。网络全 mock，照 test_guard 的假网络。

跑法：cd mcp && python3 -m unittest tests.test_season -v
"""
import copy
import unittest

from tests.test_guard import VIEW, Base, FakeResp, bili  # noqa: F401  （同一套假钥匙、假网络、临时目录）


def _ep(bvid, title="", arc_title="", dur=None, page_dur=None):
    e = {"bvid": bvid, "title": title, "arc": {"title": arc_title}}
    if dur is not None:
        e["arc"]["duration"] = dur
    if page_dur is not None:
        e["page"] = {"duration": page_dur}
    return e


def view_with_season(sections, sid=4242, title="测试合集"):
    v = copy.deepcopy(VIEW)
    v["data"]["ugc_season"] = {"id": sid, "title": title, "sections": sections}
    return v


SECTIONS = [
    {"title": "上篇", "episodes": [_ep("BV1xx411c7mA", "第一条", dur=61), _ep("BV1xx411c7mD", "测试片", dur=60)]},
    {"title": "下篇", "episodes": [_ep("BV1xx411c7mE", "", arc_title="只有 arc 标题", page_dur=90), {"title": "没有 bvid 的不算"}]},
]


class TestSeasonOf(unittest.TestCase):
    def test_flatten_sections(self):
        s = bili._season_of(view_with_season(SECTIONS)["data"])
        self.assertEqual((s["id"], s["title"]), (4242, "测试合集"))
        self.assertEqual([e["bvid"] for e in s["episodes"]], ["BV1xx411c7mA", "BV1xx411c7mD", "BV1xx411c7mE"])
        self.assertEqual(s["episodes"][2], {"bvid": "BV1xx411c7mE", "title": "只有 arc 标题", "duration": 90})
        self.assertEqual(s["episodes"][0]["duration"], 61)

    def test_none_when_not_a_season(self):
        self.assertIsNone(bili._season_of({}))
        self.assertIsNone(bili._season_of(None))
        self.assertIsNone(bili._season_of({"ugc_season": {"id": 1, "sections": []}}))
        self.assertIsNone(bili._season_of({"ugc_season": "坏的"}))
        one = view_with_season([{"episodes": [_ep("BV1xx411c7mA", "孤零零一条")]}])
        self.assertIsNone(bili._season_of(one["data"]), "不到两条不算合集，播放页不出选集")

    def test_capped(self):
        many = [{"episodes": [_ep("BV1%09dAB" % i, str(i)) for i in range(620)]}]
        s = bili._season_of(view_with_season(many)["data"])
        self.assertEqual(len(s["episodes"]), 500)


class TestClientSeason(Base):
    def setUp(self):
        super().setUp()
        self.net.on("GET", "/wbi/view", FakeResp(200, view_with_season(SECTIONS)))

    def test_video_only_with_season_flag(self):
        plain = self.c.video("BV1xx411c7mD", cover=False)
        self.assertNotIn("season", plain, "MCP 工具的 video info 回话不带合集那一长串")
        withs = self.c.video("BV1xx411c7mD", cover=False, season=True)
        self.assertEqual(len(withs["season"]["episodes"]), 3)
        self.assertEqual(self.net.paths("POST"), [])
        self.assertTrue(all(p.endswith("/wbi/view") for p in self.net.paths()), "合集不多问别的接口")

    def test_pages_carries_season(self):
        p = self.c.pages("BV1xx411c7mD")
        self.assertEqual(p["season"]["id"], 4242)
        self.assertEqual(len(p["pages"]), 1)

    def test_no_season_no_key(self):
        self.net.on("GET", "/wbi/view", FakeResp(200, VIEW))
        self.assertNotIn("season", bili.BiliClient().pages("BV1xx411c7mD"))


class TestRestSeason(Base):
    def setUp(self):
        super().setUp()
        self.net.on("GET", "/wbi/view", FakeResp(200, view_with_season(SECTIONS)))
        import bili_mcp
        self.m = bili_mcp
        self.m.CLIENT = self.c
        self.c._download_cover = lambda url, bvid: ""     # 不碰封面 CDN

    def test_rest_video_season_param(self):
        self.assertNotIn("season", self.m.REST["/video"]({"id": "BV1xx411c7mD"}))
        self.assertIn("season", self.m.REST["/video"]({"id": "BV1xx411c7mD", "season": "1"}))
        self.assertIn("season", self.m.REST["/cid"]({"bvid": "BV1xx411c7mD"}))


if __name__ == "__main__":
    unittest.main()
