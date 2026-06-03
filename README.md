# Pi Sector Extractor V1.3

## 簡介

Pi Sector Extractor 是一個使用 Python/Tkinter 開發的圓周率區段擷取與搜尋工具。此版本整合了 y-cruncher，超過 100 萬位時可自動切換為本地計算，不再受限於 API 的下載速度與限制。

## 功能

- 📥 **API 下載**：100 萬位以下透過 Pi Delivery API 下載
- ⚡ **y-cruncher 本地計算**：超過 100 萬位時自動切換為本地 y-cruncher 計算，速度極快
- 📂 **載入本地檔案**：可載入本地圓周率文字檔案（例如 pi1b.txt）
- 🎂 **生日搜尋**：輸入年份範圍，搜尋所有合法生日（YYYYMMDD 格式）在圓周率中的出現位置
- 🔢 **自訂搜尋**：搜尋指定的數字串（至少 4 位數）
- 📊 **生日統計**：以視覺化網格圖顯示指定年份每一天生日在圓周率中的出現次數
- 📑 **分頁式介面**：下載/計算、搜尋、生日統計三個獨立分頁

## y-cruncher 設定

本程式會自動偵測同目錄或子目錄下的 y-cruncher.exe。請將 y-cruncher 資料夾放在程式同一目錄下，例如：

`
PiExtractor.exe
y-cruncher v0.8.7.9547b/
    y-cruncher.exe
    Binaries/
    ...
`

y-cruncher 可從官網免費下載：http://www.numberworld.org/y-cruncher/

## 使用方式

### 方式一：直接執行
雙擊 PiExtractor.exe 即可使用。

### 方式二：從原始碼執行
`ash
python pi_extractor.py
`

## 系統需求

- Windows 10/11
- Python 3.8+（從原始碼執行時需要）
- y-cruncher（使用大數計算功能時需要）

## 授權

MIT License
