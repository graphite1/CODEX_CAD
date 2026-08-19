[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$repositoryRoot = $PSScriptRoot
$serverPath = Join-Path $repositoryRoot "src\server.mjs"
$bridgePath = Join-Path $repositoryRoot "freecad_bridge.py"

foreach ($commandName in @("node", "npm", "codex")) {
    if (-not (Get-Command $commandName -ErrorAction SilentlyContinue)) {
        throw "Required command was not found: $commandName"
    }
}

Push-Location $repositoryRoot
try {
    npm ci
    if ($LASTEXITCODE -ne 0) {
        throw "npm ci failed"
    }

    codex mcp get freecad *> $null
    if ($LASTEXITCODE -eq 0) {
        codex mcp remove freecad
        if ($LASTEXITCODE -ne 0) {
            throw "Could not replace the existing freecad MCP registration"
        }
    }

    codex mcp add freecad -- node $serverPath
    if ($LASTEXITCODE -ne 0) {
        throw "Could not register the freecad MCP server"
    }
}
finally {
    Pop-Location
}

$escapedBridgePath = $bridgePath.Replace("'", "''")
$freeCADCommand = "import runpy; _ = runpy.run_path(r'$escapedBridgePath')"

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "Open View > Panels > Python console in FreeCAD and run this line:"
Write-Host ""
Write-Host $freeCADCommand -ForegroundColor Cyan
Write-Host ""
Write-Host "Then open a new Codex task so the freecad MCP tool is loaded."
