"""Rebuild the movies pages from films.txt and the reviews folder.

  python _movies/build.py

Needs Pillow (pip install pillow) only when a review has a new poster.
Jekyll skips folders that start with an underscore, so nothing in _movies is published.
"""
import collections, datetime, html, io, re, string, sys
from films import HERE, SLUG, Problem, read, read_state

SITE = HERE.parent / "movies"
PAGE = SITE / "index.html"
# One colour per half star. Each is brighter than the last, and all stand out from the page.
RAMP = ["#4a5f89", "#56618b", "#68678a", "#7d6f85", "#987a82",
        "#b38778", "#cb976d", "#e2ab6a", "#f2c47c", "#ffe3a8"]
FIELDS = {"title", "film", "date", "intro", "poster", "film-name", "about", "credits", "poster-credit", "poster-description", "spoilers", "show-rating"}
NEW_TAB = ' target="_blank" rel="noopener"'


def glyphs(r):
    return "★" * (r // 2) + ("½" if r % 2 else "")


def spoken(r):
    return f"{r / 2:g} out of 5"


def day(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


# ---------- Reviews ----------
def curly(s):
    s = re.sub(r"(^|[\s(\[“‘*])\"", r"\1“", s).replace('"', "”")
    return re.sub(r"(^|[\s(\[“*])'", r"\1‘", s).replace("'", "’")


def text(s):
    return html.escape(curly(s), quote=False)


def attr(s):
    return html.escape(curly(s), quote=False).replace('"', "&quot;")


def inline(s):
    """**bold**, *italic* and [links](https://...)"""
    out = []
    for i, part in enumerate(re.split(r"(\[[^\]]+\]\(https?://[^\s)]+\))", s)):
        if i % 2:
            label, url = re.fullmatch(r"\[([^\]]+)\]\((.+)\)", part).groups()
            out.append(f'<a href="{html.escape(url)}"{NEW_TAB}>{text(label)}</a>')
        else:
            part = re.sub(r"\*\*(\S(?:.*?\S)?)\*\*", r"<strong>\1</strong>", text(part))
            out.append(re.sub(r"\*(\S(?:.*?\S)?)\*", r"<em>\1</em>", part))
    return "".join(out)


def load_review(path, films):
    name = f"reviews/{path.name}"
    try:
        head, _, body = path.read_text(encoding="utf-8-sig").strip().partition("\n\n")
    except UnicodeDecodeError:
        raise Problem(f"{name} is not a plain text file. Save it as UTF-8 text.")
    r = {}
    for line in head.splitlines():
        k, colon, v = line.partition(":")
        k = k.strip().lower()
        if not colon or k not in FIELDS:
            raise Problem(f"{name}: I don't recognise the line \"{line}\". Leave an empty line between the details and the review.")
        r[k] = v.strip()
    missing = [k for k in ("title", "film", "date", "intro") if not r.get(k)]
    if missing:
        raise Problem(f"{name} is missing: {', '.join(missing)}")
    if not SLUG.fullmatch(r["film"]):
        raise Problem(f"{name}: film should be the last part of the film's Letterboxd address, like irandu-vaanam")
    try:
        day(r["date"])
    except ValueError:
        raise Problem(f"{name}: write the date like 2026-12-25")
    blocks = [" ".join(b.split()) for b in re.split(r"\n\s*\n", body) if b.strip()]
    if not blocks:
        raise Problem(f"{name} has no review text. Leave an empty line, then write the review.")
    film = films.get(r["film"])
    r["film-name"] = r.get("film-name") or (film.title if film else r["film"].replace("-", " ").title())
    show = r.get("show-rating", "yes").lower()
    if show not in ("yes", "no"):
        raise Problem(f"{name}: show-rating should be yes or no")
    r["rating"] = film.rating if film and show == "yes" else 0
    r["body"] = "\n".join(f'    <p class="big">{inline(b[1:].strip())}</p>' if b.startswith(">") else f"    <p>{inline(b)}</p>"
                          for b in blocks)
    return r


def pictures(r):
    """Write the poster, its blurred backdrop and the link preview. Returns the poster's size and the preview's name."""
    out = SITE / r["film"]
    poster = out / "poster.jpg"
    source = r.get("poster") and HERE / "reviews" / r["poster"].replace("\\", "/").rsplit("/", 1)[-1]
    if source and not source.exists():
        raise Problem(f"The poster {source.name} is not in _movies/reviews. File names must match exactly, including capitals.")
    if not source and not poster.exists():
        raise Problem(f"The review of {r['film-name']} needs a poster. Upload one to _movies/reviews and add a line like poster: {r['film']}.jpg")
    from PIL import Image, ImageFilter, ImageOps
    if source:
        try:
            im = Image.open(source)
            im.load()
        except Exception:
            raise Problem(f"{source.name} could not be opened as a picture. Use a JPG or PNG.")
        data = source.read_bytes()
        if im.format != "JPEG" or im.height > 1200 or im.getexif().get(0x0112, 1) != 1:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1200, 1200), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=86, optimize=True, progressive=True)
            data = buf.getvalue()
        if not poster.exists() or poster.read_bytes() != data:
            out.mkdir(exist_ok=True)
            poster.write_bytes(data)
            im = Image.open(poster).convert("RGB")
            im.resize((156, 234), Image.LANCZOS).filter(ImageFilter.GaussianBlur(14)).save(out / "ambient.jpg", quality=88)
            wide = ImageOps.fit(im, (300, 158)).filter(ImageFilter.GaussianBlur(16)).resize((1200, 630), Image.BICUBIC)
            wide = Image.blend(wide, Image.new("RGB", wide.size, "#07090c"), .45)
            front = im.copy()
            front.thumbnail((800, 550), Image.LANCZOS)
            wide.paste(front, ((1200 - front.width) // 2, (630 - front.height) // 2))
            wide.save(out / "preview.jpg", quality=88)
    with Image.open(poster) as im:
        size = im.size
    return size, "preview.jpg" if (out / "preview.jpg").exists() else "preview.png"


def stars(r, label=None):
    return f'<span class="st" role="img" aria-label="{label or spoken(r)}">{glyphs(r)}</span>'


def write_review(r):
    (w, h), preview = r["size"], r["preview"]
    about = ""
    if r.get("about") or r.get("credits"):
        credit = f"<small>{text(r['poster-credit'])}</small>" if r.get("poster-credit") else ""
        about = (f'\n  <aside class="film"><b>{text(r.get("about") or r["film-name"])}</b>'
                 f'{text(r.get("credits", ""))}{credit}</aside>')
    page = string.Template((HERE / "review.html").read_text(encoding="utf-8")).substitute(
        title=text(r["title"]), title_attr=attr(r["title"]), intro=text(r["intro"]), intro_attr=attr(r["intro"]),
        film=r["film"], preview=preview, w=w, h=h, date=r["date"], day=day(r["date"]),
        alt=attr(r.get("poster-description") or f"{r['film-name']} poster"),
        verdict=f'\n      <p class="verdict">{stars(r["rating"], "Rated")}{spoken(r["rating"])}</p>' if r["rating"] else "",
        spoilers=f'\n  <p class="spoiler"><strong>Spoilers ahead.</strong> {text(r["spoilers"])}</p>' if r.get("spoilers") else "",
        body=r["body"], about=about)
    (SITE / r["film"]).mkdir(exist_ok=True)
    (SITE / r["film"] / "index.html").write_text(page, encoding="utf-8", newline="\n")


def feature(r):
    url, (w, h) = f"/movies/{r['film']}/", r["size"]
    when = f"{datetime.date.fromisoformat(r['date']):%B %Y}"
    return f'''  <div class="sky" aria-hidden="true"><img src="{r['film']}/ambient.jpg" alt=""></div>
  <nav class="crumbs" aria-label="Breadcrumb"><a href="/">‹ Paridhi</a></nav>
  <div class="feature">
    <div>
      <h1>Movies. <span>Thoughts on films I can’t stop arguing about.</span></h1>
      <h2><a href="{url}">{text(r['title'])}</a></h2>
      <p class="dek">{text(r['intro'])}</p>
      <p class="meta">{stars(r['rating']) if r['rating'] else ''}{text(r['film-name'])}, {when}.{' Spoilers.' if r.get('spoilers') else ''}</p>
      <a class="btn" href="{url}">Read the review</a>
    </div>
    <a class="poster" href="{url}" tabindex="-1" aria-hidden="true"><img src="{r['film']}/poster.jpg" width="{w}" height="{h}" alt="" style="view-transition-name:poster-{r['film']}"></a>
  </div>'''


def more(reviews):
    if not reviews:
        return ""
    cards = "\n".join(
        f'''    <li><a href="/movies/{r['film']}/"><img src="{r['film']}/poster.jpg" width="{r['size'][0]}" height="{r['size'][1]}" alt="" loading="lazy" style="view-transition-name:poster-{r['film']}">'''
        f'''<b>{text(r['title'])}</b><span>{stars(r['rating']) if r['rating'] else ''}{text(r['film-name'])}</span></a></li>''' for r in reviews)
    return f'''  <section class="more">
    <h2>More reviews</h2>
    <ul>
{cards}
    </ul>
  </section>'''


# ---------- The film list ----------
def row(f, on_site):
    t = html.escape(f.title)
    review = f"/movies/{f.slug}/" if f.slug in on_site else f.review_link
    link = ""
    if review:
        link = f'<a class="rv" href="{review}"{"" if review.startswith("/") else NEW_TAB} aria-label="My review of {t}">Review</a>'
    st = stars(f.rating) if f.rating else '<span class="st none">Not rated</span>'
    return f'<li data-r="{f.rating}" data-y="{f.year}"><a class="t" href="{f.link}"{NEW_TAB}>{t}</a>{link}{st}</li>'


def main():
    films = read()
    by_slug = {f.slug: f for f in films}
    reviews = [load_review(p, by_slug) for p in sorted((HERE / "reviews").glob("*.txt"))]
    if not reviews:
        raise Problem("There are no reviews in _movies/reviews.")
    if len({r["film"] for r in reviews}) != len(reviews):
        raise Problem("Two reviews are for the same film.")
    reviews.sort(key=lambda r: (r["date"], r["film"]), reverse=True)
    for r in reviews:
        r["size"], r["preview"] = pictures(r)

    years = collections.OrderedDict()
    for f in films:
        years.setdefault(f.year, []).append(f)
    if list(years) != sorted(years, reverse=True):
        raise Problem("films.txt should run from the newest year to the oldest.")
    on_site = {r["film"] for r in reviews}
    log = "\n".join(f'<section class="group"><h3>{y}</h3><ul>\n' + "\n".join(row(f, on_site) for f in fs) + "\n</ul></section>"
                    for y, fs in years.items())
    count = collections.Counter(f.rating for f in films)
    top = max([v for k, v in count.items() if k], default=1)
    bars = "\n".join(
        f'<button type="button" data-r="{r}" aria-pressed="false" aria-label="{spoken(r)}, {count[r]} films" '
        f'style="--c:{RAMP[r - 1]};--h:{count[r] / top:.3f}">'
        f'<span class="n">{count[r]}</span><i></i><span class="l">{(str(r // 2) if r > 1 else "") + ("½" if r % 2 else "")}</span></button>'
        for r in range(1, 11))

    page = PAGE.read_text(encoding="utf-8")
    blocks = {"feature": feature(reviews[0]), "more": more(reviews[1:]), "log": log, "bars": bars}
    words = {"total": str(len(films)), "unrated": str(count[0]), "updated": day(read_state()["updated"])}
    for key, value in {**blocks, **words}.items():
        value = f"\n{value}\n" if key in blocks and value else value
        page, n = re.subn(rf"(<!--{key}-->).*?(<!--/{key}-->)", lambda m: m[1] + value + m[2], page, flags=re.S)
        if n != 1:
            raise Problem(f"movies/index.html has lost its <!--{key}--> marker.")
    image = f"https://skparidhi.github.io/movies/{reviews[0]['film']}/{reviews[0]['preview']}"
    page = re.sub(r'(<meta property="og:image" content=")[^"]*', lambda m: m[1] + image, page)
    if page.count('<li data-r="') != len(films):
        raise Problem("The film list did not build correctly.")
    # Everything checked out, so write the pages
    for r in reviews:
        write_review(r)
    PAGE.write_text(page, encoding="utf-8", newline="\n")
    print(f"{len(films)} films, {len(films) - count[0]} rated, {len(reviews)} review{'s' * (len(reviews) != 1)}")


if __name__ == "__main__":
    try:
        main()
    except Problem as e:
        sys.exit(f"::error::{e}")
