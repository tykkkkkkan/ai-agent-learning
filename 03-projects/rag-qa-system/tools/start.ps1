# 一键起项目（PowerShell 版，跟 tools/start.sh 等价）：Milvus → 后端 8000 → 前端 8501，在跑的跳过
# 用法：cd D:\01-项目\rag-knowledge-qa 然后  .\tools\start.ps1
# 若提示脚本被禁：powershell -ExecutionPolicy Bypass -File .\tools\start.ps1

$Root = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $Root 'backend\.venv\Scripts\python.exe'
$env:PYTHONPATH = ""

function Test-Port([int]$port) {
    try {
        $c = New-Object Net.Sockets.TcpClient
        $c.Connect('127.0.0.1', $port)
        $c.Close()
        return $true
    } catch { return $false }
}

# 1) Milvus（要先开 Docker Desktop）
if (-not (Test-Port 9091)) {
    Write-Host '起 Milvus ...'
    Push-Location (Join-Path $Root 'deploy\milvus')
    docker compose up -d | Out-Null
    Pop-Location
    for ($i = 0; $i -lt 30; $i++) { Start-Sleep 2; if (Test-Port 9091) { break } }
}

# 2) 后端 FastAPI
if (-not (Test-Port 8000)) {
    Write-Host '起后端 8000 ...'
    Start-Process -FilePath $Py -WorkingDirectory (Join-Path $Root 'backend') -WindowStyle Hidden `
        -ArgumentList '-m', 'uvicorn', 'app.main:app', '--port', '8000'
    for ($i = 0; $i -lt 30; $i++) { Start-Sleep 2; if (Test-Port 8000) { break } }
}

# 3) 前端 Streamlit
if (-not (Test-Port 8501)) {
    Write-Host '起前端 8501 ...'
    Start-Process -FilePath $Py -WorkingDirectory $Root -WindowStyle Hidden `
        -ArgumentList '-m', 'streamlit', 'run', 'frontend/app.py', '--server.headless', 'true', '--server.port', '8501'
    for ($i = 0; $i -lt 20; $i++) { Start-Sleep 2; if (Test-Port 8501) { break } }
}

Write-Host ''
Write-Host ('后端 http://127.0.0.1:8000/docs ｜ 前端 http://127.0.0.1:8501')
