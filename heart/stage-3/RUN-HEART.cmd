@echo off
cd /d "%~dp0"
if not exist build\bin\Jarvis.Host\release\Jarvis.Host.exe call "%~dp0BUILD.cmd"
start "" "%~dp0build\bin\Jarvis.Host\release\Jarvis.Host.exe" --fake-jobs
