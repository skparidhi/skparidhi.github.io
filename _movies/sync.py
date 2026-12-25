"""Bring films.txt up to date with Letterboxd.

  python _movies/sync.py feed.xml   apply new entries from the Letterboxd feed
  python _movies/sync.py import     apply watched.csv and ratings.csv (and reviews.csv) from _movies/import

Changes films.txt and state.json only. Run build.py afterwards to rebuild the pages.
"""
import csv, datetime, pathlib, re, sys
import xml.etree.ElementTree as ET
from films import HERE, SHORT, USER, Film, Problem, add, read, read_state, write, write_state

IMPORT = HERE / "import"
LB = "{https://letterboxd.com}"
ENTRY = re.compile(rf"https://letterboxd\.com(/{USER}/film/([a-z0-9-]+)/(?:\d+/)?)")


def clean(text):
    return " ".join(text.replace("|", "/").split())


def half_stars(text):
    if not text:
        return 0
    n = float(text) * 2
    if n != int(n) or not 1 <= n <= 10:
        raise Problem(f"Letterboxd sent a rating I don't understand: {text}")
    return int(n)


def from_feed(films, state, path):
    try:
        channel = ET.parse(path).getroot().find("channel")
        if channel.findtext("link").rstrip("/") != f"https://letterboxd.com/{USER}":
            raise ValueError
    except (ET.ParseError, AttributeError, ValueError):
        raise Problem("Letterboxd did not send your feed this time. Nothing was changed.")
    entries = [i for i in channel.findall("item") if i.find(LB + "filmTitle") is not None]
    if not entries:
        raise Problem("The Letterboxd feed has no films in it. Nothing was changed.")
    notes, known = [], {f.slug: f for f in films}
    for item in reversed(entries):                              # oldest first, so the latest entry wins
        link = ENTRY.fullmatch(item.findtext("link") or "")
        year = item.findtext(LB + "filmYear") or ""
        if not link or not year.isdigit():
            notes.append(f"Skipped {item.findtext('title')}: no usable address or year")
            continue
        path_, slug = link.groups()
        title, rating = clean(item.findtext(LB + "filmTitle")), half_stars(item.findtext(LB + "memberRating"))
        liked, reviewed = item.findtext(LB + "memberLike") == "Yes", "-review-" in (item.findtext("guid") or "")
        # Apply each entry once. Otherwise an old diary entry would undo a rating you changed later.
        guid, seen = item.findtext("guid"), [title, int(year), rating, liked, reviewed]
        if state["feed"].get(guid) == seen:
            continue
        state["feed"][guid] = seen
        film = known.get(slug)
        if not film:
            film = known[slug] = Film(title, int(year), slug, rating, liked, "0")
            add(films, film)
            notes.append(f"Added {title} ({year}), {rating / 2:g} stars" if rating else f"Added {title} ({year}), not rated")
        elif rating and rating != film.rating:
            notes.append(f"{title}: {film.rating / 2:g} to {rating / 2:g} stars")
        film.title, film.liked = title, liked
        film.rating = rating or film.rating
        if film.year != int(year):
            films.remove(film)
            film.year = int(year)
            add(films, film)
        if reviewed:
            film.review = "1" if path_ == f"/{USER}/film/{slug}/" else path_
    return notes


def table(name, required=True):
    path = IMPORT / name
    if not path.exists():
        if required:
            raise Problem(f"Upload {name} to _movies/import as well. The import needs watched.csv and ratings.csv.")
        return None
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if rows and not {"Name", "Year", "Letterboxd URI"} <= set(rows[0]):
        raise Problem(f"{name} doesn't look like a Letterboxd export file.")
    return rows


def from_export(films):
    watched, ratings, reviews = table("watched.csv"), table("ratings.csv"), table("reviews.csv", required=False)
    key = lambda row: (clean(row["Name"]).casefold(), row["Year"])
    rated = {r["Letterboxd URI"]: half_stars(r["Rating"]) for r in ratings}
    rated_by_name = {key(r): half_stars(r["Rating"]) for r in ratings}   # in case the addresses differ between files
    reviewed = {key(r): r["Letterboxd URI"] for r in reviews or []}
    mine = {(f.title.casefold(), str(f.year)): f for f in films}
    notes, keep, lost, rerated = [], set(), 0, 0
    for row in watched:
        uri, year = row["Letterboxd URI"], row["Year"]
        if not year.isdigit() or not SHORT.fullmatch(uri):
            notes.append(f"Skipped {row['Name']}: no year or address")
            continue
        rating, film = rated.get(uri) or rated_by_name.get(key(row), 0), mine.get(key(row))
        if film and id(film) in keep:
            film = None                                         # two different films with one name and year
        if not film:
            film = Film(clean(row["Name"]), int(year), uri, rating, False, "0")
            add(films, film)
            notes.append(f"Added {film.title} ({year})")
        elif film.rating != rating:
            notes.append(f"{film.title}: {film.rating / 2:g} to {rating / 2:g} stars")
            lost, rerated = lost + (not rating), rerated + 1
            film.rating = rating
        keep.add(id(film))
        if reviews is not None:
            uri = reviewed.get(key(row), "")
            film.review = (film.review if film.review != "0" else uri if SHORT.fullmatch(uri) else "0") if uri else "0"
    gone = [f for f in films if id(f) not in keep]
    if len(gone) > max(5, len(films) // 10):
        raise Problem(f"This export would remove {len(gone)} films from the site, which looks wrong. Nothing was changed. "
                      "Check that watched.csv is the complete, latest export.")
    if lost > max(5, len(films) // 20) or rerated > max(20, len(films) // 4):
        raise Problem(f"This export would change {rerated} ratings and clear {lost} of them, which looks wrong. Nothing was changed. "
                      "Check that watched.csv and ratings.csv come from the same, latest export.")
    for f in gone:
        films.remove(f)
        notes.append(f"Removed {f.title} ({f.year})")
    return notes


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    films, state = read(), read_state()
    before = [repr(f) for f in films]
    notes = from_export(films) if sys.argv[1] == "import" else from_feed(films, state, pathlib.Path(sys.argv[1]))
    if [repr(f) for f in films] != before:
        india = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        state["updated"] = datetime.datetime.now(india).date().isoformat()
        write(films)
    write_state(state)
    print("\n".join(notes) or "Nothing new.")


if __name__ == "__main__":
    try:
        main()
    except Problem as e:
        sys.exit(f"::error::{e}")
