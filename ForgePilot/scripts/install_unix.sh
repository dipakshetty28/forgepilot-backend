#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
printf 'Installed. Edit .env then: . .venv/bin/activate && python -m uvicorn app.main:app --reload\n'
