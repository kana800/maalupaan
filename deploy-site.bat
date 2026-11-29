@echo off
REM Publish site/ to the gh-pages branch of origin (GitHub Pages: Settings > Pages > Branch: gh-pages).
REM ponytail: swap the push line if you host the static site somewhere else.
cd /d "%~dp0"
git add site
git commit -m "Update site" -- site
git subtree push --prefix=site origin gh-pages
echo Done.
pause
