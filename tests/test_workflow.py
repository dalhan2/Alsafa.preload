"""Offline smoke tests for the preprocess toolchain.

Fixtures are generated in temp dirs; no network, ffmpeg or CapCut required.
Run with: python -m unittest discover -s tests -v
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / 'scripts'


def run_script(name, *args, env=None):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *[str(a) for a in args]],
        capture_output=True, text=True, check=True, env=env,
    )


class TranscriptTest(unittest.TestCase):
    def test_build_transcript2_and_cutpoints(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            src = d / 'cc_abc.en.json3'
            src.write_text(json.dumps({'events': [
                {'tStartMs': 0, 'segs': [
                    {'utf8': 'Hello', 'tOffsetMs': 0},
                    {'utf8': 'world.', 'tOffsetMs': 500},
                ]},
                {'tStartMs': 20000, 'segs': [
                    {'utf8': 'After', 'tOffsetMs': 0},
                    {'utf8': 'silence.', 'tOffsetMs': 500},
                ]},
            ]}), encoding='utf-8')

            run_script('build_transcript2.py', src,
                       d / 'transcript.txt', d / 'cutpoints.txt',
                       d / 'major.txt', 'en')

            self.assertIn('Hello world.', (d / 'transcript.txt').read_text(encoding='utf-8'))
            self.assertIn('CUT at', (d / 'cutpoints.txt').read_text(encoding='utf-8'))
            self.assertIn('BREAK at', (d / 'major.txt').read_text(encoding='utf-8'))


class ChatTest(unittest.TestCase):
    def test_analyze_live_chat_finds_spike(self):
        rows = []

        def msg(t, text):
            rows.append(json.dumps({'replayChatItemAction': {
                'videoOffsetTimeMsec': int(t * 1000),
                'actions': [{'addChatItemAction': {'item': {
                    'liveChatTextMessageRenderer': {
                        'message': {'runs': [{'text': text}]},
                    },
                }}}],
            }}))

        msg(100, 'welcome')                       # intro, skipped by the analyzer
        for t in range(610, 700, 10):
            msg(t, 'hi')                          # background: 1 msg per 10 s
        for _ in range(30):
            msg(650, 'haha')                      # hype spike

        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / 'abc.live_chat.json'
            src.write_text('[\n' + ',\n'.join(rows) + '\n]', encoding='utf-8')
            out = Path(td) / 'digest.txt'
            run_script('analyze_live_chat.py', src, out)
            digest = out.read_text(encoding='utf-8')
            self.assertIn('haha', digest)
            self.assertIn('msgs/10s', digest)


class PlannerTest(unittest.TestCase):
    def test_plan_clips_v2_parses_tables_and_skips_rejected_rows(self):
        transcript = """# Stream

## Mid stream

| Time | Moment |
| --- | --- |
| 00:01:00 | **Big** moment |

### Verdict — where to cut

| Tier | Time | Moment |
| --- | --- | --- |
| — | 00:02:00 | rejected |
| A | 00:03:00–00:03:30 | confirmed |
"""
        cuts = """CUT at 00:00:58   (silent 2.0s, a -> b)
