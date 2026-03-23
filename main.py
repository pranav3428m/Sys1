import datetime
import hashlib
import os
import platform
import shutil
import socket
import tempfile
import threading
import time
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import psutil

try:
    import matplotlib

    matplotlib.use("TkAgg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure

    MATPLOTLIB_AVAILABLE = True
except Exception:
    MATPLOTLIB_AVAILABLE = False

try:
    import winreg  # type: ignore

    WINREG_AVAILABLE = True
except Exception:
    WINREG_AVAILABLE = False


COLORS = {
    "background": "#0a0e27",
    "glass": "#0f1535",
    "sidebar": "#1a1f3a",
    "card": "#16213e",
    "accent": "#00f5d4",
    "text": "#e6edf3",
    "text_dim": "#8b92a9",
    "red": "#ff3b3b",
    "yellow": "#ffa500",
    "green": "#00d084",
    "blue": "#0099ff",
}

SUSPICIOUS_KEYWORDS = [
    "miner",
    "botnet",
    "trojan",
    "ransomware",
    "backdoor",
    "crypto",
    "worm",
    "virus",
    "spyware",
    "adware",
]

SAFE_APPS = {
    "explorer.exe",
    "system",
    "svchost.exe",
    "python.exe",
    "chrome.exe",
    "firefox.exe",
    "code.exe",
    "spotify.exe",
    "discord.exe",
}


class SystemMonitorPro:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("System Monitor Pro v1.0.0")
        self.root.geometry("1400x900")
        self.root.configure(bg=COLORS["background"])

        self.running = True
        self.stop_event = threading.Event()
        self.current_tab = "dashboard"
        self.cleanup_task_running = False

        self.metrics = {
            "cpu": 0.0,
            "ram": 0.0,
            "disk": 0.0,
            "download_mbps": 0.0,
            "upload_mbps": 0.0,
            "bytes_recv": 0,
            "bytes_sent": 0,
        }
        self.history = {"cpu": [0.0] * 60, "ram": [0.0] * 60, "net": [0.0] * 60}

        self.last_net_io = psutil.net_io_counters()
        self.last_net_time = time.time()

        self.processes_cache = []
        self.tab_frames = {}
        self.nav_buttons = {}

        self.configure_styles()
        self.build_layout()
        self.create_dashboard_tab()
        self.create_processes_tab()
        self.create_network_tab()
        self.create_startup_tab()
        self.create_cleanup_tab()
        self.create_security_tab()
        self.create_health_tab()
        self.create_optimizer_tab()

        self.show_tab("dashboard")
        self.start_monitoring_thread()
        self.schedule_ui_updates()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def configure_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure("Dark.TFrame", background=COLORS["background"])
        style.configure("Card.TFrame", background=COLORS["card"])
        style.configure("Glass.TFrame", background=COLORS["glass"])
        style.configure("Sidebar.TFrame", background=COLORS["sidebar"])
        style.configure(
            "TLabel",
            background=COLORS["background"],
            foreground=COLORS["text"],
            font=("Segoe UI", 11),
        )
        style.configure(
            "Card.TLabel",
            background=COLORS["card"],
            foreground=COLORS["text"],
            font=("Segoe UI", 11),
        )
        style.configure(
            "Title.TLabel",
            background=COLORS["background"],
            foreground=COLORS["text"],
            font=("Segoe UI", 18, "bold"),
        )
        style.configure(
            "Dim.TLabel",
            background=COLORS["background"],
            foreground=COLORS["text_dim"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "TButton",
            background=COLORS["glass"],
            foreground=COLORS["text"],
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
            focusthickness=0,
            padding=8,
        )
        style.map(
            "TButton",
            background=[("active", COLORS["accent"]), ("pressed", COLORS["accent"])],
            foreground=[("active", COLORS["background"]), ("pressed", COLORS["background"])],
        )
        style.configure(
            "Treeview",
            background=COLORS["glass"],
            foreground=COLORS["text"],
            fieldbackground=COLORS["glass"],
            bordercolor=COLORS["glass"],
            rowheight=28,
            font=("Consolas", 10),
        )
        style.configure(
            "Treeview.Heading",
            background=COLORS["sidebar"],
            foreground=COLORS["accent"],
            font=("Segoe UI", 10, "bold"),
            relief="flat",
        )
        style.map("Treeview", background=[("selected", COLORS["blue"])])

    def build_layout(self):
        main = ttk.Frame(self.root, style="Dark.TFrame")
        main.pack(fill="both", expand=True)

        self.sidebar = ttk.Frame(main, width=200, style="Sidebar.TFrame")
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        title = tk.Label(
            self.sidebar,
            text="MENU",
            bg=COLORS["sidebar"],
            fg=COLORS["text"],
            font=("Segoe UI", 18, "bold"),
        )
        title.pack(pady=(20, 15))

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

        for text, key in nav_items:
            btn = tk.Button(
                self.sidebar,
                text=text,
                command=lambda k=key: self.show_tab(k),
                bg=COLORS["sidebar"],
                fg=COLORS["text"],
                activebackground=COLORS["accent"],
                activeforeground=COLORS["background"],
                relief="flat",
                bd=0,
                font=("Segoe UI", 11, "bold"),
                padx=14,
                pady=10,
                anchor="w",
            )
            btn.pack(fill="x", padx=10, pady=2)
            self.nav_buttons[key] = btn

        self.content = ttk.Frame(main, style="Dark.TFrame")
        self.content.pack(side="left", fill="both", expand=True)

    def create_tab_container(self, key, title_text):
        frame = ttk.Frame(self.content, style="Dark.TFrame")
        header = ttk.Label(frame, text=title_text, style="Title.TLabel")
        header.pack(anchor="w", padx=20, pady=(15, 10))
        self.tab_frames[key] = frame
        return frame

    def show_tab(self, key):
        self.current_tab = key
        for k, frame in self.tab_frames.items():
            if k == key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.configure(bg=COLORS["accent"], fg=COLORS["background"])
            else:
                btn.configure(bg=COLORS["sidebar"], fg=COLORS["text"])
        if key == "processes":
            self.refresh_processes()
        elif key == "network":
            self.refresh_network_tab()
        elif key == "startup":
            self.refresh_startup_items()
        elif key == "security":
            self.scan_processes_security()
        elif key == "health":
            self.refresh_health_tab()

    # Dashboard
    def create_dashboard_tab(self):
        frame = self.create_tab_container("dashboard", "📊 Dashboard")
        cards_wrap = ttk.Frame(frame, style="Dark.TFrame")
        cards_wrap.pack(fill="x", padx=20, pady=5)
        self.dashboard_metric_labels = {}
        for i, (name, color) in enumerate(
            [
                ("CPU Usage", COLORS["red"]),
                ("RAM Usage", COLORS["yellow"]),
                ("Disk Usage", COLORS["green"]),
                ("Network", COLORS["blue"]),
            ]
        ):
            card = ttk.Frame(cards_wrap, style="Card.TFrame")
            card.grid(row=0, column=i, sticky="nsew", padx=6, pady=6)
            cards_wrap.grid_columnconfigure(i, weight=1)
            ttk.Label(card, text=name, style="Card.TLabel").pack(anchor="w", padx=15, pady=(12, 2))
            val = tk.Label(card, text="0", bg=COLORS["card"], fg=color, font=("Segoe UI", 24, "bold"))
            val.pack(anchor="w", padx=15, pady=(0, 12))
            self.dashboard_metric_labels[name] = val

        charts_wrap = ttk.Frame(frame, style="Dark.TFrame")
        charts_wrap.pack(fill="both", expand=True, padx=20, pady=(5, 20))
        charts_wrap.columnconfigure(0, weight=1)
        charts_wrap.columnconfigure(1, weight=1)
        charts_wrap.rowconfigure(0, weight=1)
        charts_wrap.rowconfigure(1, weight=1)

        if MATPLOTLIB_AVAILABLE:
            self.dashboard_fig = Figure(figsize=(10, 6), dpi=100)
            self.dashboard_fig.patch.set_facecolor(COLORS["background"])
            self.ax_cpu = self.dashboard_fig.add_subplot(221)
            self.ax_ram = self.dashboard_fig.add_subplot(222)
            self.ax_net = self.dashboard_fig.add_subplot(223)
            self.ax_disk = self.dashboard_fig.add_subplot(224)
            self.chart_canvas = FigureCanvasTkAgg(self.dashboard_fig, master=charts_wrap)
            self.chart_canvas.get_tk_widget().grid(row=0, column=0, columnspan=2, rowspan=2, sticky="nsew")
            self.style_axes()
            self.update_charts()
        else:
            self.chart_fallback = tk.Text(
                charts_wrap,
                bg=COLORS["glass"],
                fg=COLORS["text"],
                font=("Consolas", 12),
                insertbackground=COLORS["text"],
                relief="flat",
                wrap="word",
            )
            self.chart_fallback.grid(row=0, column=0, columnspan=2, rowspan=2, sticky="nsew")
            self.chart_fallback.insert("end", "matplotlib not available. Live chart fallback enabled.\n")
            self.chart_fallback.configure(state="disabled")

    def style_axes(self):
        for ax in [self.ax_cpu, self.ax_ram, self.ax_net, self.ax_disk]:
            ax.set_facecolor(COLORS["glass"])
            ax.tick_params(colors=COLORS["text_dim"])
            for spine in ax.spines.values():
                spine.set_color(COLORS["text_dim"])

    def update_charts(self):
        if not MATPLOTLIB_AVAILABLE:
            return
        try:
            x = list(range(len(self.history["cpu"])))
            self.ax_cpu.clear()
            self.ax_ram.clear()
            self.ax_net.clear()
            self.ax_disk.clear()
            self.style_axes()
            self.ax_cpu.plot(x, self.history["cpu"], color=COLORS["red"], linewidth=2)
            self.ax_cpu.set_title("CPU Usage %", color=COLORS["text"])
            self.ax_cpu.set_ylim(0, 100)
            self.ax_ram.plot(x, self.history["ram"], color=COLORS["yellow"], linewidth=2)
            self.ax_ram.set_title("RAM Usage %", color=COLORS["text"])
            self.ax_ram.set_ylim(0, 100)
            self.ax_net.plot(x, self.history["net"], color=COLORS["blue"], linewidth=2)
            self.ax_net.set_title("Network Activity MB/s", color=COLORS["text"])
            disk_used = self.metrics["disk"]
            disk_free = max(0.0, 100.0 - disk_used)
            self.ax_disk.pie(
                [disk_used, disk_free],
                colors=[COLORS["red"], COLORS["green"]],
                labels=["Used", "Free"],
                textprops={"color": COLORS["text"]},
                autopct="%1.1f%%",
            )
            self.ax_disk.set_title("Disk Usage", color=COLORS["text"])
            self.dashboard_fig.tight_layout()
            self.chart_canvas.draw()
        except Exception:
            pass

    # Processes
    def create_processes_tab(self):
        frame = self.create_tab_container("processes", "⚙️ Processes")
        control = ttk.Frame(frame, style="Dark.TFrame")
        control.pack(fill="x", padx=20, pady=6)
        ttk.Label(control, text="Search:", style="TLabel").pack(side="left", padx=(0, 8))
        self.process_search_var = tk.StringVar()
        self.process_search_var.trace_add("write", lambda *_: self.apply_process_filter())
        self.process_search = tk.Entry(
            control,
            textvariable=self.process_search_var,
            bg=COLORS["glass"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            relief="flat",
            font=("Consolas", 11),
        )
        self.process_search.pack(side="left", fill="x", expand=True, padx=(0, 10), ipady=4)
        ttk.Button(control, text="🔄 Refresh", command=self.refresh_processes).pack(side="left", padx=4)
        ttk.Button(control, text="⏹️ Kill", command=self.kill_selected_process).pack(side="left", padx=4)
        ttk.Button(control, text="⏸️ Suspend", command=self.suspend_selected_process).pack(side="left", padx=4)
        ttk.Button(control, text="🚀 Boost", command=self.boost_selected_process).pack(side="left", padx=4)
        columns = ("pid", "name", "cpu", "ram", "risk")
        self.process_tree = ttk.Treeview(frame, columns=columns, show="headings")
        for col, width in [("pid", 100), ("name", 360), ("cpu", 120), ("ram", 140), ("risk", 180)]:
            self.process_tree.heading(col, text=col.upper())
            self.process_tree.column(col, width=width, anchor="w")
        self.process_tree.pack(fill="both", expand=True, padx=20, pady=(6, 20))

    def assess_process_risk(self, name, cpu_pct, ram_mb):
        lname = (name or "").lower()
        if cpu_pct > 50 or ram_mb > 500:
            return "⚠️ Hog"
        if any(keyword in lname for keyword in SUSPICIOUS_KEYWORDS):
            return "⚠️ Risky"
        if lname in SAFE_APPS:
            return "Safe"
        return "Safe"

    def refresh_processes(self):
        procs = []
        try:
            for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
                try:
                    info = p.info
                    ram_mb = (info.get("memory_info").rss / 1024 / 1024) if info.get("memory_info") else 0.0
                    cpu_pct = info.get("cpu_percent") or 0.0
                    risk = self.assess_process_risk(info.get("name", ""), cpu_pct, ram_mb)
                    procs.append(
                        {
                            "pid": info.get("pid", 0),
                            "name": info.get("name", "unknown"),
                            "cpu": cpu_pct,
                            "ram": ram_mb,
                            "risk": risk,
                        }
                    )
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        except Exception as exc:
            messagebox.showerror("Process Error", f"Failed to load processes: {exc}")
            return
        procs.sort(key=lambda x: x["cpu"], reverse=True)
        self.processes_cache = procs
        self.apply_process_filter()

    def apply_process_filter(self):
        query = self.process_search_var.get().strip().lower() if hasattr(self, "process_search_var") else ""
        for item in self.process_tree.get_children():
            self.process_tree.delete(item)
        for proc in self.processes_cache:
            haystack = f"{proc['pid']} {proc['name']} {proc['risk']}".lower()
            if query and query not in haystack:
                continue
            self.process_tree.insert(
                "",
                "end",
                values=(proc["pid"], proc["name"], f"{proc['cpu']:.1f}", f"{proc['ram']:.1f}", proc["risk"]),
            )

    def get_selected_process_pid(self):
        selected = self.process_tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a process first.")
            return None
        values = self.process_tree.item(selected[0], "values")
        if not values:
            return None
        return int(values[0])

    def kill_selected_process(self):
        pid = self.get_selected_process_pid()
        if pid is None:
            return
        if not messagebox.askyesno("Confirm Kill", f"Terminate process PID {pid}?"):
            return
        try:
            psutil.Process(pid).terminate()
            messagebox.showinfo("Success", f"Process {pid} terminated.")
            self.refresh_processes()
        except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
            messagebox.showerror("Error", f"Failed to terminate process: {exc}")

    def suspend_selected_process(self):
        pid = self.get_selected_process_pid()
        if pid is None:
            return
        try:
            psutil.Process(pid).suspend()
            messagebox.showinfo("Success", f"Process {pid} suspended.")
        except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
            messagebox.showerror("Error", f"Failed to suspend process: {exc}")

    def boost_selected_process(self):
        pid = self.get_selected_process_pid()
        if pid is None:
            return
        if not messagebox.askyesno(
            "Confirm Boost",
            (
                f"Boost priority for PID {pid}?\n\n"
                "Warning: Raising process priority can impact system stability."
            ),
        ):
            return
        try:
            proc = psutil.Process(pid)
            if os.name == "nt" and hasattr(psutil, "HIGH_PRIORITY_CLASS"):
                proc.nice(psutil.HIGH_PRIORITY_CLASS)
            else:
                proc.nice(-10)
            messagebox.showinfo("Success", f"Process {pid} priority boosted.")
        except (psutil.NoSuchProcess, psutil.AccessDenied, ValueError) as exc:
            messagebox.showerror("Error", f"Failed to boost process: {exc}")

    # Network
    def create_network_tab(self):
        frame = self.create_tab_container("network", "🌐 Network")
        stats_wrap = ttk.Frame(frame, style="Dark.TFrame")
        stats_wrap.pack(fill="x", padx=20, pady=8)
        self.net_stat_labels = {}
        stat_names = [
            "Download Speed (MB/s)",
            "Upload Speed (MB/s)",
            "Total Downloaded (GB)",
            "Total Uploaded (GB)",
        ]
        for i, stat in enumerate(stat_names):
            card = ttk.Frame(stats_wrap, style="Card.TFrame")
            card.grid(row=0, column=i, sticky="nsew", padx=6)
            stats_wrap.grid_columnconfigure(i, weight=1)
            ttk.Label(card, text=stat, style="Card.TLabel").pack(anchor="w", padx=12, pady=(10, 4))
            lbl = tk.Label(card, text="0", bg=COLORS["card"], fg=COLORS["accent"], font=("Segoe UI", 16, "bold"))
            lbl.pack(anchor="w", padx=12, pady=(0, 10))
            self.net_stat_labels[stat] = lbl

        adapter_wrap = ttk.Frame(frame, style="Dark.TFrame")
        adapter_wrap.pack(fill="both", expand=True, padx=20, pady=(8, 6))
        ttk.Label(adapter_wrap, text="Network Adapters", style="TLabel").pack(anchor="w")
        self.adapters_tree = ttk.Treeview(adapter_wrap, columns=("adapter", "ip", "mac", "status"), show="headings", height=7)
        for col, width in [("adapter", 260), ("ip", 220), ("mac", 220), ("status", 120)]:
            self.adapters_tree.heading(col, text=col.upper())
            self.adapters_tree.column(col, width=width, anchor="w")
        self.adapters_tree.pack(fill="x", pady=(4, 8))

        conn_header = ttk.Frame(frame, style="Dark.TFrame")
        conn_header.pack(fill="x", padx=20, pady=(0, 4))
        ttk.Label(conn_header, text="Active Connections", style="TLabel").pack(side="left")
        ttk.Button(conn_header, text="🔄 Refresh", command=self.refresh_connections).pack(side="right")
        self.connections_tree = ttk.Treeview(frame, columns=("local", "remote", "status", "pid"), show="headings")
        for col, width in [("local", 300), ("remote", 300), ("status", 140), ("pid", 100)]:
            self.connections_tree.heading(col, text=col.upper())
            self.connections_tree.column(col, width=width, anchor="w")
        self.connections_tree.pack(fill="both", expand=True, padx=20, pady=(0, 20))

    def refresh_network_tab(self):
        self.update_network_stats_labels()
        self.refresh_adapters()
        self.refresh_connections()

    def update_network_stats_labels(self):
        self.net_stat_labels["Download Speed (MB/s)"].configure(text=f"{self.metrics['download_mbps']:.2f}")
        self.net_stat_labels["Upload Speed (MB/s)"].configure(text=f"{self.metrics['upload_mbps']:.2f}")
        self.net_stat_labels["Total Downloaded (GB)"].configure(text=f"{self.metrics['bytes_recv'] / 1024 / 1024 / 1024:.2f}")
        self.net_stat_labels["Total Uploaded (GB)"].configure(text=f"{self.metrics['bytes_sent'] / 1024 / 1024 / 1024:.2f}")

    def refresh_adapters(self):
        for item in self.adapters_tree.get_children():
            self.adapters_tree.delete(item)
        try:
            addrs = psutil.net_if_addrs()
            stats = psutil.net_if_stats()
            for name, values in addrs.items():
                ip = "N/A"
                mac = "N/A"
                for a in values:
                    if getattr(socket, "AF_INET", None) == a.family:
                        ip = a.address
                    if str(a.family).endswith("AF_LINK") or str(a.family).endswith("AF_PACKET"):
                        mac = a.address
                status = "UP" if stats.get(name) and stats[name].isup else "DOWN"
                self.adapters_tree.insert("", "end", values=(name, ip, mac, status))
        except Exception as exc:
            self.adapters_tree.insert("", "end", values=("Error", str(exc), "-", "-"))

    def refresh_connections(self):
        for item in self.connections_tree.get_children():
            self.connections_tree.delete(item)
        try:
            conns = psutil.net_connections(kind="inet")
            for conn in conns[:20]:
                local = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else "-"
                remote = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else "-"
                self.connections_tree.insert("", "end", values=(local, remote, conn.status, conn.pid or "-"))
        except Exception as exc:
            self.connections_tree.insert("", "end", values=("Error", str(exc), "-", "-"))

    # Startup
    def create_startup_tab(self):
        frame = self.create_tab_container("startup", "🚀 Startup")
        control = ttk.Frame(frame, style="Dark.TFrame")
        control.pack(fill="x", padx=20, pady=6)
        ttk.Button(control, text="🔄 Refresh", command=self.refresh_startup_items).pack(side="left", padx=4)
        ttk.Button(control, text="❌ Disable", command=self.disable_startup_item).pack(side="left", padx=4)
        ttk.Button(control, text="✅ Enable", command=self.enable_startup_item).pack(side="left", padx=4)
        self.startup_info_label = ttk.Label(frame, text="", style="Dim.TLabel")
        self.startup_info_label.pack(anchor="w", padx=20, pady=(0, 4))
        self.startup_tree = ttk.Treeview(frame, columns=("name", "path", "enabled"), show="headings")
        for col, width in [("name", 260), ("path", 700), ("enabled", 120)]:
            self.startup_tree.heading(col, text=col.upper())
            self.startup_tree.column(col, width=width, anchor="w")
        self.startup_tree.pack(fill="both", expand=True, padx=20, pady=(0, 20))

    def refresh_startup_items(self):
        for item in self.startup_tree.get_children():
            self.startup_tree.delete(item)
        if os.name != "nt" or not WINREG_AVAILABLE:
            self.startup_info_label.configure(text="Startup management is only available on Windows with registry access.")
            return
        self.startup_info_label.configure(text="Windows startup entries from HKCU/HKLM Run keys")
        keys = [
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run"),
        ]
        for hive, key_path in keys:
            try:
                with winreg.OpenKey(hive, key_path, 0, winreg.KEY_READ) as key:
                    i = 0
                    while True:
                        try:
                            name, value, _ = winreg.EnumValue(key, i)
                            display = f"{name} ({'HKCU' if hive == winreg.HKEY_CURRENT_USER else 'HKLM'})"
                            self.startup_tree.insert("", "end", values=(display, str(value), "Enabled"))
                            i += 1
                        except OSError:
                            break
            except Exception:
                continue

    def get_selected_startup(self):
        selected = self.startup_tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a startup entry first.")
            return None
        return self.startup_tree.item(selected[0], "values")

    def disable_startup_item(self):
        row = self.get_selected_startup()
        if row is None:
            return
        if os.name != "nt" or not WINREG_AVAILABLE:
            messagebox.showinfo("Unavailable", "Startup management requires Windows registry support.")
            return
        full_name = row[0]
        name = full_name.split(" (")[0]
        hive_name = "HKCU" if "HKCU" in full_name else "HKLM"
        if hive_name == "HKLM" and not messagebox.askyesno(
            "Confirm Disable (System-wide)",
            (
                f"{name} is a system-wide startup entry (HKLM).\n\n"
                "Disabling it may impact system behavior. Continue?"
            ),
        ):
            return
        hive = winreg.HKEY_CURRENT_USER if hive_name == "HKCU" else winreg.HKEY_LOCAL_MACHINE
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        try:
            with winreg.OpenKey(hive, key_path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
            messagebox.showinfo("Success", f"Disabled startup entry: {name}")
            self.refresh_startup_items()
        except Exception as exc:
            messagebox.showerror("Error", f"Failed to disable startup entry: {exc}")

    def enable_startup_item(self):
        if os.name != "nt" or not WINREG_AVAILABLE:
            messagebox.showinfo("Unavailable", "Startup management requires Windows registry support.")
            return
        name = simpledialog.askstring("Enable Startup", "App name:")
        if not name:
            return
        path = simpledialog.askstring("Enable Startup", "Executable path/command:")
        if not path:
            return
        try:
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, name, 0, winreg.REG_SZ, path)
            messagebox.showinfo("Success", "Startup entry enabled in HKCU.")
            self.refresh_startup_items()
        except Exception as exc:
            messagebox.showerror("Error", f"Failed to enable startup entry: {exc}")

    # Cleanup
    def create_cleanup_tab(self):
        frame = self.create_tab_container("cleanup", "🧹 Cleanup")
        controls = ttk.Frame(frame, style="Dark.TFrame")
        controls.pack(fill="x", padx=20, pady=8)
        ttk.Button(controls, text="🧹 Clean Temp", command=self.clean_temp_files).pack(side="left", padx=4)
        ttk.Button(controls, text="🗑️ Empty Recycle", command=self.empty_recycle_bin).pack(side="left", padx=4)
        ttk.Button(controls, text="📁 Find Large Files", command=self.find_large_files).pack(side="left", padx=4)
        ttk.Button(controls, text="📑 Find Duplicates", command=self.find_duplicates).pack(side="left", padx=4)
        self.cleanup_output = tk.Text(
            frame,
            bg=COLORS["glass"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            font=("Consolas", 10),
            relief="flat",
            wrap="word",
        )
        self.cleanup_output.pack(fill="both", expand=True, padx=20, pady=(6, 20))

    def append_cleanup_output(self, text):
        def _append():
            self.cleanup_output.insert("end", f"{text}\n")
            self.cleanup_output.see("end")

        if threading.current_thread() is threading.main_thread():
            _append()
        else:
            self.root.after(0, _append)

    def run_cleanup_task(self, label, target):
        if self.cleanup_task_running:
            messagebox.showinfo("Cleanup Busy", "Another cleanup scan is already running.")
            return
        self.cleanup_task_running = True
        self.append_cleanup_output(f"{label} started...")

        def worker():
            try:
                target()
            finally:
                self.cleanup_task_running = False
                self.append_cleanup_output(f"{label} finished.")

        threading.Thread(target=worker, daemon=True).start()

    def clean_temp_files(self):
        if not messagebox.askyesno(
            "Confirm Temp Cleanup",
            "Delete files and folders from the temporary directory?",
        ):
            return
        temp_dir = tempfile.gettempdir()
        deleted_count = 0
        freed = 0
        errors = 0
        for name in os.listdir(temp_dir):
            path = os.path.join(temp_dir, name)
            try:
                if os.path.isfile(path) or os.path.islink(path):
                    size = os.path.getsize(path)
                    os.unlink(path)
                    deleted_count += 1
                    freed += size
                elif os.path.isdir(path):
                    size = self.get_folder_size(path)
                    shutil.rmtree(path, ignore_errors=True)
                    deleted_count += 1
                    freed += size
            except Exception:
                errors += 1
        self.append_cleanup_output(
            f"Clean Temp complete: deleted {deleted_count} items, freed {freed / 1024 / 1024:.2f} MB, errors {errors}."
        )

    def empty_recycle_bin(self):
        if os.name != "nt":
            self.append_cleanup_output("Empty Recycle is only available on Windows.")
            return
        if not messagebox.askyesno(
            "Confirm Empty Recycle Bin",
            "Permanently empty the recycle bin contents?",
        ):
            return
        try:
            import ctypes

            SHERB_NOCONFIRMATION = 0x00000001
            SHERB_NOPROGRESSUI = 0x00000002
            SHERB_NOSOUND = 0x00000004
            ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND)
            self.append_cleanup_output("Recycle bin emptied successfully.")
        except Exception as exc:
            self.append_cleanup_output(f"Failed to empty recycle bin: {exc}")

    def find_large_files(self):
        if not messagebox.askyesno(
            "Confirm Large File Scan",
            "Large file scanning can take a long time. Continue?",
        ):
            return
        self.run_cleanup_task("Large file scan", self._find_large_files_worker)

    def _find_large_files_worker(self):
        root_path = "C:\\" if os.name == "nt" and os.path.exists("C:\\") else "/"
        threshold = 100 * 1024 * 1024
        large_files = []
        self.append_cleanup_output(f"Scanning for files >100MB in {root_path} (this may take time)...")
        try:
            for base, _, files in os.walk(root_path):
                for file in files:
                    path = os.path.join(base, file)
                    try:
                        size = os.path.getsize(path)
                        if size > threshold:
                            large_files.append((path, size))
                    except Exception:
                        continue
        except Exception as exc:
            self.append_cleanup_output(f"Large file scan error: {exc}")
            return
        large_files.sort(key=lambda x: x[1], reverse=True)
        top = large_files[:20]
        self.append_cleanup_output(f"Found {len(large_files)} files >100MB. Top {len(top)}:")
        for path, size in top:
            self.append_cleanup_output(f"  {size / 1024 / 1024:.1f} MB - {path}")

    def find_duplicates(self):
        if not messagebox.askyesno(
            "Confirm Duplicate Scan",
            "Duplicate scanning can take a long time. Continue?",
        ):
            return
        self.run_cleanup_task("Duplicate scan", self._find_duplicates_worker)

    def _find_duplicates_worker(self):
        root_path = "C:\\" if os.name == "nt" and os.path.exists("C:\\") else "/"
        hashes = {}
        duplicates = []
        scanned = 0
        self.append_cleanup_output(
            f"Scanning duplicates in {root_path} using MD5 (fast fingerprinting, not for security)..."
        )
        try:
            for base, _, files in os.walk(root_path):
                for file in files:
                    path = os.path.join(base, file)
                    try:
                        if os.path.getsize(path) == 0:
                            continue
                        file_hash = self.md5_file(path)
                        scanned += 1
                        if file_hash in hashes:
                            duplicates.append((path, hashes[file_hash]))
                        else:
                            hashes[file_hash] = path
                    except Exception:
                        continue
        except Exception as exc:
            self.append_cleanup_output(f"Duplicate scan error: {exc}")
            return
        self.append_cleanup_output(f"Scanned {scanned} files. Duplicates found: {len(duplicates)}")
        for dup, original in duplicates[:20]:
            self.append_cleanup_output(f"  DUP: {dup}\n    ORIG: {original}")

    def md5_file(self, path):
        h = hashlib.md5()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()

    def get_folder_size(self, path):
        total = 0
        for base, _, files in os.walk(path):
            for f in files:
                fp = os.path.join(base, f)
                try:
                    total += os.path.getsize(fp)
                except Exception:
                    pass
        return total

    # Security
    def create_security_tab(self):
        frame = self.create_tab_container("security", "🛡️ Security")
        controls = ttk.Frame(frame, style="Dark.TFrame")
        controls.pack(fill="x", padx=20, pady=8)
        ttk.Button(controls, text="🔍 Scan Processes", command=self.scan_processes_security).pack(side="left", padx=4)
        ttk.Button(controls, text="📱 Monitor USB", command=self.monitor_usb).pack(side="left", padx=4)
        self.security_status = ttk.Label(frame, text="", style="TLabel")
        self.security_status.pack(anchor="w", padx=20, pady=(0, 6))
        self.security_tree = ttk.Treeview(frame, columns=("type", "name", "status"), show="headings")
        for col, width in [("type", 180), ("name", 600), ("status", 240)]:
            self.security_tree.heading(col, text=col.upper())
            self.security_tree.column(col, width=width, anchor="w")
        self.security_tree.pack(fill="both", expand=True, padx=20, pady=(0, 20))

    def scan_processes_security(self):
        for item in self.security_tree.get_children():
            self.security_tree.delete(item)
        threats = []
        try:
            for p in psutil.process_iter(["name", "pid"]):
                try:
                    name = (p.info.get("name") or "").lower()
                    for keyword in SUSPICIOUS_KEYWORDS:
                        if keyword in name:
                            threats.append((keyword, p.info.get("name", "unknown"), p.info.get("pid", 0)))
                            break
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        except Exception as exc:
            self.security_status.configure(text=f"Security scan failed: {exc}", foreground=COLORS["red"])
            return
        if not threats:
            self.security_status.configure(text="✅ SAFE - No suspicious processes found.", foreground=COLORS["green"])
            self.security_tree.insert("", "end", values=("Process", "No suspicious processes", "✅ SAFE"))
            return
        self.security_status.configure(
            text=f"⚠️ SUSPICIOUS - {len(threats)} potential threats detected.",
            foreground=COLORS["yellow"],
        )
        for keyword, name, pid in threats:
            self.security_tree.insert("", "end", values=("Process", f"{name} (PID {pid})", f"⚠️ Matched '{keyword}'"))

    def monitor_usb(self):
        try:
            found = 0
            for p in psutil.disk_partitions(all=False):
                device = (p.device or "").lower()
                opts = (p.opts or "").lower()
                if "removable" in opts or "usb" in device or "media" in (p.mountpoint or "").lower():
                    self.security_tree.insert("", "end", values=("USB", p.device, f"Mounted at {p.mountpoint}"))
                    found += 1
            if found == 0:
                self.security_tree.insert("", "end", values=("USB", "No removable drives", "✅ SAFE"))
        except Exception as exc:
            self.security_tree.insert("", "end", values=("USB", "Error", str(exc)))

    # Health
    def create_health_tab(self):
        frame = self.create_tab_container("health", "❤️ Health")
        cards = ttk.Frame(frame, style="Dark.TFrame")
        cards.pack(fill="x", padx=20, pady=8)
        self.health_metric_labels = {}
        for i, title in enumerate(["🔌 Power", "⏱️ Uptime", "💾 Storage", "🌡️ Temperature"]):
            card = ttk.Frame(cards, style="Card.TFrame")
            card.grid(row=0, column=i, sticky="nsew", padx=6)
            cards.grid_columnconfigure(i, weight=1)
            ttk.Label(card, text=title, style="Card.TLabel").pack(anchor="w", padx=12, pady=(10, 3))
            lbl = tk.Label(card, text="N/A", bg=COLORS["card"], fg=COLORS["accent"], font=("Segoe UI", 16, "bold"))
            lbl.pack(anchor="w", padx=12, pady=(0, 10))
            self.health_metric_labels[title] = lbl
        ttk.Label(frame, text="System Details", style="TLabel").pack(anchor="w", padx=20, pady=(12, 4))
        self.health_details = tk.Text(
            frame,
            bg=COLORS["glass"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            font=("Consolas", 10),
            relief="flat",
            wrap="word",
        )
        self.health_details.pack(fill="both", expand=True, padx=20, pady=(0, 20))

    def get_cpu_temperature(self):
        try:
            temps = psutil.sensors_temperatures()
            if not temps:
                return None
            for _, entries in temps.items():
                if entries:
                    cur = getattr(entries[0], "current", None)
                    if cur is not None:
                        return cur
        except Exception:
            return None
        return None

    def refresh_health_tab(self):
        try:
            batt = psutil.sensors_battery()
            power = f"{batt.percent:.0f}% ({'Charging' if batt.power_plugged else 'Discharging'})" if batt else "No battery"
            uptime_seconds = max(0, time.time() - psutil.boot_time())
            uptime_hours = uptime_seconds / 3600
            disk = psutil.disk_usage("/")
            storage_text = f"{disk.used / 1024**3:.1f}/{disk.total / 1024**3:.1f} GB"
            temp = self.get_cpu_temperature()
            temp_text = f"{temp:.1f}°C" if temp is not None else "Not available"
            self.health_metric_labels["🔌 Power"].configure(text=power)
            self.health_metric_labels["⏱️ Uptime"].configure(text=f"{uptime_hours:.1f} h")
            self.health_metric_labels["💾 Storage"].configure(text=storage_text)
            self.health_metric_labels["🌡️ Temperature"].configure(text=temp_text)
            cpu_freq = psutil.cpu_freq()
            vm = psutil.virtual_memory()
            du = psutil.disk_usage("/")
            boot = datetime.datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S")
            details = [
                f"Platform: {platform.system()} {platform.release()} ({platform.machine()})",
                f"CPU Cores: {psutil.cpu_count(logical=False)} physical / {psutil.cpu_count(logical=True)} logical",
                f"CPU Frequency: {cpu_freq.current:.0f} MHz" if cpu_freq else "CPU Frequency: N/A",
                f"Total RAM: {vm.total / 1024**3:.2f} GB",
                f"Total Disk: {du.total / 1024**3:.2f} GB",
                f"CPU Usage: {self.metrics['cpu']:.1f}%",
                f"RAM Usage: {self.metrics['ram']:.1f}%",
                f"Disk Usage: {self.metrics['disk']:.1f}%",
                f"Process Count: {len(psutil.pids())}",
                f"Boot Time: {boot}",
            ]
            self.health_details.delete("1.0", "end")
            self.health_details.insert("end", "\n".join(details))
        except Exception as exc:
            self.health_details.delete("1.0", "end")
            self.health_details.insert("end", f"Failed to load health data: {exc}")

    # Optimizer
    def create_optimizer_tab(self):
        frame = self.create_tab_container("optimizer", "⚡ Optimizer")
        profiles = ttk.Frame(frame, style="Dark.TFrame")
        profiles.pack(fill="x", padx=20, pady=8)
        self.profile_status = ttk.Label(frame, text="No profile active.", style="Dim.TLabel")
        for text, mode in [
            ("🎮 Gaming Mode", "Gaming Mode"),
            ("💼 Work Mode", "Work Mode"),
            ("🔋 Battery Saver", "Battery Saver"),
            ("⚡ Performance Mode", "Performance Mode"),
        ]:
            ttk.Button(profiles, text=text, command=lambda m=mode: self.activate_profile(m)).pack(side="left", padx=4)
        self.profile_status.pack(anchor="w", padx=20, pady=(2, 10))
        actions = ttk.Frame(frame, style="Dark.TFrame")
        actions.pack(fill="x", padx=20, pady=(0, 8))
        ttk.Button(actions, text="🚀 Optimize Now", command=self.optimize_now).pack(side="left", padx=4)
        ttk.Button(actions, text="📊 Generate Report", command=self.generate_report).pack(side="left", padx=4)
        self.optimizer_output = tk.Text(
            frame,
            bg=COLORS["glass"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            font=("Consolas", 10),
            relief="flat",
            wrap="word",
        )
        self.optimizer_output.pack(fill="both", expand=True, padx=20, pady=(6, 20))

    def append_optimizer_output(self, text):
        self.optimizer_output.insert("end", f"{text}\n")
        self.optimizer_output.see("end")

    def activate_profile(self, mode):
        self.profile_status.configure(text=f"Active Profile: {mode}")
        self.append_optimizer_output(f"{mode} activated (simulation).")
        if mode == "Gaming Mode":
            self.append_optimizer_output("- Simulated: reduced background application load.")
            self.append_optimizer_output("- Simulated: prioritized foreground resources.")
        elif mode == "Work Mode":
            self.append_optimizer_output("- Simulated: tuned notifications for focus.")
            self.append_optimizer_output("- Simulated: scheduled non-critical updates.")
        elif mode == "Battery Saver":
            self.append_optimizer_output("- Simulated: reduced background sync activities.")
            self.append_optimizer_output("- Simulated: applied power-saving constraints.")
        elif mode == "Performance Mode":
            self.append_optimizer_output("- Simulated: maximized performance policy.")
            self.append_optimizer_output("- Simulated: prioritized high-CPU tasks.")

    def optimize_now(self):
        self.append_optimizer_output("Starting one-click optimization (simulation)...")
        for step in [
            "Memory optimization routine executed.",
            "Temporary cache flush requested.",
            "Inactive process sweep completed.",
            "Network stack optimization checked.",
            "Startup impact analysis refreshed.",
            "Optimization complete.",
        ]:
            self.append_optimizer_output(f"- Simulated: {step}")

    def generate_report(self):
        try:
            report = [
                "=== System Health Report ===",
                f"CPU Usage: {self.metrics['cpu']:.1f}%",
                f"RAM Usage: {self.metrics['ram']:.1f}%",
                f"Disk Usage: {self.metrics['disk']:.1f}%",
                f"Network Down: {self.metrics['download_mbps']:.2f} MB/s",
                f"Network Up: {self.metrics['upload_mbps']:.2f} MB/s",
                f"Process Count: {len(psutil.pids())}",
                f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            ]
            self.append_optimizer_output("\n".join(report))
        except Exception as exc:
            self.append_optimizer_output(f"Failed to generate report: {exc}")

    # Monitoring
    def start_monitoring_thread(self):
        self.monitor_thread = threading.Thread(target=self.background_monitoring, daemon=True)
        self.monitor_thread.start()

    def background_monitoring(self):
        psutil.cpu_percent(interval=None)
        while not self.stop_event.is_set():
            try:
                cpu = psutil.cpu_percent(interval=None)
                ram = psutil.virtual_memory().percent
                disk = psutil.disk_usage("/").percent
                now = time.time()
                io = psutil.net_io_counters()
                dt = max(now - self.last_net_time, 1e-6)
                recv_speed = (io.bytes_recv - self.last_net_io.bytes_recv) / dt / 1024 / 1024
                sent_speed = (io.bytes_sent - self.last_net_io.bytes_sent) / dt / 1024 / 1024
                self.last_net_io = io
                self.last_net_time = now
                self.metrics.update(
                    {
                        "cpu": cpu,
                        "ram": ram,
                        "disk": disk,
                        "download_mbps": max(0.0, recv_speed),
                        "upload_mbps": max(0.0, sent_speed),
                        "bytes_recv": io.bytes_recv,
                        "bytes_sent": io.bytes_sent,
                    }
                )
                self.history["cpu"].append(cpu)
                self.history["ram"].append(ram)
                self.history["net"].append(max(0.0, recv_speed + sent_speed))
                for key in self.history:
                    self.history[key] = self.history[key][-60:]
            except Exception:
                pass
            self.stop_event.wait(1)

    def schedule_ui_updates(self):
        if not self.running:
            return
        try:
            if self.current_tab == "dashboard":
                self.update_dashboard_metrics()
                self.update_charts()
            elif self.current_tab == "network":
                self.update_network_stats_labels()
            elif self.current_tab == "health":
                self.refresh_health_tab()
        except Exception:
            pass
        self.root.after(1000, self.schedule_ui_updates)

    def update_dashboard_metrics(self):
        self.dashboard_metric_labels["CPU Usage"].configure(text=f"{self.metrics['cpu']:.1f}%")
        self.dashboard_metric_labels["RAM Usage"].configure(text=f"{self.metrics['ram']:.1f}%")
        self.dashboard_metric_labels["Disk Usage"].configure(text=f"{self.metrics['disk']:.1f}%")
        self.dashboard_metric_labels["Network"].configure(
            text=f"↓ {self.metrics['download_mbps']:.2f} MB/s\n↑ {self.metrics['upload_mbps']:.2f} MB/s"
        )
        if not MATPLOTLIB_AVAILABLE:
            self.chart_fallback.configure(state="normal")
            self.chart_fallback.delete("1.0", "end")
            self.chart_fallback.insert(
                "end",
                "Live metrics (chart fallback)\n"
                f"CPU: {self.metrics['cpu']:.1f}%\n"
                f"RAM: {self.metrics['ram']:.1f}%\n"
                f"Disk: {self.metrics['disk']:.1f}%\n"
                f"Net Down: {self.metrics['download_mbps']:.2f} MB/s\n"
                f"Net Up: {self.metrics['upload_mbps']:.2f} MB/s\n"
                f"History depth: {len(self.history['cpu'])} sec\n",
            )
            self.chart_fallback.configure(state="disabled")

    def on_close(self):
        self.running = False
        self.stop_event.set()
        try:
            if self.monitor_thread.is_alive():
                self.monitor_thread.join(timeout=1.5)
        except Exception:
            pass
        self.root.destroy()


def main():
    root = tk.Tk()
    SystemMonitorPro(root)
    root.mainloop()


if __name__ == "__main__":
    main()
