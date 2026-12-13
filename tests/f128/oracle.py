"""Independent binary128 arithmetic oracle using exact Python integers.

No host floating-point arithmetic, SoftFloat, or compiler runtime is used.
Results are big-endian IEEE bit patterns and SoftFloat-compatible exception
flags. Tininess is detected after rounding; NaNs are canonicalized.
"""
SIGN=1<<127
FRAC=(1<<112)-1
INF=0x7fff<<112
NAN=INF|(1<<111)
MAX=INF-1
MIN_EXP=-16494


def parts(bits):
    sign=bool(bits&SIGN);exponent=(bits>>112)&0x7fff;fraction=bits&FRAC
    if exponent==0x7fff:return sign,'nan' if fraction else 'inf',fraction,0
    return sign,'finite',fraction if not exponent else (1<<112)|fraction,MIN_EXP if not exponent else exponent-16383-112


def rounded(numerator,denominator,exponent,sign,mode):
    if mode not in range(4):raise ValueError('unsupported rounding mode')
    k=numerator.bit_length()-denominator.bit_length()
    if k>=0:
        if numerator<(denominator<<k):k-=1
    elif (numerator<<-k)<denominator:k-=1
    k+=exponent
    unit=max(k-112,MIN_EXP)
    shift=exponent-unit
    n,d=(numerator<<shift,denominator) if shift>=0 else (numerator,denominator<<-shift)
    mantissa,remainder=divmod(n,d)
    increment=(mode==0 and (remainder*2>d or (remainder*2==d and mantissa&1))) or (bool(remainder) and ((mode==2 and sign) or (mode==3 and not sign)))
    mantissa+=bool(increment)
    if mantissa>=(1<<113):mantissa>>=1;unit+=1
    field=unit+112+16383 if mantissa>=(1<<112) else 0
    if field>=0x7fff:
        infinity=mode==0 or (mode==2 and sign) or (mode==3 and not sign)
        return (SIGN if sign else 0)|(INF if infinity else MAX),5
    flags=1 if remainder else 0
    # IEEE tininess-after-rounding uses the destination precision with an
    # unbounded exponent, before rounding again to the subnormal quantum.
    # A result rounded up to min-normal can therefore still raise underflow.
    tiny=k < -16382
    if tiny and k == -16383:
        unbounded_unit=k-112
        shift=exponent-unbounded_unit
        un,ud=(numerator<<shift,denominator) if shift>=0 else (numerator,denominator<<-shift)
        um,ur=divmod(un,ud)
        ui=(mode==0 and (ur*2>ud or (ur*2==ud and um&1))) or (bool(ur) and ((mode==2 and sign) or (mode==3 and not sign)))
        tiny=um+bool(ui)<(1<<113)
    if tiny and remainder:flags|=2
    return (SIGN if sign else 0)|(field<<112)|(mantissa&FRAC),flags


def calculate(op,a,b,mode=0):
    if op not in ['add','sub','mul','div'] or mode not in range(4):raise ValueError((op,mode))
    sa,ca,ma,ea=parts(a);sb,cb,mb,eb=parts(b)
    if ca=='nan' or cb=='nan':
        invalid=(ca=='nan' and not ma&(1<<111)) or (cb=='nan' and not mb&(1<<111))
        return NAN,16 if invalid else 0
    if op=='sub':sb=not sb
    if op in ['add','sub']:
        if ca=='inf' or cb=='inf':
            if ca==cb=='inf' and sa!=sb:return NAN,16
            return INF|(SIGN if (sa if ca=='inf' else sb) else 0),0
        exponent=min(ea,eb)
        total=((-ma if sa else ma)<<(ea-exponent))+((-mb if sb else mb)<<(eb-exponent))
        if not total:return SIGN if ((sa and sb) or (sa!=sb and mode==2)) else 0,0
        return rounded(abs(total),1,exponent,total<0,mode)
    sign=sa!=sb
    if op=='mul':
        if (ca=='inf' and cb=='finite' and not mb) or (cb=='inf' and ca=='finite' and not ma):return NAN,16
        if ca=='inf' or cb=='inf':return INF|(SIGN if sign else 0),0
        if not ma or not mb:return SIGN if sign else 0,0
        return rounded(ma*mb,1,ea+eb,sign,mode)
    if ca==cb=='inf' or (ca==cb=='finite' and not ma and not mb):return NAN,16
    if ca=='inf':return INF|(SIGN if sign else 0),0
    if cb=='inf':return SIGN if sign else 0,0
    if not mb:return INF|(SIGN if sign else 0),8
    if not ma:return SIGN if sign else 0,0
    return rounded(ma,mb,ea-eb,sign,mode)
