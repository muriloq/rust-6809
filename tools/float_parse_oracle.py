"""Exact decimal-to-IEEE oracle using integers, independent of Rust's parser."""
import re
from fractions import Fraction


def bits(text, width):
    if width not in (32, 64):
        raise ValueError('only binary32/binary64')
    match = re.fullmatch(r'([+-]?)(?:([0-9]+)(?:\.([0-9]*))?|\.([0-9]+))(?:[eE]([+-]?[0-9]+))?', text)
    if not match:
        raise ValueError('not a finite decimal literal')
    sign, integer, fraction, leading_fraction, exponent = match.groups()
    fraction = leading_fraction if integer is None else (fraction or '')
    coefficient = int((integer or '0') + fraction)
    exponent = int(exponent or '0') - len(fraction)
    if abs(exponent) > 4096:
        raise ValueError('oracle exponent budget exceeded')
    value = Fraction(coefficient * 10**exponent, 1) if exponent >= 0 else Fraction(coefficient, 10**-exponent)
    sign_bit = (sign == '-') << (width - 1)
    if not value:
        return sign_bit
    precision, exponent_bits = (24, 8) if width == 32 else (53, 11)
    bias = (1 << (exponent_bits - 1)) - 1
    smallest = 1 - bias
    largest = bias
    n, d = value.numerator, value.denominator
    power = n.bit_length() - d.bit_length()
    below = (n < d << power) if power >= 0 else (n << -power < d)
    if below:
        power -= 1
    if power > largest:
        return sign_bit | ((1 << exponent_bits) - 1) << (precision - 1)
    shift = precision - 1 - max(power, smallest)
    scaled_n, scaled_d = (n << shift, d) if shift >= 0 else (n, d << -shift)
    significand, remainder = divmod(scaled_n, scaled_d)
    if remainder * 2 > scaled_d or (remainder * 2 == scaled_d and significand & 1):
        significand += 1
    if power < smallest:
        return sign_bit | significand
    if significand == 1 << precision:
        significand >>= 1
        power += 1
    if power > largest:
        return sign_bit | ((1 << exponent_bits) - 1) << (precision - 1)
    return sign_bit | ((power + bias) << (precision - 1)) | (significand - (1 << (precision - 1)))
