Write-Host "Installing dependencies..." -ForegroundColor Cyan
pip install -r requirements.txt
Write-Host "Starting PaperTrader Pro..." -ForegroundColor Green
Write-Host "Open http://127.0.0.1:8765 in your browser" -ForegroundColor Yellow
python run.py
