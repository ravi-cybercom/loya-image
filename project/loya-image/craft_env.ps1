# SPDX-License-Identifier: GPL-2.0-or-later
#
# Set up the KDE Craft environment in a script without a console, and define the craft command.
# Craft's own craftenv.ps1 begins with "cls", which is an error when there is no console.
# Usage: . craft_env.ps1    (CRAFT_ROOT is the folder of the Craft installation)

$ErrorActionPreference = 'Stop'
$env:CraftRoot = "$env:CRAFT_ROOT\craft"
$env:CRAFT_PYTHON = "$env:CRAFT_ROOT\etc\virtualenv\craft\Scripts\python.exe"

if (-not (Test-Path $env:CRAFT_PYTHON)) { throw "Craft is not installed in $env:CRAFT_ROOT" }

# These compilers of the GitHub runner bring headers and libraries that do not work with Visual Studio.
$env:PATH = (($env:PATH -split ';') | Where-Object { $_ -notmatch '^C:\\(mingw64|Strawberry)\\' }) -join ';'

$ErrorActionPreference = 'Continue'
$craftVariables = & $env:CRAFT_PYTHON "$env:CraftRoot\bin\CraftSetupHelper.py" --setup --format=json

if ($LASTEXITCODE) { throw "The Craft environment cannot be set up: exit code $LASTEXITCODE" }

foreach ($property in (($craftVariables -join "`n") | ConvertFrom-Json).PSObject.Properties) {
    Set-Item -Force -Path "env:$($property.Name)" -Value "$($property.Value)"
}

function Global:craft {
    $python = "$env:CRAFT_ROOT\dev-utils\bin\python3.exe"

    if (-not (Test-Path $python)) { $python = $env:CRAFT_PYTHON }

    & $python "$env:CRAFT_ROOT\craft\bin\craft.py" @args
}
