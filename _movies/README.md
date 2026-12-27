# How the movies pages update

Everything here runs on GitHub for free. You never need to edit a web page by hand.

## New ratings: nothing to do

Log films on Letterboxd with the **Log** button, so they go in your diary. Once a day GitHub reads your public Letterboxd feed, adds new films, updates changed ratings and publishes the page.

To update right away: open the **Actions** tab of this repository, choose **Update movies**, then **Run workflow**.

The feed only holds your 10 latest diary entries. Films you rate without logging, changes to old ratings and deleted films are not in it. The full refresh below catches those.

## Full refresh: once or twice a year

1. On Letterboxd, go to **Settings → Data → Export your data**, then unzip the download on your computer.
2. Here on GitHub, open the `_movies/import` folder and choose **Add file → Upload files**.
3. Upload only `watched.csv` and `ratings.csv`. Add `reviews.csv` too if you want review links refreshed.
4. Choose **Commit changes**. The site updates in a few minutes and the files are cleared away.

**Never upload the zip or `profile.csv`.** They contain your email address, and everything in this repository is public, including its history.

## A new long review

1. Open the `_movies/reviews` folder and choose **Add file → Upload files**.
2. Upload two files: the review as a `.txt` file and the poster as a JPG or PNG. Name both after the film's Letterboxd address, for example `kaithi.txt` and `kaithi.jpg`.
3. Choose **Commit changes**. The review gets its own page on this site.

The text file starts with a few details, then an empty line, then the review:

```
title: The Headline of Your Review
film: kaithi
date: 2027-01-15
poster: kaithi.jpg
intro: One or two sentences that make people want to read it.
spoilers: Only small ones.
about: Kaithi (2019, Tamil)
credits: Directed by Lokesh Kanagaraj. With Karthi.
poster-credit: Poster © Dream Warrior Pictures, shown here for review.
poster-description: What the poster shows, for people who can't see it.

First paragraph. Leave an empty line between paragraphs.

> A line starting with this arrow becomes a big quote.

Use *one star* for italics, **two stars** for bold, and [words](https://example.com) for a link.
```

- `title`, `film`, `date`, `intro` and `poster` are needed. The rest can be left out.
- `film` is the last part of the film's address: letterboxd.com/film/**kaithi**/
- The stars come from your Letterboxd rating. Add the line `show-rating: no` to leave them off a review. The film list still shows them.
- "Review" on the movies page always opens your Letterboxd review, never the page here. So post a review of the film on Letterboxd too, or it will have no "Review" link. Share the page here by its own address: skparidhi.github.io/movies/**kaithi**/
- To fix a typo, open the `.txt` file here, click the pencil, edit and commit.
- To remove a review, delete its `.txt` file and its folder inside `movies`.

`irandu-vaanam.txt` is a complete example.

## If something goes wrong

GitHub emails you, and the site stays as it was. Open **Actions**, click the failed run, and the reason is written in plain words. Fix the file and commit again.

If this repository has no activity for 60 days, GitHub pauses the daily update and emails you. Open **Actions → Update movies** and choose **Enable workflow**.

## For a developer

- `films.txt`: one film per line, newest first: `Title (Year)|letterboxd-slug|half stars|liked|review`
- `sync.py`: applies the feed or an export to `films.txt`. `state.json` remembers which feed entries were already applied.
- `build.py`: rebuilds `movies/` from `films.txt`, `reviews/` and `review.html`. Needs Python 3.10+ and Pillow.
- `.github/workflows/movies.yml`: the job itself.
- The look lives in `movies/movies.css` and `movies/movies.js`. Run `build.py` after changing either: it updates the `?v=` in the pages, so visitors get the new version at once.
- `movies/preview.jpg`: the picture shown when the movies page is shared. It is a fixed picture of the seats, 1200 × 630.
