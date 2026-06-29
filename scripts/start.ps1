param(
    [switch]$Help,
    [switch]$Init,
    [switch]$Start,
    [switch]$Test
)

$ErrorActionPreference = "Stop"

function Show-Help {
    Write-Host @"
AgentChatBox PowerShell Script

Usage:
    .\start.ps1 -Init     Initialize database
    .\start.ps1 -Start    Start development server
    .\start.ps1 -Test     Run tests
    .\start.ps1 -Help    Show this help
"@
}

function Test-Dependencies {
    Write-Host "Checking dependencies..."
    
    try {
        $pythonVersion = python --version 2>$null
        Write-Host "✓ Python: $pythonVersion"
    } catch {
        Write-Error "Python not found. Please install Python 3.9+."
    }
}

function Initialize-Database {
    Write-Host "Initializing database..."
    
    Test-Dependencies
    
    if (-not (Test-Path "venv")) {
        Write-Host "Creating virtual environment..."
        python -m venv venv
    }
    
    Write-Host "Installing dependencies..."
    & .\venv\Scripts\pip.exe install -q -r requirements.txt
    
    Write-Host "Running database initialization..."
    & .\venv\Scripts\python.exe scripts\init_db.py
    
    Write-Host "✓ Database initialized"
}

function Start-Server {
    Write-Host "Starting AgentChatBox..."
    
    Test-Dependencies
    Initialize-Database
    
    Write-Host "Starting API server..."
    Write-Host "Ready at: http://localhost:8000"
    Write-Host "API docs: http://localhost:8000/docs"
    Write-Host ""
    Write-Host "Press Ctrl+C to stop"
    
    & .\venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --reload
}

function Run-Tests {
    Write-Host "Running tests..."
    
    Test-Dependencies
    
    & .\venv\Scripts\python.exe -m pytest tests/ -v
}

# Main
if ($Help) {
    Show-Help
} elseif ($Init) {
    Initialize-Database
} elseif ($Test) {
    Run-Tests
} elseif ($Start) {
    Start-Server
} else {
    Show-Help
}
