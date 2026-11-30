﻿# 桌宠启动器（PowerShell 版，输出中文提示）
#   右键此文件 → 使用 PowerShell 运行
#   或在 PowerShell 里执行:  .\run.ps1

$ErrorActionPreference = 'Stop'
Set-Location -Path $PSScriptRoot

$venvPy = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

function Find-BasePython {
    foreach ($c in @('py', 'python')) {
        $cmd = Get-Command $c -ErrorAction SilentlyContinue
        if ($cmd) {
            try {
                $v = & $c --version 2>&1
                if ("$v" -match 'Python 3') { return $c }
            } catch { }
        }
    }
    return $null
}

if (-not (Test-Path $venvPy)) {
    $base = Find-BasePython
    if (-not $base) {
        Write-Host '[x] 没有找到 Python 3。请先安装： https://www.python.org/downloads/' -ForegroundColor Red
        Write-Host '    安装时务必勾选 "Add python.exe to PATH"' -ForegroundColor Red
        Read-Host '按回车退出'
        exit 1
    }

    Write-Host "[*] 首次运行：用 $base 创建虚拟环境 .venv ..." -ForegroundColor Cyan
    & $base -m venv (Join-Path $PSScriptRoot '.venv')
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[x] 创建虚拟环境失败' -ForegroundColor Red
        Read-Host '按回车退出'
        exit 1
    }

    Write-Host '[*] 正在安装 PySide6（约 250MB，首次需要几分钟）...' -ForegroundColor Cyan
    & $venvPy -m pip install --upgrade pip -q
    & $venvPy -m pip install -r (Join-Path $PSScriptRoot 'requirements.txt')
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[x] 依赖安装失败。若在公司网络，可换国内镜像：' -ForegroundColor Red
        Write-Host '    .venv\Scripts\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple'
        Read-Host '按回车退出'
        exit 1
    }
}

$gif = Join-Path $PSScriptRoot 'assets\pet.gif'
if (-not (Test-Path $gif)) {
    Write-Host '[*] 缺少素材，正在生成占位 pet.gif ...' -ForegroundColor Cyan
    & $venvPy (Join-Path $PSScriptRoot 'build_assets.py')
}

Write-Host '[*] 启动桌宠 ...  （右键宠物 → 退出，可关闭）' -ForegroundColor Green
& $venvPy (Join-Path $PSScriptRoot 'main.py')
if ($LASTEXITCODE -ne 0) { Read-Host '出错了，按回车退出' }
exit $LASTEXITCODE
