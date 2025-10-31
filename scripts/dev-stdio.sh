#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export UV_PROJECT_ENVIRONMENT="${ROOT_DIR}/.venv"
export MCP_TRANSPORT="stdio"

cd "${ROOT_DIR}"
uv run python -m mcp_serp_scraper.server "$@"
