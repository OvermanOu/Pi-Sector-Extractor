# Pi Sector Extractor V1.4（最新版）

## 簡介

Pi Sector Extractor 是一個使用 Python/Tkinter 開發的圓周率區段擷取與搜尋工具。此為最新完整功能版，具備大檔案載入進度顯示、多種生日格式、結果圖片匯出等功能。

## V1.4 新增功能

- 🔄 **大檔案載入進度條**：載入 1B 等超大圓周率檔案時顯示載入進度，避免程式看似無回應
- 🔢 **自訂搜尋放寬至 2 位數**：可搜尋 2 位數以上的數字串，結果超過 500 筆時自動限制顯示數量
- 📅 **生日格式勾選**：搜尋生日時可選擇 YYYYMMDD、MMDDYYYY 或 DDMMYYYY 格式
- 🖼️ **匯出圖片功能**：將搜尋結果和生日統計匯出為 PNG 圖片檔，方便分享傳播

## 完整功能列表

- 📥 **API 下載**：100 萬位以下透過 Pi Delivery API 下載
- ⚡ **y-cruncher 本地計算**：超過 100 萬位時自動切換為本地 y-cruncher 計算
- 📂 **載入本地檔案**：可載入本地圓周率文字檔案（例如 pi1b.txt），具備載入進度顯示
- 🎂 **生日搜尋**：輸入年份範圍，搜尋所有合法生日在圓周率中的出現位置，支援三種日期格式
- 🔢 **自訂搜尋**：搜尋 2 位數以上的任意數字串
- 📊 **生日統計**：以視覺化網格圖顯示指定年份每一天生日的出現次數，支援匯出圖片
- 🖼️ **結果匯出**：搜尋結果與統計圖表可匯出為 PNG 圖片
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
pip install Pillow
python pi_extractor.py
`

## 系統需求

- Windows 10/11
- Python 3.8+（從原始碼執行時需要）
- Pillow（圖片匯出功能需要，從原始碼執行時需安裝）
- y-cruncher（使用大數計算功能時需要）

## 授權

MIT License
