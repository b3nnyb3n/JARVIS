$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../pc/mtp-read.ps1')
$root=Join-Path ([IO.Path]::GetTempPath()) ('jarvis-npu-mtp-mock-'+[guid]::NewGuid())
[void][IO.Directory]::CreateDirectory($root)
$valid=Join-Path $root 'signed.fixture'
& node (Join-Path $PSScriptRoot 'mtp-frame.cjs') $valid
if($LASTEXITCODE){throw 'fixture generation'}
$raw=[IO.File]::ReadAllBytes($valid)
$checks=[Collections.Generic.List[string]]::new()
function Assert($condition,[string]$label){if(!$condition){throw "failed: $label"};$checks.Add($label)}
$shell=[pscustomobject]@{Target='';Copies=0}
$shell|Add-Member ScriptMethod NameSpace {param($dir)$this.Target=$dir;return $this}
$shell|Add-Member ScriptMethod CopyHere {param($item,$flags)
    $this.Copies++;$dest=Join-Path $this.Target $item.Name
    if($item.Pad){$stream=[IO.File]::Create($dest);try{$stream.SetLength($item.Pad)}finally{$stream.Dispose()}}
    else{[IO.File]::WriteAllBytes($dest,$item.Data)}
}
function Probe([byte[]]$data,$hint,$extended,[int]$ms,[string]$original='',[long]$pad=0){
    $dir=Join-Path $root ([guid]::NewGuid().ToString());[void][IO.Directory]::CreateDirectory($dir)
    $remote=[pscustomobject]@{Name='sample';Data=$data;Extended=$extended;Pad=$pad}
    if($null -ne $hint){$remote|Add-Member NoteProperty Size $hint}
    $remote|Add-Member ScriptMethod ExtendedProperty {param($property)return $this.Extended}
    $before=$shell.Copies
    try{$f=ReadOnce $remote $dir 'sample' ([DateTime]::UtcNow.AddMilliseconds($ms)) $original
        return @{ok=$true;hash=(Get-FileHash -LiteralPath $f).Hash;copies=$shell.Copies-$before}}
    catch{return @{ok=$false;reason=$_.Exception.Message;copies=$shell.Copies-$before;retained=(Test-Path -LiteralPath (Join-Path $dir 'sample'))}}
}
foreach($hint in @(0,$null)){
    $z=Probe $raw $hint $null 5000
    Assert ($z.ok -and $z.hash -eq (Get-FileHash -LiteralPath $valid).Hash -and $z.copies -eq 1) ('complete signed bytes with zero/absent remote size '+[string]$hint)
}
$z=Probe $raw 0 $raw.Length 4000
Assert ($z.ok -and $z.copies -eq 1) 'single positive System.Size hint'
$z=Probe $raw ($raw.Length+10) $null 800
Assert (!$z.ok -and $z.retained -and $z.copies -eq 1) 'known size mismatch holds with raw retained'
$z=Probe ($raw[0..180]) 0 $null 1400
Assert (!$z.ok -and $z.retained -and $z.copies -eq 1) 'stable truncated unsigned prefix with unknown size holds'
$z=Probe ([byte[]]@()) 0 $null 700 '' 29360129
Assert (!$z.ok -and $z.retained -and $z.copies -eq 1) 'actual oversized copied file held'
$z=Probe $raw 29360129 $null 900
Assert (!$z.ok -and $z.copies -eq 0) 'known oversize refused before copy'
$z=Probe $raw $raw.Length ($raw.Length+1) 900
Assert (!$z.ok -and $z.copies -eq 0) 'contradictory positive size hints held'
$z=Probe $raw 0 $null -20
Assert (!$z.ok -and $z.copies -eq 0) 'expired window starts zero copies'
foreach($kind in @('grant','witness')){
    $orig=Join-Path $root $kind;$data=[Text.Encoding]::UTF8.GetBytes('synthetic-'+$kind);[IO.File]::WriteAllBytes($orig,$data)
    $z=Probe $data 0 $null 2000 $orig
    Assert ($z.ok -and $z.hash -eq (Get-FileHash -LiteralPath $orig).Hash -and $z.copies -eq 1) "exact local $kind hash and length with zero hint"
    $data[0]=99;$z=Probe $data 0 $null 800 $orig
    Assert (!$z.ok -and $z.reason -match 'SHA-256 mismatch' -and $z.copies -eq 1) "same-length altered $kind held"
}
$until=[DateTime]::UtcNow.AddMinutes(1)
$cache=@{old='verified';unread='unavailable'}
$scan=New-EvidenceScan @('old','fresh','unread') $until
Assert ((Get-ScanAction $scan $cache 'old') -eq 'cached' -and (Get-ScanAction $scan $cache 'fresh') -eq 'copy') 'unique cached and new file classification'
$scan=New-EvidenceScan @('old','old','fresh') $until
Assert ((Get-ScanAction $scan $cache 'old') -eq 'ambiguous') 'later duplicate is checked before seen cache'
$scan=New-EvidenceScan @('old') ([DateTime]::UtcNow.AddSeconds(-1))
Assert (!$scan.WithinWindow -and (Get-ScanAction $scan $cache 'old') -eq 'expired') 'unexamined expired scan cannot become complete'
[pscustomobject]@{status='PASS';checks=$checks;count=$checks.Count;transport='mocked Shell CopyHere and actual receiver, with ephemeral synthetic signed frame';device=$false;inference=$false}|ConvertTo-Json -Depth 4
