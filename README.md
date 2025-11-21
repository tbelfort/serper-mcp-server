# MCP SERP Scraper Server

An MCP server that fetches Google SERP pages via [Serper.dev](https://serper.dev) and exposes them through a single `serp_search` tool. It is derived from the hello-world template but tailored for SEO agents that need structured SERP data across multiple pages.

## Quickstart

1. Install dependencies and create the virtual environment:
   ```bash
   uv sync
   ```
2. Copy the environment template and supply your Serper API key:
   ```bash
   cp .env.example .env
   # edit .env and set SERPER_API_KEY
   ```
3. Run the server over stdio (works with Claude Inspector):
   ```bash
   scripts/dev-stdio.sh
   ```

HTTP transport remains a stub; stdio is the supported path for now.

## Tool Overview

| Tool | Description |
|------|-------------|
| `serp_search` | Calls Serper `/search` for 1–10 pages and returns each page’s `searchParameters` plus normalized `organic` results. |

Input arguments (Pydantic schema):
- `q` *(str, required)* — search query (1–200 chars)
- `pages` *(int, required)* — number of pages to fetch (1..10)
- `location` *(str, optional)* — defaults to `"United States"`
- `gl` *(str, optional)* — Google country code, defaults to `"us"`
- `hl` *(str, optional)* — interface language, defaults to `"en"`
- `autocorrect` *(bool, optional)* — pass-through flag for Serper (default `true`)
- `tbs` *(str, optional)* — Serper freshness filter such as `qdr:d`

Structured response:
```json
{
  "query": "apple inc",
  "pages_requested": 2,
  "pages_returned": 2,
  "location": "United States",
  "gl": "us",
  "hl": "en",
  "engine": "google",
  "credits_total": 2,
  "results": [
    {
      "page": 1,
      "searchParameters": {"q": "apple inc", "page": 1, "location": "United States", "engine": "google", "gl": "us"},
      "organic": [
        {"title": "Apple", "link": "https://www.apple.com/", "snippet": "Explore ...", "position": 1},
        {"title": "Apple - Wikipedia", "link": "https://en.wikipedia.org/wiki/Apple_Inc.", "snippet": "Apple Inc. is ...", "position": 2}
      ]
    }
  ]
}
```

## Configuration

Environment variables (see `.env.example`):

- `MCP_SERVER_NAME`, `MCP_SERVER_VERSION`
- `MCP_TRANSPORT` (`stdio` or `http`)
- `HTTP_PORT`
- `LOG_LEVEL`
- `REQUEST_TIMEOUT_MS`
- `MAX_CONCURRENCY`
- `SERPER_API_KEY` *(required)*
- `INTER_PAGE_DELAY_MS` *(optional, default `0`)*

`SERPER_API_KEY` authenticates every Serper call. `INTER_PAGE_DELAY_MS` lets you introduce a pause between page requests if you need to respect rate limits.

Environment precedence: environment variables provided by the invoking process (e.g., Claude session config) always win. The server loads `.env` with `override=False`, so `.env` only fills missing variables and cannot overwrite a key already present in the environment.

## Testing

```bash
uv run pytest
```

Unit tests validate schema bounds and the tool’s aggregation logic (Serper calls are mocked). A contract smoke test spins up the stdio server, lists tools, and exercises `serp_search`.
