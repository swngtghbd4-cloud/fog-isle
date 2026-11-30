# -*- coding: utf-8 -*-
"""Tests for 《雾港晨报 · 核验班》."""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import game as mv  # noqa: E402


def optimal_state(seed):
    """按最优打法打一局：查、核、发/待/弃。返回 state。"""
    g = mv.generate_game(seed)
    st = mv.GameState(g)
    order = sorted(st.leads)
    if g["linked"]:
        src, dst = g["linked"]
        order = [src] + [i for i in order if i != src]
    for n in order:
        if st.resolved[n] is not None:
            continue
        lead = st.leads[n]
        ok, _ = st.do_read(n)
        assert ok, f"read {n} failed"
        if lead["category"] in mv.BAD_CATEGORIES:
            ok, _, _ = st.do_drop(n)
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
            [(l["title"], l["category"], l["has_second"]) for l in a["leads"]],
            [(l["title"], l["category"], l["has_second"]) for l in b["leads"]],
        )
        self.assertEqual(a["linked"], b["linked"])
        c = mv.generate_game(7)
        self.assertNotEqual(
            [(l["title"], l["category"]) for l in a["leads"]],
            [(l["title"], l["category"]) for l in c["leads"]],
        )

    def test_each_category_appears(self):
        for seed in (7, 42, 123):
            g = mv.generate_game(seed)
            cats = {l["category"] for l in g["leads"]}
            for want in ("live", "cached", "duplicate", "stale", "broken", "fabricated"):
                self.assertIn(want, cats, f"seed {seed} missing {want}: {cats}")
            self.assertEqual(len(g["leads"]), 8)

    def test_linked_pair_exists(self):
        g = mv.generate_game(42)
        self.assertIsNotNone(g["linked"])
        src, dst = g["linked"]
        src_lead = next(l for l in g["leads"] if l["id"] == src)
        dst_lead = next(l for l in g["leads"] if l["id"] == dst)
        self.assertEqual(dst_lead["cites"], src)
        self.assertEqual(dst_lead["second_url"], src_lead["source_url"])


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

    def test_hold_single_source_is_plus1(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        single = next(l["id"] for l in g["leads"] if not l["has_second"] and l["category"] in ("live", "cached"))
        ok, msg, pts = st.do_hold(single)
        self.assertEqual(pts, 1)

    def test_cached_publish_needs_label(self):
        g = mv.generate_game(42)
        st = mv.GameState(g)
        cached = next(l["id"] for l in g["leads"] if l["category"] == "cached" and l["has_second"])
        st.do_read(cached)
        st.do_check(cached)
        ok, msg, pts = st.do_publish(cached, label_cached=False)
        self.assertEqual(pts, 0)
        st2 = mv.GameState(g)
        st2.do_read(cached)
        st2.do_check(cached)
        ok, msg, pts = st2.do_publish(cached, label_cached=True)
        self.assertEqual(pts, 1)

    def test_blast_radius(self):
        g = mv.generate_game(42)
        src, dst = g["linked"]
        st = mv.GameState(g)
        st.do_read(dst)
        st.do_check(dst)
        self.assertTrue(st.crossed[dst])
        ok, msg, pts = st.do_drop(src)
        self.assertTrue(ok)
        self.assertIn("波及", msg)
        self.assertFalse(st.read[dst])
        self.assertFalse(st.crossed[dst])
        self.assertFalse(st.leads[dst]["has_second"])
        self.assertTrue(st.blast[dst])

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
            self.assertGreaterEqual(st.score, 10)
            self.assertEqual(st.minus3, 0)
            published = [i for i, v in st.resolved.items() if v == "发"]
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
            for lead in g["leads"]:
                self.assertNotIn(
                    f"【{lead['id']}】{lead['title']}：{mv.CATEGORY_NAMES[lead['category']]}",
                    prompt,
                )
            self.assertIn("玩家勿看", sealed)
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
