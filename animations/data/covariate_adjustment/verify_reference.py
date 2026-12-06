#!/usr/bin/env python3
"""Independent reference oracle for synthetic educational examples. Python 3 stdlib only.
Run: python reference/verify_reference.py (optional --write to regenerate JSON and CSV).
Not production animation code. All quantities are hypothetical, not clinical data.
"""
from itertools import combinations
from math import sqrt, isclose
from statistics import mean, variance, pvariance
from pathlib import Path
import argparse, csv, json

RAW = (
    (-2.1,-1.6,-1.3,-1.0,-.8,-.4,-.2,.1,.3,.6,1.,1.3,1.6,2.,2.2,2.8),
    (-.8,.6,1.2,-1.5,.2,1.8,-.4,-1.1,1.5,-.3,.9,-1.8,.5,1.1,-.9,.2),
    (.5,-1.4,.9,1.6,-.7,.3,-1.8,1.1,-.2,1.4,-.9,.4,-1.1,.8,-.5,.1),
)
DEMO=(2,4,6,8,9,11,13,16)
COUNTER=(1,3,5,7,9,11,13,15)
HEIGHT=(158,162,166,170,174,178,182,186)

def check(a,b):
    assert isclose(a,b,rel_tol=1e-10,abs_tol=1e-10), (a,b)

def dot(a,b): return sum(x*y for x,y in zip(a,b))
def sub(a,b): return [x-y for x,y in zip(a,b)]
def center(a): return [x-mean(a) for x in a]
def orthonormal(raw):
    basis=[]
    for r in raw:
        v=center(r)
        for q in basis:
            c=dot(v,q)/dot(q,q)
            v=sub(v,[c*x for x in q])
        s=sqrt(variance(v)); basis.append([x/s for x in v])
    for i,q in enumerate(basis):
        check(mean(q),0);check(variance(q),1)
        for j in range(i): check(dot(q,basis[j]),0)
    return basis

def build_rows():
    u,v,w=orthonormal(RAW)
    rows=[]
    for i,(a,b,c) in enumerate(zip(u,v,w),1):
        x=145+20*a; m1=145+.6*(x-145); m2=m1+sqrt(112)*b
        y0=m2+12*c
        rows.append(dict(id=i,x=x,z=b,m1=m1,m2=m2,mbad=145-12*a,y0=y0,y1=y0-5))
    return rows

def diff(a,t):
    return mean(a[i] for i in range(len(a)) if i in t)-mean(a[i] for i in range(len(a)) if i not in t)

def allocation(rows,ids):
    n=len(rows); t={i-1 for i in ids}; assert len(t)==n//2
    y=[r['y1'] if i in t else r['y0'] for i,r in enumerate(rows)]
    out={}
    for s in ('raw','m1','m2','mbad'):
        m=[0 if s=='raw' else r[s] for r in rows]; res=sub(y,m)
        out[s]=dict(delta=diff(res,t),observed_difference=diff(y,t),predicted_difference=diff(m,t),
                    control_mean=mean(res[i] for i in range(n) if i not in t),
                    treatment_mean=mean(res[i] for i in t),
                    standardized_control=mean(m)+mean(res[i] for i in range(n) if i not in t),
                    standardized_treatment=mean(m)+mean(res[i] for i in t))
        check(out[s]['delta'],out[s]['observed_difference']-out[s]['predicted_difference'])
    return out

