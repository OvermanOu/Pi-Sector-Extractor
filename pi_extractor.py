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
        self.root.title("Pi Sector Extractor v1.1")
        self.root.geometry("540x340")
        self.root.resizable(False, False)

        self._cancel_event = threading.Event()
        self._is_downloading = False

        self._build_ui()

    def _build_ui(self):
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main_frame, text="圓周率起始位置（小數點後第幾位）:") \
            .grid(row=0, column=0, sticky=tk.W, pady=6)
        self.entry_start = ttk.Entry(main_frame, width=28)
        self.entry_start.insert(0, "0")
        self.entry_start.grid(row=0, column=1, pady=6, padx=8)

        ttk.Label(main_frame, text="擷取總位數（建議不超過 100 萬）:") \
            .grid(row=1, column=0, sticky=tk.W, pady=6)
        self.entry_digits = ttk.Entry(main_frame, width=28)
        self.entry_digits.insert(0, "100000")
        self.entry_digits.grid(row=1, column=1, pady=6, padx=8)

        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(20, 10))

        self.label_status = ttk.Label(main_frame, text="準備就緒", font=("Microsoft JhengHei UI", 9, "italic"))
        self.label_status.grid(row=3, column=0, columnspan=2, pady=4)

        self.label_speed = ttk.Label(main_frame, text="", font=("Microsoft JhengHei UI", 8))
        self.label_speed.grid(row=4, column=0, columnspan=2, pady=2)

        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=5, column=0, columnspan=2, pady=(15, 0), sticky="ew")
        btn_frame.columnconfigure(0, weight=1)
        self.btn_start = ttk.Button(btn_frame, text="開始擷取", command=self._on_start_or_cancel)
        self.btn_start.grid(row=0, column=0, sticky="ew", ipady=4)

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

        save_path = filedialog.asksaveasfilename(
            title="儲存圓周率檔案", defaultextension=".txt",
            filetypes=[("文字檔", "*.txt"), ("所有檔案", "*.*")]
        )
        if not save_path:
            return

        self._is_downloading = True
        self._cancel_event.clear()
        self.btn_start.config(text="取消")
        self.progress_var.set(0)
        self.label_speed.config(text="")

        threading.Thread(target=self._download_worker, args=(start_pos, total_digits, save_path), daemon=True).start()

    def _fetch_batch(self, start, count):
        url = f"{self.API_URL}?start={start}&numberOfDigits={count}"
        last_err = None
        for attempt in range(self.MAX_RETRIES):
            if self._cancel_event.is_set():
                return None
            try:
                with urllib.request.urlopen(urllib.request.Request(url), timeout=self.REQUEST_TIMEOUT) as resp:
                    return json.loads(resp.read())["content"]
            except Exception as e:
                last_err = e
                if attempt < self.MAX_RETRIES - 1:
                    delay = self.RETRY_DELAYS[attempt]
                    self.root.after(0, lambda: self.label_status.config(text=f"重試… ({attempt+1}/{self.MAX_RETRIES})"))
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
            self.root.after(0, lambda: messagebox.showinfo("成功", f"取得完成！\n共 {total_digits:,} 位\n用時: {elapsed:.1f} 秒\n{save_path}"))

        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("失敗", f"錯誤（已下載 {downloaded:,} 位）:\n{e}"))
            self.root.after(0, lambda: self.label_status.config(text="發生錯誤"))
        finally:
            self.root.after(0, self._finish_download)

    def _finish_download(self):
        self._is_downloading = False
        self.btn_start.config(text="開始擷取", state=tk.NORMAL)


if __name__ == "__main__":
    root = tk.Tk()
    app = PiExtractorApp(root)
    root.mainloop()