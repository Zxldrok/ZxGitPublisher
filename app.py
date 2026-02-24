# ─────────────────────────────────────────────────────────────────────────────
#  GitPublisher v2  —  by Zxldrok
# ─────────────────────────────────────────────────────────────────────────────
import customtkinter as ctk
from tkinter import filedialog, BooleanVar, StringVar, IntVar
import threading, subprocess, os, sys, json, re, time
from pathlib import Path
from datetime import datetime

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

try:
    from plyer import notification as _notif
    HAS_NOTIFY = True
except ImportError:
    HAS_NOTIFY = False

# ── Theme ─────────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")

BG_ROOT  = "#080C08"
BG_PANEL = "#0D120D"
BG_CARD  = "#111811"
BG_INPUT = "#0A0E0A"
BG_TERM  = "#050805"
ACCENT   = "#39FF6E"
ACCENT2  = "#00D4FF"
DIM      = "#3A5C3A"
WHITE    = "#D4F0D4"
ERROR_C  = "#FF4444"
WARN     = "#FFD700"
SUCCESS  = "#39FF6E"
BORDER   = "#1A2E1A"

GITIGNORE_TEMPLATES = ["Aucun","Python","Node","Java","C++","Unity",
                        "VisualStudio","JetBrains","MacOS","Windows","Go","Rust"]
LICENSE_LIST = ["Aucune","MIT","Apache-2.0","GPL-3.0","BSD-2-Clause",
                "BSD-3-Clause","LGPL-2.1","MPL-2.0","AGPL-3.0","Unlicense"]

BASE_DIR = Path(__file__).parent
CFG_FILE = BASE_DIR / "config.json"
HIST_FILE= BASE_DIR / "history.json"

# ── Fonts (lazy) ──────────────────────────────────────────────────────────────
F_TITLE=F_H2=F_BODY=F_SMALL=F_MONO=F_MONO_SM=F_BIG=None
def init_fonts():
    global F_TITLE,F_H2,F_BODY,F_SMALL,F_MONO,F_MONO_SM,F_BIG
    F_TITLE  = ctk.CTkFont("Courier New", 20, "bold")
    F_H2     = ctk.CTkFont("Courier New", 13, "bold")
    F_BODY   = ctk.CTkFont("Segoe UI",    13)
    F_SMALL  = ctk.CTkFont("Segoe UI",    11)
    F_MONO   = ctk.CTkFont("Consolas",    12)
    F_MONO_SM= ctk.CTkFont("Consolas",    11)
    F_BIG    = ctk.CTkFont("Courier New", 15, "bold")

# ─────────────────────────────────────────────────────────────────────────────
#  CONFIG & HISTORY
# ─────────────────────────────────────────────────────────────────────────────
def load_cfg():
    if CFG_FILE.exists():
        try: return json.loads(CFG_FILE.read_text("utf-8"))
        except: pass
    return {}

def save_cfg(d):
    CFG_FILE.write_text(json.dumps(d, indent=2), "utf-8")

def load_hist():
    if HIST_FILE.exists():
        try: return json.loads(HIST_FILE.read_text("utf-8"))
        except: pass
    return []

def save_hist(h):
    HIST_FILE.write_text(json.dumps(h[:100], indent=2), "utf-8")

def add_hist(folder, repo_name, url, branch, fmt):
    h = load_hist()
    h.insert(0, {"folder": folder, "repo": repo_name, "url": url,
                  "branch": branch, "format": fmt,
                  "date": datetime.now().strftime("%d/%m/%Y %H:%M")})
    save_hist(h)

# ─────────────────────────────────────────────────────────────────────────────
#  GITHUB API
# ─────────────────────────────────────────────────────────────────────────────
class GitHubAPI:
    BASE = "https://api.github.com"
    def __init__(self, token):
        self.token = token
        self.hdrs  = {"Authorization": f"token {token}",
                      "Accept": "application/vnd.github+json",
                      "X-GitHub-Api-Version": "2022-11-28"}

    def get(self, path, **kw):
        r = requests.get(f"{self.BASE}{path}", headers=self.hdrs, timeout=10, **kw)
        r.raise_for_status(); return r.json()

    def post(self, path, **kw):
        r = requests.post(f"{self.BASE}{path}", headers=self.hdrs, timeout=15, **kw)
        r.raise_for_status(); return r.json()

    def patch(self, path, **kw):
        r = requests.patch(f"{self.BASE}{path}", headers=self.hdrs, timeout=15, **kw)
        r.raise_for_status(); return r.json()

    def delete(self, path):
        r = requests.delete(f"{self.BASE}{path}", headers=self.hdrs, timeout=15)
        r.raise_for_status()

    def get_user(self):      return self.get("/user")
    def list_repos(self):
        repos, page = [], 1
        while True:
            data = self.get("/user/repos", params={"per_page":100,"page":page,"sort":"updated"})
            if not data: break
            repos.extend(data); page += 1
            if len(data) < 100: break
        return repos

    def create_repo(self, name, desc, private, gitignore, license_k):
        payload = {"name":name,"description":desc,"private":private,"auto_init":True}
        if gitignore and gitignore!="Aucun":   payload["gitignore_template"]=gitignore
        if license_k and license_k!="Aucune": payload["license_template"]=license_k
        return self.post("/user/repos", json=payload)

    def delete_repo(self, owner, repo):   self.delete(f"/repos/{owner}/{repo}")
    def rename_repo(self, owner, repo, new_name):
        return self.patch(f"/repos/{owner}/{repo}", json={"name": new_name})
    def set_visibility(self, owner, repo, private: bool):
        return self.patch(f"/repos/{owner}/{repo}", json={"private": private})
    def archive_repo(self, owner, repo):
        return self.patch(f"/repos/{owner}/{repo}", json={"archived": True})
    def create_release(self, owner, repo, tag, name, body, prerelease=False):
        return self.post(f"/repos/{owner}/{repo}/releases",
                         json={"tag_name":tag,"name":name,"body":body,
                               "prerelease":prerelease})
    def list_branches(self, owner, repo):
        return self.get(f"/repos/{owner}/{repo}/branches")
    def create_branch(self, owner, repo, branch, sha):
        return self.post(f"/repos/{owner}/{repo}/git/refs",
                         json={"ref":f"refs/heads/{branch}","sha":sha})
    def get_commits(self, owner, repo, branch="main"):
        return self.get(f"/repos/{owner}/{repo}/commits",
                        params={"sha":branch,"per_page":20})

