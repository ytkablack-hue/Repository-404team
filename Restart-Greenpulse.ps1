param([switch]$NoBrowser)

$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendRoot = Join-Path $ProjectRoot 'backend'
$FrontendRoot = Join-Path $ProjectRoot 'frontend'
$LogRoot = Join-Path $ProjectRoot '.greenpulse-logs'
$ApiPort = 8000
$WebPort = 5173

function Get-ProcessTreeIds {
    param([int]$RootProcessId, [object[]]$AllProcesses)

    $result = New-Object 'System.Collections.Generic.List[int]'
    $queue = New-Object 'System.Collections.Generic.Queue[int]'
    $queue.Enqueue($RootProcessId)
    while ($queue.Count -gt 0) {
        $currentId = $queue.Dequeue()
        if ($result.Contains($currentId)) { continue }
        $result.Add($currentId)
        foreach ($child in $AllProcesses | Where-Object { $_.ParentProcessId -eq $currentId }) {
            $queue.Enqueue([int]$child.ProcessId)
        }
    }
    return ,$result.ToArray()
}

function Stop-ProjectListener {
    param([int]$Port, [ValidateSet('api','web')][string]$Kind)

    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique)
    if ($listeners.Count -eq 0) { return }

    $allProcesses = @(Get-CimInstance Win32_Process)
    foreach ($listenerId in $listeners) {
        $current = $allProcesses | Where-Object { $_.ProcessId -eq [int]$listenerId } | Select-Object -First 1
        $projectRootProcess = $null
        while ($current) {
            $commandLine = [string]$current.CommandLine
            $isProjectApi = $Kind -eq 'api' -and $commandLine -match '(?i)uvicorn.*greenpulse\.api:app'
            $isProjectWeb = $Kind -eq 'web' -and $current.Name -match '^node(\.exe)?$' -and $commandLine -match '(?i)node_modules[\\/]vite[\\/]bin[\\/]vite\.js' -and $commandLine.IndexOf($FrontendRoot, [StringComparison]::OrdinalIgnoreCase) -ge 0
            if ($isProjectApi -or $isProjectWeb) { $projectRootProcess = $current; break }
            if (-not $current.ParentProcessId) { break }
            $parentId = [int]$current.ParentProcessId
            $current = $allProcesses | Where-Object { $_.ProcessId -eq $parentId } | Select-Object -First 1
        }

        if (-not $projectRootProcess) {
            $owner = $allProcesses | Where-Object { $_.ProcessId -eq [int]$listenerId } | Select-Object -First 1
            $ownerName = if ($owner) { $owner.Name } else { 'unknown process' }
            throw "Port $Port is occupied by $ownerName (PID $listenerId), and it doesn't look like this project's $Kind process. Stop it manually, then rerun this script."
        }

        $treeIds = @(Get-ProcessTreeIds -RootProcessId ([int]$projectRootProcess.ProcessId) -AllProcesses $allProcesses)
        [array]::Reverse($treeIds)
        foreach ($processId in $treeIds) {
            Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
        }
        Write-Host "Stopped the project's $Kind process tree on port $Port."
    }
}

if (-not (Test-Path (Join-Path $FrontendRoot 'node_modules\vite\bin\vite.js'))) {
    throw "Frontend dependencies aren't installed. Run 'npm install' in $FrontendRoot, then retry."
}

$venvPython = Join-Path $BackendRoot '.venv\Scripts\python.exe'
$pythonCandidates = New-Object 'System.Collections.Generic.List[string]'
if (Test-Path $venvPython) {
    $pythonCandidates.Add($venvPython)
}
$pythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
if ($pythonCommand -and -not $pythonCandidates.Contains($pythonCommand.Source)) {
    $pythonCandidates.Add($pythonCommand.Source)
}
$PythonExe = $null
foreach ($candidate in $pythonCandidates) {
    $previousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & $candidate -c 'import fastapi, uvicorn' 2>$null
    $candidateExitCode = $LASTEXITCODE
    $ErrorActionPreference = $previousErrorActionPreference
    if ($candidateExitCode -eq 0) { $PythonExe = $candidate; break }
}
if (-not $PythonExe) {
    throw 'FastAPI/Uvicorn were not found in the project virtual environment or system Python. Follow the backend setup in README.md, then rerun this script.'
}
$nodeCommand = Get-Command node.exe -ErrorAction SilentlyContinue
if (-not $nodeCommand) { throw 'Node.js was not found. Install Node.js 20+, then rerun this script.' }

Stop-ProjectListener -Port $ApiPort -Kind api
Stop-ProjectListener -Port $WebPort -Kind web
Start-Sleep -Seconds 1

New-Item -ItemType Directory -Force -Path $LogRoot | Out-Null
$apiOut = Join-Path $LogRoot 'backend.out.log'
$apiErr = Join-Path $LogRoot 'backend.err.log'
$webOut = Join-Path $LogRoot 'frontend.out.log'
$webErr = Join-Path $LogRoot 'frontend.err.log'
$viteEntry = Join-Path $FrontendRoot 'node_modules\vite\bin\vite.js'

$apiArgs = @('-m uvicorn greenpulse.api:app --host 127.0.0.1 --port 8000 --app-dir "{0}"' -f $BackendRoot)
$webArgs = @('"{0}" --host 127.0.0.1 --port 5173 --strictPort' -f $viteEntry)
Start-Process -FilePath $PythonExe -ArgumentList $apiArgs -WorkingDirectory $BackendRoot -WindowStyle Hidden -RedirectStandardOutput $apiOut -RedirectStandardError $apiErr | Out-Null
Start-Process -FilePath $nodeCommand.Source -ArgumentList $webArgs -WorkingDirectory $FrontendRoot -WindowStyle Hidden -RedirectStandardOutput $webOut -RedirectStandardError $webErr | Out-Null

$apiReady = $false
$webReady = $false
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    if (-not $apiReady) {
        try { $null = Invoke-RestMethod -Uri "http://127.0.0.1:$ApiPort/api/health" -TimeoutSec 2; $apiReady = $true } catch {}
    }
    if (-not $webReady) {
        try { $null = Invoke-WebRequest -Uri "http://127.0.0.1:$WebPort/" -TimeoutSec 2 -UseBasicParsing; $webReady = $true } catch {}
    }
    if ($apiReady -and $webReady) { break }
    Start-Sleep -Seconds 1
}

if (-not $apiReady -or -not $webReady) {
    Write-Host "Startup logs: $LogRoot"
    if (-not $apiReady) { Get-Content $apiErr -Tail 30 -ErrorAction SilentlyContinue }
    if (-not $webReady) { Get-Content $webErr -Tail 30 -ErrorAction SilentlyContinue }
    throw 'GREENPULSE did not become ready. Check the log files shown above.'
}

if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:5173' }
Write-Host 'GREENPULSE API and frontend are running at http://127.0.0.1:5173'
if ($NoBrowser) { Write-Host 'Browser opening was skipped by -NoBrowser.' }
Write-Host "Logs are in $LogRoot"
