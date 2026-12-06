"""Compare both disease-state denominators for each observed test result."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from manim import VGroup, Line, Arrow, Dot, FadeIn, RoundedRectangle
from core.components import MUTED
from core.cohort_components import DISEASE, NO_DISEASE, people, selected_destinations
from core.spoken_scene import SpokenScene, words, column


def group_labels():
    return VGroup(words('Disease present',-3.15,1.94,size=29,color=DISEASE),
                  words('100 people',-3.15,1.31,size=26,color=DISEASE),
                  words('Disease absent',3.15,1.94,size=29,color=NO_DISEASE),
                  words('900 people',3.15,1.31,size=26,color=NO_DISEASE))


def rate_pair(negative):
    return VGroup(words('With disease',-3.15,1.74,size=28,color=DISEASE),
                  words('Without disease',3.15,1.74,size=28,color=NO_DISEASE),
                  words('P(negative | disease)' if negative else 'P(positive | disease)',
                        -3.15,.95,size=28,color=DISEASE),
                  words('P(negative | no disease)' if negative else 'P(positive | no disease)',
                        3.15,.95,size=28,color=NO_DISEASE))


class RevisedClinicalFilm(SpokenScene):
    goal = '05'

    def slide_predict(self):
        self.add(words('Pretest probability   10%',0,1.52,size=32,color=MUTED),
                 words('Negative result',0,.28,size=48),
                 words('99% sensitivity. Is the remaining probability 1%?',0,-1.38,size=31))

    def slide_denominator(self):
        self.add(words('In the accuracy study',-3.2,1.53,size=29,color=MUTED),
                 words('Among people with disease',-3.2,.42,size=31,width=5.8,color=DISEASE),
                 words('How many test positive?',-3.2,-.41,size=29,width=5.8),
                 words('At the bedside',3.2,1.53,size=29,color=MUTED),
                 words('Among people testing negative',3.2,.42,size=31,width=6),
                 words('How many have disease?',3.2,-.41,size=29,width=5.8),
                 words('The observed result can occur in either disease state.',0,-2.04,size=26,color=MUTED))

    def cohort_result(self, profile, *, negative):
        counts = self.model['profiles'][profile]['counts']
        sign='negative' if negative else 'positive'
        a,b=counts['disease_'+sign],counts['no_disease_'+sign]
        affected=people(a,DISEASE,(-3.15,.45))
        unaffected=people(b,NO_DISEASE,(3.15,.45))
        self.add(group_labels())
        if negative:
            self.reveal('false_negative',affected)
            self.reveal('true_negatives',unaffected)
        else:
            self.reveal('false_positives',unaffected)
            self.reveal('true_positives',affected)
        targets=selected_destinations(a+b)
        motions=[mark.animate.move_to(target) for mark,target in zip([*affected,*unaffected],targets,strict=True)]
        box=RoundedRectangle(width=5.1,height=1.22,corner_radius=.13,stroke_width=2,
                             color=NO_DISEASE).move_to([0,-.78,0])
        outcome=self.model['profiles'][profile]['examples'][0][sign]
        self.play_event('negative_group' if negative else 'positive_group',*motions,FadeIn(box))
        self.add(words(f'{a} with disease among {a+b} {sign} results  ≈  {outcome:.2%}',
                       0,-2.02,size=29))

    def slide_negatives(self):
        self.cohort_result('A',negative=True)

    def slide_lrminus(self):
        self.add(rate_pair(True))
        self.reveal('negative_rates',words('1 / 100 = 1%',-3.15,.09,size=33,color=DISEASE),
                    words('18 / 900 = 2%',3.15,.09,size=33),
                    words('LR− = 1% / 2% = ½',0,-1.09,size=35))
        self.reveal('negative_odds',words('Odds  1:9 × ½ = 1:18     →     Probability  1/19 ≈ 5.26%',0,-2.14,size=29))

    def slide_controlled(self):
        a=self.model['profiles']['A']
        d=self.model['profiles']['D']
        self.add(words('Same 1,000 people, 10% prior, 99% sensitivity',0,2.14,size=28,color=MUTED))
        for x,profile in [(-3.28,a),(3.28,d)]:
            self.add(words(f"Specificity  {profile['specificity']:.0%}",x,1.23,size=32),
                     words('1 negative with disease',x,.39,size=26,color=DISEASE))
        self.reveal('more_negatives',*[words(f"{p['counts']['no_disease_negative']} negatives without disease",
                    x,-.37,size=26,width=5.9,color=NO_DISEASE) for x,p in [(-3.28,a),(3.28,d)]])
        self.reveal('controlled_result',
                    words('1 / 19 ≈ 5.26%',-3.28,-1.31,size=33),
                    words('1 / 811 ≈ 0.123%',3.28,-1.31,size=33),
                    words('LR− = 1% / 2% = ½',-3.28,-2.11,size=25),
                    words('LR− = 1% / 90% = 1/90',3.28,-2.11,size=25))

    def slide_positives(self):
        self.cohort_result('B',negative=False)

    def slide_lrplus(self):
        self.add(rate_pair(False),words('2 / 100 = 2%',-3.15,.09,size=33,color=DISEASE),
                 words('9 / 900 = 1%',3.15,.09,size=33))
        self.reveal('positive_odds',words('LR+ = 2% / 1% = 2',0,-1.08,size=35),
                    words('Odds  1:9 × 2 = 2:9     →     Probability  2/11 ≈ 18.18%',0,-2.14,size=29))

    def slide_apply(self):
        self.add(words('One positive likelihood ratio  ×10',0,2.09,size=31,color=MUTED))
        for i,example in enumerate(self.model['profiles']['C']['examples']):
            p,q=example['prior'],example['positive']
            y=1.08-1.7*i
            a=lambda v: [-3.1+7.3*v,y,0]
            self.add(Line(a(0),a(1),color=MUTED,stroke_width=2),words(f'Start {p:.0%}',-4.95,y,size=25),
                     Dot(a(p),radius=.07,color=NO_DISEASE))
            for tick in (0,.5,1):
                self.add(words(f'{tick:.0%}',a(tick)[0],y-.34,size=19,color=MUTED))
            self.reveal('low_prior' if i==0 else 'high_prior',
                        Arrow(a(p),a(q),buff=0,color=DISEASE,tip_length=.13),
                        words(f'{q:.1%}',5.43,y,size=29,color=DISEASE))