# ─────────────────────────────────────────────────────────────────────────────
#  GIT RUNNER
# ─────────────────────────────────────────────────────────────────────────────
class GitRunner:
    def __init__(self, folder, log_cb):
        self.folder = folder
        self.log    = log_cb

    def run(self, *args, check=True):
        cmd = ["git"] + list(args)
        self.log(f"$ git {' '.join(args)}", ACCENT2)
        r = subprocess.run(cmd, cwd=self.folder, capture_output=True, text=True,
                           creationflags=subprocess.CREATE_NO_WINDOW if sys.platform=="win32" else 0)
        for line in (r.stdout.strip().splitlines()):
            if line: self.log(f"  {line}", WHITE)
        for line in (r.stderr.strip().splitlines()):
            if line: self.log(f"  {line}", WARN if r.returncode==0 else ERROR_C)
        if check and r.returncode != 0:
            raise RuntimeError(r.stderr.strip() or f"exit {r.returncode}")
        return r

    def is_git_repo(self):
        return self.run("rev-parse","--is-inside-work-tree",check=False).returncode==0
    def init(self):              self.run("init")
    def add_files(self, files):  self.run("add", *files)
    def add_all(self):           self.run("add",".")
    def commit(self, msg):       self.run("commit","-m",msg)
    def branch_rename(self, b):  self.run("branch","-M",b)
    def has_commits(self):
        return bool(self.run("log","--oneline","-1",check=False).stdout.strip())
    def current_branch(self):
        r = self.run("branch","--show-current",check=False)
        return r.stdout.strip() or "main"
    def get_remote_url(self):
        return self.run("remote","get-url","origin",check=False).stdout.strip()
    def status_short(self):
        return self.run("status","--short",check=False).stdout.strip()
    def diff_stat(self):
        return self.run("diff","--stat","HEAD",check=False).stdout.strip()
    def log_oneline(self, n=10):
        return self.run("log","--oneline",f"-{n}",check=False).stdout.strip()
    def set_remote(self, url):
        r = self.run("remote","get-url","origin",check=False)
        if r.returncode==0: self.run("remote","set-url","origin",url)
        else:               self.run("remote","add","origin",url)
    def push(self, branch, force=False):
        args = ["push","-u","origin",branch]
        if force: args.append("--force")
        self.run(*args)
    def ensure_identity(self, user_dict):
        r = self.run("config","user.email",check=False)
        if not r.stdout.strip():
            email = user_dict.get("email") or f"{user_dict['login']}@users.noreply.github.com"
            name  = user_dict.get("name")  or user_dict["login"]
            self.run("config","user.email", email)
            self.run("config","user.name",  name)
    def list_files(self):
        """Return all tracked+untracked files relative to repo root."""
        files = []
        r = self.run("ls-files","--others","--cached","--exclude-standard",check=False)
        for line in r.stdout.splitlines():
            if line.strip(): files.append(line.strip())
        return files

# ─────────────────────────────────────────────────────────────────────────────
#  SHARED WIDGET HELPERS (mixin)
# ─────────────────────────────────────────────────────────────────────────────
class WidgetMixin:
    def _card(self, parent, title, collapsible=False):
        outer = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=10)
        outer.pack(fill="x", padx=12, pady=5)
        hdr_row = ctk.CTkFrame(outer, fg_color="transparent")
        hdr_row.pack(fill="x", padx=12, pady=(10,6))
        ctk.CTkLabel(hdr_row, text=title, font=F_H2,
                     text_color=ACCENT).pack(side="left")
        ctk.CTkFrame(outer, fg_color=BORDER, height=1).pack(fill="x", padx=12)
        inner = ctk.CTkFrame(outer, fg_color="transparent")
        inner.pack(fill="x", padx=12, pady=(8,12))
        return inner

    def _btn(self, parent, text, cmd, bg=ACCENT, *, border_color=None,
             text_color=BG_ROOT, w=None, font=None, **kw):
        kwargs = dict(text=text, command=cmd, height=36,
                      font=font or F_BODY, fg_color=bg,
                      text_color=text_color, corner_radius=6,
                      hover_color="#2edd5e" if bg==ACCENT else
                                  "#009BB8" if bg==ACCENT2 else "#1A2E1A",
                      **kw)
        if w: kwargs["width"] = w
        if border_color: kwargs.update(border_color=border_color, border_width=1)
        return ctk.CTkButton(parent, **kwargs)

    def _entry(self, parent, **kw):
        defaults = dict(height=36, font=F_MONO,
                        fg_color=BG_INPUT, border_color=BORDER, border_width=1)
        defaults.update(kw)
        return ctk.CTkEntry(parent, **defaults)

    def _lbl(self, parent, text, color=DIM, font=None):
        return ctk.CTkLabel(parent, text=text,
                            font=font or F_SMALL, text_color=color)

    def _sep(self, parent):
        ctk.CTkFrame(parent, fg_color=BORDER, height=1).pack(fill="x", pady=8)

    def _confirm_dialog(self, title, msg) -> bool:
        result = {"ok": False}
        dlg = ctk.CTkToplevel(self)
        dlg.title(title)
        dlg.geometry("400x160")
        dlg.configure(fg_color=BG_CARD)
        dlg.grab_set()
        ctk.CTkLabel(dlg, text=msg, font=F_BODY, text_color=WHITE,
                     wraplength=360).pack(pady=(24,16))
        row = ctk.CTkFrame(dlg, fg_color="transparent")
        row.pack()
        def ok():
            result["ok"] = True; dlg.destroy()
        ctk.CTkButton(row, text="Confirmer", fg_color=ERROR_C,
                      hover_color="#CC2222", text_color=WHITE,
                      font=F_BODY, command=ok, width=120).pack(side="left", padx=6)
        ctk.CTkButton(row, text="Annuler", fg_color="transparent",
                      border_color=DIM, border_width=1, text_color=DIM,
                      font=F_BODY, command=dlg.destroy, width=120).pack(side="left", padx=6)
        dlg.wait_window()
        return result["ok"]

# ─────────────────────────────────────────────────────────────────────────────
#  TERMINAL WIDGET
# ─────────────────────────────────────────────────────────────────────────────
class Terminal(ctk.CTkFrame):
    _TAG_MAP = {ACCENT:"g", ACCENT2:"c", WHITE:"w",
                ERROR_C:"r", WARN:"y", DIM:"d"}
    def __init__(self, parent, **kw):
        super().__init__(parent, fg_color=BG_PANEL, corner_radius=0, **kw)
        hdr = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=0, height=34)
        hdr.pack(fill="x"); hdr.pack_propagate(False)
        ctk.CTkLabel(hdr, text="● Terminal", font=F_H2,
                     text_color=ACCENT).pack(side="left", padx=12, pady=6)
        ctk.CTkButton(hdr, text="✕ Effacer", font=F_SMALL,
                      fg_color="transparent", text_color=DIM,
                      hover_color=BG_CARD, width=70, height=26,
                      command=self.clear).pack(side="right", padx=8)
        self._box = ctk.CTkTextbox(self, fg_color=BG_TERM, font=F_MONO_SM,
                                   text_color=ACCENT, corner_radius=0,
                                   border_width=0, wrap="word", state="disabled")
        self._box.pack(fill="both", expand=True)
        for short, color in [("g",ACCENT),("c",ACCENT2),("w",WHITE),
                              ("r",ERROR_C),("y",WARN),("d",DIM)]:
            self._box._textbox.tag_config(short, foreground=color)

    def log(self, msg, color=None):
        """Thread-safe."""
        tag = self._TAG_MAP.get(color, "g")
        ts  = datetime.now().strftime("%H:%M:%S")

        def _do():
            self._box.configure(state="normal")
            self._box._textbox.insert("end", f"[{ts}] {msg}\n", tag)
            self._box._textbox.see("end")
            self._box.configure(state="disabled")
        try: self.after(0, _do)
        except: pass

    def clear(self):
        self._box.configure(state="normal")
        self._box._textbox.delete("1.0","end")
        self._box.configure(state="disabled")

    def sep(self):
        self.log("─"*44, DIM)

