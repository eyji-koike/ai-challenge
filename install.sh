#!/usr/bin/env bash
set -e

# ---- 1. Install Ollama ----
if ! command -v ollama &> /dev/null; then
  echo "[*] Installing Ollama..."
  curl -fsSL https://ollama.com/install.sh | sh
else
  echo "[*] Ollama already installed."
fi

# ---- 2. Create Python venv ----
echo "[*] Creating Python virtual environment..."
python3 -m venv .venv
source .venv/bin/activate

# ---- 3. Install requirements ----
if [ -f requirements.txt ]; then
  echo "[*] Installing requirements..."
  pip install --upgrade pip
  pip install -r requirements.txt
else
  echo "[!] requirements.txt not found, skipping."
fi

echo "[✔] Setup complete! Run: source .venv/bin/activate"
