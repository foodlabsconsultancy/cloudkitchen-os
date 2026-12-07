#!/bin/bash
echo "CloudKitchen OS Setup MacBook"
brew install colima docker ollama || true
colima start --cpu 4 --memory 8 --disk 60
docker compose up -d postgres redis ollama mlflow
sleep 5
ollama pull llama3.2:3b
ollama pull nomic-embed-text
ollama pull mistral:7b
echo "Done - run docker compose up -d api"
echo "Docs: http://localhost:8000/docs"
