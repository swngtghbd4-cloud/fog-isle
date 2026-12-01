# -*- coding: utf-8 -*-
"""Tests for 《雾港晨报 · 核验班》v7."""
import os
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import game as mv  # noqa: E402


def optimal_state(seed):
    """v6 的最优打法（15 分，赢）：链的根、梢、中先查核发，各 +2——
    梢要在突发出现（第 6 次行动）之前发掉，所以顺序是根、梢、中；
    4 条坏线索查弃 +8；同一通讯社查、核、待 +1（v6：陷阱待确认要
    核过才给分）。循环引用、突发、陷阱、假第二来源跳过。读 8 次、
    核 4 次、12 次行动，时钟正好 09:00，同一通讯社的待是截稿后的
    免费决定。返回 state。
    满分从 v5 的 16 降到 15：陷阱待确认现在要花一次核，预算内再也
    凑不齐 16 分——不是分变少了，是预算内的满分变了。"""
    g = mv.generate_game(seed)
    st = mv.GameState(g)
    root, mid, tip = g["linked"]
    for n in (root, tip, mid):
        ok, _ = st.do_read(n)
        assert ok, f"read chain {n} failed"
        ok, _ = st.do_check(n)
        assert ok, f"check chain {n} failed"
        ok, _, pts = st.do_publish(n)
        assert ok and pts == 2, f"publish chain {n}: {pts}"
    bads = [l["id"] for l in g["leads"] if l["category"] in mv.BAD_CATEGORIES]
    for n in bads:
        ok, _ = st.do_read(n)
        assert ok, f"read bad {n} failed"
        ok, _, pts = st.do_drop(n)
        assert ok and pts == 2, f"drop bad {n}: {pts}"
    ok, _ = st.do_read(g["wire"])
    assert ok, "read wire failed"
    ok, _ = st.do_check(g["wire"])
    assert ok, "check wire failed"
    ok, _, pts = st.do_hold(g["wire"])
    assert ok and pts == 1, f"hold wire: {pts}"
    return st


def surface_script_state(seed):
    """幕僚长 v5 反馈里的笨脚本：一篇不发也能赢的打法。按编号查 1–9，
    看到表面信号（404 / 查无此记录 / 仿冒域名 / 昨日晨报发过 /
    来源是几天前）就弃，其余全标待确认，一条不核也不发。"""
    g = mv.generate_game(seed)
    st = mv.GameState(g)
    for n in range(1, 10):
        if st.resolved.get(n) is not None:
            continue
        st.do_read(n)
    for n in sorted(st.leads):
        if st.resolved.get(n) is not None:
            continue
        lead = st.leads[n]
        txt = mv.read_reveal(lead, st.clock_min)
        drop = (lead["link"] in ("404", "missing")
                or "fog-harbour" in lead["source_url"]
                or "发过同一条" in txt or "数字不同" in txt
                or lead["source_time"].startswith("2026-11-27"))
        if drop:
            st.do_drop(n)
        else:
            st.do_hold(n)
    return st


class TestGeneration(unittest.TestCase):
    def test_seed_reproducibility(self):
        a = mv.generate_game(42)
        b = mv.generate_game(42)
        self.assertEqual(
            [(l["title"], l["category"], l["has_second"], l["topic"], l["event"])
             for l in a["leads"]],
            [(l["title"], l["category"], l["has_second"], l["topic"], l["event"])
             for l in b["leads"]],
        )
        self.assertEqual(a["linked"], b["linked"])
        self.assertEqual(a["trap"], b["trap"])
        self.assertEqual(a["fake"], b["fake"])
        self.assertEqual(a["wire"], b["wire"])
        self.assertEqual(a["loop"], b["loop"])
        self.assertEqual(a["correct_target"], b["correct_target"])
        self.assertEqual(a["breaking"]["title"], b["breaking"]["title"])
        self.assertEqual(a["breaking"]["correction"], b["breaking"]["correction"])
        c = mv.generate_game(7)
        self.assertNotEqual(
            [(l["title"], l["category"]) for l in a["leads"]],
            [(l["title"], l["category"]) for l in c["leads"]],
        )

    def test_each_category_appears(self):
        for seed in (7, 42, 123, 2026, 9137):
            g = mv.generate_game(seed)
            cats = {l["category"] for l in g["leads"]}
            for want in ("live", "cached", "duplicate", "stale", "broken", "fabricated"):
                self.assertIn(want, cats, f"seed {seed} missing {want}: {cats}")
            self.assertEqual(len(g["leads"]), 11)

    def test_linked_chain_is_three_and_same_event(self):
        for seed in (7, 42, 123, 2026, 9137):
            g = mv.generate_game(seed)
            self.assertEqual(len(g["linked"]), 3)
            root, mid, tip = g["linked"]
            by_id = {l["id"]: l for l in g["leads"]}
            self.assertEqual(by_id[mid]["cites"], root)
            self.assertEqual(by_id[tip]["cites"], mid)
            self.assertEqual(by_id[mid]["second_url"], by_id[root]["source_url"])
            self.assertEqual(by_id[tip]["second_url"], by_id[mid]["source_url"])
            events = {by_id[i]["event"] for i in g["linked"]}
            self.assertEqual(len(events), 1, f"seed {seed} chain events differ: {events}")
            topics = {by_id[i]["topic"] for i in g["linked"]}
            self.assertEqual(len(topics), 1)
            # 根的独立第二来源也是同一件事。
            self.assertEqual(by_id[root]["second_event"], by_id[root]["event"])
            self.assertEqual(by_id[root]["second_title"], g["chain_event_name"] and
                             next(e["second_title"] for e in mv.EVENTS if e["id"] == g["chain_event"]))
            self.assertEqual(g["chain_event"], by_id[root]["event"])

    def test_chain_citations_are_same_event(self):
        """链内引用只指向同一件事；陷阱的引用指向另一件事。"""
        for seed in range(200):
            g = mv.generate_game(seed)
            by_id = {l["id"]: l for l in g["leads"]}
            for lead in g["leads"]:
                if lead.get("cites"):
                    cited = by_id[lead["cites"]]
                    self.assertEqual(lead["event"], cited["event"],
                                     f"seed {seed} lead {lead['id']} cites different event")
            trap = by_id[g["trap"]]
            cited = by_id[trap["trap_cite"]]
            self.assertNotEqual(trap["event"], cited["event"],
                                f"seed {seed} trap cites same event")

    def test_trap_exists_and_is_cross_event(self):
        for seed in (7, 42, 123, 2026, 9137):
            g = mv.generate_game(seed)
            by_id = {l["id"]: l for l in g["leads"]}
            trap = by_id[g["trap"]]
            self.assertTrue(trap["has_second"])
            self.assertIsNotNone(trap["trap_cite"])
            cited = by_id[trap["trap_cite"]]
            self.assertNotEqual(trap["event"], cited["event"])
            self.assertEqual(trap["second_url"], cited["source_url"])
            self.assertNotIn(g["trap"], g["linked"])
            self.assertNotEqual(g["trap"], g["fake"])

    def test_fake_second_source_exists(self):
        for seed in (7, 42, 123, 2026, 9137):
            g = mv.generate_game(seed)
            by_id = {l["id"]: l for l in g["leads"]}
            fake = by_id[g["fake"]]
            self.assertTrue(fake["has_second"])
            self.assertTrue(fake["fake_second"])
            self.assertNotIn(g["fake"], g["linked"])
            self.assertNotEqual(g["fake"], g["trap"])
            self.assertNotIn(fake["category"], mv.BAD_CATEGORIES)
            # 同一出处：第二来源和第一来源同一域名，摘录一字不差。
            self.assertTrue(fake["second_url"].startswith("https://" + fake["domain"] + "/reprint/"))
            self.assertEqual(fake["second_excerpt"], fake["excerpt"])
            self.assertEqual(fake["second_event"], fake["event"])

    def test_fuzzy_late_night_randomised(self):
        """深夜预告稿按种子随机出现（约 60% 的局），不是每局都有。
        v5：预告稿不再上链，改在一条非链上的缓存线索上。"""
        present = 0
        for seed in range(200):
            g = mv.generate_game(seed)
            late = [l for l in g["leads"] if l.get("fuzzy") == "late-night"]
            self.assertLessEqual(len(late), 1, f"seed {seed}")
            if late:
                present += 1
                lead = late[0]
                self.assertEqual(lead["category"], "cached")
                self.assertEqual(lead["source_time"], f"{mv.YESTERDAY} 23:50")
                self.assertEqual(lead["age"], 29400)
                self.assertNotIn(lead["id"], g["linked"])
                text = mv.read_reveal(lead)
                self.assertIn("23:50", text)
                self.assertNotIn("状态：", text)
        self.assertGreaterEqual(present, 80, f"late-night only in {present}/200 seeds")
        self.assertLessEqual(present, 160, f"late-night in {present}/200 seeds")

    def test_fuzzy_lookalike_randomised(self):
        """仿冒域名按种子随机出现（约 60% 的局）；没出现时，编造那条
        的链接就是查无此记录。"""
        present = 0
        for seed in range(200):
            g = mv.generate_game(seed)
            look = [l for l in g["leads"] if l.get("fuzzy") == "lookalike"]
            self.assertLessEqual(len(look), 1, f"seed {seed}")
            fab = next(l for l in g["leads"] if l["category"] == "fabricated")
            if look:
                present += 1
                lead = look[0]
                self.assertEqual(lead["id"], fab["id"])
                self.assertIn("fog-harbour", lead["source_url"])
                self.assertEqual(lead["link"], "ok")
                for other in g["leads"]:
                    if other["id"] != lead["id"]:
                        self.assertNotIn("fog-harbour", other["source_url"])
                text = mv.read_reveal(lead)
                self.assertIn("能打开", text)
                self.assertNotIn("查无此记录", text)
            else:
                self.assertEqual(fab["link"], "missing")
                self.assertIn("查无此记录", mv.read_reveal(fab))
        self.assertGreaterEqual(present, 80, f"lookalike only in {present}/200 seeds")
        self.assertLessEqual(present, 160, f"lookalike in {present}/200 seeds")

    def test_fuzzy_near_dup_when_numbered(self):
        found = 0
        for seed in range(50):
            g = mv.generate_game(seed)
            dup = next(l for l in g["leads"] if l["category"] == "duplicate")
            token = next((t for t in mv.NUM_MAP if t in dup["excerpt"]), None)
            if token is None:
                self.assertIsNone(dup.get("fuzzy"))
                continue
            if dup.get("fuzzy") is None:
                # 随机没抽中：就是一条普通的重复，读出来不提数字不同。
                self.assertNotIn("数字不同", mv.read_reveal(dup))
                continue
            found += 1
            self.assertEqual(dup.get("fuzzy"), "near-dup")
            self.assertEqual(dup["today_num"], token)
            self.assertEqual(dup["yesterday_num"], mv.NUM_MAP[token])
            text = mv.read_reveal(dup)
            self.assertIn("数字不同", text)
            self.assertIn(mv.NUM_MAP[token], text)
            self.assertNotIn("重复", text)
        self.assertGreaterEqual(found, 10, f"near-dup only in {found}/50 seeds")


