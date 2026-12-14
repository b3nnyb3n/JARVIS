# Called by the Windows receiver. Importing this file only defines local functions.
function Get-SizeHint($item){
    $hints=@()
    try{$hints+=@($item.ExtendedProperty('System.Size'))}catch{}
    try{$hints+=@($item.Size)}catch{}
    $known=@(foreach($hint in $hints){
        $number=0L
        if([long]::TryParse([string]$hint,[ref]$number) -and $number -gt 0){$number}
    })
    $known=@($known | Sort-Object -Unique)
    if($known.Count -gt 1){throw 'Conflicting positive USB size hints'}
    if($known.Count -gt 0){return [long]$known[0]}
    return 0L
}
function New-EvidenceScan([string[]]$names,[DateTime]$deadline){
    $duplicates=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $all=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach($name in $names){if(!$all.Add($name)){[void]$duplicates.Add($name)}}
    return [pscustomobject]@{WithinWindow=[DateTime]::UtcNow -lt $deadline;Duplicates=$duplicates}
}
function Get-ScanAction($scan,$cache,[string]$name){
    if(!$scan.WithinWindow){return 'expired'}
    if($scan.Duplicates.Contains($name)){return 'ambiguous'}
    if($cache[$name] -eq 'verified'){return 'cached'}
    if($cache[$name] -eq 'unavailable'){return 'unavailable'}
    return 'copy'
}
function ReadOnce($remote,$target,$name,[DateTime]$Deadline=[DateTime]::MaxValue,[string]$KnownOriginal=''){
    $limit=[DateTime]::UtcNow.AddSeconds(45)
    if($Deadline -lt $limit){$limit=$Deadline}
    if([DateTime]::UtcNow -ge $limit){throw 'Window ended before copy'}
    $hint=Get-SizeHint $remote
    $cap=29360128L
    $expected=0L;$digest=''
    if($KnownOriginal){
        $cap=4096L
        $expected=(Get-Item -LiteralPath $KnownOriginal).Length
        if($expected -lt 1 -or $expected -gt $cap){throw 'Local original outside bound'}
        $digest=(Get-FileHash -LiteralPath $KnownOriginal).Hash
        if($hint -gt 0 -and $hint -ne $expected){throw 'Remote size conflicts with exact local original'}
    }
    if($hint -gt $cap){throw 'Remote positive size exceeds acceptance bound'}
    $received=Join-Path $target $name
    $frozen=Join-Path $target ('pc-readback-'+$name)
    if((Test-Path -LiteralPath $received) -or (Test-Path -LiteralPath $frozen)){throw 'Fresh readback path required'}
    if([DateTime]::UtcNow -ge $limit){throw 'Window ended before copy'}
    $shell.NameSpace($target).CopyHere($remote,20)
    $prior='';$lastTried='';$why='local copy incomplete'
    while([DateTime]::UtcNow -lt $limit){
        Start-Sleep -Milliseconds 150
        if([DateTime]::UtcNow -ge $limit){break}
        if(!(Test-Path -LiteralPath $received -PathType Leaf)){continue}
        $inStream=$null
        try{
            $inStream=[IO.File]::Open($received,'Open','Read','None')
            $n=$inStream.Length
            if($n -gt $cap){throw [IO.InvalidDataException]::new('Actual copied bytes exceed acceptance bound')}
            $stamp=[string]$n+'/'+[IO.File]::GetLastWriteTimeUtc($received).Ticks
            if(!$n -or ($hint -gt 0 -and $hint -ne $n) -or ($expected -gt 0 -and $expected -ne $n)){
                $prior='';$why='local copy length incomplete or inconsistent';continue
            }
            if($stamp -ne $prior){$prior=$stamp;continue}
            if($stamp -eq $lastTried){continue}
            $outStream=[IO.File]::Open($frozen,'Create','Write','None')
            try{$inStream.CopyTo($outStream);$outStream.Flush();if($outStream.Length -ne $n){throw 'Frozen local copy mismatch'}}finally{$outStream.Close()}
            $lastTried=$stamp
        }catch [IO.IOException]{$why=$_.Exception.Message;continue}
        finally{if($null -ne $inStream){$inStream.Close()}}
        if($KnownOriginal){
            if((Get-FileHash -LiteralPath $frozen).Hash -eq $digest){return $frozen}
            $why='Exact original SHA-256 mismatch'
        }else{
            $line=& node (Join-Path $PSScriptRoot 'collect.cjs') classify $frozen
            if($LASTEXITCODE -eq 0){
                $verified=$line|ConvertFrom-Json
                if($verified.classification -in 'PREFLIGHT','SIGNED_UNENROLLED_DIAGNOSTIC','HISTORICAL_PRE_ADMISSION_FAILURE'){return $frozen}
                $why=$verified.reason
                if($hint -gt 0){return $frozen} # complete reported size, collector retains/classifies invalid raw evidence
            }else{$why='Local evidence verification unavailable'}
        }
    }
    throw "USB readback unconfirmed: $why. Received bytes retained at $received"
}
