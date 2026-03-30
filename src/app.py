import difflib
import json
import os
import shutil
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_NAME = "SnapNote Code Utility"
CONFIG_NAME = "config.json"
DEFAULT_EXTENSIONS = [
    ".py", ".cpp", ".c", ".h", ".hpp", ".cs", ".java", ".js", ".ts",
    ".jsx", ".tsx", ".json", ".yaml", ".yml", ".xml", ".txt", ".md"
]
POLL_INTERVAL_SEC = 2.0

try:
    from PIL import ImageGrab  # type: ignore
    PIL_AVAILABLE = True
except Exception:
    PIL_AVAILABLE = False


@dataclass
class FileState:
    mtime: float
    content: str


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("1100x760")

        self.base_dir = Path.cwd() / "snapnote_data"
        self.notes_dir = self.base_dir / "notes"
        self.screenshots_dir = self.base_dir / "screenshots"
        self.history_dir = self.base_dir / "history"
        self.config_path = self.base_dir / CONFIG_NAME
        self.base_dir.mkdir(exist_ok=True)
        self.notes_dir.mkdir(exist_ok=True)
        self.screenshots_dir.mkdir(exist_ok=True)
        self.history_dir.mkdir(exist_ok=True)

        self.watch_folder_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready")
        self.tag_var = tk.StringVar()
        self.auto_watch_var = tk.BooleanVar(value=False)
        self.include_subfolders_var = tk.BooleanVar(value=True)
        self.extensions_var = tk.StringVar(value=", ".join(DEFAULT_EXTENSIONS))
        self.current_note_file: Path | None = None
        self.file_states: dict[str, FileState] = {}
        self.watcher_thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.log_rows: list[dict] = []

        self._build_ui()
        self._load_config()
        self._load_logs_to_table()

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=12)
        container.pack(fill="both", expand=True)

        top = ttk.LabelFrame(container, text="Watch folder and code snapshot")
        top.pack(fill="x", pady=(0, 10))

        ttk.Label(top, text="Watch folder:").grid(row=0, column=0, sticky="w", padx=8, pady=8)
        ttk.Entry(top, textvariable=self.watch_folder_var, width=80).grid(row=0, column=1, sticky="ew", padx=8, pady=8)
        ttk.Button(top, text="Browse", command=self.choose_watch_folder).grid(row=0, column=2, padx=8, pady=8)
        ttk.Button(top, text="Initial Scan", command=self.initial_scan).grid(row=0, column=3, padx=8, pady=8)

        ttk.Label(top, text="Extensions:").grid(row=1, column=0, sticky="w", padx=8, pady=8)
        ttk.Entry(top, textvariable=self.extensions_var, width=80).grid(row=1, column=1, sticky="ew", padx=8, pady=8)
        ttk.Checkbutton(top, text="Include subfolders", variable=self.include_subfolders_var).grid(row=1, column=2, sticky="w", padx=8, pady=8)
        ttk.Checkbutton(top, text="Auto watch", variable=self.auto_watch_var, command=self.toggle_auto_watch).grid(row=1, column=3, sticky="w", padx=8, pady=8)

        ttk.Label(top, text="Tag:").grid(row=2, column=0, sticky="w", padx=8, pady=8)
        ttk.Entry(top, textvariable=self.tag_var, width=30).grid(row=2, column=1, sticky="w", padx=8, pady=8)
        ttk.Button(top, text="Save manual snapshot", command=self.manual_snapshot).grid(row=2, column=2, padx=8, pady=8)
        ttk.Button(top, text="Open data folder", command=self.open_data_folder).grid(row=2, column=3, padx=8, pady=8)
        top.columnconfigure(1, weight=1)

        middle = ttk.Panedwindow(container, orient="horizontal")
        middle.pack(fill="both", expand=True)

        left = ttk.Frame(middle)
        right = ttk.Frame(middle)
        middle.add(left, weight=1)
        middle.add(right, weight=1)

        note_frame = ttk.LabelFrame(left, text="Quick note")
        note_frame.pack(fill="both", expand=True, pady=(0, 10))
        self.note_text = tk.Text(note_frame, wrap="word", height=16)
        self.note_text.pack(fill="both", expand=True, padx=8, pady=8)
        note_btns = ttk.Frame(note_frame)
        note_btns.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Button(note_btns, text="Save note", command=self.save_note).pack(side="left", padx=(0, 8))
        ttk.Button(note_btns, text="New note", command=self.new_note).pack(side="left")

        screenshot_frame = ttk.LabelFrame(left, text="Screenshot")
        screenshot_frame.pack(fill="x")
        ttk.Label(
            screenshot_frame,
            text="Capture the whole screen and save it with the current tag or timestamp."
        ).pack(anchor="w", padx=8, pady=(8, 4))
        ttk.Button(screenshot_frame, text="Capture screenshot", command=self.capture_screenshot).pack(anchor="w", padx=8, pady=(0, 8))
        self.screenshot_hint = ttk.Label(
            screenshot_frame,
            text=("Pillow detected" if PIL_AVAILABLE else "Pillow not installed: screenshot capture disabled"),
        )
        self.screenshot_hint.pack(anchor="w", padx=8, pady=(0, 8))

        history_frame = ttk.LabelFrame(right, text="Saved history")
        history_frame.pack(fill="both", expand=True)
        columns = ("time", "type", "name", "info")
        self.tree = ttk.Treeview(history_frame, columns=columns, show="headings", height=24)
        for col, width in [("time", 150), ("type", 100), ("name", 260), ("info", 420)]:
            self.tree.heading(col, text=col.title())
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=8, pady=8)
        self.tree.bind("<Double-1>", self.open_selected_entry)

        bottom = ttk.Frame(container)
        bottom.pack(fill="x", pady=(10, 0))
        ttk.Label(bottom, textvariable=self.status_var).pack(side="left")

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def choose_watch_folder(self) -> None:
        folder = filedialog.askdirectory(title="Choose a folder to watch")
        if folder:
            self.watch_folder_var.set(folder)
            self._save_config()

    def _allowed_extensions(self) -> set[str]:
        text = self.extensions_var.get().strip()
        values = [v.strip().lower() for v in text.split(",") if v.strip()]
        normalized = {v if v.startswith(".") else f".{v}" for v in values}
        return normalized or set(DEFAULT_EXTENSIONS)

    def _iter_watch_files(self) -> list[Path]:
        folder_text = self.watch_folder_var.get().strip()
        if not folder_text:
            return []
        folder = Path(folder_text)
        if not folder.exists() or not folder.is_dir():
            return []
        exts = self._allowed_extensions()
        files: list[Path] = []
        if self.include_subfolders_var.get():
            for path in folder.rglob("*"):
                if path.is_file() and path.suffix.lower() in exts:
                    files.append(path)
        else:
            for path in folder.iterdir():
                if path.is_file() and path.suffix.lower() in exts:
                    files.append(path)
        return files

    def _read_text_file(self, path: Path) -> str:
        for encoding in ("utf-8", "utf-8-sig", "cp949", "latin-1"):
            try:
                return path.read_text(encoding=encoding)
            except Exception:
                pass
        return path.read_bytes().decode("utf-8", errors="replace")

    def initial_scan(self) -> None:
        files = self._iter_watch_files()
        self.file_states.clear()
        for path in files:
            try:
                stat = path.stat()
                self.file_states[str(path)] = FileState(mtime=stat.st_mtime, content=self._read_text_file(path))
            except Exception:
                continue
        self.status_var.set(f"Initial scan completed: {len(self.file_states)} files tracked")
        self._save_config()

    def manual_snapshot(self) -> None:
        tracked = len(self.file_states)
        if tracked == 0:
            self.initial_scan()
        changes = self.scan_for_changes(manual=True)
        self.status_var.set(f"Manual snapshot complete: {changes} changes saved")

    def scan_for_changes(self, manual: bool = False) -> int:
        change_count = 0
        current_files = {str(p): p for p in self._iter_watch_files()}

        for path_str, path in current_files.items():
            try:
                stat = path.stat()
                content = self._read_text_file(path)
            except Exception:
                continue

            old = self.file_states.get(path_str)
            if old is None:
                self.file_states[path_str] = FileState(mtime=stat.st_mtime, content=content)
                continue

            if stat.st_mtime != old.mtime and content != old.content:
                self._save_code_change(path, old.content, content, manual=manual)
                self.file_states[path_str] = FileState(mtime=stat.st_mtime, content=content)
                change_count += 1
            elif stat.st_mtime != old.mtime:
                self.file_states[path_str] = FileState(mtime=stat.st_mtime, content=content)

        missing = [k for k in self.file_states.keys() if k not in current_files]
        for key in missing:
            del self.file_states[key]

        return change_count

    def _slug_tag(self) -> str:
        raw = self.tag_var.get().strip()
        if not raw:
            return "untagged"
        cleaned = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in raw)
        return cleaned[:40] or "untagged"

    def _timestamp(self) -> str:
        return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    def _project_folder_for(self, file_path: Path) -> Path:
        folder_name = file_path.parent.name or "root"
        project = self.history_dir / folder_name
        project.mkdir(parents=True, exist_ok=True)
        return project

    def _save_code_change(self, file_path: Path, before: str, after: str, manual: bool = False) -> None:
        ts = self._timestamp()
        tag = self._slug_tag()
        target_dir = self._project_folder_for(file_path)
        stem = file_path.stem
        suffix = file_path.suffix or ".txt"
        prefix = f"{stem}_{ts}_{tag}"

        backup_path = target_dir / f"{prefix}.before{suffix}"
        diff_path = target_dir / f"{prefix}.diff.txt"
        meta_path = target_dir / f"{prefix}.meta.json"

        backup_path.write_text(before, encoding="utf-8")
        diff_lines = difflib.unified_diff(
            before.splitlines(),
            after.splitlines(),
            fromfile=f"before/{file_path.name}",
            tofile=f"after/{file_path.name}",
            lineterm=""
        )
        diff_text = "\n".join(diff_lines)
        diff_path.write_text(diff_text if diff_text else "No textual diff detected.", encoding="utf-8")

        changed_lines = self._extract_changed_lines(diff_text)
        meta = {
            "source_file": str(file_path),
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "tag": tag,
            "manual_snapshot": manual,
            "before_backup": str(backup_path),
            "diff_file": str(diff_path),
            "changed_lines": changed_lines,
        }
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        self._append_log(
            log_type="code",
            name=file_path.name,
            info=f"Saved backup and diff | lines: {changed_lines or 'n/a'}",
            path=str(diff_path),
            timestamp=meta["saved_at"],
        )

    def _extract_changed_lines(self, diff_text: str) -> list[str]:
        lines = []
        for line in diff_text.splitlines():
            if line.startswith("@@"):
                lines.append(line)
        return lines[:20]

    def save_note(self) -> None:
        content = self.note_text.get("1.0", "end").strip()
        if not content:
            messagebox.showinfo(APP_NAME, "Note is empty.")
            return
        ts = self._timestamp()
        tag = self._slug_tag()
        path = self.notes_dir / f"note_{ts}_{tag}.md"
        path.write_text(content, encoding="utf-8")
        self.current_note_file = path
        self._append_log("note", path.name, "Quick note saved", str(path), datetime.now().isoformat(timespec="seconds"))
        self.status_var.set(f"Note saved: {path.name}")

    def new_note(self) -> None:
        self.note_text.delete("1.0", "end")
        self.current_note_file = None
        self.status_var.set("New note ready")

    def capture_screenshot(self) -> None:
        if not PIL_AVAILABLE:
            messagebox.showerror(APP_NAME, "Screenshot capture needs Pillow installed.")
            return
        try:
            self.root.withdraw()
            self.root.update()
            time.sleep(0.2)
            image = ImageGrab.grab(all_screens=True)
            ts = self._timestamp()
            tag = self._slug_tag()
            path = self.screenshots_dir / f"screenshot_{ts}_{tag}.png"
            image.save(path)
            self._append_log("screenshot", path.name, "Full-screen capture saved", str(path), datetime.now().isoformat(timespec="seconds"))
            self.status_var.set(f"Screenshot saved: {path.name}")
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Failed to capture screenshot:\n{exc}")
        finally:
            self.root.deiconify()
            self.root.lift()

    def _append_log(self, log_type: str, name: str, info: str, path: str, timestamp: str) -> None:
        entry = {
            "time": timestamp.replace("T", " "),
            "type": log_type,
            "name": name,
            "info": info,
            "path": path,
        }
        self.log_rows.insert(0, entry)
        self.tree.insert("", 0, values=(entry["time"], entry["type"], entry["name"], entry["info"]))
        self.tree.set(self.tree.get_children()[0], "info", entry["info"])
        self._save_log_index()

    def _save_log_index(self) -> None:
        index_path = self.base_dir / "activity_index.json"
        index_path.write_text(json.dumps(self.log_rows, ensure_ascii=False, indent=2), encoding="utf-8")

    def _load_logs_to_table(self) -> None:
        index_path = self.base_dir / "activity_index.json"
        if not index_path.exists():
            return
        try:
            self.log_rows = json.loads(index_path.read_text(encoding="utf-8"))
        except Exception:
            self.log_rows = []
            return
        for row in self.log_rows:
            self.tree.insert("", "end", values=(row["time"], row["type"], row["name"], row["info"]))

    def open_selected_entry(self, _event=None) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        item = selected[0]
        values = self.tree.item(item, "values")
        if not values:
            return
        name = values[2]
        for row in self.log_rows:
            if row["name"] == name and row["time"] == values[0]:
                self._open_path(Path(row["path"]))
                return

    def _open_path(self, path: Path) -> None:
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Failed to open path:\n{path}\n\n{exc}")

    def open_data_folder(self) -> None:
        self._open_path(self.base_dir)

    def toggle_auto_watch(self) -> None:
        if self.auto_watch_var.get():
            if not self.file_states:
                self.initial_scan()
            self.start_watcher()
            self.status_var.set("Auto watch enabled")
        else:
            self.stop_watcher()
            self.status_var.set("Auto watch disabled")
        self._save_config()

    def start_watcher(self) -> None:
        if self.watcher_thread and self.watcher_thread.is_alive():
            return
        self.stop_event.clear()
        self.watcher_thread = threading.Thread(target=self._watch_loop, daemon=True)
        self.watcher_thread.start()

    def stop_watcher(self) -> None:
        self.stop_event.set()

    def _watch_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                changes = self.scan_for_changes(manual=False)
                if changes:
                    self.root.after(0, lambda c=changes: self.status_var.set(f"Auto watch captured {c} change(s)"))
            except Exception as exc:
                self.root.after(0, lambda e=exc: self.status_var.set(f"Watch error: {e}"))
            self.stop_event.wait(POLL_INTERVAL_SEC)

    def _load_config(self) -> None:
        if not self.config_path.exists():
            return
        try:
            cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
        except Exception:
            return
        self.watch_folder_var.set(cfg.get("watch_folder", ""))
        self.tag_var.set(cfg.get("tag", ""))
        self.auto_watch_var.set(bool(cfg.get("auto_watch", False)))
        self.include_subfolders_var.set(bool(cfg.get("include_subfolders", True)))
        exts = cfg.get("extensions")
        if isinstance(exts, list) and exts:
            self.extensions_var.set(", ".join(exts))
        if self.auto_watch_var.get() and self.watch_folder_var.get().strip():
            self.initial_scan()
            self.start_watcher()

    def _save_config(self) -> None:
        cfg = {
            "watch_folder": self.watch_folder_var.get().strip(),
            "tag": self.tag_var.get().strip(),
            "auto_watch": self.auto_watch_var.get(),
            "include_subfolders": self.include_subfolders_var.get(),
            "extensions": sorted(self._allowed_extensions()),
        }
        self.config_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    def on_close(self) -> None:
        self.stop_watcher()
        self._save_config()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    try:
        ttk.Style().theme_use("clam")
    except Exception:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
