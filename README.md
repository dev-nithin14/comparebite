# CompareBite

CompareBite is a restaurant discovery and comparison app with a FastAPI backend and a static HTML/CSS/JavaScript frontend. Its runtime catalog is based on the bundled Zomato-derived Bengaluru restaurant dataset; the app does not include Mysuru OpenStreetMap listings in the runtime catalog.

## Run a local demo

From the repository root, install the dependencies if needed, then set the vector-store flag before starting the server:

```powershell
python -m pip install -r requirements.txt
$env:ENABLE_VECTOR_STORE = "false"
python -m uvicorn src.api.main:app --reload
```

Open `http://localhost:8000`. With `ENABLE_VECTOR_STORE=false`, the app skips ChromaDB initialization and retrieves review evidence from the bundled Parquet data using keyword fallback. This is suitable for a local demo without opening or building a ChromaDB index. To use LLM features such as generated comparison summaries and the AI restaurant guide, configure `GROQ_API_KEY` in the server environment. The key is not needed for the non-LLM catalog and comparison features; keep it out of frontend code and source control.

The app can ask for browser location permission and uses OpenStreetMap's public Nominatim service to resolve a locality. Coordinates are not saved, and exact distances are not calculated because the restaurant catalog does not provide restaurant coordinates. Users can enter a locality manually.

Restaurant comparison area options come from the catalog's `location` and `listed_in_city` fields. Selecting an area returns matching restaurants in the available Zomato-derived catalog.

## Deploy on Render

The root `render.yaml` defines a free Python web service on the `main` branch. In Render, create a Blueprint from this repository and apply the configuration. The service deploys automatically when new commits are pushed.

The free service sleeps after inactivity and has an ephemeral filesystem. The deployment disables ChromaDB because its generated index is not stored in the repository; review features use bundled Parquet review data with keyword-based retrieval instead. The Render Blueprint declares `GROQ_API_KEY` as a non-synced secret; configure a key in Render's environment settings to enable LLM features. Never put the key in frontend code or commit it to the repository.

## Dataset notes

The runtime catalog and review features use the bundled Zomato-derived dataset. Processed Parquet files provide restaurant metadata, review records, and food-item data. The catalog's ratings, votes, approximate costs, and review text reflect that dataset and may be incomplete or outdated. The runtime catalog is Zomato-only; OpenStreetMap/Nominatim is used for locality lookup, not to add restaurant listings.
