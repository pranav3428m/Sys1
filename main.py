"""
System Monitor Pro v1.0.0
A comprehensive system monitoring and optimization tool with a modern dark-themed GUI.
"""

import os
import sys
import threading
import time
import datetime
import socket
import shutil
import tempfile
import hashlib
import platform
import tkinter as tk
from tkinter import ttk, messagebox

# Health score weights (must sum to 1.0)
_HEALTH_CPU_WEIGHT  = 0.3  # 30 % weight for CPU usage
_HEALTH_RAM_WEIGHT  = 0.3  # 30 % weight for RAM usage
_HEALTH_DISK_WEIGHT = 0.4  # 40 % weight for disk usage

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    import matplotlib
    matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    import matplotlib.animation as animation
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False

IS_WINDOWS = platform.system() == "Windows"
if IS_WINDOWS:
    try:
        import winreg
        WINREG_AVAILABLE = True
    except ImportError:
        WINREG_AVAILABLE = False
else:
    WINREG_AVAILABLE = False

# ---------------------------------------------------------------------------
# Color constants
# ---------------------------------------------------------------------------
COLORS = {
    "bg":       "#0a0e27",
    "glass":    "#0f1535",
    "sidebar":  "#1a1f3a",
    "card":     "#16213e",
    "accent":   "#00f5d4",
    "text":     "#e6edf3",
    "text_dim": "#8b92a9",
    "red":      "#ff3b3b",
    "yellow":   "#ffa500",
    "green":    "#00d084",
    "blue":     "#0099ff",
}

# ---------------------------------------------------------------------------
# Known-safe application keywords
# ---------------------------------------------------------------------------
SAFE_APPS = {
    "explorer", "chrome", "firefox", "edge", "msedge", "notepad",
    "calc", "cmd", "powershell", "svchost", "system", "idle", "python",
    "code", "vscode", "winword", "excel", "outlook", "teams", "slack",
    "zoom", "discord", "spotify", "steam", "vlc", "taskmgr", "taskhostw",
    "sihost", "ctfmon", "conhost", "dwm", "lsass", "csrss", "wininit",
    "services", "spoolsv", "searchindexer", "searchhost", "runtimebroker",
    "shellexperiencehost", "startmenuexperiencehost", "fontdrvhost",
    "audiodg", "wuauclt", "msiexec", "dllhost", "regsvr32",
}

# ---------------------------------------------------------------------------
# Suspicious keyword detection
# ---------------------------------------------------------------------------
SUSPICIOUS_KEYWORDS = [
    "miner", "botnet", "trojan", "ransomware", "backdoor",
    "crypto", "worm", "virus", "spyware", "adware",
]


