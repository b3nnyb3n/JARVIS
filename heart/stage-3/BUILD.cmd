@echo off
cd /d "%~dp0"
set DOTNET_CLI_TELEMETRY_OPTOUT=1
set DOTNET_NOLOGO=1
set DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
set MSBUILDDISABLENODEREUSE=1
dotnet build Jarvis.slnx -c Release --disable-build-servers -v quiet
exit /b %errorlevel%
