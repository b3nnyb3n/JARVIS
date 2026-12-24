@echo off
cd /d "%~dp0"
call "%~dp0BUILD.cmd"
if errorlevel 1 echo The build failed, so no test was run.& exit /b 1
"%~dp0build\bin\Jarvis.Tests\release\Jarvis.Tests.exe" --runs runs %*
exit /b %errorlevel%
