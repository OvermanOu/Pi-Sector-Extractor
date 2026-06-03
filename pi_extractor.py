import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import urllib.request
import json
import threading
import subprocess
import os
import time
import sys
import ctypes
import calendar
import datetime
from collections import defaultdict

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

VERSION = "v1.4"


class PiExtractorApp:
    """圓周率區段擷取與搜尋工具 (支援 API 下載 / y-cruncher 計算 / 生日統計 / 圖片匯出)"""

    # API 常數
    API_URL = "https://api.pi.delivery/v1/pi"
    BATCH_SIZE = 1000
    MAX_RETRIES = 3
    REQUEST_TIMEOUT = 30
    RETRY_DELAYS = [1, 2, 4]

    # y-cruncher 門檻
    YCRUNCHER_THRESHOLD = 1_000_000  # 超過 100 萬位用 y-cruncher
    MAX_DISPLAY_POSITIONS = 500      # 搜尋結果最多顯示的位置數

    def __init__(self, root):
        self.root = root
        self.root.title(f"Pi Sector Extractor {VERSION}")
        self.root.resizable(True, True)

        # 控制變數
        self._cancel_event = threading.Event()
        self._is_downloading = False

        # 記憶體資料
        self._pi_data = ""
        self._pi_start_pos = 0

        # y-cruncher 路徑
        self._ycruncher_path = ""
        self._auto_detect_ycruncher()

        # 建立 UI
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self._build_download_tab()
        self._build_search_tab()
        self._build_birthday_stats_tab()

        # 自動調整視窗大小
        self.root.update_idletasks()
        w = max(self.root.winfo_reqwidth() + 40, 800)
        h = max(self.root.winfo_reqheight() + 20, 720)
        self.root.minsize(700, 560)
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _auto_detect_ycruncher(self):
        """自動在同目錄或子目錄尋找 y-cruncher.exe"""
        if getattr(sys, "frozen", False):
            base = os.path.dirname(sys.executable)
        else:
            base = os.path.dirname(os.path.abspath(__file__))
            
        for root, dirs, files in os.walk(base):
            if "y-cruncher.exe" in files:
                self._ycruncher_path = os.path.join(root, "y-cruncher.exe")
                break

    def _build_download_tab(self):
        tab = ttk.Frame(self.notebook, padding="20")
        self.notebook.add(tab, text="  下載/計算圓周率  ")

        ttk.Label(tab, text="起始位置（小數點後第 N 位）:") \
            .grid(row=0, column=0, sticky=tk.W, pady=6)
        self.entry_start = ttk.Entry(tab, width=28)
        self.entry_start.insert(0, "0")
        self.entry_start.grid(row=0, column=1, pady=6, padx=8)

        ttk.Label(tab, text="擷取總位數（>100萬自動切換 y-cruncher）:") \
            .grid(row=1, column=0, sticky=tk.W, pady=6)
        self.entry_digits = ttk.Entry(tab, width=28)
        self.entry_digits.insert(0, "100000")
        self.entry_digits.grid(row=1, column=1, pady=6, padx=8)

        if self._ycruncher_path:
            txt = f"已偵測到 y-cruncher: {os.path.basename(os.path.dirname(self._ycruncher_path))}"
            fg = "green"
        else:
            txt = "未偵測到 y-cruncher，大範圍擷取將無法使用"
            fg = "red"
            
        ttk.Label(tab, text=txt, foreground=fg) \
            .grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=0)

        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(tab, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(20, 10))

        self.label_status = ttk.Label(tab, text="準備就緒", font=("Microsoft JhengHei UI", 9, "italic"))
        self.label_status.grid(row=4, column=0, columnspan=2, pady=4)

        self.label_speed = ttk.Label(tab, text="", font=("Microsoft JhengHei UI", 8))
        self.label_speed.grid(row=5, column=0, columnspan=2, pady=2)

        self.btn_start = ttk.Button(tab, text="開始擷取/計算", command=self._on_start_or_cancel)
        self.btn_start.grid(row=6, column=0, columnspan=2, pady=(15, 0), sticky="ew", ipady=4)

    def _build_search_tab(self):
        tab = ttk.Frame(self.notebook, padding="16")
        self.notebook.add(tab, text="  搜尋分析  ")
        
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(4, weight=1)

        load_frame = ttk.LabelFrame(tab, text="1. 載入圓周率檔案", padding="10")
        load_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        
        self.btn_load = ttk.Button(load_frame, text="選擇檔案", command=self._load_pi_file)
        self.btn_load.pack(side=tk.LEFT, padx=(0, 8))
        
        self.label_file_info = ttk.Label(load_frame, text="尚未載入檔案", font=("Microsoft JhengHei UI", 9))
        self.label_file_info.pack(side=tk.LEFT)

        bday_frame = ttk.LabelFrame(tab, text="2. 搜尋合法生日", padding="10")
        bday_frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        
        ttk.Label(bday_frame, text="年份範圍:").grid(row=0, column=0, padx=4)
        self.entry_year_start = ttk.Entry(bday_frame, width=6)
        self.entry_year_start.insert(0, "1900")
        self.entry_year_start.grid(row=0, column=1)
        ttk.Label(bday_frame, text="~").grid(row=0, column=2, padx=2)
        self.entry_year_end = ttk.Entry(bday_frame, width=6)
        self.entry_year_end.insert(0, "2026")
        self.entry_year_end.grid(row=0, column=3)
        
        ttk.Label(bday_frame, text="格式:").grid(row=0, column=4, padx=(16, 4))
        self.bday_format_var = tk.StringVar(value="YYYYMMDD")
        ttk.Radiobutton(bday_frame, text="YYYYMMDD", variable=self.bday_format_var, value="YYYYMMDD").grid(row=0, column=5, padx=4)
        ttk.Radiobutton(bday_frame, text="MMDDYYYY", variable=self.bday_format_var, value="MMDDYYYY").grid(row=0, column=6, padx=4)
        ttk.Radiobutton(bday_frame, text="DDMMYYYY", variable=self.bday_format_var, value="DDMMYYYY").grid(row=0, column=7, padx=4)

        self.btn_search_bday = ttk.Button(bday_frame, text="搜尋生日", command=self._search_birthdays)
        self.btn_search_bday.grid(row=0, column=8, padx=16)

        custom_frame = ttk.LabelFrame(tab, text="3. 搜尋自訂數字串 (至少2位)", padding="10")
        custom_frame.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        
        ttk.Label(custom_frame, text="數字串:").grid(row=0, column=0, padx=4)
        self.entry_custom = ttk.Entry(custom_frame, width=20)
        self.entry_custom.grid(row=0, column=1)
        
        self.btn_search_custom = ttk.Button(custom_frame, text="搜尋字串", command=self._search_custom)
        self.btn_search_custom.grid(row=0, column=2, padx=16)

        self.label_search_status = ttk.Label(tab, text="", font=("Microsoft JhengHei UI", 9, "italic"))
        self.label_search_status.grid(row=3, column=0, sticky="w", pady=4)

        results_frame = ttk.Frame(tab)
        results_frame.grid(row=4, column=0, sticky="nsew")
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)

        self.text_results = tk.Text(results_frame, wrap=tk.NONE, font=("Consolas", 10), state=tk.DISABLED)
        self.text_results.grid(row=0, column=0, sticky="nsew")
        
        sy = ttk.Scrollbar(results_frame, orient=tk.VERTICAL, command=self.text_results.yview)
        sy.grid(row=0, column=1, sticky="ns")
        sx = ttk.Scrollbar(results_frame, orient=tk.HORIZONTAL, command=self.text_results.xview)
        sx.grid(row=1, column=0, sticky="ew")
        self.text_results.config(yscrollcommand=sy.set, xscrollcommand=sx.set)

        btn_export_txt = ttk.Button(results_frame, text="匯出結果為圖片", command=self._export_text_as_image)
        btn_export_txt.grid(row=2, column=0, sticky="e", pady=4)
        if not HAS_PIL:
            btn_export_txt.config(state=tk.DISABLED, text="匯出圖片 (缺少 Pillow 模組)")

    def _build_birthday_stats_tab(self):
        tab = ttk.Frame(self.notebook, padding="16")
        self.notebook.add(tab, text="  生日統計圖表  ")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)

        ctrl_frame = ttk.Frame(tab)
        ctrl_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        
        ttk.Label(ctrl_frame, text="分析年份:").pack(side=tk.LEFT, padx=4)
        self.entry_stats_year = ttk.Entry(ctrl_frame, width=6)
        self.entry_stats_year.insert(0, "2000")
        self.entry_stats_year.pack(side=tk.LEFT)
        
        ttk.Label(ctrl_frame, text="格式:").pack(side=tk.LEFT, padx=(16, 4))
        self.stats_format_var = tk.StringVar(value="YYYYMMDD")
        ttk.Radiobutton(ctrl_frame, text="YYYYMMDD", variable=self.stats_format_var, value="YYYYMMDD").pack(side=tk.LEFT, padx=4)
        ttk.Radiobutton(ctrl_frame, text="MMDDYYYY", variable=self.stats_format_var, value="MMDDYYYY").pack(side=tk.LEFT, padx=4)
        ttk.Radiobutton(ctrl_frame, text="DDMMYYYY", variable=self.stats_format_var, value="DDMMYYYY").pack(side=tk.LEFT, padx=4)

        self.btn_calc_stats = ttk.Button(ctrl_frame, text="計算該年覆蓋率", command=self._calc_birthday_stats)
        self.btn_calc_stats.pack(side=tk.LEFT, padx=16)

        btn_export_stats = ttk.Button(ctrl_frame, text="匯出為圖片", command=self._export_stats_as_image)
        btn_export_stats.pack(side=tk.RIGHT, padx=4)
        if not HAS_PIL:
            btn_export_stats.config(state=tk.DISABLED, text="匯出圖片 (缺少 Pillow 模組)")

        self.label_stats_status = ttk.Label(tab, text="請先載入圓周率檔案", font=("Microsoft JhengHei UI", 9, "italic"))
        self.label_stats_status.grid(row=1, column=0, sticky="w", pady=4)

        canvas_frame = ttk.Frame(tab, borderwidth=1, relief="solid")
        canvas_frame.grid(row=2, column=0, sticky="nsew")
        
        self.stats_canvas = tk.Canvas(canvas_frame, bg="white")
        self.stats_canvas.pack(fill=tk.BOTH, expand=True)
        self.stats_canvas.bind("<Configure>", lambda e: self._draw_grid_if_needed())
        
        self._current_stats_data = None

    def _load_pi_file(self):
        filepath = filedialog.askopenfilename(
            title="選擇圓周率文字檔",
            filetypes=[("文字檔", "*.txt"), ("所有檔案", "*.*")]
        )
        if not filepath:
            return

        self.label_search_status.config(text="檔案載入中，請稍候...")
        self.btn_load.config(state=tk.DISABLED)
        self.root.config(cursor="wait")
        self.root.update()

        threading.Thread(target=self._load_worker, args=(filepath,), daemon=True).start()

    def _load_worker(self, filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                raw_data = f.read().strip()
            
            if raw_data.startswith("3."):
                raw_data = raw_data[2:]

            self._pi_data = "".join(c for c in raw_data if c.isdigit())
            
            basename = os.path.basename(filepath)
            if basename.startswith("pi_range_"):
                try:
                    self._pi_start_pos = int(basename.replace("pi_range_", "").replace(".txt", "").split("-")[0])
                except:
                    self._pi_start_pos = 0
            else:
                self._pi_start_pos = 0

            msg = f"已載入: {basename} | 範圍: {self._pi_start_pos:,} ~ {self._pi_start_pos + len(self._pi_data):,}"
            self.root.after(0, lambda: self.label_file_info.config(text=msg))
            self.root.after(0, lambda: self.label_search_status.config(text="檔案載入完成"))
            self.root.after(0, lambda: self.label_stats_status.config(text="檔案就緒"))
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("載入失敗", f"無法讀取檔案:\n{e}"))
            self.root.after(0, lambda: self.label_search_status.config(text="載入失敗"))
        finally:
            self.root.after(0, lambda: self.btn_load.config(state=tk.NORMAL))
            self.root.after(0, lambda: self.root.config(cursor=""))

    def _show_text(self, text):
        self.text_results.config(state=tk.NORMAL)
        self.text_results.delete("1.0", tk.END)
        self.text_results.insert("1.0", text)
        self.text_results.config(state=tk.DISABLED)

    def _on_start_or_cancel(self):
        if self._is_downloading:
            self._cancel_event.set()
            self.btn_start.config(state=tk.DISABLED)
            self.label_status.config(text="正在取消…")
            return
        self._start_download()

    def _start_download(self):
        try:
            start_pos = int(self.entry_start.get().strip())
            total_digits = int(self.entry_digits.get().strip())
        except ValueError:
            messagebox.showerror("輸入錯誤", "起始位置與總位數必須為正整數！")
            return
            
        if start_pos < 0 or total_digits <= 0:
            messagebox.showerror("輸入錯誤", "數值範圍錯誤！")
            return

        if total_digits > self.YCRUNCHER_THRESHOLD and not self._ycruncher_path:
            messagebox.showerror("錯誤", "超過100萬位需要 y-cruncher，但未偵測到該程式！")
            return

        end_pos = start_pos + total_digits
        default_filename = f"pi_range_{start_pos}-{end_pos}.txt"

        save_path = filedialog.asksaveasfilename(
            title="儲存圓周率檔案", 
            initialfile=default_filename,
            defaultextension=".txt",
            filetypes=[("文字檔", "*.txt"), ("所有檔案", "*.*")]
        )
        if not save_path:
            return

        self._is_downloading = True
        self._cancel_event.clear()
        self.btn_start.config(text="取消")
        self.progress_var.set(0)
        self.label_speed.config(text="")

        if total_digits > self.YCRUNCHER_THRESHOLD:
            threading.Thread(target=self._ycruncher_worker, args=(start_pos, total_digits, save_path), daemon=True).start()
        else:
            threading.Thread(target=self._download_worker, args=(start_pos, total_digits, save_path), daemon=True).start()

    def _ycruncher_worker(self, start_pos, total_digits, save_path):
        t0 = time.perf_counter()
        
        try:
            y_end = start_pos + total_digits
            total_to_compute = y_end
            
            # y-cruncher 所在目錄作為工作目錄
            yc_dir = os.path.dirname(self._ycruncher_path)
            
            # 清除舊的 y-cruncher 輸出檔
            for f in os.listdir(yc_dir):
                if f.startswith("Pi - Dec") and f.endswith(".txt"):
                    try: os.remove(os.path.join(yc_dir, f))
                    except: pass
            
            cmd = [
                self._ycruncher_path,
                "skip-warnings",
                "pause:-2",
                "custom", "pi",
                f"-dec:{total_to_compute}"
            ]

            self.root.after(0, lambda: self.label_status.config(text=f"y-cruncher 計算中... (需運算至 {total_to_compute:,} 位)"))
            self.root.after(0, lambda: self.progress_var.set(50))

            process = subprocess.Popen(
                cmd,
                cwd=yc_dir,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )

            while process.poll() is None:
                if self._cancel_event.is_set():
                    process.terminate()
                    self.root.after(0, lambda: self.label_status.config(text="已取消計算"))
                    return
                time.sleep(0.5)

            if process.returncode != 0:
                raise Exception(f"y-cruncher 返回錯誤碼 {process.returncode}")

            self.root.after(0, lambda: self.label_status.config(text="計算完畢，正在提取指定區段..."))
            
            real_temp_file = None
            for f in os.listdir(yc_dir):
                if f.startswith("Pi - Dec") and f.endswith(".txt"):
                    real_temp_file = os.path.join(yc_dir, f)
                    break
            
            if not real_temp_file or not os.path.exists(real_temp_file):
                raise Exception("y-cruncher 執行完畢，但找不到輸出檔案！")

            with open(real_temp_file, "r", encoding="ascii", errors="ignore") as f:
                content = f.read()
                
            pi_str = "".join(c for c in content if c.isdigit())
            if len(pi_str) < y_end:
                raise Exception("y-cruncher 產生的位數不足！")

            extracted = pi_str[start_pos : y_end]
            
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(extracted)
                
            try:
                os.remove(real_temp_file)
                # 也清除可能產生的 Hex 檔或驗證檔
                for f in os.listdir(yc_dir):
                    if (f.startswith("Pi - Hex") or f.startswith("Pi - 202")) and f.endswith(".txt"):
                        os.remove(os.path.join(yc_dir, f))
            except: pass

            elapsed = time.perf_counter() - t0
            self.root.after(0, lambda: self.progress_var.set(100))
            self.root.after(0, lambda: self.label_status.config(text="計算與提取完成！"))
            self.root.after(0, lambda: messagebox.showinfo("成功", f"y-cruncher 處理完成！\n共提取 {total_digits:,} 位\n用時: {elapsed:.1f} 秒\n{save_path}"))
            
            self._pi_data = extracted
            self._pi_start_pos = start_pos
            self.root.after(0, lambda: self.label_file_info.config(text=f"自動載入範圍: {start_pos:,} ~ {start_pos + len(extracted):,}"))

        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("失敗", f"y-cruncher 執行錯誤:\n{e}"))
            self.root.after(0, lambda: self.label_status.config(text="發生錯誤"))
        finally:
            self.root.after(0, self._finish_download)

    def _fetch_batch(self, start, count):
        url = f"{self.API_URL}?start={start}&numberOfDigits={count}"
        last_err = None
        for attempt in range(self.MAX_RETRIES):
            if self._cancel_event.is_set():
                return None
            try:
                with urllib.request.urlopen(urllib.request.Request(url), timeout=self.REQUEST_TIMEOUT) as resp:
                    data = json.loads(resp.read())
                    return data["content"]
            except Exception as e:
                last_err = e
                if attempt < self.MAX_RETRIES - 1:
                    delay = self.RETRY_DELAYS[attempt]
                    self.root.after(0, lambda a=attempt: self.label_status.config(text=f"網路重試… ({a+1}/{self.MAX_RETRIES})"))
                    if self._cancel_event.wait(timeout=delay):
                        return None
        raise last_err

    def _download_worker(self, start_pos, total_digits, save_path):
        t0 = time.perf_counter()
        downloaded = 0
        try:
            with open(save_path, "w", encoding="utf-8") as f:
                while downloaded < total_digits:
                    if self._cancel_event.is_set():
                        self.root.after(0, lambda: self.label_status.config(text="已取消"))
                        self.root.after(0, lambda: self.progress_var.set(0))
                        return

                    batch = min(self.BATCH_SIZE, total_digits - downloaded)
                    content = self._fetch_batch(start_pos + downloaded, batch)

                    if content is None:
                        self.root.after(0, lambda: self.label_status.config(text="已取消"))
                        self.root.after(0, lambda: self.progress_var.set(0))
                        return

                    f.write(content)
                    downloaded += batch

                    elapsed = time.perf_counter() - t0
                    speed = downloaded / elapsed if elapsed > 0 else 0

                    self.root.after(0, lambda d=downloaded, p=(downloaded/total_digits)*100, s=speed, e=elapsed: (
                        self.progress_var.set(p),
                        self.label_status.config(text=f"已下載: {d:,} / {total_digits:,}"),
                        self.label_speed.config(text=f"{s:,.0f} 位/秒 | {e:.1f} 秒")
                    ))

            elapsed = time.perf_counter() - t0
            self.root.after(0, lambda: self.label_status.config(text="下載完成！"))
            self.root.after(0, lambda: self.label_speed.config(text=f"總用時: {elapsed:.1f} 秒"))
            self.root.after(0, lambda: messagebox.showinfo("成功", f"API 取得完成！\n共 {total_digits:,} 位\n用時: {elapsed:.1f} 秒\n{save_path}"))
            
            with open(save_path, "r", encoding="utf-8") as f:
                self._pi_data = f.read().strip()
            self._pi_start_pos = start_pos
            self.root.after(0, lambda: self.label_file_info.config(text=f"自動載入範圍: {start_pos:,} ~ {start_pos + len(self._pi_data):,}"))

        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("失敗", f"API 錯誤（已下載 {downloaded:,} 位）:\n{e}"))
            self.root.after(0, lambda: self.label_status.config(text="發生錯誤"))
        finally:
            self.root.after(0, self._finish_download)

    def _finish_download(self):
        self._is_downloading = False
        self.btn_start.config(text="開始擷取/計算", state=tk.NORMAL)

    def _search_birthdays(self):
        if not self._pi_data:
            messagebox.showwarning("警告", "請先載入或下載圓周率！")
            return
            
        try:
            y_start = int(self.entry_year_start.get().strip())
            y_end = int(self.entry_year_end.get().strip())
        except ValueError:
            messagebox.showerror("錯誤", "年份必須為數字")
            return

        fmt = self.bday_format_var.get()

        self.label_search_status.config(text="正在搜尋所有合法生日...")
        self.btn_search_bday.config(state=tk.DISABLED)
        
        threading.Thread(target=self._bday_search_worker, args=(y_start, y_end, fmt), daemon=True).start()

    def _bday_search_worker(self, y_start, y_end, fmt):
        valid_dates = []
        try:
            d = datetime.date(y_start, 1, 1)
            end = datetime.date(y_end, 12, 31)
            while d <= end:
                if fmt == "YYYYMMDD":
                    s = d.strftime("%Y%m%d")
                elif fmt == "MMDDYYYY":
                    s = d.strftime("%m%d%Y")
                else:
                    s = d.strftime("%d%m%Y")
                valid_dates.append((s, d))
                d += datetime.timedelta(days=1)
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("錯誤", f"日期範圍錯誤: {e}"))
            self.root.after(0, lambda: self.btn_search_bday.config(state=tk.NORMAL))
            return

        valid_map = {item[0]: item[1] for item in valid_dates}
        valid_set = set(valid_map.keys())
        results = defaultdict(list)
        
        data = self._pi_data
        data_len = len(data)
        
        for i in range(data_len - 7):
            chunk = data[i:i+8]
            if chunk in valid_set:
                results[chunk].append(self._pi_start_pos + i)

        lines = [f"【合法生日搜尋結果】 (格式: {fmt})"]
        lines.append(f"搜尋範圍: {self._pi_start_pos:,} ~ {self._pi_start_pos + data_len:,}")
        lines.append("-" * 60)
        lines.append(f"{'日期':<14}{'出現次數':<10}{'起始位置'}")
        lines.append("-" * 60)

        total_found = 0
        sorted_keys = sorted(results.keys(), key=lambda k: valid_map[k])
        for date_str in sorted_keys:
            positions = results[date_str]
            count = len(positions)
            total_found += count
            
            pos_strs = [f"{p:,}" for p in positions[:5]]
            pos_text = ", ".join(pos_strs)
            if count > 5:
                pos_text += " ..."
                
            dt = valid_map[date_str]
            formatted_date = f"{dt.year:04d}/{dt.month:02d}/{dt.day:02d}"
            lines.append(f"{formatted_date:<16}{count:<14}{pos_text}")

        lines.append("-" * 60)
        lines.append(f"共找到 {len(results)} 種不同生日，總計出現 {total_found:,} 次")

        final_text = "\n".join(lines)
        self.root.after(0, lambda: self._show_text(final_text))
        self.root.after(0, lambda: self.label_search_status.config(text="搜尋完畢"))
        self.root.after(0, lambda: self.btn_search_bday.config(state=tk.NORMAL))

    def _search_custom(self):
        if not self._pi_data:
            messagebox.showwarning("警告", "請先載入或下載圓周率！")
            return
            
        query = self.entry_custom.get().strip()
        if not query.isdigit() or len(query) < 2:
            messagebox.showerror("錯誤", "搜尋字串必須是至少 2 位的數字！")
            return

        self.label_search_status.config(text=f"搜尋數字串 {query} ...")
        self.btn_search_custom.config(state=tk.DISABLED)
        
        threading.Thread(target=self._custom_search_worker, args=(query,), daemon=True).start()

    def _custom_search_worker(self, query):
        data = self._pi_data
        positions = []
        idx = 0
        
        while True:
            idx = data.find(query, idx)
            if idx == -1:
                break
            positions.append(self._pi_start_pos + idx)
            idx += 1 

        lines = [f"【自訂字串搜尋結果】"]
        lines.append(f"目標字串: {query}")
        lines.append(f"搜尋範圍: {self._pi_start_pos:,} ~ {self._pi_start_pos + len(data):,}")
        lines.append(f"出現次數: {len(positions):,} 次")
        lines.append("-" * 60)
        
        if positions:
            lines.append("出現位置:")
            chunk_size = 5
            limit = min(len(positions), self.MAX_DISPLAY_POSITIONS)
            for i in range(0, limit, chunk_size):
                chunk = positions[i:i+chunk_size]
                lines.append(", ".join(f"{p:,}" for p in chunk))
            
            if len(positions) > self.MAX_DISPLAY_POSITIONS:
                lines.append(f"... (僅顯示前 {self.MAX_DISPLAY_POSITIONS} 筆)")
        else:
            lines.append("此區段中未找到該數字串。")

        final_text = "\n".join(lines)
        self.root.after(0, lambda: self._show_text(final_text))
        self.root.after(0, lambda: self.label_search_status.config(text="搜尋完畢"))
        self.root.after(0, lambda: self.btn_search_custom.config(state=tk.NORMAL))

    def _calc_birthday_stats(self):
        if not self._pi_data:
            messagebox.showwarning("警告", "請先載入圓周率！")
            return
            
        try:
            year = int(self.entry_stats_year.get().strip())
        except:
            messagebox.showerror("錯誤", "年份必須為數字")
            return

        fmt = self.stats_format_var.get()
        self.label_stats_status.config(text="正在計算，請稍候...")
        self.btn_calc_stats.config(state=tk.DISABLED)
        
        threading.Thread(target=self._stats_worker, args=(year, fmt), daemon=True).start()

    def _stats_worker(self, year, fmt):
        try:
            d = datetime.date(year, 1, 1)
            end = datetime.date(year, 12, 31)
            valid_dates = []
            while d <= end:
                if fmt == "YYYYMMDD":
                    s = d.strftime("%Y%m%d")
                elif fmt == "MMDDYYYY":
                    s = d.strftime("%m%d%Y")
                else:
                    s = d.strftime("%d%m%Y")
                valid_dates.append(s)
                d += datetime.timedelta(days=1)
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("錯誤", str(e)))
            self.root.after(0, lambda: self.btn_calc_stats.config(state=tk.NORMAL))
            return

        found_counts = {date: 0 for date in valid_dates}
        data = self._pi_data
        data_len = len(data)
        
        for i in range(data_len - 7):
            chunk = data[i:i+8]
            if chunk in found_counts:
                found_counts[chunk] += 1

        grid_data = []
        for month in range(1, 13):
            month_days = []
            _, days_in_month = calendar.monthrange(year, month)
            for day in range(1, 32):
                if day > days_in_month:
                    month_days.append(None) 
                else:
                    if fmt == "YYYYMMDD":
                        date_str = f"{year:04d}{month:02d}{day:02d}"
                    elif fmt == "MMDDYYYY":
                        date_str = f"{month:02d}{day:02d}{year:04d}"
                    else:
                        date_str = f"{day:02d}{month:02d}{year:04d}"
                    month_days.append(found_counts[date_str])
            grid_data.append(month_days)

        total_days = len(valid_dates)
        found_days = sum(1 for v in found_counts.values() if v > 0)
        coverage = (found_days / total_days) * 100

        self._current_stats_data = {
            'year': year,
            'format': fmt,
            'grid': grid_data,
            'coverage': coverage,
            'found': found_days,
            'total': total_days
        }

        self.root.after(0, self._draw_grid_if_needed)
        self.root.after(0, lambda: self.label_stats_status.config(
            text=f"{year}年 生日覆蓋率: {coverage:.2f}% ({found_days}/{total_days})"
        ))
        self.root.after(0, lambda: self.btn_calc_stats.config(state=tk.NORMAL))

    def _draw_grid_if_needed(self):
        if not self._current_stats_data: return
        
        self.stats_canvas.delete("all")
        
        w = self.stats_canvas.winfo_width()
        h = self.stats_canvas.winfo_height()
        if w < 50 or h < 50: return

        grid = self._current_stats_data['grid']
        
        margin_x, margin_y = 40, 40
        cell_w = (w - margin_x*2) / 31
        cell_h = (h - margin_y*2) / 12

        for i in range(31):
            x = margin_x + i*cell_w + cell_w/2
            self.stats_canvas.create_text(x, margin_y - 10, text=str(i+1), font=("Arial", 8))

        for j in range(12):
            y = margin_y + j*cell_h + cell_h/2
            self.stats_canvas.create_text(margin_x - 15, y, text=f"{j+1}月", font=("Microsoft JhengHei UI", 9))

        for month_idx in range(12):
            for day_idx in range(31):
                count = grid[month_idx][day_idx]
                
                x1 = margin_x + day_idx * cell_w
                y1 = margin_y + month_idx * cell_h
                x2 = x1 + cell_w
                y2 = y1 + cell_h

                if count is None:
                    color = "#f0f0f0" 
                elif count == 0:
                    color = "#ffcccc" 
                elif count < 3:
                    color = "#cce5ff" 
                elif count < 10:
                    color = "#66b2ff" 
                else:
                    color = "#0066cc" 

                self.stats_canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline="white")
                if count is not None and count > 0:
                    tc = "white" if count >= 3 else "black"
                    self.stats_canvas.create_text(x1+cell_w/2, y1+cell_h/2, text=str(count), fill=tc, font=("Arial", 7))

    def _export_text_as_image(self):
        text = self.text_results.get("1.0", tk.END).strip()
        if not text:
            messagebox.showwarning("警告", "沒有結果可以匯出！")
            return
            
        save_path = filedialog.asksaveasfilename(
            title="匯出結果為圖片",
            defaultextension=".png",
            filetypes=[("PNG 圖片", "*.png")]
        )
        if not save_path:
            return

        try:
            lines = text.split('\n')
            font_size = 14
            line_height = 20
            padding = 20
            
            width = max(len(line) for line in lines) * 8 + padding * 2
            width = max(width, 400)
            height = len(lines) * line_height + padding * 2

            img = Image.new('RGB', (width, height), color=(255, 255, 255))
            draw = ImageDraw.Draw(img)

            try:
                font = ImageFont.truetype("msjh.ttc", font_size)
            except:
                font = ImageFont.load_default()

            y_text = padding
            for line in lines:
                draw.text((padding, y_text), line, font=font, fill=(0, 0, 0))
                y_text += line_height

            img.save(save_path)
            messagebox.showinfo("成功", f"圖片已儲存至:\n{save_path}")
        except Exception as e:
            messagebox.showerror("匯出失敗", str(e))

    def _export_stats_as_image(self):
        if not self._current_stats_data:
            messagebox.showwarning("警告", "請先計算統計圖表！")
            return
            
        save_path = filedialog.asksaveasfilename(
            title="匯出圖表為圖片",
            defaultextension=".png",
            filetypes=[("PNG 圖片", "*.png")]
        )
        if not save_path:
            return

        try:
            self.root.update()
            
            w = self.stats_canvas.winfo_width()
            h = self.stats_canvas.winfo_height()
            
            import io
            ps = self.stats_canvas.postscript(colormode='color')
            img = Image.open(io.BytesIO(ps.encode('utf-8')))
            
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, (0, 0), img.convert('RGBA'))
            
            bg.save(save_path, 'PNG')
            messagebox.showinfo("成功", f"圖表已儲存至:\n{save_path}")
        except Exception as e:
            messagebox.showerror("匯出失敗", f"匯出圖表時發生錯誤:\n{e}\n\n可能缺少 Ghostscript，建議使用截圖工具。")


if __name__ == "__main__":
    root = tk.Tk()
    app = PiExtractorApp(root)
    root.mainloop()
