#!/bin/bash
# One-time setup on a Mac (Apple Silicon).
set -euo pipefail
brew install colima docker docker-compose || true
colima start --cpu 4 --memory 8 --disk 60
[ -f .env ] || { cp .env.example .env; echo "Created .env: edit its passwords and secrets, then re-run."; exit 0; }
docker compose up -d --build
echo "API docs: http://localhost:8000/docs"
echo "Optional AI services: docker compose --profile ai up -d && docker compose exec ollama ollama pull llama3.2:3b"
