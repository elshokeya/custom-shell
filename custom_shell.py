"""
Custom Shell Application
=======================

This program implements a simple desktop environment that runs on top of
Windows. It is **not** a full operating system, but rather a Windows
application that emulates some of the organisational and security
features users typically associate with an operating system.  The goal
is to demonstrate how you could build your own launcher with a secure
file vault, an application organiser and placeholders for AI model
integration.  If you want to turn this script into a Windows `.exe`
you can use a tool like PyInstaller (`pip install pyinstaller`) and
build it yourself on a Windows machine.

Features
--------

* **Secure Vault** – store sensitive files in an encrypted vault.
  Encryption uses the `cryptography.fernet` module which guarantees
  confidentiality and integrity of the data.
* **Application Blocks** – organise and launch your installed programs
  inside customisable blocks; add, remove and rename entries.
* **AI Hub** – a placeholder tab listing free tools (such as
  LM Studio) that allow you to run large language models locally on
  your machine.  The examples link to
  official sites for further information.
* **Disk Quota** – set a maximum size for your vault; the program
  prevents you from exceeding this limit.

This script is meant to be a *starting point* – you are free to
extend it with new tabs, integrate additional AI models or tweak the
layout.  The code uses `tkinter` from the Python standard library and
should run on most modern versions of Python (3.8+).
"""

import json
import os
import shutil
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend


class SecureVault:
    """A simple encrypted storage system using Fernet.

    Files added to the vault are encrypted with a key derived from
    the user's password.  The vault keeps track of its total size
    and prevents the user from exceeding a configurable limit.  All
    metadata (file names and sizes) are stored in a JSON file inside
    the vault directory.

    Parameters
    ----------
    vault_dir : Path
        Directory where encrypted files and metadata will be stored.
    max_size_bytes : int
        Maximum number of bytes allowed in the vault.  When the vault
        reaches this limit new files cannot be added.
    password : str
        User-defined password used to derive the encryption key.
    """

    META_FILE = "metadata.json"

    def __init__(self, vault_dir: Path, max_size_bytes: int, password: str):
        self.vault_dir = vault_dir
        self.max_size = max_size_bytes
        self.password = password
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        self._load_metadata()
        self._derive_key()

    def _derive_key(self):
        # Derive a key from the user password using PBKDF2.  The salt
        # is stored in the metadata file; if not present a new one is
        # generated.
        import base64 as _b64
        backend = default_backend()
        salt = self.metadata.get("salt")
        if salt is None:
            salt = os.urandom(16)
            self.metadata["salt"] = salt.hex()
            self._save_metadata()
        else:
            salt = bytes.fromhex(salt)
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(), length=32, salt=salt,
            iterations=100_000, backend=backend
        )
        key_raw = kdf.derive(self.password.encode())
        # Fernet requires a URL‑safe base64‑encoded key
        key = _b64.urlsafe_b64encode(key_raw)
        self.fernet = Fernet(key)

    def _load_metadata(self):
        meta_path = self.vault_dir / self.META_FILE
        if meta_path.exists():
            with open(meta_path, "r", encoding="utf-8") as fh:
                self.metadata = json.load(fh)
        else:
            self.metadata = {"files": {}, "salt": None}
            self._save_metadata()

    def _save_metadata(self):
        meta_path = self.vault_dir / self.META_FILE
        with open(meta_path, "w", encoding="utf-8") as fh:
            json.dump(self.metadata, fh, indent=2)

    def _current_size(self):
        # Return the total size of all encrypted files in bytes.
        return sum(item["size"] for item in self.metadata["files"].values())

    def can_add(self, file_size: int) -> bool:
        return self._current_size() + file_size <= self.max_size

    def add_file(self, filepath: Path):
        # Encrypt a file and add it to the vault.  The original file
        # remains unchanged; the encrypted file is saved with a new
        # name derived from a random token.
        name = filepath.name
        data = filepath.read_bytes()
        if not self.can_add(len(data)):
            raise ValueError("Vault size limit exceeded. Cannot add file.")
        token = os.urandom(16).hex()
        encrypted = self.fernet.encrypt(data)
        enc_path = self.vault_dir / f"{token}.vault"
        with open(enc_path, "wb") as fh:
            fh.write(encrypted)
        self.metadata["files"][token] = {"name": name, "size": len(data)}
        self._save_metadata()

    def list_files(self):
        return [
            (token, info["name"], info["size"]) for token, info in self.metadata["files"].items()
        ]

    def extract_file(self, token: str, dest: Path):
        # Decrypt and save the file to the destination path.
        enc_path = self.vault_dir / f"{token}.vault"
        if not enc_path.exists():
            raise FileNotFoundError("Encrypted file not found in vault")
        encrypted = enc_path.read_bytes()
        data = self.fernet.decrypt(encrypted)
        dest.write_bytes(data)

    def remove_file(self, token: str):
        # Remove an encrypted file from the vault and update metadata.
        enc_path = self.vault_dir / f"{token}.vault"
        if enc_path.exists():
            enc_path.unlink()
        self.metadata["files"].pop(token, None)
        self._save_metadata()


