import io
import json
import math
import os
import queue
import threading
import time
import webbrowser
from urllib.parse import unquote, urlparse

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageTk

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "ultimate_game_data.json")
# 用户的 SteamID / API Key 存在用户目录下，不放进项目目录（避免随项目提交/分享而泄露）
CONFIG_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "SteamLibrary")
CONFIG_FILE = os.path.join(CONFIG_DIR, "user_config.json")

#配色
BG_TOPBAR = "#171a21"
BG_SIDEBAR = "#171d25"
BG_MAIN = "#1b2838"
BG_INPUT = "#0f1924"
BG_ROW_HOVER = "#22384c"
BG_ROW_SELECTED = "#2a475e"
FG = "#c7d5e0"
FG_BRIGHT = "#ffffff"
FG_MUTED = "#8f98a0"
ACCENT = "#66c0f4"
FONT = "Microsoft YaHei UI"

BTN_W, BTN_H = 186, 42
BTN_NORMAL = ((0x75, 0xb0, 0x22), (0x58, 0x8a, 0x1b))
BTN_HOVER = ((0x8b, 0xc9, 0x3f), (0x6c, 0xa6, 0x22))


def _steam_librarycache():
    """本地 Steam 封面缓存目录（在线图片取不到时兜底）。"""
    candidates = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            steam_path, _ = winreg.QueryValueEx(k, "SteamPath")
            candidates.append(os.path.join(steam_path, "appcache", "librarycache"))
    except Exception:
        pass
    candidates += [
        r"D:\steam\appcache\librarycache",
        r"C:\Program Files (x86)\Steam\appcache\librarycache",
        r"C:\Program Files\Steam\appcache\librarycache",
    ]
    for p in candidates:
        if os.path.isdir(p):
            return p
    return None


def _button_image(w, h, top, bottom, radius=6, scale=2):
    """生成带圆角和垂直渐变的按钮图片（2 倍绘制后缩小，边缘更平滑）。"""
    W, H, R = w * scale, h * scale, radius * scale
    grad = Image.new("RGB", (W, H), top)
    d = ImageDraw.Draw(grad)
    for y in range(H):
        t = y / max(1, H - 1)
        d.line([(0, y), (W, y)],
               fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], radius=R, fill=255)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    return out.resize((w, h), Image.LANCZOS)


class SteamLibraryApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Steam 游戏库")
        self.root.configure(bg=BG_MAIN)
        self.root.minsize(1000, 660)
        w, h = 1180, 760
        x = max(0, (root.winfo_screenwidth() - w) // 2)
        y = max(0, (root.winfo_screenheight() - h) // 2)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

        self.games = []
        self.filtered_games = []
        self.current = None
        self.filter_mode = "all"
        self.sort_by_time = False
        self.search_text = ""
        self._data_ok = False
        self._load_error = ""
        self._empty_title = ""
        self._empty_sub = ""

        self._art_cache = {}          # appid -> PIL.Image
        self._art_appid = None
        self._art_pil = None
        self._art_state = "none"      # none / loading / ready
        self._hero_photo = None
        self._hero_size = (0, 0)
        self._steam_cache = _steam_librarycache()
        self._bg_photo = None
        self._bg_size = (0, 0)
        self._img_token = 0
        self._art_queue = queue.Queue()
        self._job_queue = queue.Queue()
        self._guide_busy = {}          # appid -> {"deadline": ts, "fetching": bool, "verb": str}
        self._lib_busy = None          # 同结构
        self._lib_msg = ""
        self._lib_msg_color = FG_MUTED
        self._game_msg = {}            # appid -> (text, color)
        self._steam_id = ""
        self._api_key = ""
        self._btn_label_shown = None
        self._load_config()

        self._btn_hover = False
        self._hint_text = ""
        self._hint_color = FG_MUTED
        self._flash_job = None
        self._resize_job = None
        self._list_w = 0

        self._row_items = []
        self._sel_index = None
        self._hover_index = None
        self._meta_text = ""
        self._desc_text = ""

        self._style = ttk.Style(self.root)
        try:
            self._style.theme_use("clam")
        except tk.TclError:
            pass
        self._style.configure(
            "Steam.Vertical.TScrollbar",
            background="#3a5a78", troughcolor=BG_SIDEBAR,
            bordercolor=BG_SIDEBAR, arrowcolor=BG_SIDEBAR,
            darkcolor="#3a5a78", lightcolor="#3a5a78", relief="flat",
        )
        self._style.map("Steam.Vertical.TScrollbar", background=[("active", "#4f7ea3")])

        self._build_ui()
        self._load_data()
        self._apply_filter()
        self._update_library_ui()
        self.root.after(80, self._poll_art)
        self.root.after(100, self._tick)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        top = tk.Frame(self.root, bg=BG_TOPBAR, height=54)
        top.pack(fill="x")
        top.pack_propagate(False)

        tk.Label(top, text="Steam", bg=BG_TOPBAR, fg="#ffffff",
                 font=("Segoe UI Semibold", 18)).pack(side="left", padx=(22, 26))

        def tab(name, active=False, command=None):
            wrap = tk.Frame(top, bg=BG_TOPBAR)
            wrap.pack(side="left", fill="y")
            lbl = tk.Label(wrap, text=name, bg=BG_TOPBAR,
                           fg=FG_BRIGHT if active else "#b8b6b4",
                           font=(FONT, 10, "bold" if active else "normal"),
                           padx=12)
            lbl.pack(side="top", expand=True)
            if active:
                tk.Frame(wrap, bg=ACCENT, height=3).pack(side="bottom", fill="x")
            elif command:
                lbl.configure(cursor="hand2")
                lbl.bind("<Enter>", lambda e: lbl.configure(fg=FG_BRIGHT))
                lbl.bind("<Leave>", lambda e: lbl.configure(fg="#b8b6b4"))
                lbl.bind("<Button-1>", lambda e: command())

        tab("商店", command=lambda: webbrowser.open("https://store.steampowered.com/"))
        tab("库", active=True)
        tab("社区", command=lambda: webbrowser.open("https://steamcommunity.com/"))

        cfg = tk.Label(top, text="⚙ 配置", bg=BG_TOPBAR, fg="#b8b6b4",
                       font=(FONT, 10), padx=14, cursor="hand2")
        cfg.pack(side="right")
        cfg.bind("<Enter>", lambda e: cfg.configure(fg=FG_BRIGHT))
        cfg.bind("<Leave>", lambda e: cfg.configure(fg="#b8b6b4"))
        cfg.bind("<Button-1>", lambda e: self.open_config())

        tk.Frame(self.root, bg="#2a475e", height=1).pack(fill="x")

        body = tk.Frame(self.root, bg=BG_SIDEBAR)
        body.pack(fill="both", expand=True)

        # ---------------- 左侧栏 ----------------
        sidebar = tk.Frame(body, bg=BG_SIDEBAR, width=306)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        head = tk.Frame(sidebar, bg=BG_SIDEBAR)
        head.pack(fill="x", padx=16, pady=(16, 8))
        tk.Label(head, text="游戏库", bg=BG_SIDEBAR, fg=FG_BRIGHT,
                 font=(FONT, 14, "bold")).pack(side="left")
        self.count_label = tk.Label(head, text="", bg=BG_SIDEBAR, fg=FG_MUTED,
                                    font=(FONT, 9))
        self.count_label.pack(side="right")

        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(
            sidebar, textvariable=self.search_var, bg=BG_INPUT, fg=FG,
            insertbackground=FG_BRIGHT, relief="flat", font=(FONT, 10),
            highlightthickness=1, highlightbackground="#2a475e",
            highlightcolor=ACCENT)
        self.search_entry.pack(fill="x", padx=16, pady=(2, 10), ipady=4)
        self._placeholder = "按名称搜索…"
        self._search_placeholder_on = False
        self.search_var.trace_add("write", self._on_search_changed)
        self.search_entry.bind("<FocusIn>", self._on_search_focus_in)
        self.search_entry.bind("<FocusOut>", self._on_search_focus_out)
        self._show_placeholder()

        tabs = tk.Frame(sidebar, bg=BG_SIDEBAR)
        tabs.pack(fill="x", padx=12, pady=(0, 8))
        self._tab_labels = {}
        for key, text, cmd in [
            ("all", "全部", lambda: self._set_mode("all")),
            ("schinese", "只看简中", lambda: self._set_mode("schinese")),
            ("zero", "吃灰游戏", lambda: self._set_mode("zero")),
            ("sort", "按时长排序", self._toggle_sort),
        ]:
            lbl = tk.Label(tabs, text=text, bg=BG_SIDEBAR, fg=FG_MUTED,
                           font=(FONT, 9), padx=7, pady=4, cursor="hand2")
            lbl.pack(side="left")
            lbl.bind("<Button-1>", lambda e, c=cmd: c())
            lbl.bind("<Enter>", lambda e, l=lbl: l.configure(fg=FG_BRIGHT))
            lbl.bind("<Leave>", lambda e: self._refresh_tabs())
            self._tab_labels[key] = lbl

        list_wrap = tk.Frame(sidebar, bg=BG_SIDEBAR)
        list_wrap.pack(fill="both", expand=True, padx=(10, 0), pady=(0, 10))
        self.list_canvas = tk.Canvas(list_wrap, bg=BG_SIDEBAR,
                                     highlightthickness=0, bd=0, yscrollincrement=16)
        self.list_scroll = ttk.Scrollbar(list_wrap, orient="vertical",
                                         command=self.list_canvas.yview,
                                         style="Steam.Vertical.TScrollbar")
        self.list_canvas.configure(yscrollcommand=self.list_scroll.set)
        self.list_scroll.pack(side="right", fill="y")
        self.list_canvas.pack(side="left", fill="both", expand=True)
        self.list_canvas.bind("<Configure>", self._on_list_configure)
        self.list_canvas.bind("<Button-1>", self._on_list_click)
        self.list_canvas.bind("<Motion>", self._on_list_motion)
        self.list_canvas.bind("<Leave>", self._on_list_leave)
        self.list_canvas.bind("<MouseWheel>", self._on_list_wheel)
        self._name_font = tkfont.Font(font=(FONT, 10))

        bottom = tk.Frame(sidebar, bg=BG_SIDEBAR)
        bottom.pack(fill="x", padx=12, pady=(0, 10))
        self.lib_status = tk.Label(bottom, text="", bg=BG_SIDEBAR, fg=FG_MUTED,
                                   font=(FONT, 9), anchor="w", justify="left",
                                   wraplength=274)
        self.lib_status.pack(fill="x")
        self.lib_btn = tk.Label(bottom, text="＋ 获取游戏库", bg="#18222e", fg=FG,
                                font=(FONT, 10, "bold"), anchor="w",
                                padx=10, pady=7, cursor="hand2",
                                highlightthickness=1, highlightbackground="#2a475e")
        self.lib_btn.pack(fill="x", pady=(4, 0))
        self.lib_btn.bind("<Button-1>", self._on_library_click)
        self.lib_btn.bind("<Enter>", lambda e: self.lib_btn.configure(fg=FG_BRIGHT))
        self.lib_btn.bind("<Leave>", lambda e: self.lib_btn.configure(
            fg=FG if self._lib_busy is None else FG_MUTED))

        # ---------------- 右侧主区 ----------------
        main_wrap = tk.Frame(body, bg=BG_MAIN)
        main_wrap.pack(side="left", fill="both", expand=True)

        c = tk.Canvas(main_wrap, bg=BG_MAIN, highlightthickness=0, bd=0)
        c.pack(fill="both", expand=True)
        self.canvas = c

        self.bg_item = c.create_image(0, 0, anchor="nw")
        self.hero_item = c.create_image(0, 0, anchor="nw", state="hidden")
        self.hero_ph = c.create_text(0, 0, anchor="center", text="",
                                     fill=FG_MUTED, font=(FONT, 10), state="hidden")
        self.title_item = c.create_text(0, 0, anchor="nw", text="", fill=FG_BRIGHT,
                                        font=(FONT, 20, "bold"), width=600, state="hidden")
        self.meta_item = c.create_text(0, 0, anchor="nw", text="", fill=FG_MUTED,
                                       font=(FONT, 10), state="hidden")
        self.desc_item = c.create_text(0, 0, anchor="nw", text="", fill=FG,
                                       font=(FONT, 10), width=600, justify="left",
                                       state="hidden")
        self.btn_item = c.create_image(0, 0, anchor="nw", state="hidden",
                                       tags=("guidebtn",))
        self.btn_text = c.create_text(0, 0, anchor="center", text="获取攻略",
                                      fill="#f3fbe8", font=(FONT, 10, "bold"),
                                      state="hidden", tags=("guidebtn",))
        self.hint_item = c.create_text(0, 0, anchor="w", text="", fill=FG_MUTED,
                                       font=(FONT, 9), state="hidden")
        self.empty_title = c.create_text(0, 0, anchor="center", text="", fill=FG,
                                         font=(FONT, 16), state="hidden")
        self.empty_sub = c.create_text(0, 0, anchor="center", text="", fill=FG_MUTED,
                                       font=(FONT, 10), width=520, justify="center",
                                       state="hidden")

        self.btn_normal_img = ImageTk.PhotoImage(_button_image(BTN_W, BTN_H, *BTN_NORMAL))
        self.btn_hover_img = ImageTk.PhotoImage(_button_image(BTN_W, BTN_H, *BTN_HOVER))

        c.bind("<Configure>", self._on_canvas_configure)
        c.bind("<Motion>", self._on_canvas_motion)
        c.bind("<Button-1>", self._on_canvas_click)
        c.bind("<Leave>", self._on_canvas_leave)

    # ------------------------------------------------------------- 数据加载
    def _load_data(self):
        self._data_ok = False
        self.games = []
        if not os.path.exists(DATA_FILE):
            self._load_error = "未找到 ultimate_game_data.json，可点击左下角「获取游戏库」开始"
            return
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, list):
                raise ValueError("数据文件应为 JSON 列表")
            self.games = [g for g in data if isinstance(g, dict)]
            self._data_ok = True
        except Exception as e:
            self._load_error = f"数据文件读取失败：{e}"

    @staticmethod
    def _playtime(g):
        v = g.get("playtime_minutes")
        if v is None:
            v = g.get("playtime_forever", 0)
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _build_meta(g):
        parts = []
        dev = g.get("developers")
        if isinstance(dev, list):
            dev = "、".join(str(x) for x in dev if x)
        if dev:
            parts.append(str(dev))
        rd = g.get("release_date")
        if isinstance(rd, dict):
            rd = rd.get("date", "")
        if rd:
            parts.append(str(rd))
        mins = SteamLibraryApp._playtime(g)
        parts.append(f"总时数 {mins / 60:.1f} 小时" if mins else "尚未游玩")
        parts.append("支持简体中文" if g.get("has_schinese") else "不支持简体中文")
        return "  ·  ".join(parts)

    # ------------------------------------------------------------- 筛选逻辑
    def _apply_filter(self):
        q = self.search_text.strip().lower()
        items = self.games
        if q:
            items = [g for g in items if q in str(g.get("name", "")).lower()]
        if self.filter_mode == "schinese":
            items = [g for g in items if g.get("has_schinese")]
        elif self.filter_mode == "zero":
            items = [g for g in items if self._playtime(g) == 0]
        if self.sort_by_time:
            items = sorted(items, key=self._playtime, reverse=True)
        self.filtered_games = list(items)

        sel = None
        if self.current is not None:
            cur_id = str(self.current.get("appid", ""))
            for i, g in enumerate(self.filtered_games):
                if g is self.current or (cur_id and str(g.get("appid", "")) == cur_id):
                    sel = i
                    break
        if sel is None and self.filtered_games:
            sel = 0
        self._sel_index = sel
        self._hover_index = None

        if not self._data_ok:
            self._empty_title = "没有找到游戏数据"
            self._empty_sub = self._load_error
        elif not self.filtered_games:
            self._empty_title = "没有符合条件的游戏"
            self._empty_sub = "换个筛选条件，或清空搜索关键词"
        else:
            self._empty_title = ""
            self._empty_sub = ""

        self._refresh_list()
        self._refresh_tabs()
        self.count_label.configure(text=f"{len(self.filtered_games)} 个游戏")
        self._show_game(self.filtered_games[sel] if sel is not None else None)

    def _set_mode(self, mode):
        if self.filter_mode == mode:
            return
        self.filter_mode = mode
        self._apply_filter()

    def _toggle_sort(self):
        self.sort_by_time = not self.sort_by_time
        self._apply_filter()

    def _refresh_tabs(self):
        for key, lbl in self._tab_labels.items():
            if key == "sort":
                active = self.sort_by_time
            else:
                active = (key == self.filter_mode)
            lbl.configure(bg=BG_ROW_SELECTED if active else BG_SIDEBAR,
                          fg=FG_BRIGHT if active else FG_MUTED)

    # ------------------------------------------------------------- 搜索框
    def _show_placeholder(self):
        self._search_placeholder_on = True
        self.search_entry.delete(0, "end")
        self.search_entry.insert(0, self._placeholder)
        self.search_entry.configure(fg=FG_MUTED)

    def _on_search_focus_in(self, event):
        if self._search_placeholder_on:
            self._search_placeholder_on = False
            self.search_entry.delete(0, "end")
            self.search_entry.configure(fg=FG)

    def _on_search_focus_out(self, event):
        if not self.search_var.get().strip():
            self._show_placeholder()

    def _on_search_changed(self, *args):
        if self._search_placeholder_on:
            return
        self.search_text = self.search_var.get()
        self._apply_filter()

    # ------------------------------------------------------------- 侧栏列表
    def _fit(self, text, maxw):
        f = self._name_font
        if f.measure(text) <= maxw:
            return text
        s = text
        while s and f.measure(s + "…") > maxw:
            s = s[:-1]
        return (s + "…") if s else "…"

    def _refresh_list(self):
        c = self.list_canvas
        c.delete("all")
        self._row_items = []
        w = max(c.winfo_width(), 260)
        y = 4
        row_h = 34
        for i, g in enumerate(self.filtered_games):
            tags = ("row", f"r{i}")
            rect = c.create_rectangle(6, y, w - 8, y + row_h, fill=BG_SIDEBAR,
                                      outline="", tags=tags)
            bar = c.create_rectangle(6, y, 9, y + row_h, fill=BG_SIDEBAR,
                                     outline="", tags=tags)
            name = str(g.get("name", "未知"))
            mins = self._playtime(g)
            hours = f"{mins / 60:.1f} h" if mins else ""
            tname = c.create_text(18, y + row_h / 2, anchor="w",
                                  text=self._fit(name, 172), fill=FG,
                                  font=(FONT, 10), tags=tags)
            thours = c.create_text(w - 16, y + row_h / 2, anchor="e",
                                   text=hours, fill=FG_MUTED,
                                   font=(FONT, 9), tags=tags)
            self._row_items.append((rect, bar, tname, thours))
            y += row_h
        c.configure(scrollregion=(0, 0, w, max(y + 4, c.winfo_height())))
        if self.filtered_games:
            if not self.list_scroll.winfo_ismapped():
                self.list_scroll.pack(side="right", fill="y", before=self.list_canvas)
        else:
            self.list_scroll.pack_forget()
        self._paint_rows()

    def _paint_rows(self):
        c = self.list_canvas
        for i, (rect, bar, tname, thours) in enumerate(self._row_items):
            if i == self._sel_index:
                fill = BG_ROW_SELECTED
                c.itemconfigure(bar, fill=ACCENT)
                c.itemconfigure(tname, fill=FG_BRIGHT)
            elif i == self._hover_index:
                fill = BG_ROW_HOVER
                c.itemconfigure(bar, fill=BG_ROW_HOVER)
                c.itemconfigure(tname, fill=FG_BRIGHT)
            else:
                fill = BG_SIDEBAR
                c.itemconfigure(bar, fill=BG_SIDEBAR)
                c.itemconfigure(tname, fill=FG)
            c.itemconfigure(rect, fill=fill)

    def _row_index_at(self, x, y):
        c = self.list_canvas
        cx, cy = c.canvasx(x), c.canvasy(y)
        for it in reversed(c.find_overlapping(cx, cy, cx, cy)):
            for t in c.gettags(it):
                if t.startswith("r") and t[1:].isdigit():
                    return int(t[1:])
        return None

    def _on_list_click(self, event):
        idx = self._row_index_at(event.x, event.y)
        if idx is not None and idx < len(self.filtered_games):
            if idx == self._sel_index:
                return
            self._sel_index = idx
            self._paint_rows()
            self._show_game(self.filtered_games[idx])

    def _on_list_motion(self, event):
        idx = self._row_index_at(event.x, event.y)
        if idx != self._hover_index:
            self._hover_index = idx
            self._paint_rows()
            self.list_canvas.configure(cursor="hand2" if idx is not None else "")

    def _on_list_leave(self, event):
        if self._hover_index is not None:
            self._hover_index = None
            self._paint_rows()
        self.list_canvas.configure(cursor="")

    def _on_list_wheel(self, event):
        self.list_canvas.yview_scroll(int(-event.delta / 120) * 2, "units")

    def _on_list_configure(self, event):
        if event.width != self._list_w:
            self._list_w = event.width
            self._refresh_list()

    # ------------------------------------------------------------- 右侧主区
    def _on_canvas_configure(self, event):
        if self._resize_job:
            self.canvas.after_cancel(self._resize_job)
        self._resize_job = self.canvas.after(60, self._layout_after_resize)

    def _layout_after_resize(self):
        self._resize_job = None
        self._layout()

    def _on_canvas_motion(self, event):
        items = self.canvas.find_overlapping(event.x, event.y, event.x, event.y)
        tags = set()
        for it in items:
            tags.update(self.canvas.gettags(it))
        is_btn = "guidebtn" in tags
        if is_btn != self._btn_hover:
            self._btn_hover = is_btn
            self.canvas.itemconfigure(
                self.btn_item,
                image=self.btn_hover_img if is_btn else self.btn_normal_img)
        self.canvas.configure(cursor="hand2" if (is_btn or "guidelnk" in tags) else "")

    def _on_canvas_leave(self, event):
        if self._btn_hover:
            self._btn_hover = False
            self.canvas.itemconfigure(self.btn_item, image=self.btn_normal_img)
        self.canvas.configure(cursor="")

    def _on_canvas_click(self, event):
        if self.current is None:
            return
        items = self.canvas.find_overlapping(event.x, event.y, event.x, event.y)
        tags = set()
        for it in items:
            tags.update(self.canvas.gettags(it))
        if "guidebtn" in tags:
            self._on_guide_btn()
        elif "guidelnk" in tags:
            self.open_guides()

    def _show_game(self, game):
        self.current = game
        if self._flash_job:
            self.canvas.after_cancel(self._flash_job)
            self._flash_job = None
        if game is None:
            self._img_token += 1
            self._art_appid = None
            self._art_pil = None
            self._art_state = "none"
            self.canvas.itemconfigure(self.hero_item, image="")
            self._hero_photo = None
            self._hero_size = (0, 0)
            self._art_appid = None
            self._layout()
            return

        self._meta_text = self._build_meta(game)
        self._desc_text = str(game.get("short_desc") or "暂无简介")
        self._update_hint()
        self._update_guide_button()

        appid = str(game.get("appid", ""))
        if appid != self._art_appid:
            self._art_appid = appid
            self._img_token += 1
            token = self._img_token
            self._art_pil = None
            self.canvas.itemconfigure(self.hero_item, image="")
            self._hero_photo = None
            self._hero_size = (0, 0)
            cached = self._art_cache.get(appid)
            if cached is None:
                local = self._local_cover(appid, game)
                if local:
                    try:
                        cached = Image.open(local).convert("RGB")
                    except Exception:
                        cached = None
            if cached is not None:
                self._art_cache[appid] = cached
                self._art_pil = cached
                self._art_state = "ready"
            else:
                url = str(game.get("header_image") or "")
                if url:
                    self._art_state = "loading"
                    threading.Thread(target=self._fetch_art,
                                     args=(url, appid, token, game),
                                     daemon=True).start()
                else:
                    self._art_state = "none"
        self._layout()

    def _local_cover(self, appid, game=None):
        """header_image 是本地文件，或 Steam 本地缓存里有封面。"""
        if game:
            u = str(game.get("header_image") or "")
            if u.startswith("file://"):
                u = unquote(urlparse(u).path)
                if len(u) > 2 and u[0] == "/" and u[2] == ":":
                    u = u[1:]
            if u and os.path.exists(u):
                return u
        if self._steam_cache and appid:
            for name in ("library_header.jpg", "library_hero.jpg"):
                p = os.path.join(self._steam_cache, appid, name)
                if os.path.exists(p):
                    return p
        return None

    def _fetch_art(self, url, appid, token, game):
        img = None
        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200 and resp.content:
                img = Image.open(io.BytesIO(resp.content)).convert("RGB")
        except Exception:
            img = None
        if img is None:
            local = self._local_cover(appid, game)
            if local:
                try:
                    img = Image.open(local).convert("RGB")
                except Exception:
                    img = None
        self._art_queue.put((img, appid, token))

    def _poll_art(self):
        try:
            try:
                while True:
                    img, appid, token = self._art_queue.get_nowait()
                    self._art_loaded(img, appid, token)
            except queue.Empty:
                pass
            try:
                while True:
                    kind, appid, result, err = self._job_queue.get_nowait()
                    self._handle_job(kind, appid, result, err)
            except queue.Empty:
                pass
        except Exception:
            pass
        finally:
            try:
                self.root.after(80, self._poll_art)
            except tk.TclError:
                pass

    def _art_loaded(self, img, appid, token):
        if img is not None:
            self._art_cache[appid] = img
        if token != self._img_token:
            return
        if img is not None:
            self._art_pil = img
            self._art_state = "ready"
            self.canvas.itemconfigure(self.hero_item, image="")
            self._hero_photo = None
            self._hero_size = (0, 0)
        else:
            self._art_pil = None
            self._art_state = "none"
        self._layout()

    @staticmethod
    def _default_bg(W, H):
        top = (0x22, 0x3b, 0x54)
        bot = (0x14, 0x1c, 0x26)
        col = Image.new("RGB", (1, H))
        px = col.load()
        for y in range(H):
            t = y / max(1, H - 1)
            px[0, y] = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        return col.resize((W, H), Image.BILINEAR)

    def _render_bg(self):
        W, H = self._bg_size
        if self._art_pil is None:
            img = self._default_bg(W, H)
        else:
            small = self._art_pil.resize((max(24, W // 12), max(12, H // 12)),
                                         Image.BILINEAR)
            small = small.filter(ImageFilter.GaussianBlur(2.5))
            big = small.resize((W, H), Image.BILINEAR)
            dark = Image.new("RGB", (W, H), "#0a121a")
            img = Image.blend(big, dark, 0.72)
        self.canvas.itemconfigure(self.bg_item, image="")
        self._bg_photo = ImageTk.PhotoImage(img)
        self.canvas.itemconfigure(self.bg_item, image=self._bg_photo)

    def _text_height(self, item):
        bb = self.canvas.bbox(item)
        return (bb[3] - bb[1]) if bb else 0

    def _layout(self):
        c = self.canvas
        W, H = c.winfo_width(), c.winfo_height()
        if W < 60 or H < 60:
            return
        if self._bg_size != (W, H):
            self._bg_size = (W, H)
            self._render_bg()

        content_items = (self.hero_item, self.hero_ph, self.title_item,
                         self.meta_item, self.desc_item, self.btn_item,
                         self.btn_text, self.hint_item)
        if self.current is None:
            for it in content_items:
                c.itemconfigure(it, state="hidden")
            c.coords(self.empty_title, W // 2, H // 2 - 18)
            c.coords(self.empty_sub, W // 2, H // 2 + 20)
            c.itemconfigure(self.empty_title, text=self._empty_title,
                            state="normal" if self._empty_title else "hidden")
            c.itemconfigure(self.empty_sub, text=self._empty_sub,
                            state="normal" if self._empty_sub else "hidden")
            return
        for it in (self.empty_title, self.empty_sub):
            c.itemconfigure(it, state="hidden")

        pad = 44
        hero_x, hero_y = pad, 30
        hero_w = max(240, W - 2 * pad)
        hero_h = int(hero_w * 215 / 460)

        if self._art_pil is not None:
            if self._hero_photo is None or self._hero_size != (hero_w, hero_h):
                iw, ih = self._art_pil.size
                scale = max(hero_w / iw, hero_h / ih)
                nw, nh = max(hero_w, int(iw * scale + 0.5)), max(hero_h, int(ih * scale + 0.5))
                im = self._art_pil.resize((nw, nh), Image.LANCZOS)
                left, top = (nw - hero_w) // 2, (nh - hero_h) // 2
                im = im.crop((left, top, left + hero_w, top + hero_h))
                c.itemconfigure(self.hero_item, image="")
                self._hero_photo = ImageTk.PhotoImage(im)
                self._hero_size = (hero_w, hero_h)
            c.coords(self.hero_item, hero_x, hero_y)
            c.itemconfigure(self.hero_item, image=self._hero_photo, state="normal")
            c.itemconfigure(self.hero_ph, state="hidden")
        else:
            c.itemconfigure(self.hero_item, state="hidden")
            c.coords(self.hero_ph, hero_x + hero_w // 2, hero_y + hero_h // 2)
            c.itemconfigure(
                self.hero_ph,
                text="封面加载中…" if self._art_state == "loading" else "暂无封面",
                state="normal")

        y = hero_y + hero_h + 22
        c.coords(self.title_item, hero_x, y)
        c.itemconfigure(self.title_item, text=str(self.current.get("name", "未知游戏")),
                        width=hero_w, state="normal")
        y += self._text_height(self.title_item) + 6

        c.coords(self.meta_item, hero_x, y)
        c.itemconfigure(self.meta_item, text=self._meta_text, state="normal")
        y += 24

        c.coords(self.desc_item, hero_x, y)
        c.itemconfigure(self.desc_item, text=self._desc_text, width=hero_w,
                        state="normal")
        y += self._text_height(self.desc_item) + 24

        c.coords(self.btn_item, hero_x, y)
        c.itemconfigure(self.btn_item,
                        image=self.btn_hover_img if self._btn_hover else self.btn_normal_img,
                        state="normal")
        c.coords(self.btn_text, hero_x + BTN_W / 2, y + BTN_H / 2)
        c.itemconfigure(self.btn_text, state="normal")
        c.coords(self.hint_item, hero_x + BTN_W + 16, y + BTN_H / 2)
        c.itemconfigure(self.hint_item, text=self._hint_text,
                        fill=self._hint_color, state="normal")

    # ------------------------------------------------------------- 攻略弹窗
    def _flash(self, text):
        self._hint_text = text
        self._hint_color = "#f0a02c"
        if self._flash_job:
            self.canvas.after_cancel(self._flash_job)
        self.canvas.itemconfigure(self.hint_item, text=text, fill="#f0a02c", tags="")
        self._flash_job = self.canvas.after(2500, self._end_flash)

    def _end_flash(self):
        self._flash_job = None
        if not self.current:
            return
        self._update_hint()

    # ------------------------------------------------------------- 配置
    def _load_config(self):
        self._steam_id = ""
        self._api_key = ""
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._steam_id = str(data.get("steam_id", "")).strip()
            self._api_key = str(data.get("api_key", "")).strip()
        except Exception:
            pass

    def open_config(self):
        win = tk.Toplevel(self.root)
        win.title("配置")
        win.transient(self.root)
        win.configure(bg=BG_MAIN)
        win.resizable(False, False)
        try:
            rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
            rw, rh = self.root.winfo_width(), self.root.winfo_height()
            win.geometry("480x450+%d+%d" % (rx + max(0, (rw - 480) // 2),
                                            ry + max(0, (rh - 450) // 2)))
        except tk.TclError:
            pass

        def add_link(parent, text, url):
            lbl = tk.Label(parent, text=text, bg=BG_MAIN, fg=ACCENT,
                           font=(FONT, 9, "underline"), cursor="hand2", anchor="w")
            lbl.bind("<Button-1>", lambda e: webbrowser.open(url))
            lbl.bind("<Enter>", lambda e: lbl.configure(fg=FG_BRIGHT))
            lbl.bind("<Leave>", lambda e: lbl.configure(fg=ACCENT))
            lbl.pack(fill="x", padx=20)

        tk.Label(win, text="SteamID", bg=BG_MAIN, fg=FG_BRIGHT,
                 font=(FONT, 11, "bold"), anchor="w").pack(fill="x", padx=20, pady=(16, 2))
        var_id = tk.StringVar(value=self._steam_id)
        ent_id = tk.Entry(win, textvariable=var_id, bg=BG_INPUT, fg=FG,
                          insertbackground=FG_BRIGHT, relief="flat", font=(FONT, 11),
                          highlightthickness=1, highlightbackground="#2a475e",
                          highlightcolor=ACCENT)
        ent_id.pack(fill="x", padx=20, ipady=5)
        tk.Label(win, text="Steam 个人资料链接里 /profiles/ 后面那串 17 位数字，不会找可以点下面链接：",
                 bg=BG_MAIN, fg=FG_MUTED, font=(FONT, 9), anchor="w",
                 justify="left", wraplength=440).pack(fill="x", padx=20, pady=(6, 0))
        add_link(win, "→ 打开 steamid.io 查我的 SteamID", "https://steamid.io/")

        tk.Label(win, text="Steam Web API Key", bg=BG_MAIN, fg=FG_BRIGHT,
                 font=(FONT, 11, "bold"), anchor="w").pack(fill="x", padx=20, pady=(12, 2))
        var_key = tk.StringVar(value=self._api_key)
        ent_key = tk.Entry(win, textvariable=var_key, bg=BG_INPUT, fg=FG, show="●",
                           insertbackground=FG_BRIGHT, relief="flat", font=(FONT, 11),
                           highlightthickness=1, highlightbackground="#2a475e",
                           highlightcolor=ACCENT)
        ent_key.pack(fill="x", padx=20, ipady=5)
        tk.Label(win, text="用于获取你的 Steam 游戏库。登录 Steam 后可在下面这个页面免费申请：",
                 bg=BG_MAIN, fg=FG_MUTED, font=(FONT, 9), anchor="w",
                 justify="left", wraplength=440).pack(fill="x", padx=20, pady=(6, 0))
        add_link(win, "→ 打开 Steam 开发者页面申请 API Key", "https://steamcommunity.com/dev/apikey")
        tk.Label(win, text="（校园网解析不了 steamcommunity.com 时，用手机流量/热点打开）",
                 bg=BG_MAIN, fg=FG_MUTED, font=(FONT, 9), anchor="w",
                 justify="left", wraplength=440).pack(fill="x", padx=20)
        tk.Label(win, text="API Key 只保存在本机 user_config.json 里，不会上传；不要把该文件或项目发给别人。",
                 bg=BG_MAIN, fg=FG_MUTED, font=(FONT, 9), anchor="w",
                 justify="left", wraplength=440).pack(fill="x", padx=20, pady=(6, 0))
        err = tk.Label(win, text="", bg=BG_MAIN, fg="#f0a02c", font=(FONT, 9), anchor="w")
        err.pack(fill="x", padx=20, pady=(4, 0))

        def save():
            sid = var_id.get().strip()
            key = var_key.get().strip()
            if not sid.isdigit() or len(sid) < 10:
                err.configure(text="SteamID 应该是纯数字（17 位）")
                return
            if not key:
                err.configure(text="请填写 Steam Web API Key")
                return
            self._steam_id = sid
            self._api_key = key
            try:
                os.makedirs(CONFIG_DIR, exist_ok=True)
                with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                    json.dump({"steam_id": sid, "api_key": key}, f,
                              ensure_ascii=False, indent=2)
            except Exception as e:
                err.configure(text=f"保存失败：{e}")
                return
            win.destroy()
            self._lib_msg = "已保存 SteamID 和 API Key"
            self._lib_msg_color = ACCENT
            self._update_library_ui()

        btns = tk.Frame(win, bg=BG_MAIN)
        btns.pack(side="bottom", fill="x", padx=20, pady=(8, 14))
        tk.Button(btns, text="保存", command=save, bg="#5c8a1f", fg=FG_BRIGHT,
                  relief="flat", font=(FONT, 10, "bold"), padx=16, pady=5,
                  cursor="hand2", activebackground="#6fa324",
                  activeforeground=FG_BRIGHT).pack(side="right", padx=(8, 0))
        tk.Button(btns, text="取消", command=win.destroy, bg="#2a475e", fg=FG,
                  relief="flat", font=(FONT, 10), padx=16, pady=5, cursor="hand2",
                  activebackground="#3d6a8a").pack(side="right")
        win.bind("<Return>", lambda e: save())
        ent_id.focus_set()

    # ------------------------------------------------------------- 抓取任务
    def _find_game(self, appid):
        for g in self.games:
            if str(g.get("appid", "")) == appid:
                return g
        return None

    def _save_data(self):
        try:
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump(self.games, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            self._lib_msg = f"保存失败：{e}"
            self._lib_msg_color = "#f0a02c"
            self._update_library_ui()
            return False

    def _guide_worker(self, appid, name):
        result = None
        err = None
        try:
            import backend
            result = backend.get_guides(name)
        except Exception as e:
            err = (type(e).__name__, str(e))
        self._job_queue.put(("guides", appid, result, err))

    def _library_worker(self, steam_id, api_key):
        result = None
        err = None
        try:
            import backend
            result = backend.get_steam_library(steam_id, api_key)
        except Exception as e:
            err = (type(e).__name__, str(e))
        self._job_queue.put(("library", None, result, err))

    def _handle_job(self, kind, appid, result, err):
        if kind == "guides":
            self._handle_guides_result(appid, result, err)
        elif kind == "library":
            self._handle_library_result(result, err)

    def _handle_guides_result(self, appid, result, err):
        b = self._guide_busy.get(appid)
        if b is not None:
            b["fetching"] = False
        if err is not None:
            name, msg = err
            if "RateLimit" in name:
                self._game_msg[appid] = ("3DM 限流，请稍后再试", "#f0a02c")
            else:
                self._game_msg[appid] = (f"获取失败：{msg or name}", "#f0a02c")
        else:
            game = self._find_game(appid)
            if game is None:
                return
            payload = result or {}
            guides = payload.get("guides") or []
            game["guides"] = guides
            game["guide_zone_url"] = payload.get("guide_zone_url", "") or ""
            if not self._save_data():
                self._game_msg[appid] = ("攻略保存失败", "#f0a02c")
            elif guides:
                self._game_msg.pop(appid, None)
            else:
                self._game_msg[appid] = ("没搜到这个游戏的攻略", FG_MUTED)
        if self.current is not None and str(self.current.get("appid", "")) == appid:
            self._update_guide_button()
            self._update_hint()

    def _handle_library_result(self, result, err):
        if self._lib_busy is not None:
            self._lib_busy["fetching"] = False
        if err is not None:
            name, msg = err
            self._lib_msg = f"获取游戏库失败：{msg or name}"
            self._lib_msg_color = "#f0a02c"
            self._update_library_ui()
            return
        old = {str(g.get("appid", "")): g for g in self.games}
        merged = []
        for item in (result or []):
            if not isinstance(item, dict):
                continue
            aid = str(item.get("appid", ""))
            base = dict(old.get(aid, {}))
            base["appid"] = item.get("appid", base.get("appid", aid))
            base["name"] = str(item.get("name") or base.get("name") or "")
            if "playtime_minutes" in item:
                base["playtime_minutes"] = item["playtime_minutes"]
            elif "playtime_forever" in item:
                base["playtime_minutes"] = item["playtime_forever"]
            elif "playtime_minutes" not in base:
                base["playtime_minutes"] = base.get("playtime_forever", 0)
            for k in ("header_image", "short_desc", "has_schinese",
                      "developers", "release_date"):
                if item.get(k) is not None:
                    base[k] = item.get(k)
            base.setdefault("header_image", "")
            base.setdefault("short_desc", "")
            base.setdefault("has_schinese", False)
            base.setdefault("developers", "")
            base.setdefault("release_date", "")
            base.setdefault("guides", [])
            base.setdefault("guide_zone_url", "")
            merged.append(base)
        if not merged:
            self._lib_msg = "Steam 返回的游戏列表为空"
            self._lib_msg_color = "#f0a02c"
            self._update_library_ui()
            return
        self.games = merged
        self._data_ok = True
        if not self._save_data():
            return
        self._apply_filter()
        detail_num = sum(1 for x in merged if x.get("header_image"))
        self._lib_msg = f"游戏库已更新，共 {len(merged)} 个游戏（{detail_num} 个有详情）"
        self._lib_msg_color = ACCENT
        self._update_library_ui()

    # ------------------------------------------------------------- 按钮状态 / 倒计时
    def _guide_label(self, game):
        if game is None:
            return "获取攻略"
        verb = "更新" if (game.get("guides") or []) else "获取"
        appid = str(game.get("appid", ""))
        b = self._guide_busy.get(appid)
        if b is not None:
            verb = b.get("verb", verb)
            rem = math.ceil(b["deadline"] - time.time())
            if rem > 0:
                return f"{verb}中… {rem}s"
            if b["fetching"]:
                return f"{verb}中…"
            return f"{verb}攻略"
        return f"{verb}攻略"

    def _update_guide_button(self):
        text = self._guide_label(self.current)
        if text != self._btn_label_shown:
            self._btn_label_shown = text
            self.canvas.itemconfigure(self.btn_text, text=text)

    def _on_guide_btn(self):
        game = self.current
        if game is None:
            return
        appid = str(game.get("appid", ""))
        b = self._guide_busy.get(appid)
        if b is not None and (b["fetching"] or time.time() < b["deadline"]):
            return
        verb = "更新" if (game.get("guides") or []) else "获取"
        name = str(game.get("name", ""))
        self._game_msg.pop(appid, None)
        self._guide_busy[appid] = {"deadline": time.time() + 5.0,
                                   "fetching": True, "verb": verb}
        self._btn_label_shown = None
        self._update_guide_button()
        self._update_hint()
        threading.Thread(target=self._guide_worker, args=(appid, name),
                         daemon=True).start()

    def _update_hint(self):
        if self.current is None:
            return
        appid = str(self.current.get("appid", ""))
        if appid in self._game_msg:
            text, color = self._game_msg[appid]
            clickable = False
        else:
            guides = self.current.get("guides") or []
            if guides:
                text, color, clickable = f"查看攻略（{len(guides)}）", ACCENT, True
            else:
                text, color, clickable = "暂无攻略", FG_MUTED, False
        self._hint_text = text
        self._hint_color = color
        self.canvas.itemconfigure(self.hint_item, text=text, fill=color,
                                  tags="guidelnk" if clickable else "")

    def _update_library_ui(self):
        if not hasattr(self, "lib_btn"):
            return
        base_verb = "更新" if self.games else "获取"
        b = self._lib_busy
        if b is not None:
            verb = b.get("verb", base_verb)
            rem = math.ceil(b["deadline"] - time.time())
            if rem > 0:
                text = f"{verb}中… {rem}s"
            elif b["fetching"]:
                text = f"{verb}中…"
            else:
                text = f"{verb}游戏库"
            fg = FG_MUTED
        else:
            text = "＋ " + base_verb + "游戏库"
            fg = FG
        self.lib_btn.configure(text=text, fg=fg)
        self.lib_status.configure(text=self._lib_msg, fg=self._lib_msg_color)

    def _on_library_click(self, event=None):
        if self._lib_busy is not None and (
                self._lib_busy["fetching"] or time.time() < self._lib_busy["deadline"]):
            return
        sid = (self._steam_id or "").strip()
        key = (self._api_key or "").strip()
        if not sid or not key:
            self._lib_msg = "请先点右上角「配置」填写 SteamID 和 API Key"
            self._lib_msg_color = "#f0a02c"
            self._update_library_ui()
            self.open_config()
            return
        verb = "更新" if self.games else "获取"
        self._lib_msg = ""
        self._lib_msg_color = FG_MUTED
        self._lib_busy = {"deadline": time.time() + 5.0, "fetching": True, "verb": verb}
        self._update_library_ui()
        threading.Thread(target=self._library_worker, args=(sid, key), daemon=True).start()

    def _tick(self):
        try:
            now = time.time()
            for appid, b in list(self._guide_busy.items()):
                if not b["fetching"] and now >= b["deadline"]:
                    del self._guide_busy[appid]
            if (self._lib_busy is not None and not self._lib_busy["fetching"]
                    and now >= self._lib_busy["deadline"]):
                self._lib_busy = None
            if self.current is not None:
                self._update_guide_button()
            self._update_library_ui()
        except Exception:
            pass
        finally:
            try:
                self.root.after(100, self._tick)
            except tk.TclError:
                pass

    def open_guides(self):
        game = self.current
        if game is None:
            return
        guides = game.get("guides") or []
        if not guides:
            self._flash("这个游戏暂时没有抓到攻略")
            return

        win = tk.Toplevel(self.root)
        win.title(f"{game.get('name', '')} — 3DM 攻略")
        win.transient(self.root)
        win.geometry("680x520")
        win.minsize(520, 380)
        win.configure(bg=BG_MAIN)
        try:
            rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
            rw, rh = self.root.winfo_width(), self.root.winfo_height()
            win.geometry("680x520+%d+%d" % (rx + max(0, (rw - 680) // 2),
                                            ry + max(0, (rh - 520) // 2)))
        except tk.TclError:
            pass

        head = tk.Frame(win, bg=BG_TOPBAR, height=56)
        head.pack(fill="x")
        head.pack_propagate(False)
        tk.Label(head, text=str(game.get("name", "")), bg=BG_TOPBAR,
                 fg=FG_BRIGHT, font=(FONT, 12, "bold")).pack(side="left", padx=18)
        tk.Label(head, text=f"共 {len(guides)} 条攻略", bg=BG_TOPBAR,
                 fg=FG_MUTED, font=(FONT, 9)).pack(side="right", padx=18)

        body = tk.Frame(win, bg=BG_MAIN)
        body.pack(fill="both", expand=True, padx=16, pady=(14, 8))
        lb = tk.Listbox(body, bg="#16212d", fg=FG, selectbackground=BG_ROW_SELECTED,
                        selectforeground=FG_BRIGHT, font=(FONT, 10), relief="flat",
                        highlightthickness=0, activestyle="none", bd=0)
        sb = ttk.Scrollbar(body, orient="vertical", command=lb.yview,
                           style="Steam.Vertical.TScrollbar")
        lb.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        lb.pack(side="left", fill="both", expand=True)
        for g in guides:
            lb.insert("end", "  " + str(g.get("title", "无标题")))

        def open_selected(event=None):
            sel = lb.curselection()
            if sel:
                url = guides[sel[0]].get("url")
                if url:
                    webbrowser.open(url)

        lb.bind("<Double-Button-1>", open_selected)
        lb.bind("<Return>", open_selected)
        tk.Label(win, text="双击标题即可在浏览器中打开攻略", bg=BG_MAIN,
                 fg=FG_MUTED, font=(FONT, 9)).pack(pady=(0, 10))


if __name__ == "__main__":
    root = tk.Tk()
    app = SteamLibraryApp(root)
    root.mainloop()