CUT at 00:01:12   (silent 3.0s, a -> b)
CUT at 00:02:58   (silent 2.0s, a -> b)
CUT at 00:03:32   (silent 4.0s, a -> b)
CUT at 00:03:40   (silent 2.0s, a -> b)
"""

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            stream = d / 'saba_abc'
            stream.mkdir()
            (stream / 'transcript v2.md').write_text(transcript, encoding='utf-8')
            (stream / 'cutpoints_abc.txt').write_text(cuts, encoding='utf-8')
            out = d / 'clips_plan.json'

            run_script('plan_clips_v2.py', stream, '--out', out, '--duration', '600')
            plan = json.loads(out.read_text(encoding='utf-8'))

            self.assertEqual(len(plan), 2)
            self.assertEqual(plan[0]['start'], 58)
            self.assertEqual(plan[1]['start'], 178)
            self.assertFalse(any('rejected' in ' '.join(c['labels']) for c in plan))


class VendoredLibTest(unittest.TestCase):
    def test_make_multi_clip_draft_imports_vendored_capcutlib(self):
        env = os.environ.copy()
        env.pop('PREPROCESS_REPO', None)
        code = (
            f"import sys; sys.path.insert(0, {str(SCRIPTS)!r}); "
            "import make_multi_clip_draft as m; print(m.cc.__file__)"
        )
        result = subprocess.run(
            [sys.executable, '-c', code],
            capture_output=True, text=True, check=True, env=env, cwd=str(REPO),
        )
        self.assertEqual(
            Path(result.stdout.strip()).resolve(),
            (REPO / 'capcutlib.py').resolve(),
        )


class CutPlanTest(unittest.TestCase):
    def test_cut_plan_clips_writes_one_file_per_entry_in_order(self):
        import capcutlib as cc

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            stream = d / 'saba_abc'
            stream.mkdir()
            (stream / 'clips_plan.json').write_text(json.dumps([
                {'idx': 2, 'start': 10, 'end': 20, 'duration': 10,
                 'labels': ['**Second moment**'], 'moments': [10, 20]},
                {'idx': 1, 'start': 0, 'end': 5, 'duration': 5,
                 'labels': ['First moment'], 'moments': [0, 5]},
            ]), encoding='utf-8')
            (stream / 'source [fE-zDTm6-OI].mkv').write_bytes(b'\0' * 8)
            out = d / 'clips'

            real_run = cc.subprocess.run
            calls = []

            class Done:
                returncode = 0
                stdout = ''
                stderr = ''

            def fake_run(cmd, **kw):
                calls.append(cmd)
                Path(cmd[-1]).write_bytes(b'\0' * 4)
                return Done()

            cc.subprocess.run = fake_run
            try:
                res = cc.cut_plan_clips(str(stream), str(out))
                again = cc.cut_plan_clips(str(stream), str(out))
            finally:
                cc.subprocess.run = real_run

            self.assertTrue(res['ok'])
            self.assertEqual(res['clips'], 2)
            self.assertEqual(res['written'], 2)
            self.assertEqual(res['total_sec'], 15.0)
            self.assertEqual([Path(p).name for p in res['files']],
                             ['01_First_moment_fE-zDTm6-OI.mkv',
                              '02_Second_moment_fE-zDTm6-OI.mkv'])
            self.assertEqual(len(calls), 2)
            self.assertTrue(all('-c' in c and 'copy' in c for c in calls))
            self.assertTrue(all('0:a:0?' in c for c in calls))

            self.assertEqual(again['written'], 0)
            self.assertEqual(again['skipped'], 2)


class ManifestTest(unittest.TestCase):
    def test_clip_manifest_is_deterministic_and_names_upload_files(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            stream = d / 'reine_Zh2yEPTjx1Y'
            stream.mkdir()
            (stream / 'clips_plan.json').write_text(json.dumps([
                {'idx': 1, 'start': 12.5, 'end': 42.5, 'duration': 30.0,
                 'labels': ['**Funny** fail'], 'moments': [15, 40],
                 'slug': 'funny_fail'},
                {'idx': 2, 'start': 100, 'end': 400, 'duration': 300.0,
                 'labels': ['Boss fight'], 'moments': [110, 390],
                 'slug': 'boss_fight'},
            ]), encoding='utf-8')
            (stream / 'cjson_Zh2yEPTjx1Y.info.json').write_text(
                json.dumps({'id': 'Zh2yEPTjx1Y', 'upload_date': '20261118'}),
                encoding='utf-8')

            run_script('clip_manifest.py', stream)
            first = (stream / 'clips_manifest.json').read_bytes()
            run_script('clip_manifest.py', stream)
            self.assertEqual(first, (stream / 'clips_manifest.json').read_bytes())

            clips = json.loads(first)
            self.assertEqual(len(clips), 2)
            short, long_ = clips
            self.assertEqual((short['talent'], short['youtube_id'],
                              short['stream_date']), ('reine', 'Zh2yEPTjx1Y',
                                                      '2026-11-18'))
            self.assertEqual(short['filename'],
                             'reine__2026-11-18__short__01__funny_fail.mp4')
            self.assertEqual(long_['filename'],
                             'reine__2026-11-18__long__02__boss_fight.mp4')
            self.assertEqual((short['kind'], short['thumb_required']),
                             ('short', False))
            self.assertEqual((long_['kind'], long_['thumb_required']),
                             ('long', True))
            self.assertEqual([c['duration_s'] for c in clips], [30.0, 300.0])
            for c in clips:
                self.assertRegex(
                    c['filename'],
                    r'^reine__\d{4}-\d{2}-\d{2}__(short|long)__\d{2}__[a-z0-9_]+\.mp4$')

    def test_clip_manifest_date_override(self):
        with tempfile.TemporaryDirectory() as td:
            stream = Path(td) / 'saba_abcDEFGHIJK'
            stream.mkdir()
            (stream / 'clips_plan.json').write_text(json.dumps([
                {'idx': 1, 'start': 0, 'end': 90, 'labels': ['x'], 'slug': 'x'},
            ]), encoding='utf-8')
            run_script('clip_manifest.py', stream, '--date', '2026-12-01')
            clips = json.loads((stream / 'clips_manifest.json').read_text('utf-8'))
            self.assertEqual(clips[0]['stream_date'], '2026-12-01')
            self.assertEqual(clips[0]['filename'],
                             'saba__2026-12-01__long__01__x.mp4')


if __name__ == '__main__':
    unittest.main()