def enumerate_trial(rows):
    n=len(rows); scores={s:[] for s in ('raw','m1','m2','mbad')}
    for t0 in combinations(range(n),n//2):
        t=set(t0); y=[r['y1'] if i in t else r['y0'] for i,r in enumerate(rows)]
        for s,vals in scores.items():
            m=[0 if s=='raw' else r[s] for r in rows];vals.append(diff(sub(y,m),t))
    return {s:dict(n=len(vals),mean=mean(vals),variance=pvariance(vals),sd=sqrt(pvariance(vals)),min=min(vals),max=max(vals)) for s,vals in scores.items()}

def main(write=False):
    rows=build_rows(); y0=[r['y0'] for r in rows]
    resvar={s:variance([r['y0']-(0 if s=='raw' else r[s]) for r in rows]) for s in ('raw','m1','m2','mbad')}
    for s,v in zip(('raw','m1','m2','mbad'),(400,256,144,832)):check(resvar[s],v)
    en=enumerate_trial(rows)
    for s,var in zip(('raw','m1','m2','mbad'),(100,64,36,208)):
        assert en[s]['n']==12870;check(en[s]['mean'],-5);check(en[s]['variance'],var)
    demo=allocation(rows,DEMO); counter=allocation(rows,COUNTER)
    for s,expected in zip(('raw','m1','m2'),(1.1181995821176827,-.018167378058105754,-5.588547376972096)):
        check(demo[s]['delta'],expected)
    assert abs(counter['m2']['delta']+5)>abs(counter['raw']['delta']+5)
    for s in demo:check(demo[s]['standardized_treatment']-demo[s]['standardized_control'],demo[s]['delta'])
    # Nonconstant effects: exact fixed-score unbiasedness is not limited to the constant-effect example.
    # Equal mean effect by construction; variance and R^2 identities need not persist.
    het=[dict(r,y1=r['y0']-5+.1*(r['x']-145)) for r in rows]
    en_het=enumerate_trial(het)
    check(mean(r['y1']-r['y0'] for r in het),-5)
    for s in en_het:check(en_het[s]['mean'],-5)
    hrows=[dict(id=i,x=x,m1=x,m2=x,mbad=0,y0=x,y1=x+2) for i,x in enumerate(HEIGHT,1)]
    hen=enumerate_trial(hrows); hdemo=allocation(hrows,(2,4,6,8))
    assert hen['raw']['n']==70;check(hen['raw']['mean'],2);check(hen['raw']['variance'],48)
    check(hen['m1']['mean'],2);check(hen['m1']['variance'],0)
    check(hdemo['raw']['delta'],6);check(hdemo['m1']['delta'],2)
    # Binary example: equal prognostic stratum shares in target population.
    p0=[.1,.6]; p1=[.5*p/(1-p+.5*p) for p in p0]
    odds=lambda p:p/(1-p)
    for p,q in zip(p0,p1):check(odds(q)/odds(p),.5)
    binary=dict(p0=p0,p1=p1,mu0=mean(p0),mu1=mean(p1),conditional_or=.5,marginal_or=odds(mean(p1))/odds(mean(p0)),rd=mean(p1)-mean(p0))
    check(binary['marginal_or'],.5884016973125884)
    # Hypothetical larger trial: normal approximation, center chosen at -5, not fixture data.
    large={}
    for s,var in resvar.items():
        se=sqrt(var*(1/100+1/100)); large[s]=dict(se=se,ci=[-5-1.96*se,-5+1.96*se])
    result=dict(scope='Synthetic examples only. All allocations equally weighted.',
                height=dict(demo=hdemo,enumeration=hen),bp=dict(demo_ids=DEMO,counter_ids=COUNTER,
                demo=demo,counter=counter,residual_sample_variance=resvar,enumeration=en,
                heterogeneous_effect_test=en_het),binary=binary,large_trial=large)
    if write:
        root=Path(__file__).resolve().parent
        (root/'expected_results.json').write_text(json.dumps(result,indent=2)+'\n')
        with (root/'bp_participants.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader();writer.writerows(rows)
        with (root/'height_participants.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(hrows[0])); writer.writeheader();writer.writerows(hrows)
    print('PASS: all 70 height and 12,870 BP allocations; fixed-score mean invariance, exact variance, HTE check, standardization, noncollapsibility and larger-trial arithmetic.')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--write',action='store_true');main(p.parse_args().write)
