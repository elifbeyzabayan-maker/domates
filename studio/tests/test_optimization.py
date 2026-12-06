"""Offline tests for the performance optimization layer. Synthetic data only, in temp folders; no network.
Run:  cd studio && python3 -m unittest discover -s tests -v
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from behind_studio import analytics, editorial, gate, memory, packaging, report, script, topics  # noqa: E402

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EP = os.path.join(STUDIO, "episodes", "nixon-gold-window")


class TempMemory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self._dir = memory.DIR; memory.DIR = self.tmp

    def tearDown(self):
        memory.DIR = self._dir; shutil.rmtree(self.tmp, ignore_errors=True)


def card(**kw):
    c = dict(slug="t", premise="In 1983 Andropov ordered RYAN collection after Reagan's speech", central_question="Why did Moscow fear a first strike?",
             conflict="NATO vs Soviet leadership", ratings={k: 4 for k in topics.CRITERIA})
    c.update(kw); return c


class Topics(unittest.TestCase):
    def test_weights_sum_to_100(self):
        self.assertEqual(sum(w for w, _ in topics.CRITERIA.values()), 100)

    def test_strong_topic_produces_generic_rejected(self):
        self.assertEqual(topics.score(card(ratings={k: 5 for k in topics.CRITERIA}))["verdict"], "PRODUCE")
        g = topics.score(card(premise="The history of the Cold War explained", central_question="What was the Cold War?",
                              ratings={k: 3 for k in topics.CRITERIA}))
        self.assertEqual(g["verdict"], "REJECT"); self.assertTrue(any("generic" in i for i in g["issues"]))

    def test_hard_gates(self):
        r = topics.score(card(central_question="", ratings={k: 5 for k in topics.CRITERIA}))
        self.assertEqual(r["verdict"], "REJECT"); self.assertIn("no central question", r["gates"])
        r = topics.score(card(ratings={**{k: 5 for k in topics.CRITERIA}, "sources": 1}))
        self.assertEqual(r["verdict"], "REJECT")

    def test_prior_ignored_below_min_n(self):
        a = topics.score(card(), memory_prior=dict(n=2, min_n=5, delta=8))
        b = topics.score(card())
        self.assertEqual(a["score"], b["score"]); self.assertIn("ignored", a["prior"])
        c = topics.score(card(), memory_prior=dict(n=6, min_n=5, delta=5))
        self.assertAlmostEqual(c["score"] - b["score"], 5, places=1)

    def test_repo_cards_load_and_rank(self):
        cards = topics.load_cards(os.path.join(STUDIO, "topics"))
        self.assertGreaterEqual(len(cards), 9)
        ranked = topics.rank(cards)
        self.assertTrue(any(r["verdict"] == "REJECT" for r in ranked))


class Memory(TempMemory):
    def _seed(self, group, n, ctr, apv, fmt="long"):
        for i in range(n):
            k = f"{group}{i}"; memory.upsert_video(k, format=fmt, thumb_concept=group, published=f"2026-0{1 + i % 9}-01")
            memory.add_metrics(k, dict(impressions=10000, ctr=ctr + (i % 3) * 0.1, apv=apv + (i % 3)), "manual")

    def test_formats_never_mix_and_source_required(self):
        with self.assertRaises(ValueError): memory.upsert_video("x", format="podcast")
        with self.assertRaises(ValueError): memory.add_metrics("x", {"ctr": 1}, "guess")
        self._seed("a", 5, 3.0, 40, "long"); self._seed("b", 5, 1.0, 20, "short")
        self.assertEqual(memory.compare_groups("thumb_concept", "long")["groups"].keys(), {"a"})

    def test_none_values_are_not_stored(self):
        memory.add_metrics("v", dict(ctr=None, views=10), "manual")
        self.assertEqual(memory.latest(memory.load_videos()[0]), {"views": 10})

    def test_insufficient_data_gives_no_finding(self):
        self._seed("a", 3, 4.0, 45); self._seed("b", 3, 1.0, 20)
        r = memory.compare_groups("thumb_concept")
        self.assertEqual(r["findings"], []); self.assertEqual(len(r["insufficient"]), 2)

    def test_clear_difference_is_found(self):
        self._seed("a", 6, 4.0, 45); self._seed("b", 6, 1.0, 25)
        r = memory.compare_groups("thumb_concept")
        self.assertTrue(any(f.startswith("CTR: 'a' beats 'b'") for f in r["findings"]))
        self.assertTrue(any(f.startswith("APV: 'a'") for f in r["findings"]))

    def test_wilson_and_welch(self):
        lo, hi = memory.wilson(80, 10000); self.assertLess(lo, 0.008); self.assertGreater(hi, 0.008)
        self.assertIsNone(memory.welch_t([1], [2, 3]))

    def test_relative_to_format_withholds_with_few_videos(self):
        self._seed("a", 2, 2.0, 30)
        self.assertIn("withheld", memory.relative_to_format("a1")["note"])

    def test_lessons_kinds(self):
        memory.add_lesson("x", "hypothesis", "e"); memory.add_lesson("y", "mistake", "e", "both")
        with self.assertRaises(ValueError): memory.add_lesson("z", "fact", "e")
        self.assertEqual(len(memory.lessons("short")), 1)


class Analytics(TempMemory):
    CSV = ("Content,Video title,Video publish time,Duration,Views,Impressions,Impressions click-through rate (%),"
           "Average view duration,Average percentage viewed (%),Subscribers\n"
           "Total,,,,1200,50000,0.9,0:01:30,30.0,12\n"
           "abc123,Did Oil Kill the Soviet Union?,\"Nov 20, 2026\",312,900,40000,0.8,0:01:34,31.3,9\n"
           "sh0rt1,A short,\"Nov 22, 2026\",45,300,10000,1.0,0:00:20,44.0,3\n")

    def test_no_credentials_never_raises_never_fabricates(self):
        for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"): os.environ.pop(k, None)
        self.assertFalse(analytics.credentials_status()["api"])
        r = analytics.collect_video("abc123")
        self.assertFalse(r["stored"]); self.assertIn("error", r)
        self.assertEqual(memory.load_videos(), [])

    def test_studio_csv_import(self):
        keys = analytics.import_studio_csv(self.CSV, as_of="2026-12-06")
        self.assertEqual(keys, ["abc123", "sh0rt1"])
        vs = {v["key"]: v for v in memory.load_videos()}
        self.assertEqual(vs["abc123"]["format"], "long"); self.assertEqual(vs["sh0rt1"]["format"], "short")
        m = memory.latest(vs["abc123"]); self.assertEqual(m["avd_s"], 94); self.assertEqual(m["ctr"], 0.8)
        self.assertEqual(vs["abc123"]["metrics"][0]["source"], "studio_csv")

    def test_retention_csv_and_report_sections(self):
        p = os.path.join(self.tmp, "ret.csv")
        open(p, "w").write("Video position (%),Audience retention (%)\n" + "\n".join(f"{x},{100 - 0.6 * x:.1f}" for x in range(0, 101, 5)))
        pts = analytics.import_retention_csv("nixon", p)
        self.assertAlmostEqual(analytics.interp(pts, 0.5), 0.70, places=2)
        memory.upsert_video("nixon", slug="nixon-gold-window", format="long", title_type="hidden_decision")
        memory.add_metrics("nixon", dict(ctr=1.1, impressions=5000), "manual")
        r = report.build("nixon", EP, record=False)
        self.assertGreaterEqual(len(r["sections"]), 3)
        self.assertTrue(any("not collected" in m for m in r["missing"]))
        self.assertTrue(os.path.exists(os.path.join(EP, "performance_report.md")))
        os.remove(os.path.join(EP, "performance_report.md"))


class Packaging(unittest.TestCase):
    B = dict(actor="Nixon", decision="closed the gold window", object="gold", hidden_actor="Connally", date_spoken="1971",
             contradiction="the diplomats weren't invited", consequence="a dollar backed by nothing", mechanism="the gold window")

    def test_at_least_three_titles_title_case(self):
        ts = packaging.generate_titles(self.B)
        self.assertGreaterEqual(len(ts), 3)
        self.assertIn("Why Nixon Closed the Gold Window", [t["title"] for t in ts])

    def test_clickbait_and_generic_penalised(self):
        good = packaging.score_title("The Weekend the Diplomats Weren't Invited", self.B)["score"]
        bait = packaging.score_title("SHOCKING Truth About the DOLLAR You Won't Believe", self.B)
        generic = packaging.score_title("Money explained", self.B)
        self.assertGreater(good, bait["score"] + 3); self.assertGreater(good, generic["score"])
        self.assertTrue(any("clickbait" in i for i in bait["issues"]))

    def test_unsupported_words_flagged(self):
        r = packaging.score_title("How Nixon Bankrupted Britain", dict(self.B, claims_text="nixon gold dollar"))
        self.assertTrue(any("not backed" in i for i in r["issues"]))

    def test_pair_penalises_repetition(self):
        t = dict(title="The Gold Window Closes", type="mechanism", score=8)
        same = packaging.pair_score(t, dict(score=8), dict(concept="decision", headline="THE GOLD WINDOW CLOSES"))
        diff = packaging.pair_score(t, dict(score=8), dict(concept="number", number="$35", headline="UNTIL 1971"))
        self.assertGreater(diff["score"], same["score"])

    def test_nixon_package_has_three_and_chosen(self):
        p = json.load(open(os.path.join(EP, "package.json")))
        self.assertGreaterEqual(len(p["titles"]), 3); self.assertGreaterEqual(len(p["thumbnails"]), 3)
        self.assertEqual(len({t["concept"] for t in p["thumbnails"]}), 3)
        self.assertTrue(p["chosen"]); self.assertGreaterEqual(len(p["test_and_compare"]), 2)


class Editorial(unittest.TestCase):
    MD = ("## [hook] {hook}\nOn 13 August 1971 Richard Nixon flew to Camp David. No diplomat was invited. Two days later the dollar lost its gold.\n"
          "## [ch1] {context}\nIn 1944 the dollar was fixed to gold at thirty-five dollars.\nCTA: If you want more, subscribe to Behind the Event.\n"
          "## [ch2] !climax {turn}\nBut on 15 August Nixon closed the gold window.\n"
          "## [outro] {conclusion}\nThe diplomats at Camp David were never invited, and the dollar never went back to gold.\n")

    def test_first30_generic_opener(self):
        bad = "## [hook]\nWelcome back to the channel. Throughout history money has mattered.\n"
        self.assertLess(editorial.first30(bad)["score"], 6)
        self.assertGreaterEqual(editorial.first30(open(os.path.join(EP, "script.md")).read())["score"], 8)
        self.assertTrue(any("subscribe" in i for i in editorial.first30(self.MD)["issues"]))  # CTA inside 30 s is flagged

    def test_structure_roles_and_callback(self):
        r = editorial.structure(self.MD)
        self.assertEqual(r["roles"], ["hook", "context", "turn", "conclusion"]); self.assertTrue(r["callback"])

    def test_retention_flags_silent_cards(self):
        md = "\n".join(f"## [ch{i}]\nSentence {i} about gold in 1971." for i in range(1, 6))
        r = editorial.retention(md)
        self.assertTrue(any("silent chapter cards" in i for i in r["issues"]))

    def test_legacy_plan_parse(self):
        proj = os.path.join(os.path.dirname(STUDIO), "production", "did-oil-kill-the-ussr")
        if not os.path.exists(proj): self.skipTest("legacy production not on this branch")
        plan = editorial.legacy_render_plan(proj)
        self.assertGreater(len(plan), 20); self.assertTrue(all(p["t1"] >= p["t0"] for p in plan))


class Gate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.ep = os.path.join(self.tmp, "ep")
        shutil.copytree(EP, self.ep, ignore=shutil.ignore_patterns("audio", "out", "assets"))
        for f in ("gate_history.jsonl",):
            p = os.path.join(self.ep, "qc", f)
            if os.path.exists(p): os.remove(p)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_all_ten_components_and_never_blocks(self):
        r = gate.run(self.ep)
        self.assertEqual(len(r["components"]), 10)
        self.assertIn(r["decision"], ("PROCEED", "REVISE_THEN_RERUN", "PROCEED_WITH_FALLBACK"))
        md = open(os.path.join(self.ep, "script.md")).read().replace("## [hook] {hook}\n", "## [hook] {hook}\nWelcome back to the channel. Throughout history, money mattered.\n")
        open(os.path.join(self.ep, "script.md"), "w").write(md)
        r1 = gate.run(self.ep); self.assertEqual(r1["decision"], "REVISE_THEN_RERUN")
        r2 = gate.run(self.ep); self.assertEqual(r2["decision"], "PROCEED_WITH_FALLBACK")
        self.assertIn("hook", r2["open_items"])

    def test_auto_revises_weak_chosen_pair(self):
        p = os.path.join(self.ep, "package.json"); pkg = json.load(open(p))
        weak = pkg["chosen"]["title"]
        for t in pkg["titles"]:
            if t["title"] == weak: t["score"] = 3.0
        json.dump(pkg, open(p, "w"))
        r = gate.run(self.ep)
        self.assertEqual(r["components"]["E title"]["status"], "AUTO_REVISED")
        self.assertNotEqual(json.load(open(p))["chosen"]["title"], weak)

    def test_cta_missing_flagged(self):
        md = "\n".join(l for l in open(os.path.join(self.ep, "script.md")).read().splitlines() if not l.startswith("CTA:"))
        open(os.path.join(self.ep, "script.md"), "w").write(md)
        r = gate.run(self.ep)
        self.assertEqual(r["components"]["J ending_cta"]["status"], "NEEDS_REVISION")


class EveryScriptHasCTA(unittest.TestCase):
    def test_every_episode_script_has_mid_cta_outside_climax(self):
        root = os.path.join(STUDIO, "episodes")
        for slug in os.listdir(root):
            p = os.path.join(root, slug, "script.md")
            if not os.path.exists(p): continue
            ch = script.parse(open(p).read())
            body = ch if len(ch) == 1 else ch[:-1]  # a one-chunk Short carries its CTA at the end
            self.assertTrue(any(c.cta for c in body), f"{slug}: no CTA")
            self.assertFalse(any(c.cta and c.climax for c in ch), f"{slug}: CTA in climax")


if __name__ == "__main__":
    unittest.main()
