"""Follow evidence to a belief, then compare actions at that belief."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from manim import VGroup, Dot, Line, Arrow, DashedLine, ValueTracker, always_redraw, linear
from manim import GrowArrow, Create, FadeIn, FadeOut
from core.components import MUTED
from core.leaf_components import (POSITIVE, NEGATIVE, leaf_axes, leaf_guide, result_curve,
                                  utility_axes, utility_line, threshold_mark, utility_mark)
from core.math import log_odds
from core.decision_math import utility_difference
from core.spoken_scene import SpokenScene, words, column


def side(text,y,color=MUTED):
    return words(text,3.85,y,size=26,color=color,width=5.7)


class RevisedClinicalFilm(SpokenScene):
    goal='06'

    def slide_predict(self):
        for x,row in zip((-4.15,0,4.15),self.model['examples']):
            self.add(words(f"{row['prior']:.0%}",x,.72,size=50),
                     words('positive result',x,-.29,size=26,color=POSITIVE))
        self.add(words('Estimated probability of pneumonia before testing',0,2.04,size=28,color=MUTED),
                 words('Suppose the same benefit and cost apply to all three.',0,-1.75,size=27))

    def slide_leaf(self):
        plot,axes=leaf_axes()
        lp,lm=self.model['lr_positive'],self.model['lr_negative']
        self.add(plot,result_curve(axes,lp),result_curve(axes,lm),
                 side('Sensitivity 60%    Specificity 80%',1.69),
                 side('10% before either result',.95))
        up=leaf_guide(axes,.1,lp)
        self.reveal('positive_leaf',up,side('Positive   10% → 25%',-.03,POSITIVE))
        self.play_event('negative_leaf',FadeOut(up),FadeIn(leaf_guide(axes,.1,lm)),
                        FadeIn(side('Negative   10% → 5.26%',-1.0,NEGATIVE)))

    def slide_logit(self):
        plot,axes=leaf_axes(log=True)
        self.add(plot,side('Post-test log odds',1.63),side('= pretest log odds + ln(LR)',.96))
        for lr,event,y,legend in [(self.model['lr_positive'],'positive_line',-.1,'Positive   +ln(3)'),
                                  (self.model['lr_negative'],'negative_line',-.98,'Negative   −ln(2)')]:
            self.reveal(event,result_curve(axes,lr,log=True),
                        side(legend,y,POSITIVE if lr>1 else NEGATIVE))

    def slide_second(self):
        p0=self.model['examples'][0]['prior']
        p1=self.model['examples'][0]['positive']
        p2=self.model['sequential_posterior']
        def point(p):
            return [3*log_odds(p)+3.3,0,0]
        self.add(Line([-5.7,0,0],[5.4,0,0],color=MUTED,stroke_width=2),
                 words('Natural log odds',0,-1.16,size=24,color=MUTED),
                 Dot(point(p0),radius=.075), words('10%',point(p0)[0],-.46,size=25))
        for event,a,b,caption,color in [('first_evidence',p0,p1,'+ln 3',POSITIVE),
                                         ('conditional_evidence',p1,p2,'+ln 2',NEGATIVE)]:
            arrow=Arrow(point(a),point(b),buff=0,color=color,tip_length=.16)
            self.play_event(event,GrowArrow(arrow),
                            FadeIn(words(caption,(point(a)[0]+point(b)[0])/2,.44,size=28,color=color)),
                            FadeIn(words(f'{b:.0%}',point(b)[0],-.46,size=25)))
            if event=='first_evidence':
                self.add(words('Among first positives:  P(second | disease) = 0.8',0,2.0,size=28),
                         words('Among first positives:  P(second | no disease) = 0.4',0,1.33,size=28))
        self.add(words('Conditional LR  =  0.8 / 0.4  =  2',0,-2.17,size=29))

    def slide_payoffs(self):
        plot,axes=utility_axes()
        self.add(plot,side('Act versus defer',1.73),side('Disease present   +4 units',.87),
                 side('Disease absent   −1 unit',.12))
        self.reveal('payoff_line',utility_line(axes),side('G(p) = 4p − (1 − p)',-.8))
        self.reveal('tie',threshold_mark(axes),side('At 20%, G = 0',-1.77,POSITIVE))

    def slide_crossing(self):
        plot,axes=utility_axes()
        start=self.model['examples'][0]
        p=ValueTracker(start['prior'])
        marker=always_redraw(lambda:utility_mark(axes,p.get_value()))
        self.add(plot,utility_line(axes),threshold_mark(axes),marker,side('At 10%   defer',1.65))
        self.play_event('cross',p.animate(rate_func=linear).set_value(start['positive']))
        marker.update(0)
        marker.clear_updaters()
        self.add(side('Positive → 25%   act',.75,POSITIVE))
        self.reveal('negative_action',utility_mark(axes,start['negative']),
                    side('Negative → 5.26%   defer',-.13,NEGATIVE))
        self.add(side('50% and 90% starts',-1.22),side('Act before and after positive',-1.87))

    def slide_estimates(self):
        data=self.model['examples']
        for x,heading in [(-4.72,'Start'),(-2.0,'G before'),(1.05,'G after positive'),(4.45,'Change in G')]:
            self.add(words(heading,x,1.9,size=26,color=MUTED,width=3.5))
        for i,row in enumerate(data):
            y=.85-i*.88
            self.add(words(f"{row['prior']:.0%}",-4.72,y,size=29),
                     words(f"{row['utility_prior']:+.2f}",-2,y,size=29))
        values=VGroup()
        for i,row in enumerate(data):
            y=.85-i*.88
            values.add(words(f"{row['utility_positive']:+.2f}",1.05,y,size=29),
                       words(f"{row['utility_change']:+.2f}",4.45,y,size=31,color=POSITIVE))
        self.reveal('revisions',values,words('G = expected utility of acting minus deferring',0,-2.11,size=27))

    def slide_cost(self):
        plot,axes=utility_axes()
        cost=ValueTracker(1)
        p=self.model['examples'][0]['positive']
        changing=always_redraw(lambda:VGroup(utility_line(axes,cost.get_value()),
                                             threshold_mark(axes,cost.get_value()),
                                             utility_mark(axes,p,cost.get_value())))
        guide=DashedLine(axes.c2p(p,-4),axes.c2p(p,4),color=MUTED,dash_length=.10)
        self.add(plot,guide,changing,side('Probability stays at 25%',1.68),
                 side('Original threshold 20%   act',.85))
        self.play_event('raise_cost',cost.animate(rate_func=linear).set_value(4))
        changing.update(0)
        changing.clear_updaters()
        self.add(side('New threshold 50%   defer',-.28,NEGATIVE),
                 side(f'At 25%, G = {utility_difference(p,4,4):.0f} units',-1.17))

    def slide_apply(self):
        self.add(column(['Original benefit 4, cost 1','Action threshold   20% = odds 1:4 = log odds −ln 4',
                         'Updated belief   25% = odds 1:3 = log odds −ln 3',
                         'Above the threshold on each scale   →   act'],
                        top=1.72,gap=1.01,size=31,width=12.1))
