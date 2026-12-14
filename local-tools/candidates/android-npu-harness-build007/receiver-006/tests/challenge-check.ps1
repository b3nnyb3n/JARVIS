$ErrorActionPreference='Stop'
$fixture=New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ('jarvis-challenge-check-'+[guid]::NewGuid()))
$files=New-Item -ItemType Directory -Path (Join-Path $fixture.FullName 'files')
$alias=New-Item -ItemType Junction -Path (Join-Path $fixture.FullName 'alias') -Target $files.FullName
$indirect=New-Item -ItemType Directory -Path (Join-Path $fixture.FullName 'redirected')
$outside=New-Item -ItemType Directory -Path (Join-Path $fixture.FullName 'other')
[void](New-Item -ItemType Junction -Path (Join-Path $indirect.FullName 'operator-v3') -Target $outside.FullName)
[IO.File]::WriteAllText((Join-Path $outside.FullName 'challenge'),[guid]::NewGuid().ToString())
$source=Join-Path $PSScriptRoot '../../project/PrivateChallenge.java'
& javac --release 8 -d $fixture.FullName $source (Join-Path $PSScriptRoot 'ChallengeCheck.java')
if($LASTEXITCODE){throw 'challenge check compilation failed'}
& java -cp $fixture.FullName local.jarvis.npuharness.ChallengeCheck $files.FullName $alias.FullName $indirect.FullName
if($LASTEXITCODE){throw 'challenge check failed'}
