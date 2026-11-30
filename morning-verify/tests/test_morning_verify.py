# -*- coding: utf-8 -*-
"""Tests for 《雾港晨报 · 核验班》v2."""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import game as mv  # noqa: E402


def optimal_state(seed):
    """按最优打法打一局：先处理引用链的根，再处理中、梢；陷阱只待不发。
    返回 state。"""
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
        elif n == g["trap"]:
            ok, _ = st.do_check(n)
            assert ok, f"check trap {n} failed"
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
            [(l["title"], l["category"], l["has_second"], l["topic"]) for l in a["leads"]],
            [(l["title"], l["category"], l["has_second"], l["topic"]) for l in b["leads"]],
        )
        self.assertEqual(a["linked"], b["linked"])
        self.assertEqual(a["trap"], b["trap"])
        c = mv.generate_game(7)
        self.assertNotEqual(
            [(l["title"], l["category"]) for l in a["leads"]],
            [(l["title"], l["category"]) for l in c["leads"]],
        )

    def test_each_category_appears(self):
        for seed in (7, 42, 123, 2026):
            g = mv.generate_game(seed)
            cats = {l["category"] for l in g["leads"]}
            for want in ("live", "cached", "duplicate", "stale", "broken", "fabricated"):
                self.assertIn(want, cats, f"seed {seed} missing {want}: {cats}")
            self.assertEqual(len(g["leads"]), 8)

    def test_linked_chain_is_three_and_same_topic(self):
        for seed in (7, 42, 123, 2026):
            g = mv.generate_game(seed)
            self.assertEqual(len(g["linked"]), 3)
            root, mid, tip = g["linked"]
            by_id = {l["id"]: l for l in g["leads"]}
            self.assertEqual(by_id[mid]["cites"], root)
            self.assertEqual(by_id[tip]["cites"], mid)
            self.assertEqual(by_id[mid]["second_url"], by_id[root]["source_url"])
            self.assertEqual(by_id[tip]["second_url"], by_id[mid]["source_url"])
            topics = {by_id[i]["topic"] for i in g["linked"]}
            self.assertEqual(len(topics), 1, f"seed {seed} chain topics differ: {topics}")

    def test_trap_exists_and_is_cross_topic(self):
        for seed in (7, 42, 123, 2026):
            g = mv.generate_game(seed)
            by_id = {l["id"]: l for l in g["leads"]}
            trap = by_id[g["trap"]]
            self.assertTrue(trap["has_second"])
            self.assertIsNotNone(trap["trap_cite"])
            cited = by_id[trap["trap_cite"]]
            self.assertNotEqual(trap["topic"], cited["topic"])
            self.assertEqual(trap["second_url"], cited["source_url"])
            self.assertNotIn(g["trap"], g["linked"])


class TestNoSpoilers(unittest.TestCase):
    def test_read_reveal_has_no_status_or_verdict(self):
        for seed in (7, 42, 2026):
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
            fab = next(l for l in g["leads"] if l["category"] == "fabricated")
            self.assertIn("查无此记录", mv.read_reveal(fab))

    def test_check_reveal_makes_no_consistency_claim(self):
        for seed in (7, 42, 2026):
            g = mv.generate_game(seed)
            for lead in g["leads"]:
                if not lead["has_second"]:
                    continue
                text = mv.check_reveal(lead, g)
                self.assertNotIn("一致", text, f"seed {seed} lead {lead['id']}")
                self.assertNotIn("状态：", text)

    def test_no_immediate_scoring(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        live = next(l["id"] for l in g["leads"] if l["category"] == "live" and l["has_second"])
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
                      if l["category"] == "cached" and l["has_second"] and l["id"] != g["trap"])
        st.do_read(cached)
        st.do_check(cached)
        ok, msg, pts = st.do_publish(cached, label_cached=False)
        self.assertEqual(pts, 0)
        st2 = mv.GameState(g)
        st2.do_read(cached)
        st2.do_check(cached)
        ok, msg, pts = st2.do_publish(cached, label_cached=True)
        self.assertEqual(pts, 1)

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
        for seed in (7, 42):
            st = optimal_state(seed)
            self.assertTrue(st.all_resolved())
            self.assertTrue(st.win(), f"seed {seed}: score={st.score}, minus3={st.minus3}")
            self.assertEqual(st.score, 14, f"seed {seed}")
            self.assertEqual(st.minus3, 0)
            published = [i for i, v in st.resolved.items() if v == "发"]
            self.assertEqual(len(published), 3)
            self.assertEqual(len(published), len(st.receipt))
            for line in st.receipt:
                self.assertIn("https://", line)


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
            self.assertNotIn("玩家勿看", prompt)
            self.assertNotIn("每条线索的类别", prompt)
            self.assertNotIn("状态：", prompt)
            self.assertNotIn("陷阱", prompt)
            for lead in g["leads"]:
                self.assertNotIn(
                    f"【{lead['id']}】{lead['title']}：{mv.CATEGORY_NAMES[lead['category']]}",
                    prompt,
                )
            self.assertIn("玩家勿看", sealed)
            self.assertIn("不相干引用陷阱", sealed)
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
