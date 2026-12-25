# Opens the private tunnel for http://search.dhacademy.localhost:8765 on this computer.
param([string]$ProfileName="dh-academy", [string]$Region="ap-southeast-2")
$ErrorActionPreference="Stop"
$env:AWS_PROFILE=$ProfileName
$env:AWS_REGION=$Region
$env:AWS_PAGER=""
& "$PSScriptRoot\..\.venv\Scripts\python.exe" "$PSScriptRoot\lab.py" start
if ($LASTEXITCODE) { throw "Check lab state with deploy/lab.py status." }