# ─────────────────────────────────────────────────────────────────────────────
#  TAB: PUBLIER
# ─────────────────────────────────────────────────────────────────────────────
class PublishTab(ctk.CTkScrollableFrame, WidgetMixin):
    def __init__(self, parent, app, **kw):
        super().__init__(parent, fg_color=BG_ROOT, **kw)
        self.app = app

        # ── Folder ────────────────────────────────────────────────────────
        fc = self._card(self, "📁  Dossier du projet")
        fr = ctk.CTkFrame(fc, fg_color="transparent")
        fr.pack(fill="x"); fr.columnconfigure(0, weight=1)
        self.folder_e = self._entry(fr, placeholder_text="C:\\MonProjet")
        self.folder_e.grid(row=0, column=0, sticky="ew", padx=(0,8))
        self._btn(fr, "Parcourir", self._browse, w=110).grid(row=0, column=1)
        self.folder_status = self._lbl(fc, "")
        self.folder_status.pack(anchor="w", pady=(6,0))
        self._btn(fc, "🔍  Analyser", self._analyse, bg="transparent",
                  border_color=ACCENT2, text_color=ACCENT2, w=140).pack(anchor="w", pady=(8,0))

        if self.app.cfg.get("last_folder"):
            self.folder_e.insert(0, self.app.cfg["last_folder"])

        # ── Mode ──────────────────────────────────────────────────────────
        mc = self._card(self, "🚀  Destination")
        self.mode_var = StringVar(value="new")
        mr = ctk.CTkFrame(mc, fg_color="transparent")
        mr.pack(fill="x")
        for val, txt in [("new","✨  Nouveau dépôt"),("existing","📦  Dépôt existant")]:
            ctk.CTkRadioButton(mr, text=txt, variable=self.mode_var, value=val,
                               font=F_BODY, text_color=WHITE,
                               fg_color=ACCENT, hover_color="#2edd5e",
                               command=self._on_mode).pack(side="left", padx=(0,24))

        # New repo form
        self.new_frame = ctk.CTkFrame(mc, fg_color=BG_INPUT, corner_radius=8)
        self.new_frame.pack(fill="x", pady=(10,0))
        self._lbl(self.new_frame, "Nom du dépôt").pack(anchor="w", padx=10, pady=(8,2))
        self.repo_name = self._entry(self.new_frame)
        self.repo_name.pack(fill="x", padx=10, pady=(0,6))
        self._lbl(self.new_frame, "Description (optionnel)").pack(anchor="w", padx=10, pady=(4,2))
        self.repo_desc = self._entry(self.new_frame, placeholder_text="Un projet incroyable…", font=F_BODY)
        self.repo_desc.pack(fill="x", padx=10, pady=(0,6))

        og = ctk.CTkFrame(self.new_frame, fg_color="transparent")
        og.pack(fill="x", padx=10, pady=(4,0))
        og.columnconfigure((0,1), weight=1, uniform="og")
        self._lbl(og, ".gitignore").grid(row=0, column=0, sticky="w")
        self._lbl(og, "Licence").grid(row=0, column=1, sticky="w", padx=(8,0))
        self.gitignore_var = StringVar(value="Python")
        ctk.CTkOptionMenu(og, variable=self.gitignore_var, values=GITIGNORE_TEMPLATES,
                          fg_color=BG_ROOT, button_color=BORDER, button_hover_color=DIM,
                          dropdown_fg_color=BG_CARD, font=F_BODY, height=34,
                          text_color=WHITE).grid(row=1, column=0, sticky="ew", pady=(4,0))
        self.license_var = StringVar(value="MIT")
        ctk.CTkOptionMenu(og, variable=self.license_var, values=LICENSE_LIST,
                          fg_color=BG_ROOT, button_color=BORDER, button_hover_color=DIM,
                          dropdown_fg_color=BG_CARD, font=F_BODY, height=34,
                          text_color=WHITE).grid(row=1, column=1, sticky="ew", padx=(8,0), pady=(4,0))
        vr = ctk.CTkFrame(self.new_frame, fg_color="transparent")
        vr.pack(fill="x", padx=10, pady=(10,10))
        self.private_var = BooleanVar(value=False)
        ctk.CTkCheckBox(vr, variable=self.private_var, text="🔒  Privé",
                        font=F_BODY, text_color=WHITE,
                        fg_color=ACCENT, hover_color="#2edd5e").pack(side="left")

        # Existing repo selector
        self.exist_frame = ctk.CTkFrame(mc, fg_color=BG_INPUT, corner_radius=8)
        self._lbl(self.exist_frame, "Dépôt GitHub existant").pack(anchor="w", padx=10, pady=(8,2))
        self.exist_var  = StringVar(value="— Connecte-toi d'abord —")
        self.exist_menu = ctk.CTkOptionMenu(
            self.exist_frame, variable=self.exist_var,
            values=["— Connecte-toi d'abord —"],
            fg_color=BG_ROOT, button_color=BORDER, button_hover_color=DIM,
            dropdown_fg_color=BG_CARD, font=F_MONO, height=36, text_color=WHITE)
        self.exist_menu.pack(fill="x", padx=10, pady=(0,10))

        # ── Fichiers ──────────────────────────────────────────────────────
        self._files_expanded = False
        file_hdr = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=10)
        file_hdr.pack(fill="x", padx=12, pady=5)
        fh_top = ctk.CTkFrame(file_hdr, fg_color="transparent")
        fh_top.pack(fill="x", padx=12, pady=(10,10))
        ctk.CTkLabel(fh_top, text="📄  Sélection des fichiers",
                     font=F_H2, text_color=ACCENT).pack(side="left")
        self._toggle_files_btn = self._btn(fh_top, "▶  Voir les fichiers",
                                            self._toggle_files, bg="transparent",
                                            border_color=DIM, text_color=DIM, w=170,
                                            font=F_SMALL)
        self._toggle_files_btn.pack(side="right")
        self._files_inner = ctk.CTkFrame(file_hdr, fg_color="transparent")
        # hidden initially
        self._file_checks  = {}
        self._file_scroll  = None

        # ── Git options ───────────────────────────────────────────────────
        gc = self._card(self, "⚙️  Options Git")
        gg = ctk.CTkFrame(gc, fg_color="transparent")
        gg.pack(fill="x"); gg.columnconfigure((0,1), weight=1, uniform="gg")
        self._lbl(gg, "Message du commit").grid(row=0, column=0, sticky="w", padx=(0,8))
        self._lbl(gg, "Branche").grid(row=0, column=1, sticky="w")
        self.commit_msg = self._entry(gg)
        self.commit_msg.grid(row=1, column=0, sticky="ew", padx=(0,8), pady=(4,0))
        self.commit_msg.insert(0, "Initial commit")
        self.branch_e = self._entry(gg)
        self.branch_e.grid(row=1, column=1, sticky="ew", pady=(4,0))
        self.branch_e.insert(0, "main")
        self._sep(gc)
        cb = ctk.CTkFrame(gc, fg_color="transparent")
        cb.pack(fill="x")
        self.force_var = BooleanVar(value=False)
        self.init_var  = BooleanVar(value=True)
        ctk.CTkCheckBox(cb, variable=self.force_var, text="⚡ Force push",
                        font=F_SMALL, text_color=WARN, fg_color=WARN,
                        hover_color="#DDC000", checkmark_color=BG_ROOT).pack(side="left")
        ctk.CTkCheckBox(cb, variable=self.init_var, text="Initialiser git si besoin",
                        font=F_SMALL, text_color=WHITE,
                        fg_color=ACCENT, hover_color="#2edd5e").pack(side="left", padx=(20,0))

        # ── Multi-folder batch ────────────────────────────────────────────
        bc = self._card(self, "📂  Publication en lot (plusieurs projets)")
        self._batch_folders = []
        br = ctk.CTkFrame(bc, fg_color="transparent")
        br.pack(fill="x")
        self._btn(br, "➕  Ajouter des dossiers", self._add_batch,
                  bg="transparent", border_color=ACCENT2, text_color=ACCENT2).pack(side="left")
        self._btn(br, "🗑  Vider", self._clear_batch,
                  bg="transparent", border_color=ERROR_C, text_color=ERROR_C,
                  w=90).pack(side="left", padx=(8,0))
        self._batch_lbl = self._lbl(bc, "Aucun dossier ajouté")
        self._batch_lbl.pack(anchor="w", pady=(6,0))
        self._btn(bc, "🚀  Publier tous les projets", self._publish_batch,
                  w=240).pack(anchor="w", pady=(8,0))

        # ── Publish button ────────────────────────────────────────────────
        pb_frame = ctk.CTkFrame(self, fg_color="transparent")
        pb_frame.pack(fill="x", padx=12, pady=(6,4))
        self.pub_btn = ctk.CTkButton(pb_frame, text="🚀  Publier sur GitHub",
                                     height=52, font=F_BIG,
                                     fg_color=ACCENT, hover_color="#2edd5e",
                                     text_color=BG_ROOT, corner_radius=10,
                                     command=self._publish)
        self.pub_btn.pack(fill="x")
        self.progress = ctk.CTkProgressBar(self, height=5,
                                           progress_color=ACCENT, fg_color=BORDER)
        self.progress.set(0)
        self.progress.pack(fill="x", padx=12, pady=(0,16))

    # ── Helpers ───────────────────────────────────────────────────────────
    def _on_mode(self):
        if self.mode_var.get() == "new":
            self.exist_frame.pack_forget()
            self.new_frame.pack(fill="x", pady=(10,0))
        else:
            self.new_frame.pack_forget()
            self.exist_frame.pack(fill="x", pady=(10,0))

    def _browse(self):
        p = filedialog.askdirectory()
        if p:
            self.folder_e.delete(0,"end")
            self.folder_e.insert(0, p)
            self.app.cfg["last_folder"] = p
            save_cfg(self.app.cfg)
            self._analyse()

    def _analyse(self):
        folder = self.folder_e.get().strip()
        if not folder or not os.path.isdir(folder):
            self.folder_status.configure(text="⚠  Dossier invalide", text_color=ERROR_C)
            return
        log = self.app.term.log
        self.app.term.sep()
        log(f"📁  Analyse : {folder}", ACCENT2)
        runner = GitRunner(folder, log)
        is_git = runner.is_git_repo()
        total  = sum(len(f) for _,_,f in os.walk(folder)
                     if ".git" not in _)
        exts   = {}
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d not in (".git","node_modules","__pycache__","venv",".venv")]
            for f in files:
                e = Path(f).suffix.lower()
                if e: exts[e] = exts.get(e,0)+1
        top = "  ".join(f"{e}({n})" for e,n in sorted(exts.items(),key=lambda x:-x[1])[:4]) or "?"
        self.folder_status.configure(
            text=f"{'✅ Repo Git' if is_git else '⚠ Pas de repo Git'}  ·  {total} fichiers  ·  {top}",
            text_color=SUCCESS if is_git else WARN)
        if is_git:
            branch = runner.current_branch()
            url    = runner.get_remote_url()
            self.branch_e.delete(0,"end"); self.branch_e.insert(0,branch)
            if url: log(f"  Remote : {url}", WHITE)
            commits = runner.log_oneline(5)
            if commits:
                for c in commits.splitlines(): log(f"  {c}", DIM)
        name = Path(folder).name
        self.repo_name.delete(0,"end"); self.repo_name.insert(0,name)
        self._load_file_list(folder, runner)

    def _load_file_list(self, folder, runner):
        """Populate the interactive file selector."""
        self._file_checks.clear()
        if self._file_scroll:
            self._file_scroll.destroy()
        all_files = []
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d not in (".git","__pycache__","node_modules","venv",".venv","dist","build")]
            for f in files:
                rel = os.path.relpath(os.path.join(root,f), folder)
                all_files.append(rel)
        if not all_files: return
        self._file_scroll = ctk.CTkScrollableFrame(
            self._files_inner, fg_color=BG_INPUT, corner_radius=6, height=200)
        self._file_scroll.pack(fill="x", padx=0, pady=(6,8))
        for f in sorted(all_files)[:150]:
            var = BooleanVar(value=True)
            ctk.CTkCheckBox(self._file_scroll, variable=var, text=f,
                            font=F_MONO_SM, text_color=WHITE,
                            fg_color=ACCENT, hover_color="#2edd5e",
                            checkmark_color=BG_ROOT).pack(anchor="w", pady=1)
            self._file_checks[f] = var
        # Select all / none row
        sa_row = ctk.CTkFrame(self._files_inner, fg_color="transparent")
        sa_row.pack(fill="x", pady=(0,6))
        self._btn(sa_row, "✓ Tout",  lambda: [v.set(True)  for v in self._file_checks.values()],
                  bg="transparent", border_color=DIM, text_color=DIM, w=80, font=F_SMALL).pack(side="left")
        self._btn(sa_row, "✗ Aucun", lambda: [v.set(False) for v in self._file_checks.values()],
                  bg="transparent", border_color=DIM, text_color=DIM, w=80, font=F_SMALL).pack(side="left", padx=(6,0))
        ctk.CTkLabel(sa_row, text=f"{len(all_files)} fichiers détectés",
                     font=F_SMALL, text_color=DIM).pack(side="right")

    def _toggle_files(self):
        self._files_expanded = not self._files_expanded
        if self._files_expanded:
            self._files_inner.pack(fill="x", padx=12, pady=(0,12))
            self._toggle_files_btn.configure(text="▼  Masquer les fichiers")
        else:
            self._files_inner.pack_forget()
            self._toggle_files_btn.configure(text="▶  Voir les fichiers")

    def _selected_files(self):
        return [f for f, v in self._file_checks.items() if v.get()]

    def _add_batch(self):
        paths = filedialog.askdirectory()
        if paths and paths not in self._batch_folders:
            self._batch_folders.append(paths)
            self._batch_lbl.configure(
                text="\n".join(f"• {p}" for p in self._batch_folders),
                text_color=WHITE)

    def _clear_batch(self):
        self._batch_folders.clear()
        self._batch_lbl.configure(text="Aucun dossier ajouté", text_color=DIM)

    def _publish_batch(self):
        if not self._batch_folders:
            self.app.term.log("⚠  Aucun dossier en lot", WARN); return
        for folder in self._batch_folders:
            self.folder_e.delete(0,"end")
            self.folder_e.insert(0, folder)
            self._publish()
            time.sleep(0.5)

    def _set_prog(self, v):
        self.after(0, lambda: self.progress.set(v))

    # ── PUBLISH ───────────────────────────────────────────────────────────
    def _publish(self):
        if not self.app.api:
            self.app.term.log("❌  Connecte-toi d'abord (onglet Auth)", ERROR_C); return
        folder = self.folder_e.get().strip()
        if not folder or not os.path.isdir(folder):
            self.app.term.log("❌  Dossier invalide", ERROR_C); return
        branch = self.branch_e.get().strip() or "main"
        commit = self.commit_msg.get().strip() or "Initial commit"
        mode   = self.mode_var.get()
        if mode=="new" and not self.repo_name.get().strip():
            self.app.term.log("❌  Entre un nom de dépôt", ERROR_C); return

        self.pub_btn.configure(state="disabled", text="⏳  Publication…")
        threading.Thread(target=self._publish_worker,
                         args=(folder,branch,commit,mode), daemon=True).start()

    def _publish_worker(self, folder, branch, commit_msg, mode):
        log   = self.app.term.log
        api   = self.app.api
        user  = self.app.user
        token = self.app.cfg.get("token","")
        force = self.force_var.get()
        try:
            runner = GitRunner(folder, log)
            self._set_prog(0.1)
            if not runner.is_git_repo():
                if self.init_var.get(): runner.init()
                else: raise RuntimeError("Pas de repo git")

            self._set_prog(0.25)
            if mode=="new":
                name     = re.sub(r"[^\w\-.]","-", self.repo_name.get().strip())
                desc     = self.repo_desc.get().strip()
                private  = self.private_var.get()
                gi       = self.gitignore_var.get()
                lic      = self.license_var.get()
                log(f"🌐  Création du dépôt « {name} »…", ACCENT2)
                data     = api.create_repo(name,desc,private,gi,lic)
                raw_url  = data["clone_url"]
                html_url = data["html_url"]
                log(f"  ✅ {html_url}", SUCCESS)
            else:
                selected = self.exist_var.get()
                name     = selected.split("/")[-1]
                raw_url  = f"https://github.com/{selected}.git"
                html_url = f"https://github.com/{selected}"
                log(f"🌐  Dépôt cible : {html_url}", ACCENT2)

            auth_url = raw_url.replace("https://", f"https://{token}@")
            self._set_prog(0.45)
            runner.set_remote(auth_url)

            self._set_prog(0.6)
            selected_files = self._selected_files() if self._file_checks else []
            if selected_files and len(selected_files) < len(self._file_checks):
                log(f"📝  Stage de {len(selected_files)} fichiers sélectionnés…", ACCENT2)
                runner.add_files(selected_files)
            else:
                log("📝  Stage de tous les fichiers…", ACCENT2)
                runner.add_all()

            if runner.status_short() or not runner.has_commits():
                runner.ensure_identity(user)
                runner.commit(commit_msg)
            else:
                log("  Rien à committer", DIM)

            self._set_prog(0.8)
            runner.branch_rename(branch)
            log(f"⬆️  Push → origin/{branch}…", ACCENT2)
            runner.push(branch, force=force)

            self._set_prog(1.0)
            self.app.term.sep()
            log(f"🎉  Succès !  {html_url}", SUCCESS)
            add_hist(folder, name, html_url, branch, "push")
            self.app.refresh_history()
            if HAS_NOTIFY:
                try: _notif.notify(title="GitPublisher",message=f"✅ {name} publié !",timeout=5)
                except: pass
            self.after(0, lambda: self.pub_btn.configure(text="✅  Publié ! Republier"))
        except Exception as e:
            log(f"❌  {e}", ERROR_C)
            self.after(0, lambda: self.pub_btn.configure(text="🚀  Publier sur GitHub"))
        finally:
            self.after(0, lambda: self.pub_btn.configure(state="normal"))

    def update_repos(self, repos):
        names = [r["full_name"] for r in repos]
        self.exist_menu.configure(values=names or ["Aucun repo"])

