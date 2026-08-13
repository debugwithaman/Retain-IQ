#!/usr/bin/env bash
# RetainIQ - full local pipeline setup (no Docker required)
# Run from the repo root: bash setup.sh
set -e

echo "== 1/6 Installing Python dependencies =="
pip install --break-system-packages -r requirements.txt

echo "== 2/6 Generating synthetic dataset =="
python3 data/generate.py

echo "== 3/6 Training churn model =="
python3 ml/train.py

echo "== 4/6 Computing SHAP explanations =="
python3 ml/shap_explain.py

echo "== 5/6 Running customer segmentation =="
python3 ml/segment.py

echo "== 6/6 Building RAG index + seeding database =="
python3 rag/retrieve.py
cd backend && python3 seed.py && cd ..

echo ""
echo "Setup complete. Next steps:"
echo "  Backend:  cd backend && uvicorn main:app --reload --port 8000"
echo "  Frontend: cd frontend && npm install && npm run dev"
