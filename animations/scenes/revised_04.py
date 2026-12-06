"""Distinguish changing diagnostic beliefs from a scalar uncertainty score."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from manim import Group, VGroup, Line, Dot, FadeIn, FadeOut, ReplacementTransform
from core.atlas_components import triangle, trace_axes, bars, path, trace, legend
from core.atlas_geometry import position
from core.components import COLORS, MUTED
from core.math import entropy
from core.spoken_scene import SpokenScene, words, differential


def cause_key():
    return VGroup(*[words(text,x,2.52,size=21,color=COLORS[i]) for i,(text,x) in enumerate(
        [('A   Heart failure',-4.4),('B   Pneumonia-related',0),('C   Malignancy',4.4)])])


class RevisedClinicalFilm(SpokenScene):
    goal = '04'

    @property
    def states(self):
        return self.model['cases']['substitution']['states']

    def slide_predict(self):
        self.add(words('Before the four findings',0,2.05,size=27,color=MUTED),
                 differential(self.states[0],width=5.9),
                 words('Start and end entropy  ≈  0.922 bits',0,-2,size=29))

    def slide_switch(self):
        chart=differential(self.states[0],width=5.9)
        title=words('Before the findings',0,2.05,size=29,color=MUTED)
        self.add(chart,title,words('Entropy ≈ 0.922 bits',0,-2.04,size=30))
        self.play_event('switch_leader', ReplacementTransform(chart,differential(self.states[-1],width=5.9)),
                        ReplacementTransform(title,words('After the fourth finding',0,2.05,size=29,color=MUTED)))

    def slide_map(self):
        current_bars = bars(self.states[0])
        self.add(cause_key(),triangle(),legend(),trace_axes(),current_bars,
                 Dot(position(self.states[0]),radius=.07))
        self.play_event('map_path', FadeIn(path(self.states)), FadeIn(trace(self.states)),
                        ReplacementTransform(current_bars, bars(self.states[-1])))

    def slide_windows(self):
        self.add(cause_key(),triangle(),legend(),trace_axes())
        current=VGroup(bars(self.states[0]),words('Starting distribution',3.7,-2.53,size=25))
        self.add(current)
        for event, first, last, note in [('early_window',0,2,'Findings 1–2'),
                                         ('late_window',2,4,'Findings 3–4'),
                                         ('full_window',0,4,'Full encounter')]:
            updated=VGroup(path(self.states,first=first,last=last),trace(self.states,first=first,last=last),
                           bars(self.states[last]),words(note,3.7,-2.53,size=25))
            self.play_event(event,FadeOut(current),FadeIn(updated))
            current=updated

    def slide_paths(self):
        self.add(words('Entropy in bits after findings 0–4',0,2.2,size=27,color=MUTED))
        for event, case, title, center in [
                ('converge','convergence','Convergence',-4.4),
                ('reopening','reopening','Reopening',0),
                ('ambiguous','persistent_ambiguity','Persistent ambiguity',4.4)]:
            left=center-1.53
            states=self.model['cases'][case]['states']
            self.add(trace_axes(left,-.8,3.06,1.75,small=True),
                     words(title,center,1.45,size=25,width=3.9))
            self.reveal(event,trace(states,left,-.8,3.06,1.75,small=True),
                        words(f'{entropy(states[0]):.2f} → {entropy(states[-1]):.2f} bits',
                              center,-1.72,size=24,width=3.9))
        self.add(words('Shared vertical scale   0 to 1.65 bits',0,-2.4,size=22,color=MUTED))

    def slide_apply(self):
        self.add(cause_key(),triangle(),legend(),path(self.states),trace_axes(),trace(self.states),
                 bars(self.states[-1]),words('Four findings, a new leading cause',3.5,-2.54,size=23,width=6.2))
