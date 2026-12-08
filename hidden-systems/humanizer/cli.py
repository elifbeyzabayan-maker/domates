"""Command line entry: python -m humanizer.cli <command>

  plan      --text "..."                          print the prosody plan (JSON)
  tts       --text/--text-file  --out DIR         full job (original + processed + qc)
  process   --wav FILE [--script FILE] --out DIR  humanise an existing WAV
  batch     --jobs jobs.json                      run many jobs with retries
  narrate   (JSON on stdin)                        used by the Node CLI (cli/lib/kokoro.ts); prints {"words": [...]}
"""
from __future__ import annotations

import argparse
import json
import logging
import sys

from .engines import EngineOptions
from .pipeline import batch, existing_job, tts_job
from .postprocess import PostOptions
from .prosody import plan_dict


def main(argv=None):
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format='%(asctime)s %(name)s %(levelname)s %(message)s')
    ap = argparse.ArgumentParser(prog='humanizer')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('plan'); p.add_argument('--text', required=True)
    t = sub.add_parser('tts')
    t.add_argument('--text'); t.add_argument('--text-file'); t.add_argument('--out', required=True)
    t.add_argument('--engine', choices=['auto', 'hangry', 'local'], default='auto')
    t.add_argument('--voice', default='bm_george'); t.add_argument('--speed', type=float, default=0.95)
    t.add_argument('--plain', action='store_true'); t.add_argument('--no-post', action='store_true')
    t.add_argument('--breaths', action='store_true'); t.add_argument('--no-pitch', action='store_true')
    e = sub.add_parser('process')
    e.add_argument('--wav', required=True); e.add_argument('--script'); e.add_argument('--out', required=True)
    e.add_argument('--breaths', action='store_true')
    b = sub.add_parser('batch'); b.add_argument('--jobs', required=True)
    sub.add_parser('narrate')
    a = ap.parse_args(argv)

    if a.cmd == 'plan':
        print(json.dumps(plan_dict(a.text), indent=2))
    elif a.cmd == 'tts':
        text = a.text if a.text else open(a.text_file).read()
        lang = 'en-gb' if a.voice.startswith('b') else 'en-us'
        r = tts_job(text, a.out, engine_kind=None if a.engine == 'auto' else a.engine,
                    opts=EngineOptions(voice=a.voice, base_speed=a.speed, lang=lang, plain=a.plain, apply_pitch=not a.no_pitch),
                    post=PostOptions(breaths=a.breaths), postprocess=not a.no_post)
        print(json.dumps({'out_dir': r['out_dir'], 'qc': r['qc']['overall']}))
    elif a.cmd == 'process':
        script = open(a.script).read() if a.script else None
        r = existing_job(a.wav, a.out, script=script, post=PostOptions(breaths=a.breaths))
        print(json.dumps({'out_dir': r['out_dir'], 'qc': r['qc']['overall'],
                          'suggest_regenerate_segments': r['report']['suggest_regenerate_segments']}))
    elif a.cmd == 'batch':
        print(json.dumps(batch(json.load(open(a.jobs))), indent=2))
    elif a.cmd == 'narrate':
        cfg = json.load(sys.stdin)
        lang = cfg.get('lang') or ('en-gb' if cfg['voice'].startswith('b') else 'en-us')
        r = tts_job(cfg['text'], cfg['out_dir'], engine_kind=cfg.get('engine'),
                    opts=EngineOptions(voice=cfg['voice'], base_speed=cfg.get('speed', 0.95), lang=lang, plain=cfg.get('plain', False)),
                    post=PostOptions(**cfg.get('post', {})), postprocess=cfg.get('postprocess', True))
        json.dump({'words': r['words'], 'qc': r['qc']['overall'], 'engine': r['report']['engine']}, sys.stdout)


if __name__ == '__main__':
    main()
