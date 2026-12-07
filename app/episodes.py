"""Episode numbers stored as text on a TV volume: '1-15', '1, 3, 5', '1-4, 7'.

Numbers are production numbers. Shared by the web app and export_json.py;
docs/js/normalize.js (parseEpisodes) reads the same format.
"""
import re

_RANGE = re.compile(r"^(\d+)\s*(?:-|–|—|to)\s*(\d+)$", re.IGNORECASE)
MAX_RANGE = 10_000


def parse_episodes(value):
    """-> (sorted unique episode numbers, list of pieces that couldn't be read)."""
    numbers, bad = set(), []
    if value is None or value == "":
        return [], bad
    pieces = value if isinstance(value, (list, tuple)) else str(value).split(",")
    for piece in pieces:
        s = str(piece).strip()
        if not s:
            continue
        m = _RANGE.match(s)
        if m:
            lo, hi = sorted((int(m.group(1)), int(m.group(2))))
            if hi - lo > MAX_RANGE:
                bad.append(s)
            else:
                numbers.update(range(lo, hi + 1))
        elif s.isdigit():
            numbers.add(int(s))
        else:
            bad.append(s)
    return sorted(numbers), bad


def format_ranges(numbers):
    """[1, 2, 3, 5, 7, 8] -> '1–3, 5, 7–8'"""
    out, i = [], 0
    while i < len(numbers):
        j = i
        while j + 1 < len(numbers) and numbers[j + 1] == numbers[j] + 1:
            j += 1
        out.append(f"{numbers[i]}–{numbers[j]}" if j > i else str(numbers[i]))
        i = j + 1
    return ", ".join(out)


def coverage(ep_count, volumes):
    """Which of 1..ep_count the volumes cover: (owned_count, missing_numbers), or (None, None) if unknown."""
    if not ep_count:
        return None, None
    owned = set()
    for v in volumes:
        owned.update(n for n in v["episode_numbers"] if 1 <= n <= ep_count)
    return len(owned), [n for n in range(1, ep_count + 1) if n not in owned]
