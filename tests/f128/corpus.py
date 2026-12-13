"""Deterministic boundary/random binary128 pairs; no target-dependent layout."""
import random
from oracle import SIGN,FRAC,INF,NAN,MAX

ONE=0x3fff<<112
VALUES=[('zero',0),('negzero',SIGN),('minsub',1),('negminsub',SIGN|1),
        ('maxsub',FRAC),('minnormal',1<<112),('nextnormal',(1<<112)+1),
        ('one',ONE),('nextone',ONE+1),('two',0x4000<<112),
        ('max',MAX),('negmax',SIGN|MAX),('inf',INF),('neginf',SIGN|INF),
        ('qnan',NAN),('snan',INF|1)]


def random_pairs(count,seed=0x1286809):
    rng=random.Random(seed)
    for i in range(count):
        a,b=rng.getrandbits(128),rng.getrandbits(128)
        regime=i%6
        if regime==1:
            b=(b&SIGN)|(a&INF)|(b&FRAC)
        elif regime==2:
            exponent=rng.randrange(1,0x7fff)<<112
            fraction=rng.getrandbits(112)
            a=exponent|fraction
            b=SIGN|exponent|((fraction+rng.randrange(1,16))&FRAC)
        elif regime==3:
            ea,eb=rng.choice([0,1,2,0x3f8e,0x3fff,0x4000,0x7ffd,0x7ffe,0x7fff]),rng.choice([0,1,2,0x3fff,0x7ffe])
            a=(a&SIGN)|(ea<<112)|(a&FRAC);b=(b&SIGN)|(eb<<112)|(b&FRAC)
        elif regime==4:
            a=ONE|(1<<rng.randrange(112));b=ONE|(1<<rng.randrange(112))
        elif regime==5:
            a=ONE|rng.randrange(16);b=((16383-113)<<112)|rng.randrange(4)
        yield a,b


def fixed_pairs():
    for an,a in VALUES:
        for bn,b in VALUES:yield an+'-'+bn,a,b
    for i,(a,b) in enumerate(random_pairs(64)):yield f'mixed-{i:03}',a,b