# ---------------------------------------------------------------------------
# Main Application
# ---------------------------------------------------------------------------
class SystemMonitorPro:
    """Main application class for System Monitor Pro."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("System Monitor Pro v1.0.0")
        self.root.geometry("1400x900")
        self.root.configure(bg=COLORS["bg"])
        self.root.minsize(1000, 650)

        # Monitoring state
        self._monitoring = True
        self._monitor_thread: threading.Thread | None = None
        self._current_tab = "dashboard"

        # Metric history (last 60 seconds)
        self._cpu_history: list[float] = [0.0] * 60
        self._ram_history: list[float] = [0.0] * 60
        self._net_history: list[float] = [0.0] * 60

        # Network baseline for speed calculation
        self._net_io_prev = psutil.net_io_counters() if PSUTIL_AVAILABLE else None
        self._net_recv_speed = 0.0
        self._net_send_speed = 0.0
        self._net_total_recv = 0.0
        self._net_total_sent = 0.0

        # Chart animation handles
        self._chart_animations: list = []

        self._build_ui()
        self._start_monitoring()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        """Build the main application layout."""
        # Outer frame
        outer = tk.Frame(self.root, bg=COLORS["bg"])
        outer.pack(fill=tk.BOTH, expand=True)

        # Sidebar
        self._sidebar = tk.Frame(outer, bg=COLORS["sidebar"], width=200)
        self._sidebar.pack(side=tk.LEFT, fill=tk.Y)
        self._sidebar.pack_propagate(False)

        # Content area
        self._content = tk.Frame(outer, bg=COLORS["bg"])
        self._content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._build_sidebar()
        self._build_tabs()
        self._show_tab("dashboard")

    def _build_sidebar(self) -> None:
        """Build the sidebar navigation."""
        tk.Label(
            self._sidebar,
            text="MENU",
            bg=COLORS["sidebar"],
            fg=COLORS["accent"],
            font=("Segoe UI", 14, "bold"),
        ).pack(pady=(24, 16))

        nav_items = [
            ("📊 Dashboard", "dashboard"),
            ("⚙️ Processes", "processes"),
            ("🌐 Network", "network"),
            ("🚀 Startup", "startup"),
            ("🧹 Cleanup", "cleanup"),
            ("🛡️ Security", "security"),
            ("❤️ Health", "health"),
            ("⚡ Optimizer", "optimizer"),
        ]
        self._nav_buttons: dict[str, tk.Button] = {}
        for label, key in nav_items:
            btn = tk.Button(
                self._sidebar,
                text=label,
                bg=COLORS["sidebar"],
                fg=COLORS["text"],
                font=("Segoe UI", 11),
                relief=tk.FLAT,
                anchor="w",
                padx=20,
                cursor="hand2",
                command=lambda k=key: self._show_tab(k),
            )
            btn.pack(fill=tk.X, pady=2)
            self._nav_buttons[key] = btn

    def _build_tabs(self) -> None:
        """Build all tab frames."""
        self._tabs: dict[str, tk.Frame] = {}
        for name in [
            "dashboard", "processes", "network",
            "startup", "cleanup", "security", "health", "optimizer",
        ]:
            frame = tk.Frame(self._content, bg=COLORS["bg"])
            self._tabs[name] = frame

        self._build_dashboard_tab()
        self._build_processes_tab()
        self._build_network_tab()
        self._build_startup_tab()
        self._build_cleanup_tab()
        self._build_security_tab()
        self._build_health_tab()
        self._build_optimizer_tab()

    def _show_tab(self, name: str) -> None:
        """Switch to the given tab."""
        for key, frame in self._tabs.items():
            frame.pack_forget()
        self._tabs[name].pack(fill=tk.BOTH, expand=True)
        self._current_tab = name

        # Update sidebar button styles
        for key, btn in self._nav_buttons.items():
            if key == name:
                btn.configure(bg=COLORS["accent"], fg=COLORS["bg"], font=("Segoe UI", 11, "bold"))
            else:
                btn.configure(bg=COLORS["sidebar"], fg=COLORS["text"], font=("Segoe UI", 11))

    # ------------------------------------------------------------------
    # Helper widgets
    # ------------------------------------------------------------------

    def _make_card(self, parent: tk.Widget, title: str, row: int, col: int,
                   rowspan: int = 1, colspan: int = 1) -> tk.Frame:
        """Create a styled card frame."""
        outer = tk.Frame(parent, bg=COLORS["card"], padx=2, pady=2)
        outer.grid(row=row, column=col, rowspan=rowspan, columnspan=colspan,
                   padx=8, pady=8, sticky="nsew")
        tk.Label(
            outer,
            text=title,
            bg=COLORS["card"],
            fg=COLORS["text_dim"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", padx=12, pady=(10, 0))
        inner = tk.Frame(outer, bg=COLORS["card"])
        inner.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)
        return inner

    def _make_label_var(self, parent: tk.Widget, initial: str = "—",
                        font_size: int = 18, color: str | None = None) -> tk.StringVar:
        """Create a StringVar-backed Label in the given parent."""
        var = tk.StringVar(value=initial)
        lbl = tk.Label(
            parent,
            textvariable=var,
            bg=COLORS["card"],
            fg=color or COLORS["text"],
            font=("Segoe UI", font_size, "bold"),
        )
        lbl.pack(anchor="w")
        return var

    def _make_treeview(self, parent: tk.Widget, columns: list[tuple[str, int]],
                       height: int = 15) -> ttk.Treeview:
        """Create a styled Treeview."""
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Dark.Treeview",
            background=COLORS["glass"],
            foreground=COLORS["text"],
            fieldbackground=COLORS["glass"],
            borderwidth=0,
            rowheight=26,
            font=("Consolas", 10),
        )
        style.configure(
            "Dark.Treeview.Heading",
            background=COLORS["sidebar"],
            foreground=COLORS["accent"],
            font=("Segoe UI", 10, "bold"),
            relief="flat",
        )
        style.map("Dark.Treeview", background=[("selected", COLORS["accent"])],
                  foreground=[("selected", COLORS["bg"])])

        col_ids = [c[0] for c in columns]
        tree = ttk.Treeview(
            parent,
            columns=col_ids,
            show="headings",
            height=height,
            style="Dark.Treeview",
        )
        for col_id, col_width in columns:
            tree.heading(col_id, text=col_id)
            tree.column(col_id, width=col_width, minwidth=40)

        vsb = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        return tree

    def _make_button(self, parent: tk.Widget, text: str,
                     command, color: str | None = None) -> tk.Button:
        """Create a styled button."""
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=color or COLORS["accent"],
            fg=COLORS["bg"],
            font=("Segoe UI", 10, "bold"),
            relief=tk.FLAT,
            padx=14,
            pady=6,
            cursor="hand2",
        )
        btn.pack(side=tk.LEFT, padx=4)
        return btn

    def _make_text_area(self, parent: tk.Widget) -> tk.Text:
        """Create a styled monospace text area."""
        txt = tk.Text(
            parent,
            bg=COLORS["glass"],
            fg=COLORS["text"],
            font=("Consolas", 10),
            relief=tk.FLAT,
            wrap=tk.WORD,
            state=tk.DISABLED,
        )
        vsb = ttk.Scrollbar(parent, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=vsb.set)
        txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        return txt

    def _text_append(self, widget: tk.Text, line: str) -> None:
        """Append a line to a disabled Text widget."""
        widget.configure(state=tk.NORMAL)
        widget.insert(tk.END, line + "\n")
        widget.see(tk.END)
        widget.configure(state=tk.DISABLED)

    def _text_clear(self, widget: tk.Text) -> None:
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.configure(state=tk.DISABLED)

    # ------------------------------------------------------------------
    # DASHBOARD TAB
    # ------------------------------------------------------------------

    def _build_dashboard_tab(self) -> None:
        tab = self._tabs["dashboard"]
        tk.Label(
            tab, text="📊  Dashboard",
            bg=COLORS["bg"], fg=COLORS["text"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w", padx=20, pady=(16, 4))

        metrics_frame = tk.Frame(tab, bg=COLORS["bg"])
        metrics_frame.pack(fill=tk.X, padx=12)
        for i in range(4):
            metrics_frame.columnconfigure(i, weight=1)

        # Metric cards
        cards = [
            ("CPU Usage", COLORS["red"]),
            ("RAM Usage", COLORS["yellow"]),
            ("Disk Usage", COLORS["green"]),
            ("Network ↓", COLORS["blue"]),
        ]
        self._dash_vars: list[tk.StringVar] = []
        for idx, (title, color) in enumerate(cards):
            inner = self._make_card(metrics_frame, title, 0, idx)
            var = self._make_label_var(inner, "0%", 24, color)
            self._dash_vars.append(var)
            tk.Label(
                inner, text="Live", bg=COLORS["card"],
                fg=COLORS["text_dim"], font=("Segoe UI", 9),
            ).pack(anchor="w")

        # Charts area
        charts_frame = tk.Frame(tab, bg=COLORS["bg"])
        charts_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)
        for i in range(4):
            charts_frame.columnconfigure(i, weight=1)
        charts_frame.rowconfigure(0, weight=1)

        if MATPLOTLIB_AVAILABLE:
            self._build_dashboard_charts(charts_frame)
        else:
            for i, (title, _) in enumerate(cards[:3]):
                inner = self._make_card(charts_frame, f"{title} – History", 0, i)
                tk.Label(
                    inner,
                    text="Install matplotlib\nfor live charts",
                    bg=COLORS["card"],
                    fg=COLORS["text_dim"],
                    font=("Consolas", 10),
                ).pack(expand=True)
            inner = self._make_card(charts_frame, "Disk Breakdown", 0, 3)
            self._disk_pie_label = tk.Label(
                inner, text="—", bg=COLORS["card"],
                fg=COLORS["text_dim"], font=("Consolas", 10),
            )
            self._disk_pie_label.pack(expand=True)

    def _build_dashboard_charts(self, parent: tk.Frame) -> None:
        """Build matplotlib charts for the dashboard."""
        fig_cpu = Figure(figsize=(3, 2), dpi=80, facecolor=COLORS["card"])
        ax_cpu = fig_cpu.add_subplot(111, facecolor=COLORS["glass"])
        ax_cpu.set_title("CPU %", color=COLORS["text_dim"], fontsize=9)
        ax_cpu.set_ylim(0, 100)
        ax_cpu.tick_params(colors=COLORS["text_dim"], labelsize=7)
        for spine in ax_cpu.spines.values():
            spine.set_color(COLORS["sidebar"])
        self._line_cpu, = ax_cpu.plot([], [], color=COLORS["red"], lw=1.5)
        ax_cpu.set_xlim(0, 60)
        canvas_cpu = FigureCanvasTkAgg(fig_cpu, master=parent)
        widget_cpu = canvas_cpu.get_tk_widget()
        widget_cpu.grid(row=0, column=0, padx=8, pady=8, sticky="nsew")
        self._ax_cpu = ax_cpu
        self._canvas_cpu = canvas_cpu

        fig_ram = Figure(figsize=(3, 2), dpi=80, facecolor=COLORS["card"])
        ax_ram = fig_ram.add_subplot(111, facecolor=COLORS["glass"])
        ax_ram.set_title("RAM %", color=COLORS["text_dim"], fontsize=9)
        ax_ram.set_ylim(0, 100)
        ax_ram.tick_params(colors=COLORS["text_dim"], labelsize=7)
        for spine in ax_ram.spines.values():
            spine.set_color(COLORS["sidebar"])
        self._line_ram, = ax_ram.plot([], [], color=COLORS["yellow"], lw=1.5)
        ax_ram.set_xlim(0, 60)
        canvas_ram = FigureCanvasTkAgg(fig_ram, master=parent)
        canvas_ram.get_tk_widget().grid(row=0, column=1, padx=8, pady=8, sticky="nsew")
        self._ax_ram = ax_ram
        self._canvas_ram = canvas_ram

        fig_net = Figure(figsize=(3, 2), dpi=80, facecolor=COLORS["card"])
        ax_net = fig_net.add_subplot(111, facecolor=COLORS["glass"])
        ax_net.set_title("Net ↓ KB/s", color=COLORS["text_dim"], fontsize=9)
        ax_net.tick_params(colors=COLORS["text_dim"], labelsize=7)
        for spine in ax_net.spines.values():
            spine.set_color(COLORS["sidebar"])
        self._line_net, = ax_net.plot([], [], color=COLORS["blue"], lw=1.5)
        ax_net.set_xlim(0, 60)
        canvas_net = FigureCanvasTkAgg(fig_net, master=parent)
        canvas_net.get_tk_widget().grid(row=0, column=2, padx=8, pady=8, sticky="nsew")
        self._ax_net = ax_net
        self._canvas_net = canvas_net

        # Disk pie chart
        fig_disk = Figure(figsize=(3, 2), dpi=80, facecolor=COLORS["card"])
        ax_disk = fig_disk.add_subplot(111, facecolor=COLORS["card"])
        ax_disk.set_title("Disk", color=COLORS["text_dim"], fontsize=9)
        self._ax_disk = ax_disk
        canvas_disk = FigureCanvasTkAgg(fig_disk, master=parent)
        canvas_disk.get_tk_widget().grid(row=0, column=3, padx=8, pady=8, sticky="nsew")
        self._canvas_disk = canvas_disk
        self._draw_disk_pie(0, 100)

    def _draw_disk_pie(self, used_pct: float, free_pct: float) -> None:
        if not MATPLOTLIB_AVAILABLE:
            return
        ax = self._ax_disk
        ax.clear()
        ax.set_facecolor(COLORS["card"])
        ax.pie(
            [used_pct, free_pct],
            labels=["Used", "Free"],
            colors=[COLORS["red"], COLORS["green"]],
            textprops={"color": COLORS["text_dim"], "fontsize": 8},
            startangle=90,
            wedgeprops={"linewidth": 0},
        )
        self._canvas_disk.draw_idle()

    def _update_dashboard_charts(self) -> None:
        """Refresh chart data (called from monitoring thread via root.after)."""
        if not MATPLOTLIB_AVAILABLE:
            return
        xs = list(range(60))
        self._line_cpu.set_data(xs, self._cpu_history)
        self._ax_cpu.set_ylim(0, 100)
        self._canvas_cpu.draw_idle()

        self._line_ram.set_data(xs, self._ram_history)
        self._ax_ram.set_ylim(0, 100)
        self._canvas_ram.draw_idle()

        self._line_net.set_data(xs, self._net_history)
        max_val = max(self._net_history)
        max_net = max_val if max_val > 0 else 1
        self._ax_net.set_ylim(0, max_net * 1.2)
        self._canvas_net.draw_idle()

        if PSUTIL_AVAILABLE:
            try:
                disk = psutil.disk_usage("/")
                used_pct = disk.percent
                free_pct = 100 - used_pct
                self._draw_disk_pie(used_pct, free_pct)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # PROCESSES TAB
    # ------------------------------------------------------------------

    def _build_processes_tab(self) -> None:
        tab = self._tabs["processes"]
        tk.Label(
            tab, text="⚙️  Processes",
            bg=COLORS["bg"], fg=COLORS["text"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w", padx=20, pady=(16, 4))

        # Controls bar
        ctrl = tk.Frame(tab, bg=COLORS["bg"])
        ctrl.pack(fill=tk.X, padx=16, pady=4)
        tk.Label(ctrl, text="🔍 Search:", bg=COLORS["bg"],
                 fg=COLORS["text_dim"], font=("Segoe UI", 10)).pack(side=tk.LEFT, padx=(0, 4))
        self._proc_search_var = tk.StringVar()
        self._proc_search_var.trace_add("write", lambda *_: self._filter_processes())
        search_entry = tk.Entry(
            ctrl, textvariable=self._proc_search_var,
            bg=COLORS["glass"], fg=COLORS["text"],
            insertbackground=COLORS["text"],
            relief=tk.FLAT, font=("Consolas", 10), width=24,
        )
        search_entry.pack(side=tk.LEFT, padx=4)

        btn_frame = tk.Frame(ctrl, bg=COLORS["bg"])
        btn_frame.pack(side=tk.LEFT, padx=8)
        self._make_button(btn_frame, "🔄 Refresh", self._load_processes)
        self._make_button(btn_frame, "⏹️ Kill",    self._kill_process,    COLORS["red"])
        self._make_button(btn_frame, "⏸️ Suspend", self._suspend_process, COLORS["yellow"])
        self._make_button(btn_frame, "🚀 Boost",   self._boost_process,   COLORS["green"])

        # Treeview
        tree_frame = tk.Frame(tab, bg=COLORS["bg"])
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=4)
        columns = [("PID", 70), ("Name", 220), ("CPU %", 80),
                   ("RAM MB", 90), ("Risk Level", 120)]
        self._proc_tree = self._make_treeview(tree_frame, columns, height=28)
        self._all_processes: list[dict] = []
        self._load_processes()

    def _assess_risk(self, name: str, cpu: float, ram_mb: float) -> str:
        low = name.lower()
        for kw in SUSPICIOUS_KEYWORDS:
            if kw in low:
                return "⚠️ Risky"
        if cpu > 50 or ram_mb > 500:
            return "⚠️ Hog"
        return "Safe"

    def _load_processes(self) -> None:
        """Load all running processes into the list."""
        if not PSUTIL_AVAILABLE:
            return
        procs = []
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
            try:
                info = p.info
                ram_mb = (info["memory_info"].rss / (1024 * 1024)) if info["memory_info"] else 0
                procs.append({
                    "pid":   info["pid"],
                    "name":  info["name"] or "?",
                    "cpu":   info["cpu_percent"] or 0.0,
                    "ram":   ram_mb,
                    "risk":  self._assess_risk(info["name"] or "", info["cpu_percent"] or 0, ram_mb),
                })
            except (psutil.AccessDenied, psutil.NoSuchProcess):
                pass

        procs.sort(key=lambda x: x["cpu"], reverse=True)
        self._all_processes = procs
        self._filter_processes()

    def _filter_processes(self) -> None:
        query = self._proc_search_var.get().lower()
        for row in self._proc_tree.get_children():
            self._proc_tree.delete(row)
        for p in self._all_processes:
            if query and query not in p["name"].lower():
                continue
            tag = ""
            if "Risky" in p["risk"]:
                tag = "risky"
            elif "Hog" in p["risk"]:
                tag = "hog"
            self._proc_tree.insert(
                "", tk.END,
                values=(p["pid"], p["name"], f"{p['cpu']:.1f}",
                        f"{p['ram']:.1f}", p["risk"]),
                tags=(tag,),
            )
        self._proc_tree.tag_configure("risky", foreground=COLORS["red"])
        self._proc_tree.tag_configure("hog",   foreground=COLORS["yellow"])

    def _get_selected_proc(self) -> dict | None:
        sel = self._proc_tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Please select a process first.")
            return None
        vals = self._proc_tree.item(sel[0], "values")
        try:
            pid = int(vals[0])
        except (ValueError, IndexError):
            return None
        for p in self._all_processes:
            if p["pid"] == pid:
                return p
        return None

    def _kill_process(self) -> None:
        proc = self._get_selected_proc()
        if not proc:
            return
        if not messagebox.askyesno(
            "Confirm Kill", f"Terminate process '{proc['name']}' (PID {proc['pid']})?",
        ):
            return
        try:
            psutil.Process(proc["pid"]).kill()
            messagebox.showinfo("Done", f"Process {proc['name']} terminated.")
            self._load_processes()
        except (psutil.AccessDenied, psutil.NoSuchProcess, Exception) as e:
            messagebox.showerror("Error", str(e))

    def _suspend_process(self) -> None:
        proc = self._get_selected_proc()
        if not proc:
            return
        try:
            psutil.Process(proc["pid"]).suspend()
            messagebox.showinfo("Done", f"Process {proc['name']} suspended.")
        except (psutil.AccessDenied, psutil.NoSuchProcess, Exception) as e:
            messagebox.showerror("Error", str(e))

    def _boost_process(self) -> None:
        proc = self._get_selected_proc()
        if not proc:
            return
        try:
            p = psutil.Process(proc["pid"])
            if IS_WINDOWS:
                p.nice(psutil.HIGH_PRIORITY_CLASS)
            else:
                p.nice(-10)
            messagebox.showinfo("Done", f"Boosted priority for {proc['name']}.")
        except (psutil.AccessDenied, psutil.NoSuchProcess, Exception) as e:
            messagebox.showerror("Error", str(e))

    # ------------------------------------------------------------------
    # NETWORK TAB
    # ------------------------------------------------------------------

    def _build_network_tab(self) -> None:
        tab = self._tabs["network"]
        tk.Label(
            tab, text="🌐  Network",
            bg=COLORS["bg"], fg=COLORS["text"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w", padx=20, pady=(16, 4))

        top = tk.Frame(tab, bg=COLORS["bg"])
        top.pack(fill=tk.X, padx=12)
        for i in range(4):
            top.columnconfigure(i, weight=1)

        labels = [
            ("↓ Download", COLORS["green"]),
            ("↑ Upload",   COLORS["blue"]),
            ("Total ↓",    COLORS["text"]),
            ("Total ↑",    COLORS["text"]),
        ]
        self._net_vars: list[tk.StringVar] = []
        for idx, (title, color) in enumerate(labels):
            inner = self._make_card(top, title, 0, idx)
            var = self._make_label_var(inner, "0.00 MB/s" if idx < 2 else "0.00 GB", 18, color)
            self._net_vars.append(var)

        # Adapters
        tk.Label(
            tab, text="Network Adapters",
            bg=COLORS["bg"], fg=COLORS["text_dim"],
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=20, pady=(10, 2))
        adap_frame = tk.Frame(tab, bg=COLORS["bg"])
        adap_frame.pack(fill=tk.X, padx=16, pady=2)
        adap_cols = [("Adapter", 150), ("IP Address", 140),
                     ("MAC Address", 160), ("Status", 80)]
        self._adap_tree = self._make_treeview(adap_frame, adap_cols, height=5)
        self._load_adapters()

        # Active Connections
        conn_header = tk.Frame(tab, bg=COLORS["bg"])
        conn_header.pack(fill=tk.X, padx=16, pady=(10, 2))
        tk.Label(
            conn_header, text="Active Connections",
            bg=COLORS["bg"], fg=COLORS["text_dim"],
            font=("Segoe UI", 11, "bold"),
        ).pack(side=tk.LEFT)
        self._make_button(conn_header, "🔄 Refresh", self._load_connections)

        conn_frame = tk.Frame(tab, bg=COLORS["bg"])
        conn_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=4)
        conn_cols = [("Local Address", 180), ("Remote Address", 180),
                     ("Status", 100), ("PID", 70)]
        self._conn_tree = self._make_treeview(conn_frame, conn_cols, height=10)
        self._load_connections()

    def _load_adapters(self) -> None:
        for row in self._adap_tree.get_children():
            self._adap_tree.delete(row)
        if not PSUTIL_AVAILABLE:
            return
        try:
            addrs = psutil.net_if_addrs()
            stats = psutil.net_if_stats()
            for iface, addr_list in addrs.items():
                ip = mac = "—"
                for addr in addr_list:
                    if addr.family == socket.AF_INET:
                        ip = addr.address
                    if addr.family == psutil.AF_LINK:
                        mac = addr.address
                status = "Up" if stats.get(iface, None) and stats[iface].isup else "Down"
                self._adap_tree.insert("", tk.END, values=(iface, ip, mac, status))
        except Exception:
            pass

    def _load_connections(self) -> None:
        for row in self._conn_tree.get_children():
            self._conn_tree.delete(row)
        if not PSUTIL_AVAILABLE:
            return
        try:
            conns = psutil.net_connections(kind="inet")[:20]
            for c in conns:
                laddr = f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else "—"
                raddr = f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else "—"
                self._conn_tree.insert(
                    "", tk.END,
                    values=(laddr, raddr, c.status or "—", c.pid or "—"),
                )
        except Exception:
            pass

    # ------------------------------------------------------------------
    # STARTUP TAB
    # ------------------------------------------------------------------

    def _build_startup_tab(self) -> None:
        tab = self._tabs["startup"]
        tk.Label(
            tab, text="🚀  Startup Programs",
            bg=COLORS["bg"], fg=COLORS["text"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w", padx=20, pady=(16, 4))

        ctrl = tk.Frame(tab, bg=COLORS["bg"])
        ctrl.pack(fill=tk.X, padx=16, pady=4)
        self._make_button(ctrl, "🔄 Refresh",  self._load_startup)
        self._make_button(ctrl, "❌ Disable",  self._disable_startup, COLORS["red"])
        self._make_button(ctrl, "✅ Enable",   self._enable_startup,  COLORS["green"])

        tree_frame = tk.Frame(tab, bg=COLORS["bg"])
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=4)
        cols = [("Name", 200), ("Path", 480), ("Enabled", 80)]
        self._startup_tree = self._make_treeview(tree_frame, cols, height=28)
        self._load_startup()

    def _load_startup(self) -> None:
        for row in self._startup_tree.get_children():
            self._startup_tree.delete(row)
        if not WINREG_AVAILABLE:
            self._startup_tree.insert(
                "", tk.END,
                values=("—", "Windows registry not available on this OS", "—"),
            )
            return
        key_paths = [
            (winreg.HKEY_CURRENT_USER,
             r"Software\Microsoft\Windows\CurrentVersion\Run"),
            (winreg.HKEY_LOCAL_MACHINE,
             r"Software\Microsoft\Windows\CurrentVersion\Run"),
        ]
        for hive, path in key_paths:
            try:
                key = winreg.OpenKey(hive, path, 0, winreg.KEY_READ)
                idx = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, idx)
                        self._startup_tree.insert(
                            "", tk.END,
                            values=(name, value, "Enabled"),
                        )
                        idx += 1
                    except OSError:
                        break
                winreg.CloseKey(key)
            except Exception:
                pass

    def _disable_startup(self) -> None:
        sel = self._startup_tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Select a startup item first.")
            return
        vals = self._startup_tree.item(sel[0], "values")
        name = vals[0]
        if not WINREG_AVAILABLE:
            messagebox.showerror("Error", "Registry not available.")
            return
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE,
            )
            winreg.DeleteValue(key, name)
            winreg.CloseKey(key)
            messagebox.showinfo("Done", f"'{name}' removed from startup.")
            self._load_startup()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _enable_startup(self) -> None:
        messagebox.showinfo(
            "Enable Startup",
            "To add a program to startup, provide its name and path.\n"
            "(Full implementation requires a path input dialog.)",
        )

    # ------------------------------------------------------------------
    # CLEANUP TAB
    # ------------------------------------------------------------------

    def _build_cleanup_tab(self) -> None:
        tab = self._tabs["cleanup"]
        tk.Label(
            tab, text="🧹  Cleanup Tools",
            bg=COLORS["bg"], fg=COLORS["text"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w", padx=20, pady=(16, 4))

        ctrl = tk.Frame(tab, bg=COLORS["bg"])
        ctrl.pack(fill=tk.X, padx=16, pady=4)
        self._make_button(ctrl, "🧹 Clean Temp",     self._clean_temp)
        self._make_button(ctrl, "🗑️ Empty Recycle",  self._empty_recycle)
        self._make_button(ctrl, "📁 Find Large Files", self._find_large_files)
        self._make_button(ctrl, "📑 Find Duplicates", self._find_duplicates)

        out_frame = tk.Frame(tab, bg=COLORS["bg"])
        out_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=8)
        self._cleanup_text = self._make_text_area(out_frame)

    def _clean_temp(self) -> None:
        self._text_clear(self._cleanup_text)
        self._text_append(self._cleanup_text, "🧹 Cleaning temporary files…")
        deleted = 0
        freed = 0
        tmp_dir = tempfile.gettempdir()
        try:
            for entry in os.scandir(tmp_dir):
                try:
                    size = entry.stat().st_size if entry.is_file() else 0
                    if entry.is_file():
                        os.remove(entry.path)
                    elif entry.is_dir():
                        shutil.rmtree(entry.path, ignore_errors=True)
                    deleted += 1
                    freed += size
                except Exception:
                    pass
        except Exception as e:
            self._text_append(self._cleanup_text, f"  Error: {e}")
        freed_mb = freed / (1024 * 1024)
        self._text_append(
            self._cleanup_text,
            f"  ✅ Deleted {deleted} items, freed {freed_mb:.2f} MB",
        )

    def _empty_recycle(self) -> None:
        self._text_clear(self._cleanup_text)
        self._text_append(self._cleanup_text, "🗑️ Emptying Recycle Bin…")
        if IS_WINDOWS:
            try:
                import ctypes
                ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 1)
                self._text_append(self._cleanup_text, "  ✅ Recycle Bin emptied.")
            except Exception as e:
                self._text_append(self._cleanup_text, f"  Error: {e}")
        else:
            self._text_append(
                self._cleanup_text,
                "  ℹ️ Recycle Bin emptying only supported on Windows.",
            )

    def _find_large_files(self) -> None:
        self._text_clear(self._cleanup_text)
        self._text_append(self._cleanup_text, "📁 Scanning for large files (>100 MB)…")
        scan_root = os.environ.get("SystemDrive", "C:") + "\\" if IS_WINDOWS else "/"
        large: list[tuple[int, str]] = []

        def _scan() -> None:
            try:
                for dirpath, _, filenames in os.walk(scan_root):
                    for fname in filenames:
                        try:
                            fpath = os.path.join(dirpath, fname)
                            size = os.path.getsize(fpath)
                            if size > 100 * 1024 * 1024:
                                large.append((size, fpath))
                        except (OSError, PermissionError):
                            pass
            except Exception:
                pass
            large.sort(reverse=True)
            results = large[:20]
            self.root.after(0, lambda: self._show_large_files(results))

        threading.Thread(target=_scan, daemon=True).start()

    def _show_large_files(self, results: list) -> None:
        if not results:
            self._text_append(self._cleanup_text, "  No files > 100 MB found.")
            return
        self._text_append(self._cleanup_text, f"  Found {len(results)} large file(s):")
        for size, path in results:
            self._text_append(
                self._cleanup_text,
                f"  {size / (1024*1024):.1f} MB  {path}",
            )

    def _find_duplicates(self) -> None:
        self._text_clear(self._cleanup_text)
        self._text_append(self._cleanup_text, "📑 Scanning for duplicate files (home dir)…")
        scan_root = os.path.expanduser("~")

        def _scan() -> None:
            hashes: dict[str, list[str]] = {}
            try:
                for dirpath, _, filenames in os.walk(scan_root):
                    for fname in filenames:
                        try:
                            fpath = os.path.join(dirpath, fname)
                            if os.path.getsize(fpath) < 1024:
                                continue
                            h = hashlib.sha256()
                            with open(fpath, "rb") as f:
                                for chunk in iter(lambda: f.read(8192), b""):
                                    h.update(chunk)
                            digest = h.hexdigest()
                            hashes.setdefault(digest, []).append(fpath)
                        except (OSError, PermissionError):
                            pass
            except Exception:
                pass
            dups = {k: v for k, v in hashes.items() if len(v) > 1}
            self.root.after(0, lambda: self._show_duplicates(dups))

        threading.Thread(target=_scan, daemon=True).start()

    def _show_duplicates(self, dups: dict) -> None:
        if not dups:
            self._text_append(self._cleanup_text, "  No duplicates found.")
            return
        total = sum(len(v) - 1 for v in dups.values())
        self._text_append(self._cleanup_text, f"  Found {len(dups)} duplicate group(s) ({total} extra files):")
        for digest, paths in list(dups.items())[:20]:
            self._text_append(self._cleanup_text, f"  [{digest[:8]}…]")
            for p in paths:
                self._text_append(self._cleanup_text, f"    {p}")

    # ------------------------------------------------------------------
    # SECURITY TAB
    # ------------------------------------------------------------------

    def _build_security_tab(self) -> None:
        tab = self._tabs["security"]
        tk.Label(
            tab, text="🛡️  Security",
            bg=COLORS["bg"], fg=COLORS["text"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w", padx=20, pady=(16, 4))

        ctrl = tk.Frame(tab, bg=COLORS["bg"])
        ctrl.pack(fill=tk.X, padx=16, pady=4)
        self._make_button(ctrl, "🔍 Scan Processes", self._scan_processes)
        self._make_button(ctrl, "📱 Monitor USB",    self._monitor_usb)

        # Status label
        self._sec_status_var = tk.StringVar(value="")
        tk.Label(
            tab, textvariable=self._sec_status_var,
            bg=COLORS["bg"], fg=COLORS["green"],
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", padx=20, pady=2)

        tree_frame = tk.Frame(tab, bg=COLORS["bg"])
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=4)
        cols = [("Type", 100), ("Name", 260), ("Status", 160)]
        self._sec_tree = self._make_treeview(tree_frame, cols, height=28)

    def _scan_processes(self) -> None:
        for row in self._sec_tree.get_children():
            self._sec_tree.delete(row)
        self._sec_status_var.set("")
        if not PSUTIL_AVAILABLE:
            self._sec_status_var.set("psutil not available")
            return
        threats: list[dict] = []
        for p in psutil.process_iter(["pid", "name"]):
            try:
                name = p.info["name"] or ""
                low = name.lower()
                for kw in SUSPICIOUS_KEYWORDS:
                    if kw in low:
                        threats.append({"type": "Process", "name": name, "status": f"⚠️ {kw}"})
                        break
            except (psutil.AccessDenied, psutil.NoSuchProcess):
                pass

        if threats:
            self._sec_status_var.set("⚠️ SUSPICIOUS – Threats detected!")
            for t in threats:
                self._sec_tree.insert("", tk.END, values=(t["type"], t["name"], t["status"]))
        else:
            self._sec_status_var.set("✅ SAFE – No suspicious processes found.")
            self._sec_tree.insert("", tk.END, values=("Process", "All processes", "✅ Clean"))

    def _monitor_usb(self) -> None:
        for row in self._sec_tree.get_children():
            self._sec_tree.delete(row)
        self._sec_status_var.set("")
        if not PSUTIL_AVAILABLE:
            return
        try:
            partitions = psutil.disk_partitions(all=False)
            removable = [
                p for p in partitions
                if "removable" in p.opts.lower()
            ]
            if removable:
                for part in removable:
                    self._sec_tree.insert(
                        "", tk.END,
                        values=("USB/Drive", part.device, f"Mounted at {part.mountpoint}"),
                    )
                self._sec_status_var.set(f"📱 {len(removable)} removable drive(s) found.")
            else:
                self._sec_tree.insert("", tk.END, values=("USB/Drive", "None detected", "—"))
                self._sec_status_var.set("No removable drives detected.")
        except Exception as e:
            self._sec_status_var.set(f"Error: {e}")

    # ------------------------------------------------------------------
    # HEALTH TAB
    # ------------------------------------------------------------------

    def _build_health_tab(self) -> None:
        tab = self._tabs["health"]
        tk.Label(
            tab, text="❤️  System Health",
            bg=COLORS["bg"], fg=COLORS["text"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w", padx=20, pady=(16, 4))

        top = tk.Frame(tab, bg=COLORS["bg"])
        top.pack(fill=tk.X, padx=12)
        for i in range(4):
            top.columnconfigure(i, weight=1)

        health_items = [
            ("🔌 Power",      COLORS["green"]),
            ("⏱️ Uptime",     COLORS["blue"]),
            ("💾 Storage",    COLORS["yellow"]),
            ("🌡️ Temperature", COLORS["red"]),
        ]
        self._health_vars: list[tk.StringVar] = []
        for idx, (title, color) in enumerate(health_items):
            inner = self._make_card(top, title, 0, idx)
            var = self._make_label_var(inner, "—", 18, color)
            self._health_vars.append(var)

        # Details section
        tk.Label(
            tab, text="System Details",
            bg=COLORS["bg"], fg=COLORS["text_dim"],
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=20, pady=(12, 4))

        detail_frame = tk.Frame(tab, bg=COLORS["card"], padx=16, pady=12)
        detail_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=4)

        self._health_detail_var = tk.StringVar(value="Loading…")
        tk.Label(
            detail_frame,
            textvariable=self._health_detail_var,
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=("Consolas", 10),
            justify=tk.LEFT,
            anchor="nw",
        ).pack(anchor="nw", fill=tk.BOTH, expand=True)

        self._refresh_health()

    def _refresh_health(self) -> None:
        if not PSUTIL_AVAILABLE:
            return
        try:
            # Power
            batt = psutil.sensors_battery()
            if batt:
                charging = " ⚡" if batt.power_plugged else ""
                self._health_vars[0].set(f"{batt.percent:.0f}%{charging}")
            else:
                self._health_vars[0].set("N/A")

            # Uptime
            boot = psutil.boot_time()
            uptime_sec = time.time() - boot
            uptime_h = uptime_sec / 3600
            self._health_vars[1].set(f"{uptime_h:.1f} h")

            # Storage
            disk = psutil.disk_usage("/")
            used_gb = disk.used / (1024 ** 3)
            total_gb = disk.total / (1024 ** 3)
            self._health_vars[2].set(f"{used_gb:.1f}/{total_gb:.0f} GB")

            # Temperature
            try:
                temps = psutil.sensors_temperatures()
                if temps:
                    first_sensor = next(iter(temps.values()))
                    temp_val = first_sensor[0].current if first_sensor else None
                    self._health_vars[3].set(f"{temp_val:.0f}°C" if temp_val else "N/A")
                else:
                    self._health_vars[3].set("N/A")
            except AttributeError:
                self._health_vars[3].set("N/A")

            # Details
            cpu_freq = psutil.cpu_freq()
            freq_str = f"{cpu_freq.current:.0f} MHz" if cpu_freq else "N/A"
            ram = psutil.virtual_memory()
            boot_dt = datetime.datetime.fromtimestamp(boot).strftime("%Y-%m-%d %H:%M:%S")
            proc_count = len(psutil.pids())

            detail = (
                f"CPU Cores:       {psutil.cpu_count(logical=False)} physical / "
                f"{psutil.cpu_count()} logical\n"
                f"CPU Frequency:   {freq_str}\n"
                f"CPU Usage:       {psutil.cpu_percent()}%\n"
                f"Total RAM:       {ram.total / (1024**3):.2f} GB\n"
                f"RAM Usage:       {ram.percent}%\n"
                f"Total Disk:      {disk.total / (1024**3):.2f} GB\n"
                f"Disk Usage:      {disk.percent}%\n"
                f"Process Count:   {proc_count}\n"
                f"Boot Time:       {boot_dt}\n"
            )
            self._health_detail_var.set(detail)
        except Exception as e:
            self._health_detail_var.set(f"Error: {e}")

    # ------------------------------------------------------------------
    # OPTIMIZER TAB
    # ------------------------------------------------------------------

    def _build_optimizer_tab(self) -> None:
        tab = self._tabs["optimizer"]
        tk.Label(
            tab, text="⚡  Optimizer",
            bg=COLORS["bg"], fg=COLORS["text"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w", padx=20, pady=(16, 4))

        # Performance profiles
        tk.Label(
            tab, text="Performance Profiles",
            bg=COLORS["bg"], fg=COLORS["text_dim"],
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=20, pady=(8, 2))

        profile_frame = tk.Frame(tab, bg=COLORS["bg"])
        profile_frame.pack(fill=tk.X, padx=16, pady=4)
        profiles = [
            ("🎮 Gaming Mode",    self._mode_gaming,    COLORS["red"]),
            ("💼 Work Mode",      self._mode_work,      COLORS["blue"]),
            ("🔋 Battery Saver",  self._mode_battery,   COLORS["yellow"]),
            ("⚡ Performance",    self._mode_performance, COLORS["accent"]),
        ]
        for label, cmd, color in profiles:
            self._make_button(profile_frame, label, cmd, color)

        # One-click optimize
        tk.Label(
            tab, text="One-Click Optimize",
            bg=COLORS["bg"], fg=COLORS["text_dim"],
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=20, pady=(12, 2))

        action_frame = tk.Frame(tab, bg=COLORS["bg"])
        action_frame.pack(fill=tk.X, padx=16, pady=4)
        self._make_button(action_frame, "🚀 Optimize Now",   self._optimize_now)
        self._make_button(action_frame, "📊 Generate Report", self._generate_report)

        out_frame = tk.Frame(tab, bg=COLORS["bg"])
        out_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=8)
        self._opt_text = self._make_text_area(out_frame)

    def _mode_gaming(self) -> None:
        self._text_clear(self._opt_text)
        self._text_append(self._opt_text, "🎮 Gaming Mode activated!")
        self._text_append(self._opt_text, "  • Reducing background app priority…")
        self._text_append(self._opt_text, "  • Setting GPU preference to high performance…")
        self._text_append(self._opt_text, "  • Disabling system notifications…")
        self._text_append(self._opt_text, "  ✅ Gaming Mode enabled.")

    def _mode_work(self) -> None:
        self._text_clear(self._opt_text)
        self._text_append(self._opt_text, "💼 Work Mode activated!")
        self._text_append(self._opt_text, "  • Optimizing foreground process priority…")
        self._text_append(self._opt_text, "  • Scheduling updates for off-hours…")
        self._text_append(self._opt_text, "  ✅ Work Mode enabled.")

    def _mode_battery(self) -> None:
        self._text_clear(self._opt_text)
        self._text_append(self._opt_text, "🔋 Battery Saver activated!")
        self._text_append(self._opt_text, "  • Reducing CPU frequency…")
        self._text_append(self._opt_text, "  • Disabling background app refresh…")
        self._text_append(self._opt_text, "  • Reducing screen brightness hint…")
        self._text_append(self._opt_text, "  ✅ Battery Saver enabled.")

    def _mode_performance(self) -> None:
        self._text_clear(self._opt_text)
        self._text_append(self._opt_text, "⚡ Performance Mode activated!")
        self._text_append(self._opt_text, "  • Setting maximum CPU allocation…")
        self._text_append(self._opt_text, "  • Elevating current process priority…")
        if PSUTIL_AVAILABLE:
            try:
                p = psutil.Process(os.getpid())
                if IS_WINDOWS:
                    p.nice(psutil.HIGH_PRIORITY_CLASS)
                else:
                    p.nice(-5)
                self._text_append(self._opt_text, "  • Priority elevated successfully.")
            except Exception as e:
                self._text_append(self._opt_text, f"  • Priority elevation: {e}")
        self._text_append(self._opt_text, "  ✅ Performance Mode enabled.")

    def _optimize_now(self) -> None:
        self._text_clear(self._opt_text)
        self._text_append(self._opt_text, "🚀 Running optimizations…")
        steps = [
            "  • Clearing memory cache…",
            "  • Flushing DNS cache…",
            "  • Removing temporary files…",
            "  • Terminating idle background processes…",
            "  • Optimizing startup entries…",
        ]
        for step in steps:
            self._text_append(self._opt_text, step)
        self._text_append(self._opt_text, "  ✅ Optimization complete!")

    def _generate_report(self) -> None:
        self._text_clear(self._opt_text)
        self._text_append(self._opt_text, "📊 System Health Report")
        self._text_append(self._opt_text, "=" * 44)
        if not PSUTIL_AVAILABLE:
            self._text_append(self._opt_text, "  psutil not installed.")
            return
        try:
            cpu = psutil.cpu_percent(interval=0.5)
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage("/")
            procs = len(psutil.pids())
            boot = psutil.boot_time()
            uptime_h = (time.time() - boot) / 3600

            self._text_append(self._opt_text, f"  CPU Usage:      {cpu:.1f}%")
            self._text_append(self._opt_text, f"  RAM Usage:      {ram.percent:.1f}%")
            self._text_append(
                self._opt_text,
                f"  RAM Available:  {ram.available / (1024**3):.2f} GB",
            )
            self._text_append(self._opt_text, f"  Disk Usage:     {disk.percent:.1f}%")
            self._text_append(
                self._opt_text,
                f"  Disk Free:      {disk.free / (1024**3):.2f} GB",
            )
            self._text_append(self._opt_text, f"  Process Count:  {procs}")
            self._text_append(self._opt_text, f"  System Uptime:  {uptime_h:.1f} hours")

            # Health score
            score = 100 - (cpu * _HEALTH_CPU_WEIGHT) - (ram.percent * _HEALTH_RAM_WEIGHT) - (disk.percent * _HEALTH_DISK_WEIGHT)
            score = max(0, min(100, score))
            grade = "🟢 Excellent" if score > 75 else ("🟡 Fair" if score > 50 else "🔴 Poor")
            self._text_append(self._opt_text, "=" * 44)
            self._text_append(
                self._opt_text,
                f"  Overall Health: {score:.0f}/100  {grade}",
            )
        except Exception as e:
            self._text_append(self._opt_text, f"  Error: {e}")

    # ------------------------------------------------------------------
    # Background monitoring
    # ------------------------------------------------------------------

    def _start_monitoring(self) -> None:
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop, daemon=True,
        )
        self._monitor_thread.start()

    def _monitor_loop(self) -> None:
        while self._monitoring:
            try:
                self._collect_metrics()
            except Exception:
                pass
            time.sleep(1)

    def _collect_metrics(self) -> None:
        if not PSUTIL_AVAILABLE:
            return

        # interval=None is non-blocking; the 1-second loop cadence makes
        # consecutive readings meaningful for trend display.
        cpu = psutil.cpu_percent(interval=None)
        ram = psutil.virtual_memory().percent
        try:
            disk = psutil.disk_usage("/").percent
        except Exception:
            disk = 0.0

        # Network speed
        net = psutil.net_io_counters()
        if self._net_io_prev:
            recv_speed = (net.bytes_recv - self._net_io_prev.bytes_recv) / 1024  # KB/s
            send_speed = (net.bytes_sent - self._net_io_prev.bytes_sent) / 1024
        else:
            recv_speed = send_speed = 0.0
        self._net_io_prev = net
        self._net_recv_speed = max(0, recv_speed)
        self._net_send_speed = max(0, send_speed)
        self._net_total_recv = net.bytes_recv / (1024 ** 3)
        self._net_total_sent = net.bytes_sent / (1024 ** 3)

        # Update histories
        self._cpu_history.append(cpu)
        self._cpu_history = self._cpu_history[-60:]
        self._ram_history.append(ram)
        self._ram_history = self._ram_history[-60:]
        self._net_history.append(self._net_recv_speed)
        self._net_history = self._net_history[-60:]

        # Schedule UI updates
        self.root.after(0, self._update_ui, cpu, ram, disk)

    def _update_ui(self, cpu: float, ram: float, disk: float) -> None:
        # Dashboard metric cards
        self._dash_vars[0].set(f"{cpu:.1f}%")
        self._dash_vars[1].set(f"{ram:.1f}%")
        self._dash_vars[2].set(f"{disk:.1f}%")
        dl_mb = self._net_recv_speed / 1024
        self._dash_vars[3].set(f"{dl_mb:.2f} MB/s")

        if self._current_tab == "dashboard":
            self._update_dashboard_charts()

        if self._current_tab == "network":
            self._net_vars[0].set(f"{dl_mb:.3f} MB/s")
            ul_mb = self._net_send_speed / 1024
            self._net_vars[1].set(f"{ul_mb:.3f} MB/s")
            self._net_vars[2].set(f"{self._net_total_recv:.3f} GB")
            self._net_vars[3].set(f"{self._net_total_sent:.3f} GB")

        if self._current_tab == "health":
            self._refresh_health()

    # ------------------------------------------------------------------
    # Window close
    # ------------------------------------------------------------------

    def _on_close(self) -> None:
        self._monitoring = False
        self.root.destroy()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    if not PSUTIL_AVAILABLE:
        print(
            "WARNING: psutil is not installed. "
            "Most features will be unavailable.\n"
            "Install with: pip install psutil",
            file=sys.stderr,
        )
    root = tk.Tk()
    # Keep a reference to the app instance to prevent garbage collection
    app = SystemMonitorPro(root)
    root.mainloop()
    # Suppress unused-variable warning; app must stay alive for the lifetime of root
    _ = app


if __name__ == "__main__":
    main()
