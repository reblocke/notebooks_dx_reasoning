"""Follow the same binary update in three coordinate systems."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from manim import always_redraw, ValueTracker, linear
from core.components import MUTED
from core.rulers import ruler_rows, dynamic_marks
from core.spoken_scene import SpokenScene, words, column


class RevisedClinicalFilm(SpokenScene):
    goal = '02'

    def slide_predict(self):
        self.add(words('Pneumonia before the finding',0,1.5,size=32,color=MUTED),
                 words('10%',0,.25,size=60),
                 words('Does three times as likely mean 30%?',0,-1.37,size=33))

    def slide_odds(self):
        self.add(words('Pretest odds',-4.25,1.25,size=28,color=MUTED),
                 words('1 with : 9 without',-4.25,.25,size=31,width=3.8))
        self.reveal('multiply', words('After multiplying by 3',0,1.25,size=27,color=MUTED),
                    words('3 : 9  =  1 : 3',0,.25,size=33,width=3.8))
        self.reveal('convert', words('Among all four',4.25,1.25,size=28,color=MUTED),
                    words('1 / (1 + 3) = 25%',4.25,.25,size=31,width=3.8),
                    words('Probability counts the case in the total.',0,-1.65,size=30))

    def rulers(self, kind, event, answers, *, inverse=False):
        examples = self.model['examples']
        self.add(ruler_rows(examples,kind), words('Open circle = starting belief',0,2.25,size=23,color=MUTED))
        tracker = ValueTracker(1 if inverse else 0)
        marks = always_redraw(lambda: dynamic_marks(examples,kind,tracker.get_value(),inverse=inverse))
        self.add(marks)
        self.play_event(event, tracker.animate(rate_func=linear).set_value(0 if inverse else 1))
        marks.update(0)
        marks.clear_updaters()
        self.add(column(answers,5.13,top=1.38,gap=1.22,width=3,size=25))

    def slide_patients(self):
        self.rulers('probability','move_probability',['25%  (+15 pp)','75%  (+25 pp)','96.43%  (+6.43 pp)'])

    def slide_factor(self):
        self.rulers('odds','move_odds',['1/9 → 1/3','1 → 3','9 → 27'])

    def slide_logs(self):
        self.rulers('log_odds','move_logs',['+ln 3']*3)

    def slide_apply(self):
        self.rulers('log_odds','inverse',['Back to 10%','Back to 50%','Back to 90%'],inverse=True)
        self.add(words('Mathematical inverse   × ⅓', 0, -1.85, size=26, color=MUTED))
        self.reveal('conditional_rates',
                    words('P(negative | pneumonia, first positive)  /  '
                          'P(negative | no pneumonia, first positive)', 0, -2.55, size=25))
