"""
MarkItDown Studio - dark-mode window for converting files to Obsidian Markdown.

Features
  * Open any PDF or document from anywhere on the computer:
      - Browse...        pick a file with the normal Windows dialog
      - Find PDFs        scan your user folder for PDF files
      - the markitdown folder is listed by default
  * Shrink PDFs toward a target size (default 100 MB). Text is never changed.
  * Convert PDFs to Markdown:
      - tables with grid lines become Markdown tables,
      - text stays in top-to-bottom order, page numbers are removed,
      - images go to an "images" folder, numbered in order of appearance,
        and are embedded once with ![[images/img_001.png]].
  * Convert other files (Word, Excel, PowerPoint, HTML, ...) with MarkItDown.
  * Checks for missing libraries and offers to install them.

Output (saved next to the original file, e.g. C:\\Users\\me\\Desktop\\report.pdf):
    report\\report.md
    report\\images\\img_001.png ...
"""

import math
import os
import random
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from studio_core import *  # shared conversion engine

# Dark palette
BG = "#0b0b12"
PANEL = "#171724"
TEXT = "#e9e9f2"
MUTED = "#8a8aa3"
PINK = "#ff4fd8"
GREEN = "#39ff14"
ORANGE = "#ff9f1c"
CYAN = "#22d3ee"
NEON = [PINK, GREEN, ORANGE, CYAN, "#ffe600", "#b84dff"]

# Exact versions that were tested. Pinning stops the installer from pulling
# a newer (or tampered) release automatically. Update deliberately.
# =====================================================================
# Window
# =====================================================================

class StudioApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("MarkItDown Studio")
        self.geometry("600x760")
        self.resizable(False, False)
        self.configure(bg=BG)

        self.busy = False
        self.finished = False
        self.error = None
        self.real_percent = None
        self.shown_percent = 0
        self.report = ""
        self.out_dir = None
        self.result_path = None
        self.particles = []
        self.paths = []           # full paths shown in the list, same order
        self.scan_done = False
        self.scan_results = []

        self.build_style()
        self.build_ui()
        self.show_folder_files()
        self.animate_header()
        self.after(400, self.check_libraries)

    # ----- theme ------------------------------------------------------

    def build_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Neon.Horizontal.TProgressbar", troughcolor=PANEL,
                        background=PINK, bordercolor=PANEL,
                        lightcolor=PINK, darkcolor=PINK)

    # ----- layout -----------------------------------------------------

    def build_ui(self):
        self.canvas = tk.Canvas(self, width=600, height=120, bg=BG,
                                highlightthickness=0)
        self.canvas.pack()
        tk.Label(self, text="MarkItDown Studio", bg=BG, fg=PINK,
                 font=("Segoe UI", 18, "bold")).pack(pady=(0, 2))
        tk.Label(self, text="Results are saved next to each original file",
                 bg=BG, fg=MUTED).pack()

        row = tk.Frame(self, bg=BG)
        row.pack(fill="x", padx=16, pady=10)
        self.entry = tk.Entry(row, font=("Segoe UI", 11), bg=PANEL, fg=TEXT,
                              insertbackground=GREEN, relief="flat")
        self.entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.entry.bind("<Return>", lambda event: self.start())
        self.entry.focus_set()
        self.convert_btn = tk.Button(row, text="Convert", width=10, bg=PINK,
                                     fg=BG, activebackground=GREEN,
                                     relief="flat", font=("Segoe UI", 10, "bold"),
                                     command=self.start)
        self.convert_btn.pack(side="left", padx=(8, 0))

        source_row = tk.Frame(self, bg=BG)
        source_row.pack(fill="x", padx=16)
        tk.Button(source_row, text="Browse...", bg=PANEL, fg=CYAN,
                  activebackground=PINK, relief="flat",
                  command=self.browse).pack(side="left", padx=(0, 6))
        self.scan_btn = tk.Button(source_row, text="Find PDFs on this PC",
                                  bg=PANEL, fg=CYAN, activebackground=PINK,
                                  relief="flat", command=self.start_scan)
        self.scan_btn.pack(side="left", padx=6)
        tk.Button(source_row, text="Show markitdown folder", bg=PANEL, fg=GREEN,
                  activebackground=PINK, relief="flat",
                  command=self.show_folder_files).pack(side="left", padx=6)

        options = tk.LabelFrame(self, text=" PDF compression ", bg=BG, fg=ORANGE,
                                bd=1, relief="solid")
        options.pack(fill="x", padx=16, pady=(10, 0))
        self.mode = tk.StringVar(value="none")
        self.mode_buttons = []
        for text, value in [("None", "none"), ("Lossless", "lossless"),
                            ("Shrink to target", "target")]:
            button = tk.Radiobutton(options, text=text, value=value,
                                    variable=self.mode, bg=BG, fg=TEXT,
                                    selectcolor=PANEL, activebackground=BG,
                                    activeforeground=GREEN)
            button.pack(side="left", padx=8, pady=4)
            self.mode_buttons.append(button)
        tk.Label(options, text="Target MB:", bg=BG, fg=MUTED).pack(side="left", padx=(12, 2))
        self.target = tk.Entry(options, width=6, bg=PANEL, fg=TEXT,
                               insertbackground=GREEN, relief="flat")
        self.target.insert(0, "100")
        self.target.pack(side="left", pady=4)

        self.list_label = tk.Label(self, text="", bg=BG, fg=MUTED, anchor="w")
        self.list_label.pack(fill="x", padx=16, pady=(10, 0))

        list_frame = tk.Frame(self, bg=BG)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(4, 0))
        scrollbar = tk.Scrollbar(list_frame, bg=PANEL, troughcolor=BG)
        scrollbar.pack(side="right", fill="y")
        self.listbox = tk.Listbox(list_frame, font=("Segoe UI", 10), bg=PANEL,
                                  fg=TEXT, selectbackground=PINK,
                                  selectforeground=BG, relief="flat",
                                  highlightthickness=0, height=10,
                                  yscrollcommand=scrollbar.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.listbox.yview)
        self.listbox.bind("<<ListboxSelect>>", self.pick_from_list)

        buttons = tk.Frame(self, bg=BG)
        buttons.pack(pady=8)
        self.open_btn = tk.Button(buttons, text="Open result folder", bg=PANEL,
                                  fg=GREEN, activebackground=PINK, relief="flat",
                                  state="disabled", command=self.open_result)
        self.open_btn.pack(side="left", padx=4)

        self.progress = ttk.Progressbar(self, maximum=100,
                                        style="Neon.Horizontal.TProgressbar")
        self.progress.pack(fill="x", padx=16)
        self.percent_label = tk.Label(self, text="0%", bg=BG, fg=TEXT)
        self.percent_label.pack(pady=(4, 0))
        self.status = tk.Label(self, text="Ready", bg=BG, fg=CYAN,
                               font=("Segoe UI", 10), wraplength=560,
                               justify="center")
        self.status.pack(pady=6)

    # ----- header animation ---------------------------------------------

    def burst(self):
        cx, cy = 300, 60
        for _ in range(40):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(0.5, 3.0)
            self.particles.append({
                "x": cx, "y": cy,
                "vx": math.cos(angle) * speed, "vy": math.sin(angle) * speed,
                "life": random.randint(40, 90), "size": random.uniform(1, 3),
                "color": random.choice(NEON),
            })

    def animate_header(self):
        if random.random() < 0.06:
            self.burst()
        self.canvas.delete("all")
        alive = []
        for p in self.particles:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vy"] += 0.02
            p["life"] -= 1
            if p["life"] > 0:
                alive.append(p)
                r = p["size"]
                self.canvas.create_oval(p["x"] - r, p["y"] - r, p["x"] + r,
                                        p["y"] + r, fill=p["color"], outline="")
        self.particles = alive
        self.after(40, self.animate_header)

    # ----- libraries ----------------------------------------------------

    def check_libraries(self):
        missing = missing_packages()
        if not missing:
            return
        if messagebox.askyesno(
                "Libraries needed",
                "Some libraries are missing:\n  " + "\n  ".join(missing) +
                "\n\nInstall them now? This needs internet and can take a few minutes."):
            self.set_busy(True)
            self.status.config(text="Installing libraries...")
            self.install_done = False
            threading.Thread(target=self.install_worker, args=(missing,),
                             daemon=True).start()
            self.after(300, self.watch_install)
        else:
            self.status.config(text="Some libraries are missing; conversion may fail.")

    def install_worker(self, missing):
        self.install_ok, self.install_log = install_packages(missing)
        self.install_done = True

    def watch_install(self):
        if not self.install_done:
            self.after(300, self.watch_install)
            return
        self.set_busy(False)
        if self.install_ok:
            self.status.config(text="Libraries installed. Ready.")
            messagebox.showinfo("Done", "Libraries installed.")
        else:
            messagebox.showerror("Install failed", self.install_log)
            self.status.config(text="Install failed. See the message.")

    # ----- choosing files -----------------------------------------------

    def browse(self):
        path = filedialog.askopenfilename(
            title="Choose a file to convert",
            initialdir=str(HOME), filetypes=DOCUMENT_TYPES)
        if path:
            self.entry.delete(0, tk.END)
            self.entry.insert(0, path)
            self.status.config(text=f"Selected: {Path(path).name}")

    def show_folder_files(self):
        self.paths = []
        self.listbox.delete(0, tk.END)
        if not FOLDER.is_dir():
            self.list_label.config(text=f"Folder not found: {FOLDER}")
            self.status.config(text="Create the markitdown folder or use Browse...")
            return
        files = sorted((p for p in FOLDER.iterdir() if p.is_file()), key=lambda p: p.name.lower())
        for path in files:
            self.paths.append(path)
            self.listbox.insert(tk.END, path.name)
        self.list_label.config(text=f"Files in the markitdown folder ({len(files)}), click one to pick it:")
        self.status.config(text="Ready")

    def start_scan(self):
        if self.busy:
            return
        self.scan_btn.config(state="disabled")
        self.status.config(text="Searching your computer for PDF files...")
        self.scan_done = False
        threading.Thread(target=self.scan_worker, daemon=True).start()
        self.after(200, self.watch_scan)

    def scan_worker(self):
        self.scan_results = scan_documents(scan_roots())
        self.scan_done = True

    def watch_scan(self):
        if not self.scan_done:
            self.after(200, self.watch_scan)
            return
        self.scan_btn.config(state="normal")
        self.paths = list(self.scan_results)
        self.listbox.delete(0, tk.END)
        for path in self.paths:
            self.listbox.insert(tk.END, str(path))
        self.list_label.config(text=f"PDF files found on this computer ({len(self.paths)}), click one to pick it:")
        self.status.config(text=f"Found {len(self.paths)} PDF file(s). Limit: {SCAN_LIMIT}.")

    def pick_from_list(self, event):
        selection = self.listbox.curselection()
        if selection and not self.busy and selection[0] < len(self.paths):
            path = self.paths[selection[0]]
            self.entry.delete(0, tk.END)
            self.entry.insert(0, str(path))

    # ----- conversion ---------------------------------------------------

    def start(self):
        if self.busy:
            return
        if missing_packages():
            self.check_libraries()
            return
        src = resolve_source(self.entry.get())
        if src is None:
            if not self.entry.get().strip():
                return
            self.status.config(text="LOL! no couscous here")
            messagebox.showwarning("Not found", "LOL! no couscous here")
            return

        is_pdf = src.suffix.lower() == ".pdf"
        mode = self.mode.get()
        if mode != "none" and not is_pdf:
            messagebox.showinfo("Compression",
                                "Compression only works on PDF files.\n"
                                "The file will be converted without compression.")
            mode = "none"

        try:
            target_mb = float(self.target.get())
        except ValueError:
            target_mb = 100.0

        # Results go next to the original file, never overwriting anything.
        self.out_dir = unique_path(src.parent / src.stem) if is_pdf else src.parent
        compressed = unique_path(src.parent / f"{src.stem}_compressed.pdf")
        self.set_busy(True)
        self.finished = False
        self.error = None
        self.real_percent = None
        self.report = ""
        self.shown_percent = 0
        self.progress["value"] = 0
        self.percent_label.config(text="0%")
        self.open_btn.config(state="disabled")
        self.status.config(text=f"Working on {src.name}...")

        threading.Thread(target=self.work,
                         args=(src, mode, target_mb, is_pdf, compressed),
                         daemon=True).start()
        self.tick()

    def work(self, src, mode, target_mb, is_pdf, compressed):
        """Background thread. Never touches widgets."""
        try:
            source = src
            if mode != "none":
                reached = compress_pdf(src, compressed, mode, target_mb,
                                       progress=self.set_real_progress)
                note = "" if reached or mode == "lossless" else " (target not reached)"
                self.report = (f"Compressed {size_text(src)} -> "
                               f"{size_text(compressed)}{note}. ")
                source = compressed
                self.set_real_progress(0)

            self.out_dir.mkdir(parents=True, exist_ok=True)
            if is_pdf:
                md_path, count = convert_pdf(source, self.out_dir, src.stem,
                                             progress=self.set_real_progress)
                self.report += f"{count} image(s) saved. "
            else:
                md_path, _ = convert_other(source, self.out_dir, src.stem,
                                           progress=self.set_real_progress)
            self.result_path = md_path
        except Exception as error:
            self.error = error
        finally:
            self.finished = True

    def set_real_progress(self, percent):
        self.real_percent = percent

    def tick(self):
        if self.real_percent is not None:
            target = 100 if self.finished else self.real_percent
        elif self.finished:
            target = 100
        else:
            target = min(self.shown_percent + 1, 95)
        self.shown_percent = max(self.shown_percent, min(target, 100))
        self.progress["value"] = self.shown_percent
        self.percent_label.config(text=f"{self.shown_percent}%")

        if self.finished and self.shown_percent >= 100:
            self.on_done()
        else:
            self.after(50, self.tick)

    def on_done(self):
        self.set_busy(False)
        if self.error:
            self.progress["value"] = 0
            self.percent_label.config(text="0%")
            self.status.config(text="Conversion failed")
            messagebox.showerror("Error", f"Conversion failed:\n{self.error}")
            return
        self.status.config(text=f"{self.report}Saved: {self.result_path.name}")
        self.open_btn.config(state="normal")
        messagebox.showinfo("Done!", "It's done!!")
        self.show_folder_files()

    def open_result(self):
        if self.out_dir and self.out_dir.exists():
            os.startfile(str(self.out_dir))

    def set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        self.convert_btn.config(state=state)
        self.entry.config(state=state)
        self.target.config(state=state)
        for button in self.mode_buttons:
            button.config(state=state)


if __name__ == "__main__":
    StudioApp().mainloop()
