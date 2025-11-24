# PowerShell wrapper for the monorepo command runner
# Usage: .\run.ps1 <command> [service] [options]

param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("start", "test", "install", "server", "list")]
    [string]$Command,
    
    [Parameter(Mandatory=$false)]
    [string]$Service = "all",
    
    [Parameter(Mandatory=$false)]
    [int]$Port,
    
    [Parameter(Mandatory=$false, ValueFromRemainingArguments=$true)]
    [string[]]$ExtraArgs
)

# Activate virtual environment if it exists
if (Test-Path "venv\Scripts\Activate.ps1") {
    & "venv\Scripts\Activate.ps1"
}

# Build Python command
$pythonCmd = "python run.py $Command $Service"

if ($Port) {
    $pythonCmd += " --port $Port"
}

if ($ExtraArgs) {
    $pythonCmd += " " + ($ExtraArgs -join " ")
}

# Execute
Invoke-Expression $pythonCmd