# ─────────────────────────────────────────────────────────────────────────────
#  TAB: MES REPOS
# ─────────────────────────────────────────────────────────────────────────────
class ReposTab(ctk.CTkFrame, WidgetMixin):
    def __init__(self, parent, app, **kw):
        super().__init__(parent, fg_color=BG_ROOT, **kw)
        self.app   = app
        self._repos= []

        # Top bar
        top = ctk.CTkFrame(self, fg_color=BG_PANEL, corner_radius=0, height=48)
        top.pack(fill="x"); top.pack_propagate(False)
        ctk.CTkLabel(top, text="Mes dépôts GitHub", font=F_H2,
                     text_color=WHITE).pack(side="left", padx=16, pady=12)
        self._btn(top, "🔄  Actualiser", self._refresh,
                  bg="transparent", border_color=ACCENT2, text_color=ACCENT2,
                  w=130, font=F_SMALL).pack(side="right", padx=12, pady=8)

        # Search
        sr = ctk.CTkFrame(self, fg_color=BG_PANEL, height=44)
        sr.pack(fill="x", padx=12, pady=(6,0))
        self.search_e = ctk.CTkEntry(sr, placeholder_text="🔍  Rechercher un dépôt…",
                                     height=36, font=F_BODY,
                                     fg_color=BG_INPUT, border_color=BORDER)
        self.search_e.pack(fill="x", pady=4)
        self.search_e.bind("<KeyRelease>", lambda _: self._render())

        # Filter
        fr = ctk.CTkFrame(self, fg_color=BG_ROOT)
        fr.pack(fill="x", padx=12, pady=(4,0))
        self.filter_var = StringVar(value="Tous")
        for val in ["Tous","Public","Privé","Archivé"]:
            ctk.CTkRadioButton(fr, text=val, variable=self.filter_var, value=val,
                               font=F_SMALL, text_color=WHITE,
                               fg_color=ACCENT, hover_color="#2edd5e",
                               command=self._render).pack(side="left", padx=(0,16))

        self.scroll = ctk.CTkScrollableFrame(self, fg_color=BG_ROOT)
        self.scroll.pack(fill="both", expand=True)
        self.empty_lbl = ctk.CTkLabel(self.scroll,
                                      text="Connecte-toi pour voir tes dépôts.",
                                      font=F_BODY, text_color=DIM)
        self.empty_lbl.pack(pady=60)

    def set_repos(self, repos):
        self._repos = repos
        self._render()

    def _refresh(self):
        if not self.app.api:
            self.app.term.log("⚠  Connecte-toi d'abord", WARN); return
        threading.Thread(target=self._load, daemon=True).start()

    def _load(self):
        try:
            repos = self.app.api.list_repos()
            self.app.repos = repos
            self.app.publish_tab.update_repos(repos)
            self.after(0, lambda: self.set_repos(repos))
            self.app.term.log(f"🔄  {len(repos)} dépôts chargés", SUCCESS)
        except Exception as e:
            self.app.term.log(f"❌  {e}", ERROR_C)

    def _render(self):
        for w in self.scroll.winfo_children():
            if w != self.empty_lbl: w.destroy()
        q   = self.search_e.get().strip().lower()
        flt = self.filter_var.get()
        repos = [r for r in self._repos
                 if (not q or q in r["name"].lower() or q in (r.get("description") or "").lower())
                 and (flt=="Tous"
                      or (flt=="Public"  and not r["private"] and not r.get("archived"))
                      or (flt=="Privé"   and r["private"])
                      or (flt=="Archivé" and r.get("archived")))]
        if not repos:
            self.empty_lbl.pack(pady=60); return
        self.empty_lbl.pack_forget()
        for repo in repos:
            self._repo_row(self.scroll, repo)

    def _repo_row(self, parent, repo):
        row = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=8)
        row.pack(fill="x", padx=10, pady=3)
        row.columnconfigure(1, weight=1)

        # Lock/archive badge
        badge_txt = "🔒" if repo["private"] else "🌐"
        if repo.get("archived"): badge_txt = "📦"
        ctk.CTkLabel(row, text=badge_txt, font=F_BODY,
                     width=30).grid(row=0, column=0, rowspan=2, padx=(10,8), pady=8)

        ctk.CTkLabel(row, text=repo["name"], font=F_H2,
                     text_color=WHITE, anchor="w").grid(row=0, column=1, sticky="w", pady=(8,0))

        meta = f"⭐ {repo.get('stargazers_count',0)}  🍴 {repo.get('forks_count',0)}  👁 {repo.get('watchers_count',0)}"
        desc = (repo.get("description") or "Pas de description")[:60]
        ctk.CTkLabel(row, text=f"{desc}  ·  {meta}",
                     font=F_SMALL, text_color=DIM, anchor="w").grid(
                         row=1, column=1, sticky="w", pady=(0,8))

        # Actions
        actions = ctk.CTkFrame(row, fg_color="transparent")
        actions.grid(row=0, column=2, rowspan=2, padx=(0,8))

        if not repo.get("archived"):
            self._btn(actions, "✏️", lambda r=repo: self._rename(r),
                      bg="transparent", border_color=DIM, text_color=ACCENT2,
                      w=34, font=F_SMALL).pack(side="left", padx=2)
            vis_ico = "🌐" if repo["private"] else "🔒"
            self._btn(actions, vis_ico, lambda r=repo: self._toggle_vis(r),
                      bg="transparent", border_color=DIM, text_color=WHITE,
                      w=34, font=F_SMALL).pack(side="left", padx=2)
            self._btn(actions, "📦", lambda r=repo: self._archive(r),
                      bg="transparent", border_color=DIM, text_color=WARN,
                      w=34, font=F_SMALL).pack(side="left", padx=2)
            self._btn(actions, "🏷", lambda r=repo: self._release_dialog(r),
                      bg="transparent", border_color=DIM, text_color=ACCENT,
                      w=34, font=F_SMALL).pack(side="left", padx=2)
        self._btn(actions, "🗑", lambda r=repo: self._delete(r),
                  bg="transparent", border_color=ERROR_C, text_color=ERROR_C,
                  w=34, font=F_SMALL).pack(side="left", padx=2)

    def _rename(self, repo):
        dlg = ctk.CTkInputDialog(text=f"Nouveau nom pour « {repo['name']} » :",
                                  title="Renommer")
        name = dlg.get_input()
        if not name: return
        threading.Thread(target=self._do_rename, args=(repo,name), daemon=True).start()

    def _do_rename(self, repo, name):
        try:
            self.app.api.rename_repo(repo["owner"]["login"], repo["name"], name)
            self.app.term.log(f"✅  Renommé en « {name} »", SUCCESS)
            self._load()
        except Exception as e:
            self.app.term.log(f"❌  {e}", ERROR_C)

    def _toggle_vis(self, repo):
        action = "public" if repo["private"] else "privé"
        if not self._confirm_dialog("Visibilité", f"Rendre « {repo['name']} » {action} ?"):
            return
        threading.Thread(target=self._do_vis, args=(repo,), daemon=True).start()

    def _do_vis(self, repo):
        try:
            self.app.api.set_visibility(repo["owner"]["login"], repo["name"], not repo["private"])
            self.app.term.log(f"✅  Visibilité modifiée", SUCCESS)
            self._load()
        except Exception as e:
            self.app.term.log(f"❌  {e}", ERROR_C)

    def _archive(self, repo):
        if not self._confirm_dialog("Archiver", f"Archiver « {repo['name']} » (lecture seule) ?"):
            return
        threading.Thread(target=lambda: self._do_archive(repo), daemon=True).start()

    def _do_archive(self, repo):
        try:
            self.app.api.archive_repo(repo["owner"]["login"], repo["name"])
            self.app.term.log(f"✅  Archivé", SUCCESS); self._load()
        except Exception as e:
            self.app.term.log(f"❌  {e}", ERROR_C)

    def _delete(self, repo):
        if not self._confirm_dialog("⚠️ Supprimer",
            f"Supprimer DÉFINITIVEMENT « {repo['name']} » ?\nCette action est irréversible."):
            return
        threading.Thread(target=lambda: self._do_delete(repo), daemon=True).start()

    def _do_delete(self, repo):
        try:
            self.app.api.delete_repo(repo["owner"]["login"], repo["name"])
            self.app.term.log(f"🗑  « {repo['name']} » supprimé", WARN); self._load()
        except Exception as e:
            self.app.term.log(f"❌  {e}", ERROR_C)

    def _release_dialog(self, repo):
        win = ctk.CTkToplevel(self)
        win.title(f"Créer une release — {repo['name']}")
        win.geometry("480x380")
        win.configure(fg_color=BG_CARD)
        win.grab_set()
        ctk.CTkLabel(win, text=f"🏷  Release pour {repo['name']}",
                     font=F_H2, text_color=ACCENT).pack(padx=20, pady=(16,4), anchor="w")
        def row(lbl, placeholder, show=""):
            ctk.CTkLabel(win, text=lbl, font=F_SMALL, text_color=DIM).pack(anchor="w", padx=20)
            e = ctk.CTkEntry(win, height=36, font=F_MONO,
                             placeholder_text=placeholder,
                             fg_color=BG_INPUT, border_color=BORDER,
                             border_width=1, show=show)
            e.pack(fill="x", padx=20, pady=(2,8))
            return e
        tag_e  = row("Tag (ex: v1.0.0)", "v1.0.0")
        name_e = row("Nom de la release", "Version 1.0.0")
        ctk.CTkLabel(win, text="Notes de release", font=F_SMALL, text_color=DIM).pack(anchor="w", padx=20)
        body_e = ctk.CTkTextbox(win, height=90, font=F_MONO,
                                fg_color=BG_INPUT, border_color=BORDER, border_width=1)
        body_e.pack(fill="x", padx=20, pady=(2,8))
        pre_var = BooleanVar(value=False)
        ctk.CTkCheckBox(win, variable=pre_var, text="Pre-release",
                        font=F_SMALL, text_color=WHITE,
                        fg_color=ACCENT, hover_color="#2edd5e").pack(anchor="w", padx=20)
        def create():
            owner = repo["owner"]["login"]
            threading.Thread(target=self._do_release,
                args=(owner,repo["name"],tag_e.get(),name_e.get(),
                      body_e.get("1.0","end"),pre_var.get(),win),
                daemon=True).start()
        ctk.CTkButton(win, text="🚀  Créer la release", fg_color=ACCENT,
                      hover_color="#2edd5e", text_color=BG_ROOT,
                      font=F_BIG, command=create).pack(pady=12, padx=20, fill="x")

    def _do_release(self, owner, repo, tag, name, body, pre, win):
        try:
            self.app.api.create_release(owner, repo, tag, name, body.strip(), pre)
            self.app.term.log(f"🏷  Release {tag} créée !", SUCCESS)
            self.after(0, win.destroy)
        except Exception as e:
            self.app.term.log(f"❌  {e}", ERROR_C)

