# ParamEdit local web app

React + TypeScript frontend and FastAPI backend. Runs on **localhost**. Files are not uploaded to any cloud by ParamEdit.

## Dev

```bash
# from repo root
pip install -e '.[web,image,pdf]'
paramedit web --reload

# other terminal
cd web/frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173 (Vite proxies `/api` to port 8787).

## Production-style

```bash
cd web/frontend && npm install && npm run build
paramedit web --host 127.0.0.1 --port 8787
```

Open http://127.0.0.1:8787 — API serves `frontend/dist` when present.

## Modes

- **Free chatbot (default):** Copy AI prompt → paste into ChatGPT Free / Gemini / Grok → import PEP JSON.
- **Local AI:** Settings → Local AI → Ollama or LM Studio OpenAI-compatible URL.
- **API:** Settings → API mode + your own key (optional).
