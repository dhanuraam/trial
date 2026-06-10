# Precision Drive Prototype

A compact, static car-driving simulator prototype that is ready to deploy on GitHub Pages.

## What is included

- `index.html` — the complete GitHub Pages app in one file: HTML, CSS, and JavaScript.
- `app.py` — optional local preview server only; GitHub Pages does **not** need Python.
- `.nojekyll` — tells GitHub Pages to publish the files exactly as-is.

## Run locally

```bash
python app.py
```

Then open <http://127.0.0.1:8000/index.html>.

You can also open `index.html` directly in a browser, but local serving is closer to GitHub Pages behavior.

## Deploy to GitHub Pages

1. Push this repository to GitHub.
2. In the GitHub repo, open **Settings → Pages**.
3. Under **Build and deployment**, choose **Deploy from a branch**.
4. Select the branch you pushed and the repository root folder (`/`).
5. Save. GitHub Pages will publish `index.html` as the site homepage.

## Prototype notes

- The simulator starts by asking for GPS, coordinates, or a place name.
- The driving world is generated locally in the browser to reduce data usage.
- Google Maps, Street View, and Google Earth are opened only when the user clicks those buttons.
- Place lookup uses a small browser-side Nominatim request with local cache; coordinates or GPS are the most precise options.
