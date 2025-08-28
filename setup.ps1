# ---- 1. Install Ollama ----
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Output "[*] Installing Ollama..."
    $InstallerPath = "$env:TEMP\OllamaSetup.exe"
    Invoke-WebRequest -Uri "https://ollama.com/download/OllamaSetup.exe" -OutFile $InstallerPath
    Start-Process -FilePath $InstallerPath -ArgumentList "/S" -Wait
} else {
    Write-Output "[*] Ollama already installed."
}

# ---- 2. Create Python venv ----
Write-Output "[*] Creating Python virtual environment..."
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# ---- 3. Install requirements ----
if (Test-Path "requirements.txt") {
    Write-Output "[*] Installing requirements..."
    pip install --upgrade pip
    pip install -r requirements.txt
} else {
    Write-Output "[!] requirements.txt not found, skipping."
}

Write-Output "[✔] Setup complete! Run: .\.venv\Scripts\Activate.ps1"
