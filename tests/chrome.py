"""Print HTML to PDF with Chrome, using a throwaway profile."""
import os, pathlib, shutil, subprocess, tempfile

CHROME = os.environ.get("CHROME") or next(filter(None, map(shutil.which, ("chrome", "google-chrome", "chromium", "msedge"))), None) \
    or r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def print_pdf(html, out):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        src = pathlib.Path(t, "in.html")
        src.write_text(html, encoding="utf8")
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={t}/profile",
                        f"--print-to-pdf={pathlib.Path(out).resolve()}", src.as_uri()], check=True, capture_output=True, timeout=55)
