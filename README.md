# CompareBite

CompareBite is a restaurant discovery and comparison app with a FastAPI backend and a static HTML frontend.

## Run locally

Use Python 3.11, install the runtime dependencies, then start the app:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn src.api.main:app --reload
```

Open `http://localhost:8000`. Set `GROQ_API_KEY` to enable generated comparison summaries; without it, the app returns its fallback response.

## Deploy on Render

The root `render.yaml` defines a free Python web service on the `main` branch. In Render, create a Blueprint from this repository and apply the configuration. The service deploys automatically when new commits are pushed.

The free service sleeps after inactivity and has an ephemeral filesystem. The deployment disables ChromaDB because its generated index is not stored in the repository; review features use the included data with keyword-based retrieval instead. To enable LLM summaries, add `GROQ_API_KEY` in the Render service's environment settings.
