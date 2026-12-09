# CompareBite

CompareBite is a restaurant discovery and comparison app with a FastAPI backend and a static HTML frontend.

## Run locally

Use Python 3.11, install the runtime dependencies, then start the app:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn src.api.main:app --reload
```

Open `http://localhost:8000`. Set `GROQ_API_KEY` in the server environment to enable generated comparison summaries and the AI restaurant guide. The guide can search the bundled restaurant data, answer questions using retrieved reviews, explain app features, and prepare a comparison or filtered search for you to open. It does not book, pay, or change data. Without the key, the guide reports that it is unavailable; existing dataset-backed features continue to work.

“Use Current Location” asks for browser permission, then sends the coordinates to OpenStreetMap's public Nominatim service to resolve a locality. CompareBite does not save the coordinates, and it cannot calculate exact distances because the restaurant dataset has no coordinates. Users can always enter a locality manually.

Restaurant comparison area options are drawn from both the catalog's `location` and `listed_in_city` fields. Selecting an area lists all matching restaurants from the available datasets.

## Deploy on Render

The root `render.yaml` defines a free Python web service on the `main` branch. In Render, create a Blueprint from this repository and apply the configuration. The service deploys automatically when new commits are pushed.

The free service sleeps after inactivity and has an ephemeral filesystem. The deployment disables ChromaDB because its generated index is not stored in the repository; review features use the included data with keyword-based retrieval instead. The Render Blueprint declares `GROQ_API_KEY` as a non-synced secret; provide a key from your Groq account in Render's environment settings to enable LLM summaries and the AI restaurant guide. Never put the key in frontend code or commit it to the repository.

## Dataset notes

The Bengaluru catalog and review features use the bundled Zomato-derived dataset. The default catalog also includes 60 community-mapped Mysuru (Mysore) place listings in `data/supplemental/mysuru_openstreetmap.csv`, captured from OpenStreetMap/Nominatim on 2026-12-09. Mysuru records contain names, mapped categories, and available locality/address fields only; ratings, review counts, cuisine, and prices are not inferred. Current business availability is unverified.

The Mysuru supplement is OpenStreetMap-derived data made available under the [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) terms. The app displays attribution to [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), and each record links to its source map object.
