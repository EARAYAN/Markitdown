# MarkItDown Studio
<img width="1000" height="500
  " alt="logo" src="https://github.com/user-attachments/assets/b6fdf1ad-febf-4edf-8091-841adda51bbc" />

A dark-mode Windows app that converts documents to Markdown for Obsidian.
It can also shrink large PDFs and pull out their images.

## What it does

- **Opens files from anywhere on your computer**
  - **Browse...** lets you pick any file with the Windows file dialog.
  - **Find PDFs on this PC** searches your user folder for PDF files.
  - **Show markitdown folder** lists the files in your working folder.
- **Shrinks PDFs** (optional)
  - **Lossless** repacks the file. Nothing is removed, but the saving is small.
  - **Shrink to target** lowers image resolution in steps until the file is under the target size (100 MB by default). Text is never changed.
- **Converts PDFs to Markdown**
  - Tables with grid lines become Markdown tables.
  - Text stays in top-to-bottom order, and page numbers are removed.
  - Images are saved in an `images` folder, numbered in the order they appear, and each one is embedded once with `![[images/img_001.png]]`.
- **Converts other files** (Word, Excel, PowerPoint, HTML, CSV, and more) using MarkItDown.

## Setup

1. Install **Python 3.10 or newer** from python.org.
   During installation, tick **"Add Python to PATH"**.
2. Keep all the project files in one folder.
3. Double-click **`MarkItDown Studio.bat`**.
4. If the app says libraries are missing, click **Yes**. It installs them automatically.
   This needs an internet connection and takes a few minutes the first time.

## Output

Results are saved **next to the original file**, in a folder with the same name.
For example, if your PDF is at `C:\Users\User\Desktop\report.pdf`, the app creates:

```
C:\Users\User\Desktop\
    report.pdf               (original, unchanged)
    report\
        report.md
        images\
            img_001.png
            img_002.png
            ...
```

Compressed PDFs are saved next to the original as `report_compressed.pdf`.
Existing files are never overwritten: a new result gets a number, such as `report (2)`.

## Using the app

1. Choose a file in one of three ways:
   - type or paste its full path into the box,
   - click **Browse...**,
   - click a file in the list (after **Find PDFs on this PC**, or from the folder list).
2. Pick a compression option (optional). For **Shrink to target**, set the target size in MB.
3. Press **Convert** or Enter.
4. When it finishes, click **Open result folder**.

## Command line (for developers and AI agents)

The same engine runs without a window, with three commands:

| Command | What it does |
|---|---|
| `Markdown "path"` | Converts a file to Markdown (PDFs also get their images) |
| `Shrink "path"` | Shrinks a PDF toward 100 MB (`--target 50` for another size, `--lossless` to repack only) |
| `Find pdf` | Lists all PDFs on the computer: Name, Date of last modification, Path (`--csv` for CSV) |

Results are saved next to the original file, and existing files are never overwritten.

**Windows (PowerShell)**

```powershell
.\markitdown.ps1 Markdown "C:\Users\me\Desktop\report.pdf"
.\markitdown.ps1 Shrink "C:\Users\me\Desktop\report.pdf" -Target 50
.\markitdown.ps1 Shrink "C:\Users\me\Desktop\report.pdf" -Lossless
.\markitdown.ps1 Find pdf
.\markitdown.ps1 Find pdf -Csv
```

To type `markitdown` from anywhere, add this line to your PowerShell profile (`notepad $PROFILE`):

```powershell
function markitdown { & "C:\Users\me\Desktop\MarkItDown_Studio\markitdown.ps1" @args }
```

If PowerShell blocks the script, run this once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

**macOS and Linux**

```bash
chmod +x markitdown.sh
./markitdown.sh markdown "/Users/me/Desktop/report.pdf"
./markitdown.sh shrink "/Users/me/Desktop/report.pdf" --target 50
./markitdown.sh shrink "/Users/me/Desktop/report.pdf" --lossless
./markitdown.sh find pdf
./markitdown.sh find pdf --csv
```

To use `markitdown` from anywhere, add this to `~/.zshrc` or `~/.bashrc`:

```bash
alias markitdown='/path/to/MarkItDown_Studio/markitdown.sh'
```

**Requirements:** Python 3.10 or newer. The first run offers to install the libraries.

**Direct Python:** `python markitdown_cli.py find pdf` works on every system.

## Safety

- **Pinned libraries:** the installer installs only these tested versions:
  `markitdown[all]==0.1.7`, `pdfplumber==0.11.10`, `pymupdf==2.2`.
  To upgrade, change the versions in the `REQUIRED` section of the script and test again.
- **No overwriting:** if a result already exists, the new one gets a number, such as
  `report (2)`. Earlier work is never replaced.
- **Escaped PDF text:** text from PDFs is escaped, so a `<script>` or `<b>` tag in a document
  appears as plain text in your notes. Only the PDF conversion is escaped. Other file types
  (Word, HTML, and so on) keep MarkItDown's formatting, which can include HTML.
- **Only convert files you trust.** PDF readers can have security bugs, so avoid opening
  PDFs from unknown senders.

## Notes and limits

- **Scanned PDFs:** pages that are only pictures have no text to read. Their images are still saved.
- **Multi-column layouts:** these are not handled specially, so the reading order may be off.
- **Shrinking:** the lowest setting reduces scanned images to about 60 dpi. Text stays sharp, but image detail drops.
- **Large files:** shrinking a 1 GB PDF takes much longer than a small one, and the target may not be reached. The app reports this.
- **Search:** the search skips hidden folders, AppData, and common system folders. It stops after 5,000 PDFs.
- **Antivirus or SmartScreen:** the app is a script, so it should not trigger warnings. If your antivirus blocks the `.bat` file, allow it.

## Troubleshooting

- **The window does not open:** run the app from a command prompt with `python "MarkItDown Studio.py"` to see the error.
- **"LOL! no couscous here":** the name you typed is not in the markitdown folder and is not a full path. Use **Browse...** or check the spelling.
- **Libraries fail to install:** check your internet connection, then run `python -m pip install "markitdown[all]" pdfplumber pymupdf` in a command prompt.
- **Conversion failed on a large PDF:** try **Shrink to target** first, then convert the `_compressed.pdf` file.

## Files

| File | Purpose |
|---|---|
| `MarkItDown Studio.bat` | Double-click to start the window app |
| `MarkItDown Studio.py` | The window app |
| `markitdown_cli.py` | The command line (Markdown, Shrink, Find) |
| `markitdown.ps1` | PowerShell wrapper for the command line |
| `markitdown.sh` | macOS and Linux wrapper for the command line |
| `studio_core.py` | The shared conversion engine used by both |
| `README.md` | This file |
