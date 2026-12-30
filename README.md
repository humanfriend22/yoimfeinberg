# yo im feinberg

Searchable "yo im feinberg" and "feinberg if he was" jokes from YouTube comments on [Feinberg Sucks](https://www.youtube.com/@FeinbergSucks).

Site: https://humanfriend22.github.io/yoimfeinberg/

Fan-made, not affiliated with Feinberg.

## Update it

Needs Python 3 and [yt-dlp](https://github.com/yt-dlp/yt-dlp).

```bash
python3 scrape.py --refresh-list   # download comments into data/ (resumable, not committed)
python3 find_meme.py               # find the jokes and rebuild docs/index.html
python3 test_find_meme.py
```

Edit `site/template.html` to change the page, never `docs/index.html`.
