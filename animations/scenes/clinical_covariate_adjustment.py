"""Speech-timed covariate adjustment film. Every selection reconstructs its entry state."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from manim import FadeIn, FadeOut, Group, Scene, Succession, Text, Transform, VGroup, config

from core.adjustment_exhibits import exhibit
from core.adjustment_graphics import BG, GRID, LIGHT, MINT, MUTED, Layers, line, txt
from core.story07 import validate_fixtures


def section_label(chapter):
    if chapter <= 4:
        return 'HEIGHT THOUGHT EXPERIMENT'
    if chapter <= 9:
        return 'SYNTHETIC BLOOD PRESSURE TRIAL'
    if chapter <= 13:
        return 'FIXED BASELINE FORECASTS'
    if chapter <= 15:
        return 'REPEATED RANDOMIZATION'
    if chapter == 16:
        return 'HYPOTHETICAL LARGER TRIAL'
    if chapter == 19:
        return 'SEPARATE BINARY EXAMPLE'
    return 'READING A RANDOMIZED TRIAL'


class ClinicalCovariateAdjustment(Scene):
    def hold_until(self, target):
        frames = target - self.frame15
        if frames < 0:
            raise ValueError('Visual event passed its spoken cue')
        if frames:
            # Cairo floors static frame counts, and uses arange for moving frames.
            self.wait(frames / 15 + 1e-8, frozen_frame=True)
            self.frame15 = target

    def show_chrome(self, cue):
        self.remove(self.chrome)
        self.chrome = VGroup(
            txt(section_label(int(cue['beat_id'][-2:])), -6.28, 3.67, 18, MINT, bold=True),
            txt(cue['title'], -6.31, 3.13, 38, LIGHT, 12.60, bold=True),
            line(-6.28, 2.74, 6.28, 2.74),
            txt(cue['caption'], 0, -2.57, 25, MUTED, 12.60, align='center'),
        )
        self.add(self.chrome)

    def transition(self, target, frames):
        previous = self.layers
        moves = [
            Transform(previous.moving[key], obj)
            for key, obj in target.moving.items()
            if key in previous.moving
        ]
        old = [obj for key, obj in previous.fixed.items() if key not in target.fixed]
        old.extend(obj for key, obj in previous.moving.items() if key not in target.moving)
        new = [obj for key, obj in target.fixed.items() if key not in previous.fixed]
        new.extend(obj for key, obj in target.moving.items() if key not in previous.moving)
        if old or new:
            # Successive fades keep two different table entries from overprinting.
            effects = ([FadeOut(Group(*old))] if old else []) + ([FadeIn(Group(*new))] if new else [])
            moves.append(Succession(*effects))
        if moves:
            self.play(*moves, run_time=frames / 15 - 1e-8)
            self.frame15 += frames
        else:
            self.hold_until(self.frame15 + frames)
        self.layers = target
        # Replace transformed objects by the exact computed endpoints.
        self.clear()
        self.add(self.chrome, *target.fixed.values(), *target.moving.values())

    def construct(self):
        validate_fixtures(ROOT / 'data/covariate_adjustment')
        paths = list(ROOT.glob('07_covariate_adjustment*_timing.json'))
        if len(paths) != 1:
            raise ValueError('Render from a frozen snapshot containing one selected timeline')
        timing = json.loads(paths[0].read_text())
        self.camera.background_color = BG
        self.frame15 = 0
        self.chrome = VGroup()
        self.layers = exhibit(timing['entry_view']) if timing['entry_view'] else Layers()
        self.add(*self.layers.fixed.values(), *self.layers.moving.values())
        states = []
        for cue in timing['cues']:
            self.hold_until(cue['start_frame'])
            self.show_chrome(cue)
            for e in timing['events']:
                if e['beat_id'] == cue['beat_id']:
                    self.hold_until(e['start_frame'])
                    view = e['id'].split('_', 1)[1]
                    self.transition(exhibit(view), e['end_frame'] - e['start_frame'])
                    labels = [
                        m
                        for group in (self.chrome, *self.layers.fixed.values())
                        for m in group.get_family()
                        if isinstance(m, Text)
                    ]
                    states.append(
                        dict(
                            event=e['id'],
                            frame15=self.frame15,
                            participants=self.layers.participants,
                            quantities=self.layers.measures,
                            labels=[
                                dict(
                                    text=m.original_text,
                                    box=[
                                        float(m.get_left()[0]),
                                        float(m.get_bottom()[1]),
                                        float(m.get_right()[0]),
                                        float(m.get_top()[1]),
                                    ],
                                )
                                for m in labels
                            ],
                        )
                    )
            self.hold_until(cue['end_frame'])
        receipt = Path(config.media_dir) / (Path(config.output_file).stem + '_states.json')
        receipt.write_text(json.dumps(states, indent=2) + '\n')
