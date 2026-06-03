import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import urllib.request
import json
import threading
import os
import time

class PiExtractorApp:
    API_URL = "https://api.pi.delivery/v1/pi"
    BATCH_SIZE = 1000
    MAX_RETRIES = 3
    REQUEST_TIMEOUT = 30
    RETRY_DELAYS = [1, 2, 4]

    def __init__(self, root):
        self.root = root
        self.root.title("Pi Sector Extractor v1.2")
        self.root.resizable(True, True)

        self._cancel_event = threading.Event()
        self._is_downloading = False

        self._pi_data = ""
        self._pi_start_pos = 0

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self._build_download_tab()
        self._build_search_tab()

        self.root.geometry("680x520")

    def _build_download_tab(self):
        tab = ttk.Frame(self.notebook, padding="20")
        self.notebook.add(tab, text="  下載圓周率  ")

        ttk.Label(tab, text="起始位置（小數點後第 N 位）:") \
            .grid(row=0, column=0, sticky=tk.W, pady=6)
        self.entry_start = ttk.Entry(tab, width=28)
        self.entry_start.insert(0, "0")
        self.entry_start.grid(row=0, column=1, pady=6, padx=8)

        ttk.Label(tab, text="擷取總位數（API建議 < 100萬）:") \
            .grid(row=1, column=0, sticky=tk.W, pady=6)
        self.entry_digits = ttk.Entry(tab, width=28)
        self.entry_digits.insert(0, "100000")
        self.entry_digits.grid(row=1, column=1, pady=6, padx=8)

        self.progress_var = tk.DoubleVar()
        ttk.Progressbar(tab, variable=self.progress_var, maximum=100).grid(row=2, column=0, columnspan=2, sticky="ew", pady=(20, 10))

        self.label_status = ttk.Label(tab, text="準備就緒", font=("Microsoft JhengHei UI", 9, "italic"))
        self.label_status.grid(row=3, column=0, columnspan=2, pady=4)

        self.label_speed = ttk.Label(tab, text="", font=("Microsoft JhengHei UI", 8))
        self.label_speed.grid(row=4, column=0, columnspan=2, pady=2)

        self.btn_start = ttk.Button(tab, text="開始擷取", command=self._on_start_or_cancel)
        self.btn_start.grid(row=5, column=0, columnspan=2, pady=(15, 0), sticky="ew", ipady=4)

    def _build_search_tab(self):
        tab = ttk.Frame(self.notebook, padding="16")
        self.notebook.add(tab, text="  搜尋分析  ")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(4, weight=1)

        load_frame = ttk.LabelFrame(tab, text="載入圓周率檔案", padding="10")
        load_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.btn_load = ttk.Button(load_frame, text="載入檔案", command=self._load_pi_file)
        self.btn_load.pack(side=tk.LEFT, padx=(0, 8))
        self.label_file_info = ttk.Label(load_frame, text="尚未載入檔案", font=("Microsoft JhengHei UI", 9))
        self.label_file_info.pack(side=tk.LEFT)

        bday_frame = ttk.LabelFrame(tab, text="搜尋合法生日（YYYYMMDD）", padding="10")
        bday_frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(bday_frame, text="年份範圍:").grid(row=0, column=0, padx=4)
        self.entry_year_start = ttk.Entry(bday_frame, width=6)
        self.entry_year_start.insert(0, "1900")
        self.entry_year_start.grid(row=0, column=1)
        ttk.Label(bday_frame, text="~").grid(row=0, column=2, padx=2)
        self.entry_year_end = ttk.Entry(bday_frame, width=6)
        self.entry_year_end.insert(0, "2026")
        self.entry_year_end.grid(row=0, column=3)
        self.btn_search_bday = ttk.Button(bday_frame, text="搜尋生日", command=self._search_birthdays)
        self.btn_search_bday.grid(row=0, column=4, padx=16)

        custom_frame = ttk.LabelFrame(tab, text="搜尋自訂數字串", padding="10")
        custom_frame.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(custom_frame, text="數字串 (至少4位):").grid(row=0, column=0, padx=4)
        self.entry_custom = ttk.Entry(custom_frame, width=20)
        self.entry_custom.grid(row=0, column=1)
        self.btn_search_custom = ttk.Button(custom_frame, text="搜尋", command=self._search_custom)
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

    def _show_text(self, text):
        self.text_results.config(state=tk.NORMAL)
        self.text_results.delete("1.0", tk.END)
        self.text_results.insert("1.0", text)
        self.text_results.config(state=tk.DISABLED)

    def _load_pi_file(self):
        filepath = filedialog.askopenfilename(title="選擇檔案", filetypes=[("文字檔", "*.txt"), ("所有", "*.*")])
        if not filepath: return
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                raw = f.read().strip()
            if raw.startswith("3."): raw = raw[2:]
            self._pi_data = "".join(c for c in raw if c.isdigit())
            
            basename = os.path.basename(filepath)
            if basename.startswith("pi_range_"):
                try:
                    self._pi_start_pos = int(basename.replace("pi_range_", "").replace(".txt", "").split("-")[0])
                except:
                    self._pi_start_pos = 0
            else:
                self._pi_start_pos = 0

            self.label_file_info.config(text=f"已載入: {basename} | {self._pi_start_pos:,} ~ {self._pi_start_pos + len(self._pi_data):,}")
        except Exception as e:
            messagebox.showerror("錯誤", str(e))

    def _on_start_or_cancel(self):
        if self._is_downloading:
            self._cancel_event.set()
            return
        self._start_download()

    def _start_download(self):
        try:
            sp = int(self.entry_start.get())
            td = int(self.entry_digits.get())
        except:
            messagebox.showerror("錯誤", "必須為整數"); return
            
        save_path = filedialog.asksaveasfilename(
            initialfile=f"pi_range_{sp}-{sp+td}.txt",
            defaultextension=".txt", filetypes=[("TXT", "*.txt")]
        )
        if not save_path: return

        self._is_downloading = True
        self._cancel_event.clear()
        self.btn_start.config(text="取消")
        threading.Thread(target=self._download_worker, args=(sp, td, save_path), daemon=True).start()

    def _download_worker(self, sp, td, save_path):
        try:
            downloaded = 0
            with open(save_path, "w", encoding="utf-8") as f:
                while downloaded < td:
                    if self._cancel_event.is_set(): return
                    batch = min(self.BATCH_SIZE, td - downloaded)
                    content = json.loads(urllib.request.urlopen(f"{self.API_URL}?start={sp+downloaded}&numberOfDigits={batch}").read())["content"]
                    f.write(content)
                    downloaded += batch
                    self.root.after(0, lambda p=(downloaded/td)*100: self.progress_var.set(p))
            
            self._pi_data = open(save_path, "r", encoding="utf-8").read()
            self._pi_start_pos = sp
            self.root.after(0, lambda: messagebox.showinfo("完成", f"下載 {td} 位完成"))
            self.root.after(0, lambda: self.label_file_info.config(text=f"自動載入範圍: {sp} ~ {sp+td}"))
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("錯誤", str(e)))
        finally:
            self.root.after(0, lambda: self.btn_start.config(text="開始擷取"))
            self._is_downloading = False

    def _search_birthdays(self):
        if not self._pi_data: return
        try:
            yl, yh = int(self.entry_year_start.get()), int(self.entry_year_end.get())
        except: return
        self.label_search_status.config(text="搜尋中...")
        threading.Thread(target=self._bday_worker, args=(yl, yh), daemon=True).start()

    def _bday_worker(self, yl, yh):
        import datetime, calendar
        valid_dates = []
        d = datetime.date(yl, 1, 1)
        end = datetime.date(yh, 12, 31)
        while d <= end:
            valid_dates.append(d.strftime("%Y%m%d"))
            d += datetime.timedelta(days=1)
        valid_set = set(valid_dates)
        
        results = {}
        data = self._pi_data
        for i in range(len(data)-7):
            chunk = data[i:i+8]
            if chunk in valid_set:
                if chunk not in results: results[chunk] = []
                results[chunk].append(self._pi_start_pos + i)
                
        lines = [f"搜尋範圍: {self._pi_start_pos} ~ {self._pi_start_pos + len(data)}", "", "日期\t次數\t位置"]
        for k in sorted(results.keys()):
            pos = [str(x) for x in results[k][:10]]
            pos_str = ", ".join(pos) + ("..." if len(results[k])>10 else "")
            lines.append(f"{k[:4]}/{k[4:6]}/{k[6:]}\t{len(results[k])}\t{pos_str}")
        self.root.after(0, lambda: self._show_text("\n".join(lines)))
        self.root.after(0, lambda: self.label_search_status.config(text="完成"))

    def _search_custom(self):
        if not self._pi_data: return
        query = self.entry_custom.get().strip()
        if len(query) < 4:
            messagebox.showerror("錯誤", "至少4位")
            return
        self.label_search_status.config(text="搜尋中...")
        threading.Thread(target=self._custom_worker, args=(query,), daemon=True).start()
        
    def _custom_worker(self, query):
        data = self._pi_data
        pos = []
        idx = 0
        while True:
            idx = data.find(query, idx)
            if idx == -1: break
            pos.append(self._pi_start_pos + idx)
            idx += 1
            
        lines = [f"目標: {query}", f"次數: {len(pos)}", "", "位置:"]
        for i in range(0, min(len(pos), 1000), 5):
            lines.append(", ".join(str(x) for x in pos[i:i+5]))
        self.root.after(0, lambda: self._show_text("\n".join(lines)))
        self.root.after(0, lambda: self.label_search_status.config(text="完成"))


if __name__ == "__main__":
    root = tk.Tk()
    app = PiExtractorApp(root)
    root.mainloop()