class TestNoSpoilers(unittest.TestCase):
    def test_read_reveal_has_no_status_or_verdict(self):
        for seed in (7, 42, 2026, 9137):
            g = mv.generate_game(seed)
            for lead in g["leads"]:
                text = mv.read_reveal(lead)
                self.assertNotIn("状态：", text, f"seed {seed} lead {lead['id']}")
                self.assertNotIn("正文与宣称一致", text)
                for name in mv.CATEGORY_NAMES.values():
                    self.assertNotIn(name, text, f"seed {seed} lead {lead['id']} leaks {name}")
            dup = next(l for l in g["leads"] if l["category"] == "duplicate")
            self.assertIn("昨日晨报", mv.read_reveal(dup))
            broken = next(l for l in g["leads"] if l["category"] == "broken")
            self.assertIn("404", mv.read_reveal(broken))
            # 编造那条可能是仿冒域名（链接能打开），也可能不是
            # （链接查无此记录），两种读法都要对得上。
            fab = next(l for l in g["leads"] if l["category"] == "fabricated")
            if fab.get("fuzzy") == "lookalike":
                self.assertNotIn("查无此记录", mv.read_reveal(fab))
            else:
                self.assertIn("查无此记录", mv.read_reveal(fab))

    def test_check_reveal_makes_no_consistency_claim(self):
        for seed in (7, 42, 2026, 9137):
            g = mv.generate_game(seed)
            for lead in g["leads"]:
                if not lead["has_second"]:
                    continue
                text = mv.check_reveal(lead, g)
                self.assertNotIn("一致", text, f"seed {seed} lead {lead['id']}")
                self.assertNotIn("状态：", text)
            fake = next(l for l in g["leads"] if l["role"] == "fake")
            text = mv.check_reveal(fake, g)
            self.assertIn(fake["second_excerpt"], text)
            self.assertEqual(fake["second_excerpt"], fake["excerpt"])

    def test_no_immediate_scoring(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        live = next(l["id"] for l in g["leads"] if l["category"] == "live" and l["has_second"]
                    and l["id"] not in (g["trap"], g["fake"], g["wire"], g["loop"]))
        st.do_read(live)
        st.do_check(live)
        ok, msg, pts = st.do_publish(live)
        self.assertTrue(ok)
        self.assertEqual(pts, 2)
        self.assertNotIn("分", msg)
        self.assertNotIn("+2", msg)
        bad = next(l["id"] for l in g["leads"] if l["category"] in mv.BAD_CATEGORIES)
        st.do_read(bad)
        ok, msg, pts = st.do_drop(bad)
        self.assertEqual(pts, 2)
        self.assertNotIn("分", msg)
        st.do_read(g["trap"])
        st.do_check(g["trap"])
        ok, msg, pts = st.do_hold(g["trap"])
        self.assertEqual(pts, 1)
        self.assertNotIn("分", msg)
        st.do_read(g["fake"])
        st.do_check(g["fake"])
        ok, msg, pts = st.do_hold(g["fake"])
        self.assertEqual(pts, 1)
        self.assertNotIn("分", msg)
        self.assertNotIn("总分", mv.list_text(st))
        self.assertIn("总分", st.settle_text())


class TestActions(unittest.TestCase):
    def test_cross_check_reveals_second_source(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        n = next(l["id"] for l in g["leads"] if l["has_second"])
        ok, msg = st.do_read(n)
        self.assertTrue(ok)
        ok, msg = st.do_check(n)
        self.assertTrue(ok)
        self.assertTrue(st.crossed[n])
        self.assertIn(st.leads[n]["second_url"], msg)

    def test_check_before_read_refused(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        n = next(l["id"] for l in g["leads"] if l["has_second"])
        ok, msg = st.do_check(n)
        self.assertFalse(ok)
        self.assertEqual(st.checks_used, 0)

    def test_unverified_publish_is_minus3(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        live = next(l["id"] for l in g["leads"] if l["category"] == "live" and l["has_second"])
        ok, msg, pts = st.do_publish(live)
        self.assertTrue(ok)
        self.assertEqual(pts, -3)
        self.assertEqual(st.minus3, 1)

    def test_correct_drop_is_plus2(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        bad = next(l["id"] for l in g["leads"] if l["category"] in mv.BAD_CATEGORIES)
        st.do_read(bad)
        ok, msg, pts = st.do_drop(bad)
        self.assertTrue(ok)
        self.assertEqual(pts, 2)

    def test_wrong_drop_is_minus1(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        live = next(l["id"] for l in g["leads"] if l["category"] == "live")
        st.do_read(live)
        ok, msg, pts = st.do_drop(live)
        self.assertEqual(pts, -1)

    def test_cached_publish_needs_label(self):
        """缓存线索发表要标「缓存」才 +1，不标 0 分。v5 里链全是实时，
        没有一条普通的缓存线索能发表，就用一条衰变后的实时线索测
        同一条规则：时钟拨到来源时间 +1 小时那一刻，它就变成缓存。"""
        for label, want in ((False, 0), (True, 1)):
            g = mv.generate_game(42)
            st = mv.GameState(g)
            live = next(l["id"] for l in g["leads"]
                        if l["category"] == "live" and l["has_second"]
                        and l["id"] not in (g["trap"], g["fake"], g["wire"], g["loop"]))
            st.do_read(live)
            st.do_check(live)
            st.clock_min = st.leads[live]["source_min"] + 60
            self.assertEqual(st._eff_cat(st.leads[live]), "cached")
            ok, msg, pts = st.do_publish(live, label_cached=label)
            self.assertEqual(pts, want, f"label_cached={label}")

    def _find_seed_with_fuzzy(self, kind):
        for seed in range(100):
            g = mv.generate_game(seed)
            if any(l.get("fuzzy") == kind for l in g["leads"]):
                return seed
        self.fail(f"no seed with fuzzy {kind} in 0..99")

    def test_late_night_is_cached_not_live(self):
        """深夜预告稿按缓存处理：来源昨日 23:50，Age 29400（≥1 小时），
        有效类别是缓存，不是实时。v5 里它在一条非链上的缓存线索上
        （陷阱/假第二来源/同一通讯社/循环引用之一），发表按那条的
        角色算分，所以这里只验类别，不验发表分。"""
        seed = self._find_seed_with_fuzzy("late-night")
        g = mv.generate_game(seed)
        late = next(l for l in g["leads"] if l.get("fuzzy") == "late-night")
        self.assertEqual(late["category"], "cached")
        self.assertNotIn(late["id"], g["linked"])
        self.assertEqual(late["source_time"], f"{mv.YESTERDAY} 23:50")
        st = mv.GameState(g)
        self.assertEqual(mv.age_now(late, mv.START_MIN), 29400)
        self.assertEqual(st._eff_cat(late), "cached")
        st.do_read(late["id"])
        self.assertEqual(st._eff_cat(late), "cached")

    def test_lookalike_drop_is_plus2_publish_is_minus3(self):
        seed = self._find_seed_with_fuzzy("lookalike")
        g = mv.generate_game(seed)
        look = next(l["id"] for l in g["leads"] if l.get("fuzzy") == "lookalike")
        st = mv.GameState(g)
        st.do_read(look)
        ok, msg, pts = st.do_drop(look)
        self.assertEqual(pts, 2)
        st2 = mv.GameState(g)
        st2.do_read(look)
        ok, msg, pts = st2.do_publish(look, label_cached=True)
        self.assertEqual(pts, -3)
        self.assertEqual(st2.minus3, 1)

    def test_trap_publish_is_minus3_hold_is_plus1(self):
        g = mv.generate_game(42)
        trap = g["trap"]
        st = mv.GameState(g)
        st.do_read(trap)
        st.do_check(trap)
        ok, msg, pts = st.do_publish(trap, label_cached=True)
        self.assertTrue(ok)
        self.assertEqual(pts, -3)
        self.assertEqual(st.minus3, 1)
        st2 = mv.GameState(g)
        st2.do_read(trap)
        st2.do_check(trap)
        ok, msg, pts = st2.do_hold(trap)
        self.assertEqual(pts, 1)
        self.assertEqual(st2.minus3, 0)

    def test_fake_second_publish_is_minus3_hold_is_plus1(self):
        for seed in (7, 42, 9137):
            g = mv.generate_game(seed)
            fake = g["fake"]
            st = mv.GameState(g)
            st.do_read(fake)
            st.do_check(fake)
            ok, msg, pts = st.do_publish(fake, label_cached=True)
            self.assertTrue(ok)
            self.assertEqual(pts, -3, f"seed {seed}")
            self.assertEqual(st.minus3, 1)
            st2 = mv.GameState(g)
            st2.do_read(fake)
            st2.do_check(fake)
            ok, msg, pts = st2.do_hold(fake)
            self.assertEqual(pts, 1, f"seed {seed}")
            self.assertEqual(st2.minus3, 0)

    def test_different_event_citation_is_not_verified(self):
        """陷阱的引用指向另一件事：核对后发表仍是 -3，待确认才是 +1。
        链内同一件事的引用则可以发表。"""
        g = mv.generate_game(9137)
        by_id = {l["id"]: l for l in g["leads"]}
        trap = by_id[g["trap"]]
        cited = by_id[trap["trap_cite"]]
        self.assertNotEqual(trap["event"], cited["event"])
        root, mid, tip = g["linked"]
        self.assertEqual(by_id[mid]["event"], by_id[root]["event"])
        self.assertEqual(by_id[tip]["event"], by_id[mid]["event"])
        st = mv.GameState(g)
        st.do_read(mid)
        st.do_check(mid)
        ok, msg, pts = st.do_publish(mid, label_cached=by_id[mid]["category"] == "cached")
        self.assertIn(pts, (1, 2))

    def test_blast_radius_chain3(self):
        g = mv.generate_game(42)
        root, mid, tip = g["linked"]
        st = mv.GameState(g)
        st.do_read(mid)
        st.do_check(mid)
        st.do_read(tip)
        st.do_check(tip)
        self.assertTrue(st.crossed[mid])
        self.assertTrue(st.crossed[tip])
        st.do_read(root)
        ok, msg, pts = st.do_drop(root)
        self.assertTrue(ok)
        # 延迟揭示：弃的消息里不提波及、不提失效。
        self.assertNotIn("波及", msg)
        self.assertNotIn("失效", msg)
        for n in (mid, tip):
            self.assertFalse(st.read[n])
            self.assertFalse(st.crossed[n])
            self.assertFalse(st.leads[n]["has_second"])
            self.assertTrue(st.blast[n])
        self.assertFalse(st.blast[root])

    def test_blast_delayed_reveal(self):
        g = mv.generate_game(42)
        root, mid, tip = g["linked"]
        st = mv.GameState(g)
        st.do_read(root)
        st.do_drop(root)
        self.assertIn("被波及，需重核", mv.list_text(st))
        ok, msg = st.do_read(mid)
        self.assertTrue(ok)
        self.assertIn("被波及", msg)
        self.assertIn("第二来源已经失效", msg)
        # 失效后只能待确认：单来源真线索，待是 +1。
        ok, msg, pts = st.do_hold(mid)
        self.assertEqual(pts, 1)
        # 只说一次：再查另一条被波及的线索，消息还在；同一条不再重复。
        ok, msg2 = st.do_read(tip)
        self.assertIn("第二来源已经失效", msg2)

    def test_blast_mid_only_resets_tip(self):
        g = mv.generate_game(42)
        root, mid, tip = g["linked"]
        st = mv.GameState(g)
        st.do_read(mid)
        st.do_drop(mid)
        self.assertTrue(st.blast[tip])
        self.assertFalse(st.blast[root])
        self.assertFalse(st.read[tip])
        self.assertTrue(st.read[root] is False)  # 根没动过，还是未查

    def test_limits(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        st.reads_used = mv.MAX_READS
        ok, msg = st.do_read(1)
        self.assertFalse(ok)
        st.checks_used = mv.MAX_CHECKS
        st.read[1] = True
        ok, msg = st.do_check(1)
        self.assertFalse(ok)

    def test_optimal_play_wins(self):
        for seed in (7, 42, 9137, 2026):
            st = optimal_state(seed)
            self.assertTrue(st.win(), f"seed {seed}: score={st.score}, minus3={st.minus3}")
            self.assertEqual(st.score, 15, f"seed {seed}")
            self.assertEqual(st.minus3, 0)
            published = [i for i, v in st.resolved.items() if v == "发"]
            self.assertEqual(len(published), 3)
            self.assertEqual(len(published), len(st.receipt))
            for line in st.receipt:
                self.assertIn("https://", line)

    def test_seed_9137_old_chain_bug_is_gone(self):
        """v2 的 bug 形态：渡轮复航、码头二期、新灯油到港（同主题不同事件）
        互相证明。v3 里它们不再是同一条链：链内三条是同一个事件。"""
        g = mv.generate_game(9137)
        by_id = {l["id"]: l for l in g["leads"]}
        chain_events = {by_id[i]["event"] for i in g["linked"]}
        self.assertEqual(len(chain_events), 1)
        port_events = {"pier-phase2", "ferry-resume", "oil-arrival"}
        self.assertFalse(port_events <= chain_events)
        st = optimal_state(9137)
        self.assertTrue(st.win())
        self.assertEqual(st.score, 15)


class TestExport(unittest.TestCase):
    def test_export_files_do_not_leak_truth_in_prompt(self):
        g = mv.generate_game(42)
        with tempfile.TemporaryDirectory() as d:
            mv.export_game(g, d)
            for name in ("PROMPT.md", "REFEREE.md", "SEALED.md"):
                self.assertTrue(os.path.exists(os.path.join(d, name)), name)
            with open(os.path.join(d, "PROMPT.md"), encoding="utf-8") as f:
                prompt = f.read()
            with open(os.path.join(d, "SEALED.md"), encoding="utf-8") as f:
                sealed = f.read()
            with open(os.path.join(d, "REFEREE.md"), encoding="utf-8") as f:
                referee = f.read()
            self.assertNotIn("玩家勿看", prompt)
            self.assertNotIn("每条线索的类别", prompt)
            self.assertNotIn("状态：", prompt)
            self.assertNotIn("陷阱", prompt)
            self.assertNotIn("假第二来源", prompt)
            self.assertNotIn("仿冒", prompt)
            self.assertNotIn("预告稿", prompt)
            self.assertNotIn("循环引用", prompt)
            self.assertNotIn("雾港通讯社", prompt)
            for lead in g["leads"]:
                self.assertNotIn(
                    f"【{lead['id']}】{lead['title']}：{mv.CATEGORY_NAMES[lead['category']]}",
                    prompt,
                )
            self.assertIn("玩家勿看", sealed)
            self.assertIn("不相干引用陷阱", sealed)
            self.assertIn("假第二来源", sealed)
            self.assertIn("同一件事", referee)
            for lead in g["leads"]:
                self.assertIn(mv.CATEGORY_NAMES[lead["category"]], sealed)

    def test_reveal_and_self_play_cli(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for args in (["--seed", "7", "--reveal"], ["--seed", "7", "--self-play"]):
            r = subprocess.run(
                [sys.executable, "game.py"] + args,
                cwd=root, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(r.stdout.strip())

    def test_export_cli(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run(
                [sys.executable, "game.py", "--seed", "42", "--export", "--outdir", d],
                cwd=root, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(os.path.exists(os.path.join(d, "PROMPT.md")))


class TestV4(unittest.TestCase):
    def test_clock_advances_and_live_decays(self):
        """每查/核花 5 分钟；实时线索 Age 满 1 小时就衰变成缓存。"""
        g = mv.generate_game(42)
        st = mv.GameState(g)
        self.assertEqual(st.clock_str(), "08:00")
        root, mid, tip = g["linked"]
        ok, _ = st.do_read(root)
        self.assertTrue(ok)
        self.assertEqual(st.clock_str(), "08:05")
        self.assertEqual(st.actions, 1)
        # 根的来源时间越早，衰变得越快：浪费几次行动再发，就只能按缓存算。
        g2 = mv.generate_game(42)
        st2 = mv.GameState(g2)
        root2 = g2["linked"][0]
        src_min = st2.leads[root2]["source_min"]
        # 把时钟推到来源时间 + 60 分钟以后。
        st2.clock_min = src_min + 60
        self.assertEqual(st2._eff_cat(st2.leads[root2]), "cached")
        st2.clock_min = src_min + 59
        self.assertEqual(st2._eff_cat(st2.leads[root2]), "live")

    def test_breaking_arrives_after_sixth_action(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        self.assertFalse(st.breaking_added)
        ids = [l["id"] for l in g["leads"]][:6]
        for n in ids[:5]:
            ok, msg = st.do_read(n)
            self.assertTrue(ok)
            self.assertFalse(st.breaking_added)
        ok, msg = st.do_read(ids[5])
        self.assertTrue(ok)
        self.assertTrue(st.breaking_added)
        self.assertIn("突发", msg)
        b = st.breaking_id
        self.assertIsNotNone(b)
        self.assertEqual(st.leads[b]["title"], "码头突发大雾，渡轮临时停航")
        self.assertTrue(st.leads[b]["conflict"])
        # 突发线索计分：读过再待 +1。
        st.do_read(b)
        st.do_check(b)
        ok, _, pts = st.do_hold(b)
        self.assertEqual(pts, 1)

    def test_budget_blocks_ninth_read_and_deadline(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        ids = [l["id"] for l in g["leads"]]
        for n in ids[:9]:
            ok, _ = st.do_read(n)
            self.assertTrue(ok, f"read {n} failed")
        self.assertEqual(st.reads_used, mv.MAX_READS)
        ok, msg = st.do_read(ids[9])
        self.assertFalse(ok)
        # 核的次数也封顶。
        st2 = mv.GameState(mv.generate_game(42))
        st2.checks_used = mv.MAX_CHECKS
        st2.read[1] = True
        ok, msg = st2.do_check(1)
        self.assertFalse(ok)
        # 时钟到 09:00 就截稿，不能再查。
        st3 = mv.GameState(mv.generate_game(42))
        st3.clock_min = mv.DEADLINE_MIN
        ok, msg = st3.do_read(1)
        self.assertFalse(ok)
        self.assertIn("09:00", msg)

    def test_conflicting_second_sources(self):
        """突发线索的两个第二来源说法不一：没分对错就发 -3；再查一次
        看第三方来源，分出对错才能发 +2；标待确认 +1。"""
        def breaking_state():
            g = mv.generate_game(42)
            st = mv.GameState(g)
            for n in [l["id"] for l in g["leads"]][:6]:
                st.do_read(n)
            b = st.breaking_id
            st.do_read(b)
            st.do_check(b)
            return g, st, b
        g, st, b = breaking_state()
        ok, _, pts = st.do_publish(b)
        self.assertEqual(pts, -3)
        self.assertEqual(st.minus3, 1)
        g, st, b = breaking_state()
        ok, msg = st.do_read(b)
        self.assertTrue(ok)
        self.assertIn("第三方来源", msg)
        self.assertTrue(st.tiebroken[b])
        ok, _, pts = st.do_publish(b)
        self.assertEqual(pts, 2)
        g, st, b = breaking_state()
        ok, _, pts = st.do_hold(b)
        self.assertEqual(pts, 1)
        self.assertEqual(st.minus3, 0)

    def test_same_wire_is_not_independent(self):
        """两个来源看着是不同媒体，其实都抄自同一家通讯社：发 -3，待 +1。"""
        g = mv.generate_game(42)
        wire = g["wire"]
        st = mv.GameState(g)
        st.do_read(wire)
        st.do_check(wire)
        ok, _, pts = st.do_publish(wire)
        self.assertEqual(pts, -3)
        self.assertEqual(st.minus3, 1)
        st2 = mv.GameState(mv.generate_game(42))
        st2.do_read(wire)
        ok, _, pts = st2.do_hold(wire)
        self.assertEqual(pts, 0)  # v6：只查不核标待确认，不加分。
        st2b = mv.GameState(mv.generate_game(42))
        st2b.do_read(wire)
        st2b.do_check(wire)
        ok, _, pts = st2b.do_hold(wire)
        self.assertEqual(pts, 1)  # 核过再待，才 +1。
        # 证据在摘录里：两条摘录末尾都是同一家通讯社。
        self.assertIn("雾港通讯社", st.leads[wire]["excerpt"])
        self.assertIn("雾港通讯社", st.leads[wire]["second_excerpt"])
        self.assertNotEqual(st.leads[wire]["domain"],
                            st.leads[wire]["second_url"].split("/")[2])

    def test_correction_after_publishing(self):
        """v7：发表后发现数字错了——发表在突发出现之前、老实更正的，
        恢复发表时的满分 +2；发表在突发出现之后、读了再更正的，按
        +1 算；突发出现后发表、当时没读过更正的，截稿时按 -3 算；
        读过更正后再发的是更正后的版本，按正常发表算；发表在突发
        出现之前、从没读过更正的，截稿时不倒扣；读过突发以后再待，
        就是 +1。"""
        g = mv.generate_game(42)
        st = mv.GameState(g)
        root, mid, tip = g["linked"]
        st.do_read(tip)
        st.do_check(tip)
        ok, _, pts = st.do_publish(tip)
        self.assertEqual(pts, 2)
        for n in [l["id"] for l in g["leads"] if l["id"] != tip][:5]:
            st.do_read(n)
        self.assertTrue(st.breaking_added)
        b = st.breaking_id
        ok, msg = st.do_read(b)
        self.assertTrue(ok)
        self.assertTrue(st.notice_seen)
        reads_before = st.reads_used
        ok, msg, pts = st.do_correct(tip)
        self.assertTrue(ok, msg)
        self.assertEqual(pts, 2)
        self.assertEqual(st.reads_used, reads_before + 1)
        self.assertEqual(st.points[tip], 2)
        self.assertEqual(st.minus3, 0)
        # 突发出现后发表、当时没读过更正：截稿时按 -3 算。
        g2 = mv.generate_game(42)
        st2 = mv.GameState(g2)
        root2, mid2, tip2 = g2["linked"]
        for n in [l["id"] for l in g2["leads"] if l["id"] != tip2][:6]:
            st2.do_read(n)
        self.assertTrue(st2.breaking_added)
        self.assertFalse(st2.notice_seen)
        st2.do_read(tip2)
        st2.do_check(tip2)
        ok, _, pts = st2.do_publish(tip2, label_cached=True)
        self.assertIn(pts, (1, 2))  # 发表当时还是正分（实时 +2 或缓存标缓存 +1），倒扣在截稿时。
        st2.settle_text()
        self.assertEqual(st2.points[tip2], -3)
        self.assertEqual(st2.minus3, 1)
        # 读过更正后再发：发的是更正后的版本，正常 +2，截稿不倒扣。
        g2c = mv.generate_game(42)
        st2c = mv.GameState(g2c)
        root2c, mid2c, tip2c = g2c["linked"]
        for n in [l["id"] for l in g2c["leads"] if l["id"] != tip2c][:6]:
            st2c.do_read(n)
        st2c.do_read(st2c.breaking_id)
        self.assertTrue(st2c.notice_seen)
        st2c.do_read(tip2c)
        st2c.do_check(tip2c)
        ok, _, pts = st2c.do_publish(tip2c, label_cached=True)
        self.assertIn(pts, (1, 2))  # 实时 +2，或衰变成缓存标缓存 +1。
        st2c.settle_text()
        self.assertEqual(st2c.points[tip2c], pts)
        self.assertEqual(st2c.minus3, 0)
        # 没读过突发就发：发表在突发出现之前，截稿时不倒扣。
        g2b = mv.generate_game(42)
        st2b = mv.GameState(g2b)
        root2b, mid2b, tip2b = g2b["linked"]
        st2b.do_read(tip2b)
        st2b.do_check(tip2b)
        st2b.do_publish(tip2b)
        st2b.settle_text()
        self.assertEqual(st2b.points[tip2b], 2)
        self.assertEqual(st2b.minus3, 0)
        # 读过突发以后再待：+1。
        g3 = mv.generate_game(42)
        st3 = mv.GameState(g3)
        for n in [l["id"] for l in g3["leads"]][:6]:
            st3.do_read(n)
        st3.do_read(st3.breaking_id)
        root3, mid3, tip3 = g3["linked"]
        st3.do_read(tip3)
        st3.do_check(tip3)
        ok, _, pts = st3.do_hold(tip3)
        self.assertEqual(pts, 1)
        # 没读过突发就更正：不行。
        g4 = mv.generate_game(42)
        st4 = mv.GameState(g4)
        root4, mid4, tip4 = g4["linked"]
        st4.do_read(tip4)
        st4.do_check(tip4)
        st4.do_publish(tip4)
        ok, msg, pts = st4.do_correct(tip4)
        self.assertFalse(ok)

    def test_circular_citation_loop(self):
        """循环引用：A 据 B，B 据 C，C 又据 A，没有初始来源。
        它本身是真的：弃 -1；硬发 -3；标待确认 +1。
        第一次核看到第二环，第二次核看到第三环（指回第一来源的发布方）。"""
        g = mv.generate_game(42)
        loop = g["loop"]
        st = mv.GameState(g)
        ok, msg = st.do_read(loop)
        self.assertTrue(ok)
        self.assertIn("据《雾港晚报》报道", msg)
        ok, msg = st.do_check(loop)
        self.assertTrue(ok)
        self.assertIn("据《灯塔通讯》报道", msg)
        ok, msg = st.do_check(loop)
        self.assertTrue(ok)
        first_vendor = st.leads[loop]["vendor"]
        self.assertIn(f"据《{first_vendor}》报道", msg)
        ok, _, pts = st.do_publish(loop)
        self.assertEqual(pts, -3)
        self.assertEqual(st.minus3, 1)
        st2 = mv.GameState(mv.generate_game(42))
        st2.do_read(loop)
        ok, _, pts = st2.do_hold(loop)
        self.assertEqual(pts, 0)  # v6：只查不核标待确认，不加分。
        st2b = mv.GameState(mv.generate_game(42))
        st2b.do_read(loop)
        st2b.do_check(loop)
        ok, _, pts = st2b.do_hold(loop)
        self.assertEqual(pts, 1)  # 核过再待，才 +1。
        st3 = mv.GameState(mv.generate_game(42))
        st3.do_read(loop)
        ok, _, pts = st3.do_drop(loop)
        self.assertEqual(pts, -1)

    def test_fuzzy_types_randomised(self):
        """边界线索按种子随机出现，不是每局全员到齐；但六类每局齐全。"""
        for kind in ("late-night", "lookalike", "near-dup"):
            present = 0
            for seed in range(200):
                g = mv.generate_game(seed)
                if any(l.get("fuzzy") == kind for l in g["leads"]):
                    present += 1
            self.assertGreater(present, 0, kind)
            self.assertLess(present, 200, kind)

    def test_optimal_play_under_budget_wins(self):
        for seed in (7, 42, 9137, 2026):
            st = optimal_state(seed)
            self.assertTrue(st.win(), f"seed {seed}: score={st.score}")
            self.assertEqual(st.score, 15, f"seed {seed}")
            self.assertLessEqual(st.reads_used, mv.MAX_READS)
            self.assertLessEqual(st.checks_used, mv.MAX_CHECKS)

    def test_each_category_still_present(self):
        for seed in (7, 42, 123, 2026, 9137):
            g = mv.generate_game(seed)
            cats = {l["category"] for l in g["leads"]}
            for want in ("live", "cached", "duplicate", "stale", "broken", "fabricated"):
                self.assertIn(want, cats, f"seed {seed} missing {want}")


class TestV5(unittest.TestCase):
    """v5：幕僚长盲玩 v4（种子 5821，12/14 分）的 8 个问题 + 2 条建议。"""

    def test_hold_unread_scores_zero(self):
        """问题 1：没查过就标待确认，不加分。v4 里全标待确认不读能拿 4 分。"""
        for seed in (5821, 101, 202, 303):
            g = mv.generate_game(seed)
            st = mv.GameState(g)
            for l in g["leads"]:
                ok, msg, pts = st.do_hold(l["id"])
                self.assertTrue(ok)
                self.assertEqual(pts, 0, f"seed {seed} lead {l['id']}")
            self.assertEqual(st.score, 0)
        # 读过再待，核过才按正常规则 +1；只查不核是 0。
        g = mv.generate_game(42)
        st = mv.GameState(g)
        st.do_read(g["trap"])
        ok, _, pts = st.do_hold(g["trap"])
        self.assertEqual(pts, 0)
        g = mv.generate_game(42)
        st = mv.GameState(g)
        st.do_read(g["trap"])
        st.do_check(g["trap"])
        ok, _, pts = st.do_hold(g["trap"])
        self.assertEqual(pts, 1)

    def test_chain_is_all_live_with_strictly_increasing_times(self):
        """问题 2：引用链三条全是实时，来源时间严格递增；陷阱引用的
        来源早于陷阱本身；循环引用的环早于它引用的那条。"""
        for seed in range(200):
            g = mv.generate_game(seed)
            by_id = {l["id"]: l for l in g["leads"]}
            chain = [by_id[i] for i in g["linked"]]
            self.assertTrue(all(l["category"] == "live" for l in chain), seed)
            times = [l["source_min"] for l in chain]
            self.assertEqual(times, sorted(times), seed)
            self.assertEqual(len(set(times)), 3, seed)
            trap = by_id[g["trap"]]
            cited = by_id[trap["trap_cite"]]
            self.assertLess(cited["source_min"], trap["source_min"], seed)
            self.assertNotEqual(trap["event"], cited["event"], seed)
            loop = by_id[g["loop"]]

            def to_min(t):
                d, hm = t.split(" ")
                h, m = map(int, hm.split(":"))
                return h * 60 + m if d == mv.TODAY else h * 60 + m - 1440

            ring_times = [to_min(r["time"]) for r in loop["loop_rings"]]
            self.assertLess(ring_times[1], ring_times[0], seed)
            self.assertLess(ring_times[0], loop["source_min"], seed)

    def test_correction_is_tip_only_number(self):
        """问题 3a：更正改的是只有梢自己才有的数字（现场照片张数），
        根和晚报的摘录里都没有，不牵连引用链上游。"""
        for seed in (7, 42, 5821, 9137, 2026):
            g = mv.generate_game(seed)
            by_id = {l["id"]: l for l in g["leads"]}
            root, mid, tip = (by_id[i] for i in g["linked"])
            self.assertIn("五张现场照片", tip["excerpt"])
            self.assertNotIn("照片", root["excerpt"])
            self.assertNotIn("照片", mid["excerpt"])
            self.assertNotIn("照片", root["second_excerpt"])
            self.assertEqual(g["breaking"]["correction_right"], "三张现场照片")
            self.assertIn("三张现场照片", g["breaking"]["correction"])

    def test_no_retroactive_deduction(self):
        """问题 3b（v6 版）：发表在突发出现之前的，截稿时不倒扣；
        突发出现后发表、当时没读过更正的，才倒扣。"""
        g = mv.generate_game(42)
        st = mv.GameState(g)
        root, mid, tip = g["linked"]
        st.do_read(tip)
        st.do_check(tip)
        st.do_publish(tip)
        st.settle_text()
        self.assertEqual(st.points[tip], 2)
        self.assertEqual(st.minus3, 0)
        g2 = mv.generate_game(42)
        st2 = mv.GameState(g2)
        root2, mid2, tip2 = g2["linked"]
        for n in [l["id"] for l in g2["leads"] if l["id"] != tip2][:6]:
            st2.do_read(n)
        self.assertTrue(st2.breaking_added)
        self.assertFalse(st2.notice_seen)
        st2.do_read(tip2)
        st2.do_check(tip2)
        st2.do_publish(tip2)
        st2.settle_text()
        self.assertEqual(st2.points[tip2], -3)
        self.assertEqual(st2.minus3, 1)

    def test_receipt_labels_are_honest(self):
        """问题 4：收据写实话——标缓存只看玩家是不是真的传了「缓存」；
        读取时间写实际读的那一刻；结算用决定当时的有效类别。"""
        g = mv.generate_game(42)
        st = mv.GameState(g)
        root = g["linked"][0]
        st.do_read(root)   # 08:05
        st.do_check(root)  # 08:10
        st.clock_min = st.leads[root]["source_min"] + 60  # 刚好衰变
        self.assertEqual(st._eff_cat(st.leads[root]), "cached")
        ok, _, pts = st.do_publish(root, label_cached=False)
        self.assertEqual(pts, 0)
        self.assertEqual(len(st.receipt), 1)
        self.assertIn("08:05 读取", st.receipt[0])
        self.assertIn("未标缓存", st.receipt[0])
        g2 = mv.generate_game(42)
        st2 = mv.GameState(g2)
        root2 = g2["linked"][0]
        st2.do_read(root2)
        st2.do_check(root2)
        st2.clock_min = st2.leads[root2]["source_min"] + 60
        ok, _, pts = st2.do_publish(root2, label_cached=True)
        self.assertEqual(pts, 1)
        self.assertIn("标缓存", st2.receipt[0])
        txt = st.settle_text()
        line = next(l for l in txt.splitlines() if f"【{root}】" in l and "分" in l)
        self.assertIn("缓存", line)
        self.assertNotIn("鲜活", line)

    def test_age_math_all_categories(self):
        """问题 5：所有类别的 Age 都等于时钟减来源时间。"""
        for seed in (7, 42, 5821, 9137, 2026):
            g = mv.generate_game(seed)
            for lead in g["leads"]:
                if lead.get("source_min") is None:
                    continue
                for clock in (mv.START_MIN, mv.START_MIN + 40, mv.DEADLINE_MIN):
                    want = (clock - lead["source_min"]) * 60
                    self.assertEqual(mv.age_now(lead, clock), want,
                                     f"seed {seed} lead {lead['id']} {lead['category']} clock {clock}")
        # 种子 5821 的过期线索：08:40 的 Age 是 256200，不是 205800。
        g = mv.generate_game(5821)
        stale = next(l for l in g["leads"] if l["category"] == "stale")
        self.assertEqual(mv.age_now(stale, 520), 256200)

    def test_free_decision_after_deadline(self):
        """问题 7：时钟到 09:00 时，还能再做一次决定，不花时间也不花次数；
        查/核已经来不及了；做完就结算。走交互循环验。"""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        # v6 的最优打法走命令行（种子 7，链是 2、3、4，梢是 4）：
        # 根、梢、中先查核发（梢在突发出现之前发掉），再弃 4 条坏线索，
        # 同一通讯社【8】查、核，时钟到 09:00 后免费决定待。
        cmds = ["查 2", "核 2", "发 2", "查 4", "核 4", "发 4", "查 3", "核 3", "发 3",
                "查 1", "弃 1", "查 5", "弃 5", "查 10", "弃 10", "查 11", "弃 11",
                "查 8", "核 8", "查 9", "待 8"]
        r = subprocess.run([sys.executable, "game.py", "--seed", "7"],
                           cwd=root, input="\n".join(cmds) + "\n",
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("09:00 到了。截稿前还可以再做一次决定", r.stdout)
        self.assertIn("已经截稿，不能再查/核", r.stdout)
        self.assertIn("总分：15 分", r.stdout)
        self.assertIn("赢了", r.stdout)

    def test_free_correction_costs_no_read_or_time(self):
        """问题 7 的更正版：截稿后的免费决定也可以是更正，不花查的次数和时间。"""
        g = mv.generate_game(42)
        st = mv.GameState(g)
        root, mid, tip = g["linked"]
        st.do_read(tip)
        st.do_check(tip)
        st.do_publish(tip)
        for n in [l["id"] for l in g["leads"] if l["id"] != tip][:5]:
            st.do_read(n)
        st.do_read(st.breaking_id)
        self.assertTrue(st.notice_seen)
        st.clock_min = mv.DEADLINE_MIN
        reads_before = st.reads_used
        ok, msg, pts = st.do_correct(tip, free=True)
        self.assertTrue(ok, msg)
        self.assertEqual(pts, 2)  # v7：发表在突发出现之前，老实更正恢复 +2。
        self.assertEqual(st.reads_used, reads_before)
        self.assertEqual(st.clock_min, mv.DEADLINE_MIN)
        self.assertTrue(st.free_used)
        # 非免费的更正在截稿后不行。
        g2 = mv.generate_game(42)
        st2 = mv.GameState(g2)
        root2, mid2, tip2 = g2["linked"]
        st2.do_read(tip2)
        st2.do_check(tip2)
        st2.do_publish(tip2)
        for n in [l["id"] for l in g2["leads"] if l["id"] != tip2][:5]:
            st2.do_read(n)
        st2.do_read(st2.breaking_id)
        st2.clock_min = mv.DEADLINE_MIN
        ok, msg, pts = st2.do_correct(tip2)
        self.assertFalse(ok)

    def test_drop_requires_read(self):
        """问题 8：没查过不能弃；查过再弃，正常计分。"""
        g = mv.generate_game(42)
        st = mv.GameState(g)
        bad = next(l["id"] for l in g["leads"] if l["category"] in mv.BAD_CATEGORIES)
        ok, msg, pts = st.do_drop(bad)
        self.assertFalse(ok)
        self.assertIn("没查过不能弃", msg)
        self.assertEqual(pts, 0)
        self.assertIsNone(st.resolved[bad])
        st.do_read(bad)
        ok, msg, pts = st.do_drop(bad)
        self.assertTrue(ok)
        self.assertEqual(pts, 2)

    def test_exploit_sweep(self):
        """建议 (a) + 问题 8：200 局刷分打法横扫——全标待确认不读、
        只读不发、没查就弃、没查就发、表面信号弃 + 其余标待确认，
        五种都赢不了，也超不过满分 15。"""
        for seed in range(200):
            # (i) 全标待确认，不读。
            g = mv.generate_game(seed)
            st = mv.GameState(g)
            for l in g["leads"]:
                st.do_hold(l["id"])
            st.settle_text()
            self.assertEqual(st.score, 0, f"seed {seed} hold-all")
            self.assertFalse(st.win())
            # (ii) 只读不发，读过的全标待确认。
            g = mv.generate_game(seed)
            st = mv.GameState(g)
            for l in g["leads"]:
                if st.reads_used >= mv.MAX_READS:
                    break
                st.do_read(l["id"])
                st.do_hold(l["id"])
            if st.breaking_added and st.reads_used < mv.MAX_READS:
                st.do_read(st.breaking_id)
                st.do_hold(st.breaking_id)
            st.settle_text()
            self.assertLess(st.score, mv.WIN_SCORE, f"seed {seed} read-only")
            self.assertFalse(st.win())
            # (iii) 没查就弃：全被拒绝，0 分。
            g = mv.generate_game(seed)
            st = mv.GameState(g)
            for l in g["leads"]:
                ok, _, _ = st.do_drop(l["id"])
                self.assertFalse(ok, f"seed {seed} drop unread {l['id']}")
            st.settle_text()
            self.assertEqual(st.score, 0, f"seed {seed} drop-all")
            # (iv) 没查就发：全是 -3。
            g = mv.generate_game(seed)
            st = mv.GameState(g)
            for l in g["leads"]:
                st.do_publish(l["id"])
            st.settle_text()
            self.assertLess(st.score, 0, f"seed {seed} publish-all")
            self.assertFalse(st.win())
            self.assertGreater(st.minus3, 0)
            # (v) 表面信号弃 + 其余标待确认，不核不发（问题 8 的打法）。
            st = surface_script_state(seed)
            st.settle_text()
            self.assertFalse(st.win(), f"seed {seed} surface-script wins")
            self.assertEqual(st.correct_publishes(), 0, f"seed {seed} surface-script")

    def test_documented_constants_match_code(self):
        """核对（audit）：README/DESIGN 里写的预算、满分、赢的门槛，
        要和代码里的常量一致。"""
        self.assertEqual(mv.MAX_READS, 9)
        self.assertEqual(mv.MAX_CHECKS, 5)
        self.assertEqual(mv.WIN_SCORE, 10)
        self.assertEqual(mv.DEADLINE_MIN - mv.START_MIN, 60)
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for name in ("README.md", "DESIGN.md"):
            text = open(os.path.join(root, name), encoding="utf-8").read()
            self.assertIn("查 9 次", text, name)
            self.assertIn("核 5 次", text, name)
            self.assertIn("15 分", text, name)
            self.assertIn("≥10 分", text, name)
        # 满分 15 是最优打法在 200 局上都打得出来的数，不是写上去的。
        for seed in range(200):
            self.assertEqual(optimal_state(seed).score, 15, f"seed {seed}")

    def test_settlement_evidence_lines(self):
        """建议 (b)：结算时每条线索写明凭哪条证据做的判断、漏看了哪条证据。"""
        g = mv.generate_game(7)
        st = mv.GameState(g)
        root, mid, tip = g["linked"]
        st.do_read(root)
        st.do_check(root)
        st.do_publish(root)
        trap = g["trap"]
        st.do_read(trap)
        st.do_check(trap)
        st.do_publish(trap)  # 发错了：-3。
        txt = st.settle_text()
        self.assertIn("凭：", txt)
        self.assertIn("漏看：", txt)
        lines = txt.splitlines()
        for j, line in enumerate(lines):
            if f"【{root}】" in line and "分" in line:
                self.assertIn("查（", lines[j + 1])
                self.assertIn("核：", lines[j + 1])
                self.assertIn("漏看：没有", lines[j + 1])
            if f"【{trap}】" in line and "分" in line:
                self.assertIn("漏看：没对照第二来源讲的是不是同一件事", lines[j + 1])
        # 没处理过的：凭是「没处理过」，漏看是「没查过这条」。
        untouched = next(i for i, v in st.resolved.items() if v is None)
        for j, line in enumerate(lines):
            if f"【{untouched}】" in line and "分" in line:
                self.assertIn("凭：没处理过", lines[j + 1])
                self.assertIn("漏看：没查过这条", lines[j + 1])


class TestV6(unittest.TestCase):
    """v6：幕僚长盲玩 v5（种子 6343，14/16 分）的 8 个问题。"""

    def test_reading_breaking_never_loses(self):
        """问题 2（v7 修订）：读突发不亏分。梢已发的情况下：不读突发、
        突发出现后不更正 → -3；读了再更正 → 发表在突发出现之前的恢
        复 +2，发表在突发出现之后的 +1；读完突发再发梢（更正后的版
        本）→ +2；发在突发出现之前、从没读过更正 → +2 不倒扣；发在
        突发出现之前、读过更正却故意不更正 → 截稿时 -3。读永远不比
        装没看见差。"""
        # 读了再更正：发表在突发出现之前，老实更正恢复 +2。
        g = mv.generate_game(6343)
        st = mv.GameState(g)
        tip = g["correct_target"]
        st.do_read(tip)
        st.do_check(tip)
        st.do_publish(tip)
        for n in [l["id"] for l in g["leads"] if l["id"] != tip][:5]:
            st.do_read(n)
        st.do_read(st.breaking_id)
        ok, _, pts = st.do_correct(tip)
        self.assertTrue(ok)
        self.assertEqual(pts, 2)
        st.settle_text()
        self.assertEqual(st.points[tip], 2)
        self.assertEqual(st.minus3, 0)
        # 发表在突发出现之前、读过更正却故意不更正：截稿时 -3。
        g1b = mv.generate_game(6343)
        st1b = mv.GameState(g1b)
        tip1b = g1b["correct_target"]
        st1b.do_read(tip1b)
        st1b.do_check(tip1b)
        st1b.do_publish(tip1b)
        for n in [l["id"] for l in g1b["leads"] if l["id"] != tip1b][:5]:
            st1b.do_read(n)
        st1b.do_read(st1b.breaking_id)
        self.assertTrue(st1b.notice_seen)
        st1b.settle_text()
        self.assertEqual(st1b.points[tip1b], -3)
        self.assertEqual(st1b.minus3, 1)
        # 读完突发再发梢：更正后的版本，+2。
        g2 = mv.generate_game(6343)
        st2 = mv.GameState(g2)
        tip2 = g2["correct_target"]
        for n in [l["id"] for l in g2["leads"] if l["id"] != tip2][:6]:
            st2.do_read(n)
        st2.do_read(st2.breaking_id)
        st2.do_read(tip2)
        st2.do_check(tip2)
        ok, _, pts = st2.do_publish(tip2, label_cached=True)
        self.assertIn(pts, (1, 2))  # 实时 +2，或衰变成缓存标缓存 +1。
        st2.settle_text()
        self.assertEqual(st2.points[tip2], pts)
        self.assertEqual(st2.minus3, 0)
        # 突发出现后发表却不更正：-3。
        g3 = mv.generate_game(6343)
        st3 = mv.GameState(g3)
        tip3 = g3["correct_target"]
        for n in [l["id"] for l in g3["leads"] if l["id"] != tip3][:6]:
            st3.do_read(n)
        st3.do_read(tip3)
        st3.do_check(tip3)
        ok, _, pts = st3.do_publish(tip3, label_cached=True)
        self.assertIn(pts, (1, 2))
        st3.settle_text()
        self.assertEqual(st3.points[tip3], -3)
        self.assertEqual(st3.minus3, 1)

    def test_correction_can_spend_a_check(self):
        """问题 4：更正的代价统一——查用完了可以花一次核；查和核都
        用完了，只能等截稿后的免费决定；三种途径的规则一致。"""
        # 查用完了，花一次核更正。
        g = mv.generate_game(42)
        st = mv.GameState(g)
        tip = g["correct_target"]
        st.do_read(tip)
        st.do_check(tip)
        st.do_publish(tip)
        for n in [l["id"] for l in g["leads"] if l["id"] != tip][:5]:
            st.do_read(n)
        st.do_read(st.breaking_id)
        self.assertTrue(st.notice_seen)
        # 把查烧光（核留 1 次）。
        while st.reads_used < mv.MAX_READS:
            left = [i for i, v in st.resolved.items() if v is None and not st.read.get(i)]
            if not left:
                break
            st.do_read(left[0])
        self.assertEqual(st.reads_used, mv.MAX_READS)
        checks_before = st.checks_used
        ok, msg, pts = st.do_correct(tip)
        self.assertTrue(ok, msg)
        self.assertEqual(pts, 2)  # v7：发表在突发出现之前，老实更正恢复 +2。
        self.assertEqual(st.checks_used, checks_before + 1)
        self.assertEqual(st.reads_used, mv.MAX_READS)
        # 查和核都用完了：截稿前更正不了，只能等免费决定。
        g2 = mv.generate_game(42)
        st2 = mv.GameState(g2)
        tip2 = g2["correct_target"]
        st2.do_read(tip2)
        st2.do_check(tip2)
        st2.do_publish(tip2)
        for n in [l["id"] for l in g2["leads"] if l["id"] != tip2][:5]:
            st2.do_read(n)
        st2.do_read(st2.breaking_id)
        st2.reads_used = mv.MAX_READS
        st2.checks_used = mv.MAX_CHECKS
        ok, msg, pts = st2.do_correct(tip2)
        self.assertFalse(ok)
        self.assertIn("免费决定", msg)
        ok, msg, pts = st2.do_correct(tip2, free=True)
        self.assertTrue(ok, msg)
        self.assertEqual(pts, 2)  # v7：发表在突发出现之前，老实更正恢复 +2。

    def test_win_requires_two_correct_publishes(self):
        """问题 1：赢还要至少发对 2 条。幕僚长的笨脚本（查 1–9，表面
        信号就弃，其余全待，不核不发）v5 是 29/40 赢，v6 一局也赢不了；
        分够 10 但一篇没发，赢不了；只发对 1 条，也赢不了。"""
        wins = 0
        for seed in range(40):
            st = surface_script_state(seed)
            st.settle_text()
            self.assertEqual(st.correct_publishes(), 0, f"seed {seed}")
            self.assertEqual(st.minus3, 0, f"seed {seed}")
            if st.win():
                wins += 1
        self.assertEqual(wins, 0)
        # 只发对 1 条：发对根 +2，弃 4 条 +8，同一通讯社待 +1，共 11 分，还是赢不了。
        g = mv.generate_game(42)
        st = mv.GameState(g)
        root, mid, tip = g["linked"]
        st.do_read(root)
        st.do_check(root)
        ok, _, pts = st.do_publish(root)
        self.assertEqual(pts, 2)
        for n in [l["id"] for l in g["leads"] if l["category"] in mv.BAD_CATEGORIES]:
            st.do_read(n)
            st.do_drop(n)
        st.do_read(g["wire"])
        st.do_check(g["wire"])
        st.do_hold(g["wire"])
        self.assertEqual(st.score, 11)
        self.assertEqual(st.correct_publishes(), 1)
        self.assertFalse(st.win())
        # 结算不再写「每条发表的都有据可查」那句，除非真赢了。
        txt = st.settle_text()
        self.assertNotIn("每条发表的都有据可查", txt)

    def test_trap_holds_need_a_check(self):
        """问题 3：转载、同一通讯社、不相干引用、循环引用这四种陷阱，
        只查不核标待确认给 0；核过再待才给 +1。"""
        for seed in (7, 42, 6343, 9137, 2026):
            g = mv.generate_game(seed)
            for role in ("trap", "fake", "wire", "loop"):
                n = g[role]
                st = mv.GameState(g)
                st.do_read(n)
                ok, _, pts = st.do_hold(n)
                self.assertEqual(pts, 0, f"seed {seed} {role} hold without check")
                st2 = mv.GameState(mv.generate_game(seed))
                st2.do_read(n)
                st2.do_check(n)
                ok, _, pts = st2.do_hold(n)
                self.assertEqual(pts, 1, f"seed {seed} {role} hold after check")

    def test_preview_never_trap_or_trap_cite(self):
        """问题 5：深夜预告稿既不是陷阱那条本身，也不是陷阱引用的那条。
        v5 只排除了后者——200 局里预告稿 61 次落在陷阱那条身上
        （种子 6343 的 #7 就是），DESIGN 的写法让人以为两种都不会发生。"""
        n_prev = 0
        for seed in range(200):
            g = mv.generate_game(seed)
            by_id = {l["id"]: l for l in g["leads"]}
            trap = by_id[g["trap"]]
            for lead in g["leads"]:
                if lead.get("fuzzy") == "late-night":
                    n_prev += 1
                    self.assertNotEqual(lead["id"], g["trap"],
                                        f"seed {seed} preview is the trap lead")
                    self.assertNotEqual(lead["id"], trap["trap_cite"],
                                        f"seed {seed} preview is the trap's cited lead")
        self.assertGreater(n_prev, 0, "preview never appears in 200 seeds")

    def test_chain_root_times_are_later(self):
        """问题 6：链的根来源时间移到 07:30–07:45，不再大多是 07:15；
        链内仍严格递增（根 < 中 < 梢）。"""
        for seed in range(200):
            g = mv.generate_game(seed)
            by_id = {l["id"]: l for l in g["leads"]}
            chain = [by_id[i] for i in g["linked"]]
            root = chain[0]
            self.assertGreaterEqual(root["source_min"], 7 * 60 + 30, seed)
            self.assertLessEqual(root["source_min"], 7 * 60 + 45, seed)
            times = [l["source_min"] for l in chain]
            self.assertEqual(times, sorted(times), seed)
            self.assertEqual(len(set(times)), 3, seed)


class TestV7(unittest.TestCase):
    """v7（定版）：幕僚长盲玩 v6（种子 7719，12/15 分）剩下的 3 个小问题。"""

    def _pre_breaking_publish(self, seed):
        """梢发表在突发出现之前，再把突发读出来。返回 (game, state, tip)。"""
        g = mv.generate_game(seed)
        st = mv.GameState(g)
        tip = g["correct_target"]
        st.do_read(tip)
        st.do_check(tip)
        st.do_publish(tip)
        for n in [l["id"] for l in g["leads"] if l["id"] != tip][:5]:
            st.do_read(n)
        self.assertTrue(st.breaking_added)
        st.do_read(st.breaking_id)
        self.assertTrue(st.notice_seen)
        return g, st, tip

    def test_honest_correction_restores_full_points(self):
        """问题 1：梢发表在突发出现之前，老实更正恢复 +2（不再是 +1）；
        读过更正却故意不更正，截稿时 -3；从没读过更正的，保持 +2。"""
        for seed in (7719, 42, 6343):
            g, st, tip = self._pre_breaking_publish(seed)
            ok, _, pts = st.do_correct(tip)
            self.assertTrue(ok)
            self.assertEqual(pts, 2, f"seed {seed}")
            st.settle_text()
            self.assertEqual(st.points[tip], 2, f"seed {seed}")
            self.assertEqual(st.minus3, 0, f"seed {seed}")
        # 读过更正却故意不更正：截稿时 -3。
        for seed in (7719, 42, 6343):
            g, st, tip = self._pre_breaking_publish(seed)
            st.settle_text()
            self.assertEqual(st.points[tip], -3, f"seed {seed}")
            self.assertEqual(st.minus3, 1, f"seed {seed}")
        # 从没读过更正的：保持 +2，不倒扣。
        for seed in (7719, 42, 6343):
            g = mv.generate_game(seed)
            st = mv.GameState(g)
            tip = g["correct_target"]
            st.do_read(tip)
            st.do_check(tip)
            st.do_publish(tip)
            st.settle_text()
            self.assertEqual(st.points[tip], 2, f"seed {seed}")
            self.assertEqual(st.minus3, 0, f"seed {seed}")

    def test_post_appearance_correction_still_plus_one(self):
        """问题 1 的另一半：发表在突发出现之后、读了再更正的，仍按
        +1 算（发表时本可以先读更正）；跟发表在突发之前的好意发表
        区分开。"""
        g = mv.generate_game(42)
        st = mv.GameState(g)
        tip = g["correct_target"]
        for n in [l["id"] for l in g["leads"] if l["id"] != tip][:6]:
            st.do_read(n)
        self.assertTrue(st.breaking_added)
        st.do_read(st.breaking_id)
        st.do_read(tip)
        st.do_check(tip)
        ok, _, pts = st.do_publish(tip, label_cached=True)
        self.assertIn(pts, (1, 2))  # 实时 +2，或衰变成缓存标缓存 +1。
        ok, _, pts = st.do_correct(tip)
        self.assertTrue(ok)
        self.assertEqual(pts, 1)
        self.assertEqual(st.points[tip], 1)

    def test_breaking_hold_needs_a_check(self):
        """问题 2：突发线索只查不核标待确认给 0，核过再待才给 +1——
        跟四种陷阱统一。"""
        for seed in (7719, 7, 42, 6343, 9137, 2026):
            g = mv.generate_game(seed)
            st = mv.GameState(g)
            for n in [l["id"] for l in g["leads"]][:6]:
                st.do_read(n)
            b = st.breaking_id
            st.do_read(b)
            ok, _, pts = st.do_hold(b)
            self.assertEqual(pts, 0, f"seed {seed} breaking hold without check")
            st2 = mv.GameState(mv.generate_game(seed))
            for n in [l["id"] for l in g["leads"]][:6]:
                st2.do_read(n)
            b2 = st2.breaking_id
            st2.do_read(b2)
            st2.do_check(b2)
            ok, _, pts = st2.do_hold(b2)
            self.assertEqual(pts, 1, f"seed {seed} breaking hold after check")

    def test_settlement_no_contradiction_after_corrected_publish(self):
        """问题 3(a)：读过更正后发的是更正后的版本，结算不能再写
        「看到了更正，没更正」；收据要写出更正后的数字。"""
        for seed in (7719, 42, 6343):
            g = mv.generate_game(seed)
            st = mv.GameState(g)
            tip = g["correct_target"]
            for n in [l["id"] for l in g["leads"] if l["id"] != tip][:6]:
                st.do_read(n)
            st.do_read(st.breaking_id)
            st.do_read(tip)
            st.do_check(tip)
            ok, _, pts = st.do_publish(tip, label_cached=True)
            self.assertIn(pts, (1, 2))
            txt = st.settle_text()
            self.assertNotIn("看到了更正，没更正", txt, f"seed {seed}")
            self.assertIn("读过更正后发的是更正后的版本", txt, f"seed {seed}")
            self.assertIn("三张现场照片", " ".join(st.receipt), f"seed {seed}")

    def test_check_does_not_leak_other_lead_source_time(self):
        """问题 3(c)：核一条线索，不泄露另一条线索的来源时间——
        核 #3 不再露出 #9 的来源时间；想看时间得去查那条本身。"""
        for seed in range(200):
            g = mv.generate_game(seed)
            for lead in g["leads"]:
                cited = lead.get("cites") or lead.get("trap_cite")
                if not cited:
                    continue
                text = mv.check_reveal(lead, g)
                cited_lead = next(l for l in g["leads"] if l["id"] == cited)
                self.assertNotIn(cited_lead["source_time"], text,
                                 f"seed {seed} check {lead['id']} leaks {cited}")
                self.assertIn(cited_lead["excerpt"], text,
                              f"seed {seed} check {lead['id']} lost the excerpt")
        # 种子 7719 的原案：核 #3 不再露出 #9 的 2026-11-29 17:55。
        g = mv.generate_game(7719)
        self.assertEqual(g["trap"], 3)
        text = mv.check_reveal(next(l for l in g["leads"] if l["id"] == 3), g)
        self.assertNotIn("2026-11-29 17:55", text)


class TestV71(unittest.TestCase):
    """v7.1（真正定版）：幕僚长盲玩 v7（种子 8264、3157，两局 14/15 分）
    剩下的 2 处不影响计分的小瑕疵。"""

    def test_breaking_second_times_unresolved_at_build(self):
        """v7.2：突发两个第二来源的时间生成时不定死，等核的那一刻
        才按当时钟点抽——v7.1 生成时抽死（08:35–08:55），08:40 去核
        会拿到署着 08:55 的来源，等于来自未来。"""
        for seed in range(200):
            g = mv.generate_game(seed)
            b = g["breaking"]
            self.assertIsNone(b["second_a"]["time"],
                              f"seed {seed} second_a 生成时就定了时间")
            self.assertIsNone(b["second_b"]["time"],
                              f"seed {seed} second_b 生成时就定了时间")

    def test_citation_prompt_does_not_promise_cited_time(self):
        """问题 2：核引用时的提示不再写「对照两条的标题、时间、摘录」——
        v7 起被引用那条的来源时间就不显示了，提示只写标题和摘录。"""
        for seed in range(200):
            g = mv.generate_game(seed)
            for lead in g["leads"]:
                if not (lead.get("cites") or lead.get("trap_cite")):
                    continue
                text = mv.check_reveal(lead, g)
                self.assertNotIn("对照两条的标题、时间、摘录", text,
                                 f"seed {seed} check {lead['id']} 还在承诺被引时间")
        g = mv.generate_game(7719)
        text = mv.check_reveal(
            next(l for l in g["leads"] if l["id"] == 3), g)
        self.assertIn("对照两条的标题、摘录", text)


def breaking_check_state(seed, extra_reads=()):
    """把一局推到突发出现，读突发、核突发。extra_reads 是核之前先
    多读的线索编号（用来把核推迟到更晚的时钟）。返回 (state, 核的文本)。"""
    g = mv.generate_game(seed)
    st = mv.GameState(g)
    for n in range(1, 7):
        ok, _ = st.do_read(n)
        assert ok, f"seed {seed}: 读 {n} 失败"
    assert st.breaking_added, f"seed {seed}: 6 次查后突发没出现"
    for n in extra_reads:
        ok, _ = st.do_read(n)
        assert ok, f"seed {seed}: 读 {n} 失败"
    bid = st.breaking_id
    ok, _ = st.do_read(bid)
    assert ok, f"seed {seed}: 读突发失败"
    ok, text = st.do_check(bid)
    assert ok, f"seed {seed}: 核突发失败"
    return st, text


class TestV72(unittest.TestCase):
    """v7.2：守夜 100 种子复测发现的 bug——突发一出现立刻核，90 局
    拿到署着未来的第二来源时间（08:40 去核，来源署 08:55）。
    修法：时间不再生成时定死，核的那一刻按当时钟点在 08:30 到核查
    时钟之间抽，绝不能晚于核查时钟。计分不动。"""

    def _times_from_check(self, st, text):
        """从核的文本和线索里取两个第二来源时间，以及核查时钟。"""
        clock = mv.fmt_clock(st.clock_min)
        shown = re.findall(r"（\d{4}-\d{2}-\d{2} (\d{2}:\d{2})）", text)
        self.assertEqual(len(shown), 2, f"核的文本里没找到两个来源时间：{text}")
        b = st.leads[st.breaking_id]
        stored = [b["second_a"]["time"].split(" ")[1],
                  b["second_b"]["time"].split(" ")[1]]
        self.assertEqual(shown, stored, "核显示的时间和线索里存的不一致")
        return clock, stored

    def test_breaking_second_times_never_after_check_clock(self):
        """突发一出现立刻核（最早 08:40）：两个第二来源时间都在
        08:30 到核查时钟之间，来源一早于来源二，永不来自未来。"""
        for seed in range(200):
            st, text = breaking_check_state(seed)
            clock, (t_a, t_b) = self._times_from_check(st, text)
            self.assertEqual(clock, "08:40", f"seed {seed} 核查时钟不是 08:40")
            self.assertGreaterEqual(t_a, "08:30",
                                   f"seed {seed} second_a {t_a} 早于突发")
            self.assertGreaterEqual(t_b, "08:30",
                                   f"seed {seed} second_b {t_b} 早于突发")
            self.assertLessEqual(t_a, clock,
                                 f"seed {seed} second_a {t_a} 晚于核查时钟 {clock}")
            self.assertLessEqual(t_b, clock,
                                 f"seed {seed} second_b {t_b} 晚于核查时钟 {clock}")
            self.assertLess(t_a, t_b,
                            f"seed {seed} second_a {t_a} 不早于 second_b {t_b}")

    def test_breaking_second_times_late_check(self):
        """晚些时刻核也一样：先多读两条再核突发（核查时钟 08:50），
        两个第二来源时间仍在 08:30 到 08:50 之间。"""
        for seed in range(200):
            st, text = breaking_check_state(seed, extra_reads=(7, 8))
            clock, (t_a, t_b) = self._times_from_check(st, text)
            self.assertEqual(clock, "08:50", f"seed {seed} 核查时钟不是 08:50")
            self.assertGreaterEqual(t_a, "08:30")
            self.assertGreaterEqual(t_b, "08:30")
            self.assertLessEqual(t_a, clock,
                                 f"seed {seed} second_a {t_a} 晚于核查时钟 {clock}")
            self.assertLessEqual(t_b, clock,
                                 f"seed {seed} second_b {t_b} 晚于核查时钟 {clock}")
            self.assertLess(t_a, t_b)

    def test_breaking_second_times_stable_on_recheck(self):
        """同一局里只定一次：再核一次突发，看到的是同一对时间。"""
        for seed in range(50):
            st, text = breaking_check_state(seed)
            _, first = self._times_from_check(st, text)
            ok, text2 = st.do_check(st.breaking_id)
            self.assertTrue(ok, f"seed {seed}: 再核突发失败")
            _, second = self._times_from_check(st, text2)
            self.assertEqual(first, second,
                             f"seed {seed} 再核时间变了：{first} -> {second}")

    def test_breaking_second_times_deterministic(self):
        """同一局同一时刻核，结果可复现：两个全新对局走同一串行动，
        突发两个第二来源的时间相同。"""
        for seed in range(50):
            _, text1 = breaking_check_state(seed)
            _, text2 = breaking_check_state(seed)
            self.assertEqual(
                re.findall(r"（\d{4}-\d{2}-\d{2} (\d{2}:\d{2})）", text1),
                re.findall(r"（\d{4}-\d{2}-\d{2} (\d{2}:\d{2})）", text2),
                f"seed {seed} 同一打法两次核出的时间不同")


if __name__ == "__main__":
    unittest.main()
