"""Shared by the scripts that cut training lines."""


def single(line, page) -> bool:
    """False when the line's box is taller than the page's line spacing allows, so its crop takes in the
    neighbouring lines too (skewed or tightly set pages): a one-line label on that would teach the wrong thing."""
    tops = sorted(l["box"][1] for l in page["lines"] if l.get("role") == "body")
    gaps = sorted(b - a for a, b in zip(tops, tops[1:]) if b > a)
    if len(gaps) < 3:
        return True
    return line["box"][3] - line["box"][1] <= 1.1 * gaps[len(gaps) // 2]