# ─────────────────────────────────────────────────────────────────────────────
#  TAB: README GENERATOR
# ─────────────────────────────────────────────────────────────────────────────
class ReadmeTab(ctk.CTkFrame, WidgetMixin):
    def __init__(self, parent, app, **kw):
        super().__init__(parent, fg_color=BG_ROOT, **kw)
        self.app = app

        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        # Left: form
        left = ctk.CTkScrollableFrame(self, fg_color=BG_ROOT, corner_radius=0)
        left.grid(row=0, column=0, sticky="nsew")

        ctk.CTkLabel(left, text="📝  Générateur de README",
                     font=F_H2, text_color=ACCENT).pack(anchor="w", padx=14, pady=(12,6))

        fc = self._card(left, "📋  Infos principales")
        def lbl_entry(parent, label, ph=""):
            ctk.CTkLabel(parent, text=label, font=F_SMALL,
                         text_color=DIM).pack(anchor="w", pady=(4,1))
            e = ctk.CTkEntry(parent, height=34, font=F_BODY,
                             placeholder_text=ph,
                             fg_color=BG_INPUT, border_color=BORDER, border_width=1)
            e.pack(fill="x")
            return e
        self.r_title   = lbl_entry(fc, "Titre du projet", "MonProjet")
        self.r_tagline = lbl_entry(fc, "Tagline", "Un outil incroyable 🚀")
        self.r_desc    = lbl_entry(fc, "Description courte")

        tc = self._card(left, "🛠  Sections")
        self.r_install = lbl_entry(tc, "Installation", "pip install -r requirements.txt")
        ctk.CTkLabel(tc, text="Usage", font=F_SMALL, text_color=DIM).pack(anchor="w", pady=(8,1))
        self.r_usage = ctk.CTkTextbox(tc, height=70, font=F_MONO,
                                      fg_color=BG_INPUT, border_color=BORDER, border_width=1)
        self.r_usage.pack(fill="x")
        self.r_contribs = lbl_entry(tc, "Contributions", "Pull requests bienvenues !")
        self.r_author   = lbl_entry(tc, "Auteur", "Zxldrok")

        bc = self._card(left, "🏷  Badges automatiques")
        self.badge_vars = {}
        badges = [("Python","Python version"),("License","Licence"),
                  ("Stars","GitHub stars"),("Issues","Issues ouvertes"),
                  ("Version","Dernière version")]
        for key, lbl in badges:
            var = BooleanVar(value=True)
            ctk.CTkCheckBox(bc, variable=var, text=lbl, font=F_SMALL,
                            text_color=WHITE, fg_color=ACCENT,
                            hover_color="#2edd5e").pack(anchor="w", pady=1)
            self.badge_vars[key] = var

        lc = self._card(left, "📄  Licence & extras")
        self.r_license = lbl_entry(lc, "Licence","MIT")
        self.r_github  = lbl_entry(lc, "URL GitHub","https://github.com/user/repo")

        row = ctk.CTkFrame(left, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(4,12))
        self._btn(row, "✨  Générer le README", self._generate,
                  w=200).pack(side="left")
        self._btn(row, "💾  Sauvegarder fichier", self._save_file,
                  bg="transparent", border_color=ACCENT2, text_color=ACCENT2,
                  w=200).pack(side="left", padx=(10,0))

        # Right: preview
        right = ctk.CTkFrame(self, fg_color=BG_PANEL, corner_radius=0)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=1)
        phdr = ctk.CTkFrame(right, fg_color=BG_CARD, height=34, corner_radius=0)
        phdr.pack(fill="x"); phdr.pack_propagate(False)
        ctk.CTkLabel(phdr, text="👁  Aperçu (Markdown brut)",
                     font=F_H2, text_color=ACCENT).pack(side="left", padx=12, pady=6)
        self.preview = ctk.CTkTextbox(right, font=F_MONO_SM,
                                      fg_color=BG_TERM, text_color=WHITE,
                                      corner_radius=0, border_width=0, wrap="word")
        self.preview.pack(fill="both", expand=True)
        self._generated_md = ""

    def _generate(self):
        title   = self.r_title.get().strip()   or "Mon Projet"
        tagline = self.r_tagline.get().strip()
        desc    = self.r_desc.get().strip()
        install = self.r_install.get().strip()
        usage   = self.r_usage.get("1.0","end").strip()
        contrib = self.r_contribs.get().strip()
        author  = self.r_author.get().strip()  or "Zxldrok"
        license_= self.r_license.get().strip() or "MIT"
        github  = self.r_github.get().strip()
        gh_user = github.rstrip("/").split("/")[-2] if "/" in github else "user"
        gh_repo = github.rstrip("/").split("/")[-1] if "/" in github else title.replace(" ","-")

        badges = []
        if self.badge_vars["Python"].get():
            badges.append(f"![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=for-the-badge&logo=python)")
        if self.badge_vars["License"].get():
            badges.append(f"![License](https://img.shields.io/badge/license-{license_}-green?style=for-the-badge)")
        if github and self.badge_vars["Stars"].get():
            badges.append(f"![Stars](https://img.shields.io/github/stars/{gh_user}/{gh_repo}?style=for-the-badge)")
        if github and self.badge_vars["Issues"].get():
            badges.append(f"![Issues](https://img.shields.io/github/issues/{gh_user}/{gh_repo}?style=for-the-badge)")
        if github and self.badge_vars["Version"].get():
            badges.append(f"![Version](https://img.shields.io/github/v/release/{gh_user}/{gh_repo}?style=for-the-badge)")

        md = f"<div align=\"center\">\n\n# {title}\n"
        if tagline: md += f"\n**{tagline}**\n"
        if badges:  md += "\n" + "  ".join(badges) + "\n"
        md += "\n</div>\n\n---\n\n"
        if desc:    md += f"## 📖  À propos\n\n{desc}\n\n"
        if install: md += f"## 📦  Installation\n\n```bash\n{install}\n```\n\n"
        if usage:   md += f"## 🚀  Utilisation\n\n```\n{usage}\n```\n\n"
        if contrib: md += f"## 🤝  Contributions\n\n{contrib}\n\n"
        md += f"## 📄  Licence\n\nDisponible sous licence **{license_}**.\n\n"
        md += f"---\n\n<div align=\"center\">\n\nFait avec ❤️ par **{author}**\n\n</div>\n"

        self._generated_md = md
        self.preview.configure(state="normal")
        self.preview.delete("1.0","end")
        self.preview.insert("1.0", md)
        self.preview.configure(state="disabled")
        self.app.term.log("📝  README généré !", SUCCESS)

    def _save_file(self):
        if not self._generated_md:
            self._generate()
        path = filedialog.asksaveasfilename(
            defaultextension=".md", filetypes=[("Markdown","*.md"),("All","*")],
            initialfile="README.md")
        if path:
            Path(path).write_text(self._generated_md, "utf-8")
            self.app.term.log(f"💾  README sauvegardé : {path}", SUCCESS)

