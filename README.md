# Decoding Value review website

A static product review site built from the Decoding Value YouTube channel: 108 review pages with real thumbnails, click-to-play videos, categories, brand pages, comparisons and buying guides, with SEO set up (titles, descriptions, structured data, sitemap).

## How it is built

`src/build.py` (Python 3, no extra packages) turns `src/videos.txt` into the site.

```
BUILD=production SITE_URL=https://YOUR-ADDRESS python3 src/build.py   # writes site/
python3 src/build.py                                                 # also writes site-preview/ (opens videos on YouTube)
```

To add a video, add a line to `src/videos.txt`, put its thumbnail in `src/thumbs/VIDEOID.jpg` (640x360), and rebuild.
Optional files: `src/dates.json` (exact upload dates) and `src/verdicts.json` (the creator's verdicts, scores, pros and cons, buy links). See the top of `build.py`.

## Going live for free

**GitHub Pages:** free Pages needs a public repository. Make the repository public, then in Settings > Pages set Source to "GitHub Actions". The workflow in `.github/workflows/pages.yml` then builds and publishes on every push, at `https://OWNER.github.io/REPOSITORY/`.

**Cloudflare Pages (works with a private repository):** connect this repository, set the build command to `BUILD=production python3 src/build.py`, the output folder to `site`, and the environment variable `SITE_URL` to the `pages.dev` address Cloudflare gives the project.

After going live, add the address to Google Search Console and submit `/sitemap.xml`.
