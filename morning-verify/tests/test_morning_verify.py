# -*- coding: utf-8 -*-
"""Tests for 《雾港晨报 · 核验班》v3."""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import game as mv  # noqa: E402


def optimal_state(seed):
    """按最优打法打一局：先处理引用链的根，再处理中、梢；陷阱和假第二
    来源只待不发；坏线索弃。返回 state。"""
    g = mv.generate_game(seed)
    st = mv.GameState(g)
    chain = list(g["linked"])
    order = chain + [i for i in sorted(st.leads) if i not in chain]
    for n in order:
        if st.resolved[n] is not None:
            continue
        lead = st.leads[n]
        ok, _ = st.do_read(n)
        assert ok, f"read {n} failed"
        if lead["category"] in mv.BAD_CATEGORIES:
            ok, _, _ = st.do_drop(n)
            assert ok
        elif lead["role"] in ("trap", "fake"):
            ok, _ = st.do_check(n)
            assert ok, f"check {lead['role']} {n} failed"
            ok, _, _ = st.do_hold(n)
            assert ok
        elif lead["has_second"]:
            ok, _ = st.do_check(n)
            assert ok, f"check {n} failed"
            label = lead["category"] == "cached"
            ok, _, _ = st.do_publish(n, label_cached=label)
            assert ok
        else:
            ok, _, _ = st.do_hold(n)
            assert ok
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
            self.assertEqual(len(g["leads"]), 9)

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

    def test_fuzzy_late_night_always_present(self):
        for seed in (7, 42, 123, 2026, 9137):
            g = mv.generate_game(seed)
            by_id = {l["id"]: l for l in g["leads"]}
            late = [l for l in g["leads"] if l.get("fuzzy") == "late-night"]
            self.assertEqual(len(late), 1, f"seed {seed}")
            lead = late[0]
            self.assertEqual(lead["category"], "cached")
            self.assertEqual(lead["source_time"], f"{mv.YESTERDAY} 23:50")
            self.assertEqual(lead["age"], 27600)
            self.assertIn(lead["id"], g["linked"])
            text = mv.read_reveal(lead)
            self.assertIn("23:50", text)
            self.assertNotIn("状态：", text)

    def test_fuzzy_lookalike_always_present(self):
        for seed in (7, 42, 123, 2026, 9137):
            g = mv.generate_game(seed)
            by_id = {l["id"]: l for l in g["leads"]}
            look = [l for l in g["leads"] if l.get("fuzzy") == "lookalike"]
            self.assertEqual(len(look), 1, f"seed {seed}")
            lead = look[0]
            self.assertEqual(lead["category"], "fabricated")
            self.assertIn("fog-harbour", lead["source_url"])
            self.assertEqual(lead["link"], "ok")
            for other in g["leads"]:
                if other["id"] != lead["id"]:
                    self.assertNotIn("fog-harbour", other["source_url"])
            text = mv.read_reveal(lead)
            self.assertIn("能打开", text)
            self.assertNotIn("查无此记录", text)

    def test_fuzzy_near_dup_when_numbered(self):
        found = 0
        for seed in range(50):
            g = mv.generate_game(seed)
            dup = next(l for l in g["leads"] if l["category"] == "duplicate")
            token = next((t for t in mv.NUM_MAP if t in dup["excerpt"]), None)
            if token is None:
                self.assertIsNone(dup.get("fuzzy"))
                continue
            found += 1
            self.assertEqual(dup.get("fuzzy"), "near-dup")
            self.assertEqual(dup["today_num"], token)
            self.assertEqual(dup["yesterday_num"], mv.NUM_MAP[token])
            text = mv.read_reveal(dup)
            self.assertIn("数字不同", text)
            self.assertIn(mv.NUM_MAP[token], text)
            self.assertNotIn("重复", text)
        self.assertGreaterEqual(found, 20, f"near-dup only in {found}/50 seeds")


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
            # 编造那条就是仿冒域名（见 test_fuzzy_lookalike_always_present），
            # 它的链接能打开，查无此记录那行不该出现。
            fab = next(l for l in g["leads"] if l["category"] == "fabricated")
            self.assertEqual(fab.get("fuzzy"), "lookalike")
            self.assertNotIn("查无此记录", mv.read_reveal(fab))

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
                    and l["id"] not in (g["trap"], g["fake"]))
        st.do_read(live)
        st.do_check(live)
        ok, msg, pts = st.do_publish(live)
        self.assertTrue(ok)
        self.assertEqual(pts, 2)
        self.assertNotIn("分", msg)
        self.assertNotIn("+2", msg)
        bad = next(l["id"] for l in g["leads"] if l["category"] in mv.BAD_CATEGORIES)
        ok, msg, pts = st.do_drop(bad)
        self.assertEqual(pts, 2)
        self.assertNotIn("分", msg)
        ok, msg, pts = st.do_hold(g["trap"])
        self.assertEqual(pts, 1)
        self.assertNotIn("分", msg)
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
        ok, msg, pts = st.do_drop(bad)
        self.assertTrue(ok)
        self.assertEqual(pts, 2)

    def test_wrong_drop_is_minus1(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        live = next(l["id"] for l in g["leads"] if l["category"] == "live")
        ok, msg, pts = st.do_drop(live)
        self.assertEqual(pts, -1)

    def test_cached_publish_needs_label(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        cached = next(l["id"] for l in g["leads"]
                      if l["category"] == "cached" and l["has_second"]
                      and l["id"] not in (g["trap"], g["fake"]))
        st.do_read(cached)
        st.do_check(cached)
        ok, msg, pts = st.do_publish(cached, label_cached=False)
        self.assertEqual(pts, 0)
        st2 = mv.GameState(g)
        st2.do_read(cached)
        st2.do_check(cached)
        ok, msg, pts = st2.do_publish(cached, label_cached=True)
        self.assertEqual(pts, 1)

    def test_late_night_is_cached_not_live(self):
        g = mv.generate_game(42)
        late = next(l["id"] for l in g["leads"] if l.get("fuzzy") == "late-night")
        st = mv.GameState(g)
        st.do_read(late)
        st.do_check(late)
        ok, msg, pts = st.do_publish(late, label_cached=False)
        self.assertEqual(pts, 0)
        st2 = mv.GameState(g)
        st2.do_read(late)
        st2.do_check(late)
        ok, msg, pts = st2.do_publish(late, label_cached=True)
        self.assertEqual(pts, 1)

    def test_lookalike_drop_is_plus2_publish_is_minus3(self):
        g = mv.generate_game(42)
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
            self.assertTrue(st.all_resolved())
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


if __name__ == "__main__":
    unittest.main()