# ─────────────────────────────────────────────────────────────────────────────
#  TAB: HISTORIQUE
# ─────────────────────────────────────────────────────────────────────────────
class HistoryTab(ctk.CTkFrame, WidgetMixin):
    def __init__(self, parent, app, **kw):
        super().__init__(parent, fg_color=BG_ROOT, **kw)
        self.app = app
        top = ctk.CTkFrame(self, fg_color=BG_PANEL, corner_radius=0, height=48)
        top.pack(fill="x"); top.pack_propagate(False)
        ctk.CTkLabel(top, text="Historique des publications",
                     font=F_H2, text_color=WHITE).pack(side="left", padx=16, pady=12)
        self._btn(top, "🗑  Effacer", self._clear,
                  bg="transparent", border_color=ERROR_C, text_color=ERROR_C,
                  w=90, font=F_SMALL).pack(side="right", padx=12, pady=8)
        sr = ctk.CTkFrame(self, fg_color=BG_PANEL, height=44)
        sr.pack(fill="x", padx=12, pady=(4,0))
        self.search_e = ctk.CTkEntry(sr, placeholder_text="🔍  Rechercher…",
                                     height=36, font=F_BODY,
                                     fg_color=BG_INPUT, border_color=BORDER)
        self.search_e.pack(fill="x", pady=4)
        self.search_e.bind("<KeyRelease>", lambda _: self.refresh())
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=BG_ROOT)
        self.scroll.pack(fill="both", expand=True)
        self.empty = ctk.CTkLabel(self.scroll,
                                  text="Aucune publication dans l'historique.",
                                  font=F_BODY, text_color=DIM)
        self.empty.pack(pady=60)

    def refresh(self):
        for w in self.scroll.winfo_children():
            if w != self.empty: w.destroy()
        items = load_hist()
        q = self.search_e.get().strip().lower()
        if q: items = [i for i in items if q in i.get("repo","").lower()
                                        or q in i.get("folder","").lower()]
        if not items:
            self.empty.pack(pady=60); return
        self.empty.pack_forget()
        for entry in items:
            row = ctk.CTkFrame(self.scroll, fg_color=BG_CARD, corner_radius=8)
            row.pack(fill="x", padx=10, pady=3)
            row.columnconfigure(1, weight=1)
            ctk.CTkLabel(row, text="🚀", font=F_BODY, width=30).grid(
                row=0, column=0, rowspan=2, padx=(10,8), pady=8)
            ctk.CTkLabel(row, text=entry.get("repo","?"), font=F_H2,
                         text_color=WHITE, anchor="w").grid(row=0, column=1, sticky="w", pady=(8,0))
            meta = f"📅 {entry.get('date','')}  ·  🌿 {entry.get('branch','')}  ·  📁 {entry.get('folder','')[:40]}"
            ctk.CTkLabel(row, text=meta, font=F_SMALL,
                         text_color=DIM, anchor="w").grid(row=1, column=1, sticky="w", pady=(0,8))
            acts = ctk.CTkFrame(row, fg_color="transparent")
            acts.grid(row=0, column=2, rowspan=2, padx=(0,8))
            url = entry.get("url","")
            folder = entry.get("folder","")
            if url:
                import subprocess as _sp
                self._btn(acts, "🌐", lambda u=url: _sp.Popen(["start","",u],shell=True),
                          bg="transparent", border_color=ACCENT2, text_color=ACCENT2,
                          w=34, font=F_SMALL).pack(side="left", padx=2)
            if folder and os.path.isdir(folder):
                self._btn(acts, "📁", lambda f=folder: os.startfile(f),
                          bg="transparent", border_color=DIM, text_color=DIM,
                          w=34, font=F_SMALL).pack(side="left", padx=2)
                self._btn(acts, "↺", lambda f=folder: self._re_publish(f),
                          bg="transparent", border_color=ACCENT, text_color=ACCENT,
                          w=34, font=F_SMALL).pack(side="left", padx=2)

    def _re_publish(self, folder):
        self.app.publish_tab.folder_e.delete(0,"end")
        self.app.publish_tab.folder_e.insert(0, folder)
        self.app.tabs.set("🚀  Publier")

    def _clear(self):
        save_hist([])
        self.refresh()

