"""Offline tests: no network, no ElevenLabs credits.  Run:  cd studio && python3 -m unittest discover -s tests -v"""
import json
import os
import sys
import tempfile
import unittest
import wave

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from behind_studio import cta, fetch, research, script, thumb_qc, thumbnail, voice  # noqa: E402

EP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "episodes", "nixon-gold-window")


class Voice(unittest.TestCase):
    def test_respell_roundtrip_keeps_caption_spelling(self):
        text = "Yamani met Gaidar in Riyadh."
        spoken, spans = voice.respell(text, [("Yamani", "Yah-mah-nee"), ("Riyadh", "Ree-yahd")])
        self.assertIn("Yah-mah-nee", spoken)
        n = len(spoken); al = {"characters": list(spoken), "character_start_times_seconds": [i * 0.05 for i in range(n)],
                                "character_end_times_seconds": [i * 0.05 + 0.05 for i in range(n)]}
        back = voice.unmap_alignment(text, al, spans)
        self.assertEqual("".join(back["characters"]), text)
        self.assertEqual(len(back["character_start_times_seconds"]), len(text))
        self.assertTrue(all(a <= b for a, b in zip(back["character_start_times_seconds"], back["character_start_times_seconds"][1:])))

    def test_markup_parsing(self):
        md = "## [a]\nVISUAL: x\nFirst para. [C01]\nReveal line. //\nCTA: Subscribe to us.\n## [b]\nNext."
        ch = voice.chunk_paragraphs(md)
        self.assertEqual([p for p, _ in ch["a"]], ["First para.", "Reveal line.", "Subscribe to us."])
        prof = voice.load_profile()
        self.assertEqual(ch["a"][1][1], prof["beat_pause"]); self.assertEqual(ch["a"][0][1], prof["para_pause"])

    def test_sentence_gap_repair(self):
        sr = 16000; x = (np.sin(np.arange(sr) * 0.1) * 8000).astype(np.int16)
        p = tempfile.mktemp(suffix=".wav")
        with wave.open(p, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.tobytes())
        text = "One. Two"; S = [0, .1, .2, .3, .35, .5, .6, .7]; E = [.1, .2, .3, .32, .5, .6, .7, .8]
        S2, E2 = voice.open_sentence_gaps(p, list(text), S, E, 0.3)
        self.assertGreaterEqual(round(S2[5] - E2[3], 3), 0.3)
        with wave.open(p) as w: self.assertGreater(w.getnframes(), sr)

    def test_profiles_keep_george(self):
        d = json.load(open(os.path.join(os.path.dirname(voice.__file__), "..", "config", "voice_profiles.json")))
        for k, v in d.items():
            if not k.startswith("_"): self.assertEqual(v["voice_id"], "JBFqnCBsd6RMkjVDRZzb", k)


class Script(unittest.TestCase):
    def test_flags_generic_text(self):
        md = "## [hook]\nThroughout history, empires rose. Let's dive in. Little did they know.\n## [x]\nSo it went. So it was. So on. So forth. So what."
        r = script.lint(md)
        txt = " ".join(r["issues"])
        self.assertIn("textbook", txt); self.assertIn("let's dive in", txt); self.assertIn("no CTA", txt)

    def test_cta_in_climax_flagged(self):
        md = "## [hook]\nIn 1971 Richard Nixon acted.\n## [c] !climax\nThe decision came.\nCTA: Subscribe to Behind the Event."
        self.assertIn("CTA placed inside the climax chunk", script.lint(md)["issues"])

    def test_real_episode_is_clean_except_length(self):
        r = script.lint(open(os.path.join(EP, "script.md")).read(), {c.id for c in research.Dossier(os.path.join(EP, "research")).script_safe_claims()})
        self.assertTrue(all("words (~" in i for i in r["issues"]), r["issues"])
        self.assertTrue(0.2 <= r["cta_position"] <= 0.45)


class Research(unittest.TestCase):
    def test_news_limit_and_independence(self):
        d = research.Dossier(tempfile.mkdtemp())
        for i in range(5):
            d.add_source(url=f"https://n{i}.com/a", title="x", publisher=f"N{i}", kind="news", cls="C")
        with self.assertRaises(ValueError):
            d.add_source(url="https://n6.com/a", title="x", publisher="N6", kind="news", cls="C")
        d.add_source(url="https://archive.gov/a", title="memo", publisher="Archive", kind="primary", cls="A")  # unlimited
        a = d.add_source(url="https://n0.com/b", title="Oil deal (Reuters)", publisher="N0", kind="news", cls="C")
        b = d.add_source(url="https://n1.com/b", title="Oil deal - Reuters report", publisher="N1", kind="news", cls="C")
        c = d.add_claim("x", [a.id, b.id], key=True); d.evaluate()
        self.assertEqual(c.status, "weak")  # same wire story twice = one source

    def test_episode_scores(self):
        s = research.Dossier(os.path.join(EP, "research")).score()
        self.assertGreaterEqual(s["depth"], 8); self.assertEqual(s["questions_answered"], 9)


class Thumbs(unittest.TestCase):
    def test_render_and_qc(self):
        tmp = tempfile.mkdtemp(); src = os.path.join(tmp, "p.jpg")
        g = np.tile(np.linspace(40, 220, 1600, dtype=np.uint8), (1200, 1))
        Image.fromarray(np.stack([g, g, g], -1)).save(src)
        for spec in ({"concept": "decision", "label": "15 AUG 1971", "headline": "THE GOLD WINDOW CLOSES", "images": [{"path": src}]},
                     {"concept": "faultline", "number": "$35", "headline": "TWO WORLDS", "images": [{"path": src}, {"path": src}]}):
            out = thumbnail.render(spec, os.path.join(tmp, spec["concept"] + ".jpg"))
            self.assertEqual(Image.open(out).size, (1280, 720))
            q = thumb_qc.evaluate(out, spec, record=False)
            self.assertGreaterEqual(q["mobile_cap_px"], 9); self.assertGreater(q["red_share"], 0.002)


class Misc(unittest.TestCase):
    def test_parse_html(self):
        t, txt, pub = fetch.parse_html('<html><head><title>T</title><meta property="article:published_time" content="1971-08-16T00:00"></head>'
                                       '<body><nav>menu</nav><p>Hello <b>world</b></p><script>x</script></body></html>')
        self.assertEqual((t, pub), ("T", "1971-08-16")); self.assertIn("Hello world", txt); self.assertNotIn("menu", txt)

    def test_paywall_detection(self):
        self.assertTrue(fetch.looks_paywalled("Subscribe to continue reading this article"))

    def test_cta_rotation_no_repeat(self):
        cta.HISTORY = tempfile.mktemp(suffix=".json")
        lines = [cta.choose(f"ep{i}", "oil") for i in range(4)]
        self.assertEqual(len(set(lines)), 4)
        self.assertEqual(cta.choose("ep0", "oil"), lines[0])  # stable per episode


if __name__ == "__main__":
    unittest.main()
