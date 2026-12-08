"""Unit tests (no TTS model needed). Run: .kokoro/venv/bin/python -m pytest humanizer/tests -q"""
import xml.dom.minidom

import numpy as np

from humanizer import qc
from humanizer.align import align_with_script
from humanizer.engines import EngineOptions, build_ssml
from humanizer.postprocess import PostOptions, cap_silences, clip_runs, process
from humanizer.prosody import plan
from humanizer.textnorm import speakable_text

SR = 24000
TEXT = ("May the twentieth, 1910. A man was being held by the Newark police for a smaller crime. "
        "And suddenly... he confessed to a murder nobody knew about. What made him talk? According to the paper... a comet.")


def tone(sec, f=150.0, amp=0.3):
    t = np.arange(int(sec * SR)) / SR
    env = np.minimum(1, np.minimum(t, t[::-1]) / 0.02)
    return (amp * env * np.sin(2 * np.pi * f * t)).astype(np.float32)


def silence(sec):
    return np.zeros(int(sec * SR), dtype=np.float32)


def test_plan_is_deterministic_and_bounded():
    a, b = plan(TEXT), plan(TEXT)
    assert [s.to_dict() for s in a] == [s.to_dict() for s in b]
    for s in a:
        assert 0.88 <= s.pace <= 1.04
        assert abs(s.pitch_st) <= 0.5
        assert len(s.emphasis) <= 1
        assert 80 <= s.pause_after_ms <= 1200


def test_plan_tokens_cover_text_exactly():
    toks = [t for s in plan(TEXT) for t in s.tokens]
    assert toks == TEXT.split()


def test_plan_semantics():
    segs = {s.text: s for s in plan(TEXT)}
    assert segs['What made him talk?'].intonation == 'rise'
    assert segs['And suddenly...'].intonation == 'suspend'
    assert segs['And suddenly...'].pause_after_ms > segs['May the twentieth, 1910.'].pause_after_ms
    assert segs['he confessed to a murder nobody knew about.'].emphasis == ['nobody']
    assert segs['he confessed to a murder nobody knew about.'].tone == 'serious'


def test_years_spoken():
    assert speakable_text('In 1910, then 1758 and 1905.') == 'In nineteen ten, then seventeen fifty-eight and nineteen oh five.'
    assert speakable_text('$1,910 and 1900') == '$1,910 and nineteen hundred'


def test_ssml_valid_and_escaped():
    seg = plan('Smith & Sons said "nothing" happened... at all.')[0]
    x = build_ssml(seg, EngineOptions())
    xml.dom.minidom.parseString(x)  # well-formed
    assert '&amp;' in x and x.startswith('<speak>')


def test_plain_mode_ignores_plan():
    seg = plan('He confessed to a murder nobody knew about.')[0]
    x = build_ssml(seg, EngineOptions(plain=True, base_speed=0.95))
    assert 'pitch' not in x and 'break' not in x and 'speed="0.950"' in x


def test_cap_silences():
    a = np.concatenate([tone(1), silence(3.0), tone(1)])
    out, n, cuts = cap_silences(a, SR, 1300, 100)
    assert n == 1
    assert abs(len(out) / SR - (2 + 1.3)) < 0.05


def test_clip_detection():
    a = tone(1, amp=1.2).clip(-1, 1)
    assert clip_runs(a) > 0
    assert clip_runs(tone(1, amp=0.5)) == 0


def test_process_hits_loudness_and_true_peak(tmp_path):
    a = np.concatenate([silence(0.3), tone(2, 140), silence(0.5), tone(2, 150), silence(0.3)])
    out, rep = process(a, SR, None, PostOptions())
    p = tmp_path / 'o.wav'
    import soundfile as sf
    sf.write(p, out, SR)
    lufs = qc.integrated_lufs(str(p))
    tp = qc.true_peak_db(str(p))
    assert abs(lufs + 16) < 1.0
    assert tp is not None and tp <= -1.0


def test_qc_catches_hard_cut_and_voice_change():
    a = np.concatenate([silence(0.5), tone(1.5, 150), silence(0.5), tone(1.5, 150), silence(0.5), tone(1.5, 260), silence(0.5)])
    a[int(0.5 * SR)] = 0.0
    hard = np.concatenate([silence(0.5), 0.5 * np.ones(10, dtype=np.float32)])
    segs = [{'index': i, 'text': 'x.', 'start': s, 'end': s + 1.5, 'plan': {'tone': 'neutral'}} for i, s in enumerate([0.5, 2.5, 4.5])]
    r = qc.check(a, SR, segments=segs)
    assert r['voice_consistency']['status'] == 'warn'
    assert any(o.get('segment') == 2 for o in r['voice_consistency']['outliers'])
    t = np.arange(SR) / SR
    cut = np.concatenate([silence(0.5), (0.5 * np.sin(2 * np.pi * 200 * t)).astype(np.float32), silence(0.5)])
    r2 = qc.check(cut, SR, segments=[{'index': 0, 'text': 'x.', 'start': 0.5, 'end': 1.5, 'plan': {'tone': 'neutral'}}])
    assert r2['abrupt_cuts']['status'] == 'warn'
    assert len(hard) > 0


def test_align_with_script_finds_pauses():
    script = 'First sentence is here. Second one is a bit longer than that. Third.'
    a = np.concatenate([silence(0.1), tone(1.6), silence(0.45), tone(2.6), silence(0.5), tone(0.5), silence(0.1)])
    r = align_with_script(a, SR, script)
    starts = [s['start'] for s in r['segments']]
    assert abs(starts[1] - 2.15) < 0.1 and abs(starts[2] - 5.25) < 0.1
    assert r['confidence'] in ('high', 'medium')