# ─────────────────────────────────────────────────────────────────────────────
#  TAB: AUTH  (compact header card)
# ─────────────────────────────────────────────────────────────────────────────
class AuthBar(ctk.CTkFrame, WidgetMixin):
    """Persistent auth strip at the top of the window."""
    def __init__(self, parent, app, **kw):
        super().__init__(parent, fg_color=BG_PANEL, corner_radius=0,
                         height=56, **kw)
        self.app = app
        self.pack_propagate(False)
        # Token entry
        ctk.CTkLabel(self, text="Token:", font=F_SMALL,
                     text_color=DIM).pack(side="left", padx=(16,4))
        self.tok_e = ctk.CTkEntry(self, show="•", width=240, height=32,
                                   font=F_MONO, fg_color=BG_INPUT,
                                   border_color=BORDER, border_width=1,
                                   placeholder_text="ghp_…")
        self.tok_e.pack(side="left", pady=12)
        self._btn(self, "Connexion", self._login, w=100,
                  font=F_SMALL).pack(side="left", padx=(8,0))
        self._show_var = BooleanVar(value=False)
        ctk.CTkCheckBox(self, variable=self._show_var, text="👁",
                        width=36, font=F_SMALL, text_color=DIM,
                        fg_color=ACCENT, hover_color="#2edd5e",
                        command=lambda: self.tok_e.configure(
                            show="" if self._show_var.get() else "•")).pack(side="left", padx=4)
        self.badge = ctk.CTkLabel(self, text="⚫  Non connecté",
                                   font=F_SMALL, text_color=DIM)
        self.badge.pack(side="right", padx=16)
        # Auto-fill token
        if app.cfg.get("token"):
            self.tok_e.insert(0, app.cfg["token"])

    def _login(self):
        token = self.tok_e.get().strip()
        if not token: return
        self.badge.configure(text="⏳  Connexion…", text_color=WARN)
        threading.Thread(target=self._do, args=(token,), daemon=True).start()

    def _do(self, token):
        try:
            api  = GitHubAPI(token)
            user = api.get_user()
            self.app.api  = api
            self.app.user = user
            self.app.cfg["token"] = token
            save_cfg(self.app.cfg)
            name = user["login"]
            self.after(0, lambda: self.badge.configure(
                text=f"✅  @{name}", text_color=SUCCESS))
            self.app.term.log(f"✅  Connecté : @{name}", SUCCESS)
            repos = api.list_repos()
            self.app.repos = repos
            self.after(0, lambda: self.app.publish_tab.update_repos(repos))
            self.after(0, lambda: self.app.repos_tab.set_repos(repos))
            self.app.term.log(f"  {len(repos)} dépôts chargés", DIM)
        except Exception as e:
            self.after(0, lambda: self.badge.configure(
                text=f"❌  Erreur", text_color=ERROR_C))
            self.app.term.log(f"❌  {e}", ERROR_C)

