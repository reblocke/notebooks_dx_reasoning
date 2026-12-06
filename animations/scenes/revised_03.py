"""Show how probability weights the surprise of a possible diagnosis."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from manim import ValueTracker, always_redraw, linear, FadeIn
from core.components import COLORS, MUTED
from core.entropy_components import axes, rectangles, rare_a_leader
from core.entropy_geometry import rectangle_geometry
from core.math import entropy, bridge
from core.spoken_scene import SpokenScene, words, column


class RevisedClinicalFilm(SpokenScene):
    goal = '03'

    def slide_predict(self):
        self.add(words('Hypothetical cardiac cause',0,1.68,size=31,color=MUTED),
                 words('10%   →   1%',0,.35,size=56,color=COLORS[0]),
                 words('More surprising if true. What happens to its expected contribution?',0,-1.35,size=30))

    def slide_build(self):
        self.add(axes(),column(['Cardiac cause','Probability   10%'],3.9,top=1.5,gap=.72,width=4.7))
        p=self.model['states']['R1']['p']
        self.reveal('height',rectangles(p,(0,)),words('Surprise   3.32 bits',3.9,-.12,size=29,width=4.5))
        self.reveal('product',words('0.10 × 3.32 ≈ 0.332 bits',3.85,-1.19,size=28,width=4.8))

    def slide_rare(self):
        p=ValueTracker(.10)
        def distribution():
            a=p.get_value()
            return [a,(1-a)/2,(1-a)/2]
        changing=always_redraw(lambda: rectangles(distribution(),(0,)))
        self.add(axes(), changing, column(['Cardiac cause','Start at 10%','Area ≈ 0.332 bits'],3.85,top=1.5,width=4.6))
        self.play_event('narrow',p.animate(rate_func=linear).set_value(.01))
        changing.update(0)
        changing.clear_updaters()
        self.add(rare_a_leader(distribution()),words('At 1%   ≈ 0.066 bits',3.85,-1.4,size=29,width=4.7))

    def slide_sum(self):
        p=self.model['states']['R0']['p']
        self.add(axes(),rectangles(p,(0,)),words('Probability × surprise',3.85,1.92,size=28,width=4.7,color=MUTED),
                 words('½ × 1 bit = ½ bit',3.85,1.05,size=30,color=COLORS[0]))
        self.reveal('all_areas',rectangles(p,(1,2)),words('¼ × 2 bits = ½ bit',3.85,.13,size=30,color=COLORS[1]),
                    words('¼ × 2 bits = ½ bit',3.85,-.77,size=30,color=COLORS[2]))
        self.reveal('sum_areas',words(f'Total   {entropy(p):.2f} bits',3.85,-1.82,size=30))

    def slide_maximum(self):
        prior=self.model['prior']
        uniform=self.model['states']['U']['p']
        t=ValueTracker(0)
        def current():
            a=t.get_value()
            if a<=1:
                return [(1-a)*u+a*p for u,p in zip(uniform,prior)]
            return bridge(prior,self.model['likelihood'],a-1)
        changing=always_redraw(lambda: rectangles(current()))
        self.add(axes(),changing,words('Three equal probabilities',3.89,1.65,size=27,width=4.7),
                 words('Maximum ≈ 1.585 bits',3.89,1.04,size=25,color=MUTED))
        self.play_event('concentrate', t.animate(rate_func=linear).set_value(1))
        self.add(words('90% / 5% / 5%   ≈ 0.569 bits',3.89,.05,size=26,width=4.8))
        self.play_event('reopen', t.animate(rate_func=linear).set_value(2))
        changing.update(0)
        changing.clear_updaters()
        self.add(words('50% / 25% / 25%   = 1.5 bits',3.89,-1.02,size=26,width=4.8))

    def slide_apply(self):
        p=self.model['states']['R2']['p']
        self.add(axes(),rectangles(p,(0,)),rare_a_leader(p),
                 column(['1% probability','6.64 bits of surprise','0.066 bits of entropy','How harmful would a miss be?'],
                        4.4,top=1.55,gap=.88,width=4.8,size=28))
