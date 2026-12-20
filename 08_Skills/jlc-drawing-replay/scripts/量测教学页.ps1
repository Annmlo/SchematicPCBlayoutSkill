# 只用于工作区内这套离线教学页。原生 EDA 页面不受影响。
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$browser='C:/Program Files/Google/Chrome/Application/chrome.exe'
$cache=(Resolve-Path -LiteralPath (Join-Path $root '02_抽取数据/JLC_图板复现库/.工作缓存')).Path
$d=(Resolve-Path -LiteralPath (Join-Path $root '10_设计范例/统一原理图画法')).Path
foreach ($loc in @($cache,$d)) {
    if (!$loc.StartsWith($root+'\',[StringComparison]::OrdinalIgnoreCase)){throw '工作区边界错误'}
}
$env:TEMP=$cache
$env:TMP=$cache
$env:TMPDIR=$cache
$target=[Uri](Join-Path $d '从初排到统一风格.html')
$flags=@('--headless','--disable-gpu','--disable-extensions','--disable-background-networking','--no-first-run','--no-default-browser-check',"--user-data-dir=$cache/planChrome","--disk-cache-dir=$cache/planChromeCache",'--window-size=1520,1250','--virtual-time-budget=2700','--dump-dom')
foreach($fmt in @('A3','A4')){
    $suffix=if($fmt -eq 'A4'){'#a4'}else{''}
    $shot=Join-Path $d ($fmt+'页面核对.png')
    $html=& $browser @flags "--screenshot=$shot" ($target.AbsoluteUri+'?measure'+$suffix) 2>$null|Out-String
    if($LASTEXITCODE -ne 0){throw '浏览器未生成有效报告'}
    $match=[regex]::Match($html,'<p id="test"[^>]*data-report="([^"]+)"')
    if(!$match.Success){throw '没有读到浏览器实测结果'}
    $r=[Net.WebUtility]::HtmlDecode($match.Groups[1].Value) |ConvertFrom-Json -AsHashtable -Depth 45
    if($r.n -ne 458 -or $r.errors.Count -or $r.plan.format -ne $fmt){throw ($r.errors|Out-String)}
    $vector=[regex]::Match($html,'<output[^>]*id="vector"[^>]*>([a-zA-Z0-9+/=]+)</output>')
    if(!$vector.Success){throw '缺矢量数据'}
    $bytes=[Convert]::FromBase64String($vector.Groups[1].Value)
    $text=[Text.Encoding]::UTF8.GetString($bytes)
    if($text -match '<script|<foreignObject|onload='){throw '示意图含不支持的内容'}
    [xml]$test=$text
    if($test.DocumentElement.LocalName -ne 'svg'){throw '矢量输出错误'}
    [IO.File]::WriteAllBytes((Join-Path $d ($fmt+'试排示意.svg')),$bytes)
    $f=Join-Path $d ($fmt+'实测分区.json')
    $r.plan|ConvertTo-Json -Depth 40|Set-Content -LiteralPath $f -Encoding utf8
    python -B -X utf8 (Join-Path $PSScriptRoot 'sheet_plan.py') check $f
    if($LASTEXITCODE -ne 0){throw '量测分区复核失败'}
    Write-Output "$fmt  $($r.n) 个视觉对象，已回读"
}
