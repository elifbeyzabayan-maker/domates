"""Text normalisation for speech only (captions keep the original words)."""
import re

ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'x x twenty thirty forty fifty sixty seventy eighty ninety'.split()


def _two(n: int) -> str:
    return ONES[n] if n < 20 else TENS[n // 10] + ('' if n % 10 == 0 else '-' + ONES[n % 10])


def year(n: int) -> str:
    """1910 → nineteen ten · 1905 → nineteen oh five · 1900 → nineteen hundred · 2005 → two thousand five."""
    hi, lo = divmod(n, 100)
    if 2000 <= n < 2010:
        return 'two thousand' + ('' if lo == 0 else ' ' + ONES[lo])
    if lo == 0:
        return _two(hi) + ' hundred'
    return _two(hi) + ' ' + ('oh ' + ONES[lo] if lo < 10 else _two(lo))


def speakable_text(t: str) -> str:
    # Kokoro otherwise reads "1910" as "nineteen hundred and ten"
    return re.sub(r'(?<![\d,$])\b(1[1-9]\d\d|20\d\d)\b(?!,\d)', lambda m: year(int(m.group(1))), t)
