# MAALUPAAN

> [!IMPORTANT]  
> Maalupaan is a vibecoded event showcasing site for Sri Lanka.

Static site, no server. The backend (scraping, submissions) lives elsewhere.

Organiser fills the Google Form → row lands in the Sheet → you set `APPROVED` to `yes` → build → deploy.

```
build-site.bat                  # builds site/ from events.csv
build-site.bat <csv-url|.xlsx>  # or from a published Google Sheet / downloaded sheet
build-site.bat --check          # report only, writes nothing
deploy-site.bat                 # commits site/ and pushes it to the gh-pages branch
```

Pages are rendered from `templates/`; see the docstrings in `build.py` and `generator.py`.
