"""Reads and writes films.txt and state.json. Shared by sync.py and build.py."""
import json, pathlib, re
from dataclasses import dataclass

HERE = pathlib.Path(__file__).resolve().parent
FILMS, STATE = HERE / "films.txt", HERE / "state.json"
USER = "skparidhi"
SLUG = re.compile(r"[a-z0-9-]+")
SHORT = re.compile(r"https://boxd\.it/[A-Za-z0-9]+")


class Problem(Exception):
    """Something the owner can fix. Shown as one plain sentence, and nothing is published."""


@dataclass
class Film:
    title: str
    year: int
    slug: str        # Letterboxd's name for the film, or a https://boxd.it/ link
    rating: int      # half stars: 9 means 4.5 stars, 0 means not rated
    liked: bool
    review: str      # "0" none, "1" the usual Letterboxd address, else a path or https://boxd.it/ link

    @property
    def link(self):
        return self.slug if self.slug.startswith("https://") else f"https://letterboxd.com/film/{self.slug}/"

    @property
    def review_link(self):
        if self.review == "0":
            return ""
        if self.review == "1":
            return f"https://letterboxd.com/{USER}/film/{self.slug}/"
        return self.review if self.review.startswith("https://") else "https://letterboxd.com" + self.review


def read():
    films = []
    for n, line in enumerate(FILMS.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        parts = line.rsplit("|", 4)
        name = re.fullmatch(r"(.+) \((\d{4})\)", parts[0])
        if len(parts) != 5 or not name or not parts[2].isdigit() or not 0 <= int(parts[2]) <= 10:
            raise Problem(f"films.txt line {n} is not in the right format: {line}")
        if not (SLUG.fullmatch(parts[1]) or SHORT.fullmatch(parts[1])):
            raise Problem(f"films.txt line {n} has an unexpected film address: {parts[1]}")
        films.append(Film(name[1], int(name[2]), parts[1], int(parts[2]), parts[3] == "1", parts[4]))
    if len({f.slug for f in films}) != len(films):
        raise Problem("films.txt lists the same film twice.")
    return films


def write(films):
    FILMS.write_text("".join(f"{f.title} ({f.year})|{f.slug}|{f.rating}|{int(f.liked)}|{f.review}\n" for f in films),
                     encoding="utf-8", newline="\n")


def add(films, film):
    """The list runs from newest to oldest, so a new film goes in front of the others from its year."""
    at = next((i for i, f in enumerate(films) if f.year <= film.year), len(films))
    films.insert(at, film)


def read_state():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"updated": "", "feed": {}}


def write_state(state):
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
