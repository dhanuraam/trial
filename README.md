# Precision Drive Prototype

A GitHub Pages-ready driving prototype inspired by the relaxed road-trip feel of slowroads.io. It loads a real 5 km OpenStreetMap area around the user's chosen location, then falls back to Minecraft-style deterministic chunk generation when map data is unavailable.

## Files

- `index.html` — static site entry point for GitHub Pages.
- `styles.css` — responsive HUD/menu/game styling.
- `src/world.js` — geocoding, 5 km OpenStreetMap loading, coordinate projection, and chunk-world fallback generation.
- `src/game.js` — canvas renderer, car physics, controls, mini-map, and game loop.
- `app.py` — optional local preview server only.
- `.nojekyll` — lets GitHub Pages serve the files directly.

## Run locally

```bash
python app.py
```

Open <http://127.0.0.1:8000/>.

## How to play

1. Enter coordinates or a place name, or click **GPS**.
2. Click **Load 5 km world & drive**.
3. Drive with **WASD** or **arrow keys**.
4. Use **Space** for a drift/handbrake, **R** to reset, and **M** to toggle the mini-map.

## GitHub Pages deployment

1. Push these files to your GitHub repository.
2. Open **Settings → Pages** in the repository.
3. Choose **Deploy from a branch**.
4. Select the branch and root folder `/`.
5. Save. GitHub will publish `index.html` as the homepage.

## Car model note

The referenced Free3D Bugatti Chiron model is not bundled here because GitHub Pages should run instantly and external model downloads/licensing can break the demo. The current game uses a built-in Bugatti-inspired low-poly placeholder drawn in canvas. A downloaded `.obj`/`.glb` model can be added later once the asset is stored in the repo and its license is confirmed.
