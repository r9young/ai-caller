# Backend

FastAPI backend for the AI Japanese real estate voice assistant. See `../plan.md`.

```bash
uv sync                          # install dependencies
cp .env.example .env             # then set OPENAI_API_KEY
uv run python -m app.main        # start server on http://127.0.0.1:8000 (docs at /docs)
                                 # browser test console: http://127.0.0.1:8000/test
uv run python cli.py devices     # list audio devices + show which ones .env selects
uv run python cli.py echo        # audio round-trip test (record+playback, or live with headphones)
uv run python cli.py say         # AI speaks one Japanese sentence via OpenAI Live (needs OPENAI_API_KEY)
uv run python cli.py talk --property シティハウス東京新橋 --room 712   # full three-question call
uv run pytest                    # tests
uv run ruff check . && uv run ruff format --check .   # lint + format check
```
