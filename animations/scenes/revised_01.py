"""Could a useful fluid test make the differential wider?"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from manim import VGroup, FadeIn, ReplacementTransform
from core.components import COLORS, MUTED
from core.spoken_scene import SpokenScene, words, differential, column


class RevisedClinicalFilm(SpokenScene):
    goal = '01'

    def slide_prior(self):
        self.add(words('Pleural effusion  •  one of three causes', 0, 2.12, size=28, color=MUTED),
                 differential(self.model['prior'], width=5.8))

    def slide_finding(self):
        self.add(differential(self.model['prior'], x=-1.25),
                 words('Before testing', -1.25, 1.97, size=25))
        rates = column([f'{p:.0%}' for p in self.model['likelihood']], 4.22, top=1.05, gap=.95)
        self.reveal('rates', words('P(exudate | cause)', 4.22, 1.97, size=25), rates)

    def slide_condition(self):
        after = self.model['observed']
        names = ('Heart failure', 'Pneumonia', 'Malignancy')
        self.add(column(names,-4.7,top=1.12,gap=.89,width=3,size=26),
                 column([f'{p*1000:.0f}' for p in self.model['prior']], -1.6, top=1.12,gap=.89),
                 words('Before test', -1.6, 2.05,size=26,color=MUTED))
        counts = [f'{p*1000:.0f}' for p in after.joint]
        self.reveal('select', words('Exudates',1.0,2.05,size=26,color=MUTED),
                    column(counts,1.0,top=1.12,gap=.89),
                    words(f'Total  {sum(after.joint)*1000:.0f}',1,-1.65,size=26))
        self.reveal('normalize', words('Among exudates',4.3,2.05,size=26,color=MUTED),
                    column([f'{n}/180 = {p:.0%}' for n,p in zip(counts,after.posterior)],
                           4.3,top=1.12,gap=.89,width=3.5,size=28))

    def slide_observed(self):
        initial = differential(self.model['prior'], width=5)
        self.add(initial, words('Before the result   H ≈ 0.569 bits',0,-2.1,size=28,color=MUTED))
        self.play_event('compare', ReplacementTransform(initial, differential(self.model['observed'].posterior,width=5)),
                        FadeIn(words('After the exudative result   H = 1.500 bits',0,2.02,size=30)))

    def slide_expected(self):
        self.add(words('Two possible outcomes of the same fluid test',0,2.03,size=28,color=MUTED))
        names = ('Exudative', 'Non-exudative')
        groups = VGroup()
        for x, name, result in zip((-3.1,3.1), names, (self.model['observed'],self.model['absent'])):
            groups.add(words(f'{name}   {result.evidence_probability:.0%}',x,.93, size=33),
                       words('  /  '.join(f'{p:.2%}' for p in result.posterior),x,.08,size=25,width=5.4),
                       words(f"Entropy ≈ {self.model['observed_h' if name=='Exudative' else 'absent_h']:.3f} bits",
                             x,-.64,size=24,color=MUTED))
        self.reveal('branches', groups)
        self.reveal('average', words('0.18 × 1.500 + 0.82 × 0.107 ≈ 0.358 bits',0,-1.9,size=32))

    def slide_apply(self):
        self.add(words('After the observed exudative finding',0,2.05,size=27,color=MUTED),
                 differential(self.model['observed'].posterior, width=5.8),
                 words('Before testing, expected information gain ≈ 0.211 bits',0,-2.1,size=26))
