"""Exercise each storyboard in an isolated producer tree, at both playback rates."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from core.films import resolve_film
from core.provenance import source_files_for_film
from core.speech_timeline import build_audio, compile_timeline

ROOT=Path(__file__).resolve().parents[1]

SCENE_CHECK = """
import importlib, json, sys
from pathlib import Path
from manim import tempconfig
root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from core.films import resolve_film
film = resolve_film(sys.argv[2], 'clinical')
cls = importlib.import_module('scenes.'+film.scene[:-3]).RevisedClinicalFilm
for fps in (15,30):
    with tempconfig(dict(dry_run=True,frame_rate=fps,pixel_height=240,pixel_width=426,
                         progress_bar='none',verbosity='ERROR')):
        scene = cls()
        hold = scene.hold_until
        def checked_hold(frame):
            for m in scene.mobjects:
                if not len(m.get_all_points()):
                    continue
                assert m.get_left()[0] >= -7.12 and m.get_right()[0] <= 7.12, (frame,m)
                assert m.get_bottom()[1] >= -4 and m.get_top()[1] <= 4, (frame,m)
            hold(frame)
        scene.hold_until = checked_hold
        scene.construct_from(root)
        assert scene.frame15 == scene.timing['duration_frames']
        assert round(scene.time*fps) == scene.frame15*(fps//15)
for name,m in list(sys.modules.items()):
    if name.startswith(('core.','scenes.')) and getattr(m,'__file__',None):
        assert Path(m.__file__).is_relative_to(root),name
"""


class SpokenScenes(unittest.TestCase):
    def test_scoped_snapshots_and_slide_boundaries(self):
        for number in range(1,7):
            goal=f'{number:02}'
            with self.subTest(goal=goal), tempfile.TemporaryDirectory() as folder:
                root=Path(folder)
                film=resolve_film(goal,'clinical')
                for source in source_files_for_film(ROOT,film.slug,film.scene,True):
                    destination=root/source.relative_to(ROOT)
                    destination.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copy2(source,destination)
                slides=json.loads((root/film.storyboard).read_text())
                # Every phrase is two seconds, enough to exercise its authored reveal.
                record=build_audio(slides,root,root/'fixture.wav',lambda *_:b'\x60\x00'*96000)
                _,timing=compile_timeline(slides,record)
                (root/f'{film.slug}_timing.json').write_text(json.dumps(timing))
                check=subprocess.run([sys.executable,'-I','-B','-c',SCENE_CHECK,str(root),goal],
                                     cwd=root,capture_output=True,text=True)
                self.assertEqual(check.returncode,0,check.stderr[-2500:])
