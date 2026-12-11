param(
  [Parameter(ValueFromRemainingArguments=$true)]
  [string[]]$EngineArgs
)
$ErrorActionPreference = 'Stop'
$taskPython = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) {
  $taskPython = (Get-Command python -ErrorAction Stop).Source
}
Push-Location $PSScriptRoot
try {
  & $taskPython -B -X utf8 -m edit_engine @EngineArgs
  $taskExitCode = $LASTEXITCODE
} finally {
  Pop-Location
}
exit $taskExitCode
