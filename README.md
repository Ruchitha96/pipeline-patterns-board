# Pipeline Patterns board with a daily radar

`index.html` is the interactive board. It reads `updates.json` on load and shows the
"Daily radar" section. `fetch_updates.py` rebuilds `updates.json` from release feeds, and a
GitHub Actions workflow runs it every day, so the board stays current without any manual work.

The board is itself a small batch pipeline: scheduled job, pull feeds, filter, write a file, page reloads.

## Set it up (about 10 minutes, free)

1. Create a new public GitHub repository and upload everything in this folder, keeping the
   `.github/workflows/daily.yml` path.
2. In the repository, open Settings, then Pages. Set the source to "Deploy from a branch",
   branch `main`, folder `/ (root)`. Your board appears at `https://<you>.github.io/<repo>/`.
3. Open the Actions tab, pick "Daily radar update", and press "Run workflow" once.
   After it finishes, `updates.json` holds live data and the board shows today's date.
4. From then on it runs daily at 11:00 UTC. Change the `cron` line in `daily.yml` to move it.

## Check the feeds once

The GitHub feeds are standard. The Google Cloud feed URLs follow the pattern
`https://cloud.google.com/feeds/<product>-release-notes.xml` and the AWS feed is
`https://aws.amazon.com/about-aws/whats-new/recent/feed/`. Open each in a browser after the first run.
A feed that fails shows as "Stale" or "Unavailable" on the board and the job keeps running.
Read the job log in the Actions tab to see which feed failed and why.

## Add or change sources

Edit the `FEEDS` list at the top of `fetch_updates.py`. Each entry needs an `id`, a `name` and a `url`.
Use `skip_pre: True` to hide release candidates and `keep` (a regex) to filter by keyword.

## Run it on your own machine

    python3 fetch_updates.py

Then open `index.html` through a local server (`python3 -m http.server`), since browsers
block `fetch` from a file opened directly.

## Known limits

- The seed items in `updates.json` came from news coverage, not from the feeds. The first job run replaces them.
- Google Cloud release-note entries are titled with a date, so the script shows the start of the entry text instead.
- Feeds change. If one breaks, the board marks it stale and keeps the last good items.