# ─────────────────────────────────────────────────────────────────────────────
#  MAIN APP
# ─────────────────────────────────────────────────────────────────────────────
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        init_fonts()
        self.title("GitPublisher v2  —  by Zxldrok")
        self.geometry("1100x760")
        self.minsize(900, 640)
        self.configure(fg_color=BG_ROOT)
        try:
            ico = BASE_DIR/"logo"/"git.ico"
            if ico.exists(): self.iconbitmap(str(ico))
        except: pass

        self.cfg   = load_cfg()
        self.api   = None
        self.user  = None
        self.repos = []

        self._build()
        # Keyboard shortcut: Ctrl+Enter → publish
        self.bind("<Control-Return>", lambda _: self.publish_tab._publish())
        # Auto-login
        if self.cfg.get("token"):
            threading.Thread(target=self.auth_bar._do,
                             args=(self.cfg["token"],), daemon=True).start()

    def _build(self):
        # ── Header ────────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color=BG_PANEL, corner_radius=0, height=56)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        ctk.CTkFrame(hdr, fg_color=ACCENT, corner_radius=0, height=2).pack(
            fill="x", side="bottom")
        ctk.CTkLabel(hdr, text="◆ GitPublisher",
                     font=F_TITLE, text_color=ACCENT).pack(side="left", padx=20, pady=12)
        ctk.CTkLabel(hdr, text="Ctrl+Enter = Publier",
                     font=F_SMALL, text_color=DIM).pack(side="right", padx=20)

        # ── Auth bar ──────────────────────────────────────────────────────
        self.auth_bar = AuthBar(self, self)
        self.auth_bar.pack(fill="x")
        ctk.CTkFrame(self, fg_color=BORDER, corner_radius=0, height=1).pack(fill="x")

        # ── Main layout ───────────────────────────────────────────────────
        body = ctk.CTkFrame(self, fg_color=BG_ROOT)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)

        # Left: tabs
        left = ctk.CTkFrame(body, fg_color=BG_ROOT, corner_radius=0)
        left.grid(row=0, column=0, sticky="nsew")
        left.rowconfigure(1, weight=1)

        self.tabs = ctk.CTkTabview(
            left, fg_color=BG_PANEL,
            segmented_button_fg_color=BG_CARD,
            segmented_button_selected_color=ACCENT,
            segmented_button_selected_hover_color="#2edd5e",
            segmented_button_unselected_color=BG_CARD,
            segmented_button_unselected_hover_color="#1A2E1A",
            text_color=WHITE, border_width=0)
        self.tabs.pack(fill="both", expand=True, padx=0, pady=0)

        for name in ["🚀  Publier","🗃️  Mes Repos","📝  README","📚  Historique"]:
            self.tabs.add(name)

        self.publish_tab = PublishTab(self.tabs.tab("🚀  Publier"), self)
        self.publish_tab.pack(fill="both", expand=True)

        self.repos_tab = ReposTab(self.tabs.tab("🗃️  Mes Repos"), self)
        self.repos_tab.pack(fill="both", expand=True)

        self.readme_tab = ReadmeTab(self.tabs.tab("📝  README"), self)
        self.readme_tab.pack(fill="both", expand=True)

        self.history_tab = HistoryTab(self.tabs.tab("📚  Historique"), self)
        self.history_tab.pack(fill="both", expand=True)

        # Tab change hook
        self.tabs.configure(command=self._on_tab)

        # Right: terminal
        self.term = Terminal(body)
        self.term.grid(row=0, column=1, sticky="nsew")
        self.term.log("◆ GitPublisher v2 prêt.", ACCENT)
        self.term.log("  Entre ton token et appuie sur Connexion.", DIM)
        self.term.sep()

    def _on_tab(self):
        t = self.tabs.get()
        if "Historique" in t: self.history_tab.refresh()

    def refresh_history(self):
        self.after(0, self.history_tab.refresh)

# ─────────────────────────────────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
def main():
    if not HAS_REQUESTS:
        subprocess.run([sys.executable,"-m","pip","install","requests","plyer","--quiet"],
                       creationflags=subprocess.CREATE_NO_WINDOW if sys.platform=="win32" else 0)
    App().mainloop()

if __name__ == "__main__":
    main()
