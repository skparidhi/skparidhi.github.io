"""Rebuild the film log in movies/index.html from films.txt.

Usage: python _movies/build.py
films.txt has one film per line, newest first:
  Title (Year)|letterboxd-slug|rating in half stars, 0 = not rated|liked|review: 0, 1 or a path
Jekyll skips folders that start with an underscore, so this one is not published.
"""
import collections, html, pathlib, re

HERE = pathlib.Path(__file__).parent
PAGE = HERE.parent / "movies" / "index.html"
ON_SITE = {"irandu-vaanam": "/movies/irandu-vaanam/"}  # reviews written for this site
RAMP = ["#4a5f89", "#56618b", "#68678a", "#7d6f85", "#987a82",
        "#b38778", "#cb976d", "#e2ab6a", "#f2c47c", "#ffe3a8"]


def glyphs(r):
    return "★" * (r // 2) + ("½" if r % 2 else "")


def spoken(r):
    return f"{r / 2:g} out of 5"


films = []
for line in (HERE / "films.txt").read_text(encoding="utf-8").splitlines():
    name, slug, r, _liked, review = line.split("|")
    title, year = re.fullmatch(r"(.+) \((\d{4})\)", name).groups()
    if review == "1":
        review = f"/skparidhi/film/{slug}/"
    films.append((title, int(year), slug, int(r), ON_SITE.get(slug) or (review != "0" and "https://letterboxd.com" + review)))


def row(f):
    title, year, slug, r, review = f
    t = html.escape(title)
    ext = ' target="_blank" rel="noopener"'
    link = ""
    if review:
        link = f'<a class="rv" href="{review}"{"" if review.startswith("/") else ext} aria-label="My review of {t}">Review</a>'
    stars = (f'<span class="st" role="img" aria-label="{spoken(r)}">{glyphs(r)}</span>' if r
             else '<span class="st none">Not rated</span>')
    return (f'<li data-r="{r}" data-y="{year}"><a class="t" href="https://letterboxd.com/film/{slug}/"{ext}>{t}</a>'
            f'{link}{stars}</li>')


years = collections.OrderedDict()
for f in films:
    years.setdefault(f[1], []).append(f)
log = "\n".join(
    f'<section class="group"><h3>{y}</h3><ul>\n' + "\n".join(map(row, fs)) + "\n</ul></section>"
    for y, fs in years.items())

count = collections.Counter(f[3] for f in films)
top = max(v for k, v in count.items() if k)
bars = "\n".join(
    f'<button type="button" data-r="{r}" aria-pressed="false" aria-label="{spoken(r)}, {count[r]} films" '
    f'style="--c:{RAMP[r - 1]};--h:{count[r] / top:.3f}">'
    f'<span class="n">{count[r]}</span><i></i><span class="l">{(str(r // 2) if r > 1 else "") + ("½" if r % 2 else "")}</span></button>'
    for r in range(1, 11))

page = PAGE.read_text(encoding="utf-8")
for key, value in {"log": log, "bars": bars, "total": str(len(films)), "unrated": str(count[0])}.items():
    pattern = rf"(<!--{key}-->).*?(<!--/{key}-->)"
    nl = "\n" if key in ("log", "bars") else ""
    page, n = re.subn(pattern, lambda m: m[1] + nl + value + nl + m[2], page, flags=re.S)
    assert n, f"marker {key} missing"
PAGE.write_text(page, encoding="utf-8", newline="\n")
print(f"{len(films)} films, {len(films) - count[0]} rated, {len(years)} years")
