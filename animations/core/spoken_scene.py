"""Manim slide cuts and reveals driven exclusively by a frozen speech timeline."""
import importlib
import json
from pathlib import Path

from manim import Scene, Group, VGroup, Line, Rectangle, FadeIn, config

from .components import BG, COLORS, MUTED, WHITE, label
from .films import resolve_film


def words(text, x, y, *, size=30, color=WHITE, width=11.8):
    return label(text, size, color, width).move_to([x, y, 0])


def column(texts, x=0, *, top=1.1, gap=.85, width=11.5, size=31):
    return VGroup(*[words(text, x, top-i*gap, size=size, width=width)
                    for i, text in enumerate(texts)])


def differential(probabilities, *, x=0, width=4.1, names=('Heart failure', 'Pneumonia', 'Malignancy')):
    group = VGroup()
    for i, (name, p) in enumerate(zip(names, probabilities, strict=True)):
        y = 1.05 - i*.95
        left = x-width/2
        group.add(words(name, left-1.45, y, size=26, width=2.6, color=COLORS[i]),
                  Line([left,y,0], [left+width,y,0], color='#374151', stroke_width=4),
                  Rectangle(width=width*p, height=.19, stroke_width=0, fill_color=COLORS[i],
                            fill_opacity=1).move_to([left+width*p/2,y,0]),
                  words(f'{100*p:.0f}%', left+width+.75, y, size=26, width=1.3))
    return group


class SpokenScene(Scene):
    goal = ''

    def construct(self):
        self.construct_from(Path(__file__).resolve().parents[1])

    def construct_from(self, root):
        film = resolve_film(self.goal, 'clinical')
        self.camera.background_color = BG
        self.timing = json.loads((root/f'{film.slug}_timing.json').read_text())
        model = importlib.import_module(film.story_module)
        self.model = model.story(root/film.fixture_path) if self.goal == '05' else model.story()
        self.frame15 = 0
        self.pending = []
        for cue in self.timing['cues']:
            self.hold_until(cue['start_frame'])
            self.clear()
            self.add(words(cue['title'], 0, 3.11, size=39, width=13.1),
                     words(cue['caption'], 0, -3.34, size=26, width=13),
                     words('ILLUSTRATIVE MODEL', 0, 3.71, size=17, color=MUTED))
            self.pending = [e for e in self.timing['events'] if e['beat_id'] == cue['beat_id']]
            getattr(self, 'slide_' + cue['beat_id'])()
            if self.pending:
                raise ValueError(f"Unplayed visual events on {cue['beat_id']}")
            self.hold_until(cue['end_frame'])

    def hold_until(self, target):
        count = target - self.frame15
        if count < 0:
            raise ValueError('Slide passed its speech boundary')
        if count:
            # Cairo computes repeat count via floor(duration / dt).
            self.wait(count/15 + 1e-8, frozen_frame=True)
            self.frame15 = target

    def play_event(self, name, *animations):
        if not self.pending or self.pending[0]['id'] != name:
            raise ValueError(f'Unexpected visual event {name}')
        event = self.pending.pop(0)
        self.hold_until(event['start_frame'])
        # Dynamic plays use arange(0, duration, dt), unlike frozen waits.
        duration = (event['end_frame'] - self.frame15)/15
        self.play(*animations, run_time=max(1/config.frame_rate, duration-1e-8))
        self.frame15 = event['end_frame']

    def reveal(self, name, *items):
        self.play_event(name, FadeIn(Group(*items)))