class AppBlockManager:
    """Manage a collection of application shortcuts organised into blocks.

    Applications are grouped by a user-defined category.  Each category
    contains a list of entries with a display name and the full path to
    the executable.  The configuration is saved to disk for later use.
    """

    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.blocks = {}  # category -> list of dicts {name, path}
        self._load_config()

    def _load_config(self):
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as fh:
                    self.blocks = json.load(fh)
            except Exception:
                self.blocks = {}
        else:
            self._save_config()

    def _save_config(self):
        with open(self.config_path, "w", encoding="utf-8") as fh:
            json.dump(self.blocks, fh, indent=2)

    def add_entry(self, category: str, name: str, path: str):
        self.blocks.setdefault(category, []).append({"name": name, "path": path})
        self._save_config()

    def remove_entry(self, category: str, index: int):
        if category in self.blocks and 0 <= index < len(self.blocks[category]):
            self.blocks[category].pop(index)
            if not self.blocks[category]:
                del self.blocks[category]
            self._save_config()

    def get_blocks(self):
        return self.blocks


class CustomShellApp(tk.Tk):
    """Main application window.

    The GUI uses a notebook (tabbed interface) with three pages: Vault,
    Programs and AI Hub.  Each tab interacts with a corresponding
    manager class (``SecureVault`` for encrypted storage and
    ``AppBlockManager`` for application shortcuts).
    """

    def __init__(self):
        super().__init__()
        self.title("Custom Shell")
        self.geometry("800x600")
        self.resizable(True, True)

        # Ask the user for a password to derive the encryption key.  In a
        # real application you should secure and hide the password entry.
        password = simpledialog.askstring(
            "Password",
            "Enter vault password (will be used to derive encryption key):",
            show="*",
        )
        if not password:
            messagebox.showerror("Error", "A password is required to initialise the vault.")
            self.destroy()
            return

        # Ask for maximum vault size (MB) with a sensible default
        size_mb = simpledialog.askinteger(
            "Vault Size", "Enter maximum vault size in MB (e.g. 500):", initialvalue=100
        )
        if not size_mb or size_mb <= 0:
            size_mb = 100

        # Create a directory inside the user's home folder for persistent storage
        base_dir = Path.home() / ".custom_shell"
        base_dir.mkdir(exist_ok=True)

        # Initialise managers
        self.vault = SecureVault(base_dir / "vault", size_mb * 1024 * 1024, password)
        self.blocks_manager = AppBlockManager(base_dir / "blocks.json")

        # Create Notebook
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # Create tabs
        self.vault_tab = ttk.Frame(self.notebook)
        self.programs_tab = ttk.Frame(self.notebook)
        self.ai_tab = ttk.Frame(self.notebook)

        self.notebook.add(self.vault_tab, text="Secure Vault")
        self.notebook.add(self.programs_tab, text="Programs")
        self.notebook.add(self.ai_tab, text="AI Hub")

        # Build each tab
        self._build_vault_tab()
        self._build_programs_tab()
        self._build_ai_tab()

    # ----------------- Vault Tab -----------------
    def _build_vault_tab(self):
        frame = self.vault_tab
        # Buttons for adding and extracting files
        btn_add = ttk.Button(frame, text="Add File", command=self._vault_add_file)
        btn_add.pack(side=tk.TOP, pady=5)
        btn_refresh = ttk.Button(frame, text="Refresh", command=self._vault_refresh)
        btn_refresh.pack(side=tk.TOP, pady=5)

        # Listbox to display vault contents
        self.vault_listbox = tk.Listbox(frame)
        self.vault_listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self._vault_refresh()
        # Context menu for extract and delete
        self.vault_menu = tk.Menu(self, tearoff=0)
        self.vault_menu.add_command(label="Extract", command=lambda: self._vault_extract_selected())
        self.vault_menu.add_command(label="Delete", command=lambda: self._vault_delete_selected())
        self.vault_listbox.bind("<Button-3>", self._show_vault_menu)

    def _show_vault_menu(self, event):
        try:
            index = self.vault_listbox.nearest(event.y)
            self.vault_listbox.selection_clear(0, tk.END)
            self.vault_listbox.selection_set(index)
            self.vault_menu.post(event.x_root, event.y_root)
        finally:
            self.vault_menu.grab_release()

    def _vault_add_file(self):
        filepath = filedialog.askopenfilename(title="Select file to encrypt")
        if filepath:
            path = Path(filepath)
            try:
                self.vault.add_file(path)
                messagebox.showinfo("Success", f"Added {path.name} to vault.")
                self._vault_refresh()
            except Exception as e:
                messagebox.showerror("Error", str(e))

    def _vault_extract_selected(self):
        selection = self.vault_listbox.curselection()
        if not selection:
            return
        token = self.vault_listbox.get(selection[0]).split(" | ")[0]
        dest = filedialog.asksaveasfilename(title="Select destination to save decrypted file")
        if dest:
            self.vault.extract_file(token, Path(dest))
            messagebox.showinfo("Done", "File extracted successfully.")

    def _vault_delete_selected(self):
        selection = self.vault_listbox.curselection()
        if not selection:
            return
        token = self.vault_listbox.get(selection[0]).split(" | ")[0]
        confirm = messagebox.askyesno("Confirm", "Delete selected file from vault?")
        if confirm:
            self.vault.remove_file(token)
            self._vault_refresh()

    def _vault_refresh(self):
        self.vault_listbox.delete(0, tk.END)
        for token, name, size in self.vault.list_files():
            self.vault_listbox.insert(tk.END, f"{token} | {name} ({size} bytes)")

    # ----------------- Programs Tab -----------------
    def _build_programs_tab(self):
        frame = self.programs_tab
        top_frame = ttk.Frame(frame)
        top_frame.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)
        add_btn = ttk.Button(top_frame, text="Add Program", command=self._program_add)
        add_btn.pack(side=tk.LEFT)
        refresh_btn = ttk.Button(top_frame, text="Refresh", command=self._program_refresh)
        refresh_btn.pack(side=tk.LEFT, padx=5)
        # Treeview to show categories and apps
        self.program_tree = ttk.Treeview(frame)
        self.program_tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.program_tree.heading("#0", text="Applications")
        self._program_refresh()
        # Bind double-click to launch
        self.program_tree.bind("<Double-1>", self._launch_selected_program)

    def _program_add(self):
        # Ask for category and program path/name
        category = simpledialog.askstring("Category", "Enter category name:")
        if not category:
            return
        path = filedialog.askopenfilename(title="Select program (exe or script)")
        if not path:
            return
        name = simpledialog.askstring("Display Name", "Enter display name:", initialvalue=Path(path).stem)
        if not name:
            name = Path(path).stem
        self.blocks_manager.add_entry(category, name, path)
        self._program_refresh()

    def _program_refresh(self):
        self.program_tree.delete(*self.program_tree.get_children())
        for category, entries in self.blocks_manager.get_blocks().items():
            cat_id = self.program_tree.insert("", tk.END, text=category)
            for idx, entry in enumerate(entries):
                self.program_tree.insert(cat_id, tk.END, text=f"{entry['name']} ({entry['path']})", values=(category, idx))

    def _launch_selected_program(self, event):
        item = self.program_tree.focus()
        if not item:
            return
        parent = self.program_tree.parent(item)
        # Only launch if it's a child (i.e., a program entry) and not a category
        if parent:
            values = self.program_tree.item(item, 'values')
            if len(values) == 2:
                category, idx = values
                entry = self.blocks_manager.get_blocks().get(category, [])[int(idx)]
                path = entry["path"]
                try:
                    if sys.platform.startswith('win'):
                        os.startfile(path)
                    else:
                        subprocess.Popen([path])
                except Exception as exc:
                    messagebox.showerror("Error", f"Failed to launch program: {exc}")

    # ----------------- AI Hub Tab -----------------
    def _build_ai_tab(self):
        frame = self.ai_tab
        # Provide a description of local LLM tools and a list with clickable links
        description = (
            "هذه المساحة مخصصة لنماذج الذكاء الاصطناعي المحلية. يمكنك تنزيل "
            "وتشغيل نماذج لغة كبيرة (LLMs) على جهازك دون اتصال بالإنترنت. "
            "تشير المقالة التي نشرها موقع GetStream إلى أن بعض الأدوات مثل LM Studio توفر "
            "خادم استدلال محلي وتسمح لك بتشغيل نماذج متعددة في وقت واحد مع حماية "
            "بياناتك.\n\n"
            "هذه الروابط تقودك إلى مواقع رسمية حيث يمكنك تنزيل التطبيقات أو "
            "قراءة المزيد عنها:\n"
        )
        lbl = tk.Label(frame, text=description, wraplength=750, justify=tk.LEFT)
        lbl.pack(anchor=tk.W, padx=10, pady=10)
        links = [
            ("LM Studio", "https://lmstudio.ai"),
            ("Ollama", "https://ollama.com"),
            ("LocalAI", "https://localai.io"),
            ("AnythingLLM", "https://anythingllm.ai"),
            ("Jan AI", "https://jan.ai"),
        ]
        for title, url in links:
            link = tk.Label(frame, text=title, fg="blue", cursor="hand2")
            link.pack(anchor=tk.W, padx=20)
            link.bind("<Button-1>", lambda e, u=url: self._open_url(u))

    def _open_url(self, url: str):
        import webbrowser
        webbrowser.open(url)


def main():
    app = CustomShellApp()
    app.mainloop()


if __name__ == '__main__':
    main()