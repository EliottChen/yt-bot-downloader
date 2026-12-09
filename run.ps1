
# One-command launcher for Windows (PowerShell): starts llama-server, runs the bot, stops the server.
# Usage: .\run.ps1 songs.txt   (or .\run.ps1 to paste a list)
# If scripts are blocked: powershell -ExecutionPolicy Bypass -File .\run.ps1 songs.txt
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$Model = "bartowski/Qwen2.5-7B-Instruct-GGUF:Q4_K_M"
$Port = 8080

# Use the project venv if there is one
$python = "python"
if (Test-Path ".venv\Scripts\python.exe") { $python = ".venv\Scripts\python.exe" }

# Start the server in the background (llama-server must be in PATH), logs go to *.log files
$server = Start-Process -FilePath "llama-server" `
    -ArgumentList @("-hf", $Model, "--jinja", "-c", "8192", "--port", "$Port") `
    -RedirectStandardOutput "llama-server.log" `
    -RedirectStandardError "llama-server.err.log" `
    -NoNewWindow -PassThru

try {
    # Wait until the model is loaded (the first run also downloads it, which can take a while)
    Write-Host "Loading model (see llama-server.err.log)..."
    while ($true) {
        if ($server.HasExited) {
            throw "llama-server exited unexpectedly, check llama-server.err.log"
        }
        try {
            $r = Invoke-WebRequest -Uri "http://localhost:$Port/health" -UseBasicParsing -TimeoutSec 2
            if ($r.StatusCode -eq 200) { break }
        } catch { }  # server still loading (503) or not listening yet
        Start-Sleep -Seconds 1
    }

    & $python music_bot.py @args
}
finally {
    # Always stop the server (normal end, error or Ctrl+C)
    if (-not $server.HasExited) { Stop-Process -Id $server.Id -Force }
    Write-Host "llama-server stopped."
}