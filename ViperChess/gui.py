import os
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from board import Board
from grader import SearchEngine
from pgn import move_to_san, save_pgn_file, load_pgn_file
from leaderboard import record_match_result, get_ranked_rows, reset_leaderboard
from bot_profiles import (
    DEFAULT_BOT_PROFILE, STARTER_PROFILES,
    load_bot_profile, save_bot_profile, apply_profile_to_board
)
from gui_widgets import (
    BG_DARK, PANEL_BG, RATING_COLORS,
    EvalBarWidget, BoardCanvasWidget,
    ask_promotion_dialog, compute_accuracy_pct
)

class ExternalUCIEngine:
    """Universal UCI subprocess wrapper supporting any .exe or .py chess engine."""
    def __init__(self, engine_path):
        self.engine_path = engine_path
        self.engine_name = os.path.splitext(os.path.basename(engine_path))[0]

        cmd = [sys.executable, "-u", engine_path] if engine_path.lower().endswith(".py") else [engine_path]
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1
        )
        self._send("uci")
        while True:
            line = self.proc.stdout.readline()
            if not line:
                break
            line = line.strip()
            if line.startswith("id name "):
                self.engine_name = line[len("id name "):].strip()
            elif line == "uciok":
                break

        self._send("isready")
        while True:
            line = self.proc.stdout.readline()
            if not line or line.strip() == "readyok":
                break

    def _send(self, cmd):
        self.proc.stdin.write(cmd + "\n")
        self.proc.stdin.flush()

    def get_best_move(self, uci_moves, movetime_ms=2000, start_fen=None):
        pos_cmd = f"position fen {start_fen}" if start_fen else "position startpos"
        if uci_moves:
            pos_cmd += " moves " + " ".join(uci_moves)
        self._send(pos_cmd)
        self._send(f"go movetime {movetime_ms}")
        while True:
            line = self.proc.stdout.readline()
            if not line:
                return None
            line = line.strip()
            if line.startswith("bestmove"):
                parts = line.split()
                return parts[1] if len(parts) > 1 and parts[1] != "0000" else None

    def quit(self):
        try:
            self._send("quit")
            self.proc.terminate()
        except Exception:
            pass

class ChessGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("ViperChess v1.2.0 — The Porting Update")
        self.root.configure(bg=BG_DARK)
        self.root.resizable(True, True)
        self.root.minsize(780, 560)

        self.board = Board()
        self.engine = SearchEngine(self.board)

        self.sq_size = 74
        self.human_side = 1
        self.ext_engine_side = None
        self.ext_engine_path = None
        self.ext_engine_name = "External Engine"
        self.selected_sq = None
        self.legal_moves = self.board.generate_legal_moves()
        self.last_move = None
        self.eval_cp = 0
        self.bot_thinking = False
        self.game_over = False
        self.move_number = 1

        # Active .json bot profiles for White (1) and Black (-1)
        self.bot_profiles = {
            1:  dict(DEFAULT_BOT_PROFILE, name="ViperChess MAX", elo=2500),
            -1: dict(DEFAULT_BOT_PROFILE, name="ViperChess (~1200)", elo=1200),
        }

        self.start_fen = None
        self.uci_moves = []
        self.san_moves = []
        self.game_result = "*"

        self.match_id = 0
        self.stop_event = threading.Event()
        self.engine_lock = threading.Lock()

        self.stats = {
            1:  {"cpl": [], "counts": {k: 0 for k in RATING_COLORS}},
            -1: {"cpl": [], "counts": {k: 0 for k in RATING_COLORS}},
        }

        self._build_ui()
        self.refresh_board()
        self.eval_bar.update_score(0, flipped=False)

    def _format_elo_label(self, elo, custom_name=None):
        prefix = f"[{custom_name}] " if custom_name else ""
        if elo == 0:
            return f"{prefix}0 (WorstFish)", "#ca3431"
        elif elo <= 99:
            return f"{prefix}{elo} (Noisy Worst)", "#e6912c"
        elif elo >= 2500:
            return f"{prefix}MAX (Depth 11)", "#1baca6"
        return f"{prefix}~{elo} Elo", "#f0c15c"

    def _build_ui(self):
        main_frame = tk.Frame(self.root, bg=BG_DARK, padx=14, pady=14)
        main_frame.pack(fill=tk.BOTH, expand=True)

        bar_height = self.sq_size * 8
        self.eval_bar = EvalBarWidget(main_frame, height=bar_height, width=28)
        self.eval_bar.pack(side=tk.LEFT, anchor="n", padx=(0, 12))

        self.board_canvas = BoardCanvasWidget(main_frame, self.sq_size, self.on_square_click)
        self.board_canvas.pack(side=tk.LEFT, anchor="n")

        side_panel = tk.Frame(main_frame, bg=PANEL_BG, width=365, padx=14, pady=10)
        side_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(14, 0))

        tk.Label(
            side_panel, text="ViperChess v1.2.0", font=("Segoe UI", 14, "bold"),
            fg="white", bg=PANEL_BG
        ).pack(anchor="w")

        self.status_label = tk.Label(
            side_panel, text="Your Turn (White)", font=("Segoe UI", 10, "bold"),
            fg="#81b64c", bg=PANEL_BG
        )
        self.status_label.pack(anchor="w", pady=(1, 6))

        # White Bot Slider + Import/Export JSON buttons
        w_header = tk.Frame(side_panel, bg=PANEL_BG)
        w_header.pack(fill=tk.X)
        tk.Label(w_header, text="White Bot:", font=("Segoe UI", 9, "bold"), fg="#cccccc", bg=PANEL_BG).pack(side=tk.LEFT)
        self.w_elo_display = tk.Label(w_header, text="MAX (Depth 11)", font=("Segoe UI", 8, "bold"), fg="#1baca6", bg=PANEL_BG)
        self.w_elo_display.pack(side=tk.RIGHT)

        self.w_elo_var = tk.IntVar(value=2500)
        tk.Scale(
            side_panel, from_=0, to=2500, orient=tk.HORIZONTAL,
            variable=self.w_elo_var, showvalue=False, bg=PANEL_BG, fg="white",
            troughcolor="#444444", highlightthickness=0, command=self.on_w_elo_change
        ).pack(fill=tk.X, pady=(1, 4))

        # Black Bot Slider
        b_header = tk.Frame(side_panel, bg=PANEL_BG)
        b_header.pack(fill=tk.X)
        tk.Label(b_header, text="Black Bot:", font=("Segoe UI", 9, "bold"), fg="#cccccc", bg=PANEL_BG).pack(side=tk.LEFT)
        self.b_elo_display = tk.Label(b_header, text="~1200 Elo", font=("Segoe UI", 8, "bold"), fg="#f0c15c", bg=PANEL_BG)
        self.b_elo_display.pack(side=tk.RIGHT)

        self.b_elo_var = tk.IntVar(value=1200)
        tk.Scale(
            side_panel, from_=0, to=2500, orient=tk.HORIZONTAL,
            variable=self.b_elo_var, showvalue=False, bg=PANEL_BG, fg="white",
            troughcolor="#444444", highlightthickness=0, command=self.on_b_elo_change
        ).pack(fill=tk.X, pady=(1, 4))

        preset_frame = tk.Frame(side_panel, bg=PANEL_BG)
        preset_frame.pack(fill=tk.X, pady=(0, 6))
        for label, w_v, b_v in [("MAX vs 0", 2500, 0), ("800", 800, 800), ("1500", 1500, 1500), ("MAX", 2500, 2500)]:
            tk.Button(
                preset_frame, text=label, font=("Segoe UI", 8, "bold"),
                bg="#3a3835", fg="white", relief=tk.FLAT, padx=5, pady=2,
                command=lambda w=w_v, b=b_v: self.apply_preset(w, b)
            ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

        # Porting Bar: Bot JSON Import/Export
        bot_port_row = tk.Frame(side_panel, bg=PANEL_BG)
        bot_port_row.pack(fill=tk.X, pady=(0, 6))
        tk.Button(
            bot_port_row, text="Import Bot .json", font=("Segoe UI", 8, "bold"),
            bg="#2d5a4c", fg="white", relief=tk.FLAT, pady=3,
            command=self.import_bot_json_dialog
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        tk.Button(
            bot_port_row, text="Export Bot .json", font=("Segoe UI", 8, "bold"),
            bg="#3a3835", fg="#dddddd", relief=tk.FLAT, pady=3,
            command=self.export_bot_json_dialog
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))

        tk.Label(
            side_panel, text="Move Analysis (?? to !!)", font=("Segoe UI", 9, "bold"),
            fg="#cccccc", bg=PANEL_BG
        ).pack(anchor="w", pady=(1, 2))

        log_frame = tk.Frame(side_panel, bg="#1b1a18")
        log_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = tk.Scrollbar(log_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.move_log = tk.Text(
            log_frame, bg="#1b1a18", fg="#eeeeee", font=("Consolas", 9),
            width=38, height=11, wrap=tk.WORD, state=tk.DISABLED,
            relief=tk.FLAT, padx=6, pady=6, yscrollcommand=scrollbar.set
        )
        self.move_log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.move_log.yview)

        for sym, color in RATING_COLORS.items():
            self.move_log.tag_configure(sym, foreground=color, font=("Consolas", 9, "bold"))
        self.move_log.tag_configure("dim", foreground="#888888", font=("Consolas", 8))

        # Row 1: Play White / Play Black / Flip
        btn_row1 = tk.Frame(side_panel, bg=PANEL_BG)
        btn_row1.pack(fill=tk.X, pady=(8, 3))
        tk.Button(
            btn_row1, text="Play White", font=("Segoe UI", 9, "bold"),
            bg="#81b64c", fg="white", relief=tk.FLAT, pady=4,
            command=lambda: self.start_new_game(human_side=1)
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        tk.Button(
            btn_row1, text="Play Black", font=("Segoe UI", 9, "bold"),
            bg="#3a3835", fg="white", relief=tk.FLAT, pady=4,
            command=lambda: self.start_new_game(human_side=-1)
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Button(
            btn_row1, text="Flip", font=("Segoe UI", 9, "bold"),
            bg="#3a3835", fg="white", relief=tk.FLAT, pady=4,
            command=self.flip_board
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))

        # Row 2: Bot vs Bot / Watch vs Engine
        btn_row2 = tk.Frame(side_panel, bg=PANEL_BG)
        btn_row2.pack(fill=tk.X, pady=(0, 3))
        self.exhibition_btn = tk.Button(
            btn_row2, text="Bot vs Bot", font=("Segoe UI", 9, "bold"),
            bg="#5c8bb0", fg="white", relief=tk.FLAT, pady=4,
            command=self.toggle_bot_vs_bot
        )
        self.exhibition_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        self.ext_engine_btn = tk.Button(
            btn_row2, text="Watch vs Engine", font=("Segoe UI", 9, "bold"),
            bg="#9b59b6", fg="white", relief=tk.FLAT, pady=4,
            command=self.toggle_vs_external_engine
        )
        self.ext_engine_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))

        # Row 3: Import/Export FEN & PGN
        btn_row3 = tk.Frame(side_panel, bg=PANEL_BG)
        btn_row3.pack(fill=tk.X, pady=(0, 3))
        tk.Button(
            btn_row3, text="Import FEN", font=("Segoe UI", 8, "bold"),
            bg="#3a3835", fg="#dddddd", relief=tk.FLAT, pady=3,
            command=self.import_fen_dialog
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 1))
        tk.Button(
            btn_row3, text="Export FEN", font=("Segoe UI", 8, "bold"),
            bg="#3a3835", fg="#dddddd", relief=tk.FLAT, pady=3,
            command=self.export_fen_dialog
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(
            btn_row3, text="Import PGN", font=("Segoe UI", 8, "bold"),
            bg="#3a3835", fg="#dddddd", relief=tk.FLAT, pady=3,
            command=self.import_pgn_dialog
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(
            btn_row3, text="Export PGN", font=("Segoe UI", 8, "bold"),
            bg="#3a3835", fg="#dddddd", relief=tk.FLAT, pady=3,
            command=self.export_pgn_dialog
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(1, 0))

        # Row 4: Accuracy Leaderboard (0-100)
        tk.Button(
            side_panel, text="Leaderboard (0-100)", font=("Segoe UI", 9, "bold"),
            bg="#1baca6", fg="white", relief=tk.FLAT, pady=4,
            command=self.show_leaderboard_window
        ).pack(fill=tk.X)

        self.root.bind("<Configure>", self._on_window_resize)

    def _on_window_resize(self, event):
        if event.widget is not self.root:
            return
        avail_w = event.width - 435
        avail_h = event.height - 32
        new_sq = max(44, min(140, min(avail_w, avail_h) // 8))
        if new_sq != self.sq_size:
            self.sq_size = new_sq
            self.eval_bar.resize(new_sq * 8)
            self.board_canvas.resize(new_sq)
            self.refresh_board()

    def on_w_elo_change(self, val):
        elo = int(val)
        self.bot_profiles[1]["elo"] = elo
        custom = self.bot_profiles[1].get("custom_tag")
        txt, col = self._format_elo_label(elo, custom)
        self.w_elo_display.config(text=txt, fg=col)

    def on_b_elo_change(self, val):
        elo = int(val)
        self.bot_profiles[-1]["elo"] = elo
        custom = self.bot_profiles[-1].get("custom_tag")
        txt, col = self._format_elo_label(elo, custom)
        self.b_elo_display.config(text=txt, fg=col)

    def apply_preset(self, w_elo, b_elo):
        self.bot_profiles[1].pop("custom_tag", None)
        self.bot_profiles[-1].pop("custom_tag", None)
        self.w_elo_var.set(w_elo)
        self.b_elo_var.set(b_elo)
        self.on_w_elo_change(w_elo)
        self.on_b_elo_change(b_elo)

    # ==========================================
    # PORTING: IMPORT / EXPORT BOT .JSON
    # ==========================================
    def import_bot_json_dialog(self):
        path = filedialog.askopenfilename(
            title="Import Custom Bot Profile (.json)",
            filetypes=[("JSON Bot Profiles", "*.json"), ("All Files", "*.*")]
        )
        if not path:
            return
        try:
            prof = load_bot_profile(path)
        except Exception as err:
            messagebox.showerror("Import Bot .json Error", f"Invalid bot JSON file:\n{err}")
            return

        assign_white = messagebox.askyesno(
            "Assign Imported Bot",
            f"Loaded '{prof['name']}' (Elo {prof['elo']}, Depth {prof['max_depth']}, King Safety x{prof['king_safety_scale']}).\n\n"
            f"Click YES to assign to White Bot, or NO to assign to Black Bot."
        )
        side = 1 if assign_white else -1
        prof["custom_tag"] = prof["name"]
        self.bot_profiles[side] = prof

        if side == 1:
            self.w_elo_var.set(prof["elo"])
            self.on_w_elo_change(prof["elo"])
        else:
            self.b_elo_var.set(prof["elo"])
            self.on_b_elo_change(prof["elo"])

        messagebox.showinfo("Bot Imported", f"'{prof['name']}' is ready on {'White' if side == 1 else 'Black'}!")

    def export_bot_json_dialog(self):
        export_white = messagebox.askyesno(
            "Export Bot .json",
            "Click YES to export White Bot's current settings, or NO to export Black Bot's settings."
        )
        side = 1 if export_white else -1
        prof = dict(self.bot_profiles[side])
        name = simpledialog.askstring("Bot Profile Name", "Enter a name for this bot profile:", initialvalue=prof.get("name", "Custom Viper"))
        if not name:
            return
        prof["name"] = name

        path = filedialog.asksaveasfilename(
            title="Export Bot Profile (.json)",
            defaultextension=".json",
            filetypes=[("JSON Bot Profiles", "*.json"), ("All Files", "*.*")],
            initialfile=f"{name.lower().replace(' ', '_')}.json"
        )
        if path:
            save_bot_profile(path, prof)
            messagebox.showinfo("Export Bot .json", f"Bot profile saved to:\n{path}")

    # ==========================================
    # PORTING: IMPORT / EXPORT FEN & PGN
    # ==========================================
    def import_fen_dialog(self):
        fen_str = simpledialog.askstring(
            "Import FEN Position",
            "Paste a standard FEN string:",
            initialvalue=self.board.get_fen()
        )
        if not fen_str:
            return
        try:
            with self.engine_lock:
                self.match_id += 1
                self.stop_event.set()
                self.board.load_fen(fen_str.strip())
                self.engine.tt.clear()
                self.start_fen = fen_str.strip()
                self.uci_moves = []
                self.san_moves = []
                self.game_result = "*"
                self.selected_sq = None
                self.last_move = None
                self.game_over = False
                self.bot_thinking = False
                self.human_side = self.board.turn
                self.ext_engine_side = None
                self.legal_moves = self.board.generate_legal_moves()
                self.move_number = self.board.fullmove_number
        except Exception as err:
            messagebox.showerror("Invalid FEN", f"Could not load FEN:\n{err}")
            return

        self.move_log.config(state=tk.NORMAL)
        self.move_log.delete("1.0", tk.END)
        self.move_log.config(state=tk.DISABLED)
        self._reset_button_styles()
        self.eval_cp = self.board.evaluate_cp()
        self.eval_bar.update_score(self.eval_cp, flipped=self.board_canvas.flipped)
        self.refresh_board()
        side_txt = "White" if self.human_side == 1 else "Black"
        self.status_label.config(text=f"FEN Loaded — Your Turn ({side_txt})", fg="#81b64c")

    def export_fen_dialog(self):
        fen = self.board.get_fen()
        self.root.clipboard_clear()
        self.root.clipboard_append(fen)
        messagebox.showinfo("Export FEN (Copied to Clipboard)", f"Current FEN copied to clipboard:\n\n{fen}")

    def import_pgn_dialog(self):
        path = filedialog.askopenfilename(
            title="Import PGN Game File",
            filetypes=[("PGN Chess Files", "*.pgn"), ("All Files", "*.*")]
        )
        if not path:
            return
        try:
            with self.engine_lock:
                self.match_id += 1
                self.stop_event.set()
                headers, uci_list, san_list = load_pgn_file(path, self.board)
                self.engine.tt.clear()
                self.start_fen = headers.get("FEN")
                self.uci_moves = uci_list
                self.san_moves = san_list
                self.game_result = "*"
                self.selected_sq = None
                self.last_move = self.board.parse_uci_move(uci_list[-1]) if uci_list else None
                self.game_over = False
                self.bot_thinking = False
                self.human_side = self.board.turn
                self.ext_engine_side = None
                self.legal_moves = self.board.generate_legal_moves()
                self.move_number = self.board.fullmove_number
        except Exception as err:
            messagebox.showerror("Import PGN Error", f"Could not load PGN:\n{err}")
            return

        self.move_log.config(state=tk.NORMAL)
        self.move_log.delete("1.0", tk.END)
        for idx, san in enumerate(san_list):
            if idx % 2 == 0:
                self.move_log.insert(tk.END, f"{(idx // 2) + 1}. {san} ")
            else:
                self.move_log.insert(tk.END, f"{san}\n")
        self.move_log.config(state=tk.DISABLED)
        self._reset_button_styles()
        self.eval_cp = self.board.evaluate_cp()
        self.eval_bar.update_score(self.eval_cp, flipped=self.board_canvas.flipped)
        self.refresh_board()
        side_txt = "White" if self.human_side == 1 else "Black"
        self.status_label.config(text=f"PGN Loaded ({len(san_list)} plies) — Your Turn ({side_txt})", fg="#81b64c")

    def export_pgn_dialog(self):
        if not self.san_moves:
            messagebox.showinfo("Export PGN", "Play at least one move first!")
            return
        w_name, b_name = self._get_player_names()
        path = filedialog.asksaveasfilename(
            title="Save PGN Game",
            defaultextension=".pgn",
            filetypes=[("PGN Chess Files", "*.pgn"), ("All Files", "*.*")],
            initialfile="viperchess_game.pgn"
        )
        if path:
            save_pgn_file(self.san_moves, w_name, b_name, self.game_result, filename=path, start_fen=self.start_fen)
            messagebox.showinfo("Export PGN", f"Game saved to:\n{path}")

    def get_bot_elo_for_side(self, side):
        val = self.bot_profiles[side]["elo"]
        return None if val >= 2500 else val

    def flip_board(self):
        self.board_canvas.flipped = not self.board_canvas.flipped
        self.eval_bar.update_score(self.eval_cp, flipped=self.board_canvas.flipped)
        self.refresh_board()

    def refresh_board(self):
        self.board_canvas.render(self.board, self.selected_sq, self.legal_moves, self.last_move)

    def log_move(self, text, tag=None):
        self.move_log.config(state=tk.NORMAL)
        if tag:
            self.move_log.insert(tk.END, text, tag)
        else:
            self.move_log.insert(tk.END, text)
        self.move_log.see(tk.END)
        self.move_log.config(state=tk.DISABLED)

    def _record_move_stat(self, side, sym, cp_loss):
        self.stats[side]["cpl"].append(cp_loss)
        if sym in self.stats[side]["counts"]:
            self.stats[side]["counts"][sym] += 1

    def _viper_label_for_side(self, side):
        prof = self.bot_profiles[side]
        if prof.get("custom_tag"):
            return prof["custom_tag"]
        elo = self.get_bot_elo_for_side(side)
        if elo is None:
            return "ViperChess MAX"
        elif elo <= 99:
            return f"ViperChess WorstFish ({elo} Elo)"
        return f"ViperChess ({elo} Elo)"

    def _get_player_names(self):
        if self.ext_engine_side == 1:
            return self.ext_engine_name, self._viper_label_for_side(-1)
        elif self.ext_engine_side == -1:
            return self._viper_label_for_side(1), self.ext_engine_name
        elif self.human_side == 1:
            return "Human", self._viper_label_for_side(-1)
        elif self.human_side == -1:
            return self._viper_label_for_side(1), "Human"
        else:
            return self._viper_label_for_side(1), self._viper_label_for_side(-1)

    def show_leaderboard_window(self):
        win = tk.Toplevel(self.root)
        win.title("ViperChess Accuracy Leaderboard (Out of 100)")
        win.configure(bg=BG_DARK)
        win.resizable(False, False)

        frame = tk.Frame(win, bg=PANEL_BG, padx=16, pady=14)
        frame.pack(padx=12, pady=12)

        tk.Label(
            frame, text="Accuracy Leaderboard (0 - 100 Scale)",
            font=("Segoe UI", 14, "bold"), fg="white", bg=PANEL_BG
        ).pack(anchor="w")

        tk.Label(
            frame, text="Ranked by average game accuracy (0-100%) across completed games.",
            font=("Segoe UI", 9), fg="#aaaaaa", bg=PANEL_BG
        ).pack(anchor="w", pady=(0, 10))

        table = tk.Text(
            frame, bg="#1b1a18", fg="#eeeeee", font=("Consolas", 10),
            width=66, height=14, relief=tk.FLAT, padx=10, pady=8
        )
        table.pack()

        table.tag_configure("header", foreground="#f0c15c", font=("Consolas", 10, "bold"))
        table.tag_configure("top1", foreground="#1baca6", font=("Consolas", 10, "bold"))

        def populate_table():
            table.config(state=tk.NORMAL)
            table.delete("1.0", tk.END)
            rows = get_ranked_rows()
            header = f"{'#':<3} {'Player / Engine':<24} {'Avg/100':>8} {'Best':>7} {'Games':>6} {'W-L-D':>9}\n"
            table.insert(tk.END, header, "header")
            table.insert(tk.END, "-" * 63 + "\n", "header")

            if not rows:
                table.insert(tk.END, "\nNo completed games recorded yet.\nFinish a match to add scores to the leaderboard!")
            else:
                for idx, (avg_acc, best_acc, name, games, w, l, d) in enumerate(rows, start=1):
                    wld = f"{w}-{l}-{d}"
                    line = f"{idx:<3} {name:<24} {avg_acc:>7.1f}% {best_acc:>6.1f}% {games:>6} {wld:>9}\n"
                    table.insert(tk.END, line, "top1" if idx == 1 else None)

            table.config(state=tk.DISABLED)

        populate_table()

        btn_bar = tk.Frame(frame, bg=PANEL_BG)
        btn_bar.pack(fill=tk.X, pady=(10, 0))

        def on_reset():
            if messagebox.askyesno("Reset Leaderboard", "Clear all saved leaderboard stats?", parent=win):
                reset_leaderboard()
                populate_table()

        tk.Button(
            btn_bar, text="Reset Stats", font=("Segoe UI", 9, "bold"),
            bg="#ca3431", fg="white", relief=tk.FLAT, padx=10, pady=4,
            command=on_reset
        ).pack(side=tk.LEFT)

        tk.Button(
            btn_bar, text="Close", font=("Segoe UI", 9, "bold"),
            bg="#3a3835", fg="white", relief=tk.FLAT, padx=14, pady=4,
            command=win.destroy
        ).pack(side=tk.RIGHT)

    def _reset_button_styles(self):
        self.exhibition_btn.config(text="Bot vs Bot", bg="#5c8bb0")
        self.ext_engine_btn.config(text="Watch vs Engine", bg="#9b59b6")

    def toggle_bot_vs_bot(self):
        if self.human_side is None and self.ext_engine_side is None and self.bot_thinking and not self.game_over:
            self.match_id += 1
            self.stop_event.set()
            self.bot_thinking = False
            self.game_over = True
            self._reset_button_styles()
            self.status_label.config(text="Exhibition Stopped", fg="#e6912c")
            return

        self.start_new_game(human_side=None, ext_engine_side=None)

    def toggle_vs_external_engine(self):
        if self.ext_engine_side is not None and self.bot_thinking and not self.game_over:
            self.match_id += 1
            self.stop_event.set()
            self.bot_thinking = False
            self.game_over = True
            self._reset_button_styles()
            self.status_label.config(text="Engine Match Stopped", fg="#e6912c")
            return

        path = filedialog.askopenfilename(
            title="Select Any Existing UCI Chess Engine (Stockfish, Leela, Komodo, .py, etc.)",
            filetypes=[("UCI Chess Engines", "*.exe *.py"), ("Executable", "*.exe"), ("Python Engine", "*.py"), ("All Files", "*.*")]
        )
        if not path:
            return
        self.ext_engine_path = path

        ext_side = 1 if self.board_canvas.flipped else -1
        self.start_new_game(human_side=None, ext_engine_side=ext_side)

    def on_square_click(self, clicked_sq):
        if self.bot_thinking or self.game_over or self.human_side is None or self.board.turn != self.human_side:
            return

        if self.selected_sq is not None:
            matching = [m for m in self.legal_moves if m[0] == self.selected_sq and m[1] == clicked_sq]
            if matching:
                if len(matching) > 1:
                    promo = ask_promotion_dialog(self.root, is_white=(self.human_side == 1))
                    chosen_move = (self.selected_sq, clicked_sq, promo)
                else:
                    chosen_move = matching[0]

                self.selected_sq = None
                self.bot_thinking = True
                self.status_label.config(text="Analyzing your move...", fg="#f0c15c")
                self.root.update_idletasks()
                threading.Thread(
                    target=self._run_human_then_bot,
                    args=(chosen_move, self.match_id, self.stop_event),
                    daemon=True
                ).start()
                return

        piece = self.board.board[clicked_sq]
        if piece != 0 and (piece > 0) == (self.human_side > 0):
            self.selected_sq = clicked_sq
        else:
            self.selected_sq = None
        self.refresh_board()

    def _run_human_then_bot(self, human_move, run_id, stop_evt):
        with self.engine_lock:
            if run_id != self.match_id or stop_evt.is_set():
                return

            mover = self.board.turn
            sym, label, cp_loss, best_m, played_eval = self.engine.classify_move(human_move, eval_depth=4, stop_event=stop_evt)
            if run_id != self.match_id or stop_evt.is_set():
                return

            self._record_move_stat(mover, sym, cp_loss)
            san_str = move_to_san(self.board, human_move)
            best_uci = self.board.move_to_uci(best_m)
            self.uci_moves.append(self.board.move_to_uci(human_move))
            self.san_moves.append(san_str)

            self.board.make_move(human_move)
            self.last_move = human_move
            self.eval_cp = played_eval

            def after_human_ui():
                if run_id != self.match_id:
                    return
                prefix = f"{self.move_number}. " if mover == 1 else "   ..."
                self.log_move(f"{prefix}{san_str}")
                self.log_move(f"{sym}", sym)
                if sym in ("?!", "?", "??") and best_m != human_move:
                    self.log_move(f" ({label}, best {best_uci})\n", "dim")
                else:
                    self.log_move(f" ({label})\n", "dim")

                if mover == -1:
                    self.move_number += 1
                self.eval_bar.update_score(played_eval, flipped=self.board_canvas.flipped)
                self.refresh_board()

            self.root.after(0, after_human_ui)

            if self._check_game_end_locked(run_id):
                return

            self._bot_loop_locked(run_id, stop_evt)

    def _start_bot_worker(self, run_id, stop_evt, reset_board=False):
        with self.engine_lock:
            if run_id != self.match_id or stop_evt.is_set():
                return

            if reset_board:
                self.board.setup_start_position()
                self.engine.tt.clear()
                self.root.after(0, self.refresh_board)

            self._bot_loop_locked(run_id, stop_evt)

    def _bot_loop_locked(self, run_id, stop_evt):
        ext_proc = None
        try:
            if self.ext_engine_side is not None:
                try:
                    ext_proc = ExternalUCIEngine(self.ext_engine_path)
                    self.ext_engine_name = ext_proc.engine_name
                except Exception as err:
                    def show_err():
                        self.game_over = True
                        self.bot_thinking = False
                        self._reset_button_styles()
                        self.status_label.config(text="Engine failed to start", fg="#ca3431")
                        messagebox.showerror("UCI Engine Error", f"Could not launch selected engine:\n{err}")
                    self.root.after(0, show_err)
                    return

            while run_id == self.match_id and not stop_evt.is_set():
                bot_side = self.board.turn
                is_ext_turn = (self.ext_engine_side == bot_side)

                if is_ext_turn:
                    eng_label = self.ext_engine_name
                    def set_ext_status(lbl=eng_label):
                        if run_id == self.match_id:
                            self.status_label.config(text=f"{lbl} thinking...", fg="#9b59b6")
                    self.root.after(0, set_ext_status)

                    ext_uci = ext_proc.get_best_move(self.uci_moves, movetime_ms=2000, start_fen=self.start_fen)
                    bot_move = self.board.parse_uci_move(ext_uci) if ext_uci else None
                else:
                    prof = dict(self.bot_profiles[bot_side])
                    apply_profile_to_board(self.board, prof)
                    bot_label = self._viper_label_for_side(bot_side)
                    target_elo = self.get_bot_elo_for_side(bot_side)

                    def set_thinking(lbl=bot_label):
                        if run_id == self.match_id:
                            self.status_label.config(text=f"{lbl} thinking...", fg="#e6912c")
                    self.root.after(0, set_thinking)

                    # Check if custom profile has a scripted opening move for this ply
                    bot_move = None
                    book_moves = prof.get("opening_moves", [])
                    ply_idx = len(self.uci_moves)
                    if ply_idx < len(book_moves):
                        candidate = self.board.parse_uci_move(book_moves[ply_idx])
                        if candidate is not None:
                            bot_move = candidate

                    if bot_move is None:
                        default_cap = 10.0 if self.human_side is None else 15.0
                        cap = prof.get("time_limit", default_cap)
                        m_depth = prof.get("max_depth", 11)
                        bot_move, _ = self.engine.search(
                            max_depth=m_depth, time_limit=cap, uci_mode=True,
                            target_elo=target_elo, stop_event=stop_evt
                        )

                if run_id != self.match_id or stop_evt.is_set() or bot_move is None:
                    return

                b_sym, b_label, b_cpl, b_best, b_eval = self.engine.classify_move(bot_move, eval_depth=4, stop_event=stop_evt)
                if run_id != self.match_id or stop_evt.is_set():
                    return

                self._record_move_stat(bot_side, b_sym, b_cpl)
                san_str = move_to_san(self.board, bot_move)
                b_best_uci = self.board.move_to_uci(b_best)
                self.uci_moves.append(self.board.move_to_uci(bot_move))
                self.san_moves.append(san_str)

                self.board.make_move(bot_move)
                self.last_move = bot_move
                self.eval_cp = b_eval

                def after_bot_ui(bs=bot_side, san=san_str, sym=b_sym, lbl=b_label, best=b_best, best_u=b_best_uci, mv=bot_move, ev=b_eval):
                    if run_id != self.match_id:
                        return
                    prefix = f"{self.move_number}. " if bs == 1 else "   ..."
                    self.log_move(f"{prefix}{san}")
                    self.log_move(f"{sym}", sym)
                    if sym in ("?!", "?", "??") and best != mv:
                        self.log_move(f" ({lbl}, best {best_u})\n", "dim")
                    else:
                        self.log_move(f" ({lbl})\n", "dim")

                    if bs == -1:
                        self.move_number += 1
                    self.eval_bar.update_score(ev, flipped=self.board_canvas.flipped)
                    self.refresh_board()

                    if self.human_side is not None:
                        self.legal_moves = self.board.generate_legal_moves()
                        self.bot_thinking = False
                        human_name = "White" if self.human_side == 1 else "Black"
                        self.status_label.config(text=f"Your Turn ({human_name})", fg="#81b64c")

                self.root.after(0, after_bot_ui)

                if self._check_game_end_locked(run_id):
                    return

                if self.human_side is not None:
                    return

                time.sleep(0.35)
        finally:
            if ext_proc is not None:
                ext_proc.quit()

    def _build_post_game_report(self, result_msg):
        w_acc = compute_accuracy_pct(self.stats[1]["cpl"])
        b_acc = compute_accuracy_pct(self.stats[-1]["cpl"])
        wc = self.stats[1]["counts"]
        bc = self.stats[-1]["counts"]
        w_name, b_name = self._get_player_names()

        return (
            f"{result_msg}\n\n"
            f"{w_name} (White) Accuracy: {w_acc:.1f} / 100\n"
            f"  !! {wc['!!']} | ! {wc['!']} | !? {wc['!?']} | ✓ {wc['✓']} | ?! {wc['?!']} | ? {wc['?']} | ?? {wc['??']}\n\n"
            f"{b_name} (Black) Accuracy: {b_acc:.1f} / 100\n"
            f"  !! {bc['!!']} | ! {bc['!']} | !? {bc['!?']} | ✓ {bc['✓']} | ?! {bc['?!']} | ? {bc['?']} | ?? {bc['??']}"
        )

    def _check_game_end_locked(self, run_id):
        if run_id != self.match_id:
            return True

        legal = self.board.generate_legal_moves()
        result_msg = None

        if not legal:
            if self.board.is_in_check(self.board.turn):
                winner = "Black" if self.board.turn == 1 else "White"
                self.game_result = "0-1" if self.board.turn == 1 else "1-0"
                result_msg = f"Checkmate! {winner} wins!"
            else:
                self.game_result = "1/2-1/2"
                result_msg = "Stalemate! It's a draw."
        elif self.board.is_repetition(count_needed=3):
            self.game_result = "1/2-1/2"
            result_msg = "Draw by Threefold Repetition!"
        elif self.board.is_fifty_move_draw():
            self.game_result = "1/2-1/2"
            result_msg = "Draw by 50-Move Rule!"
        elif self.board.is_insufficient_material():
            self.game_result = "1/2-1/2"
            result_msg = "Draw by Insufficient Material!"

        if result_msg:
            w_acc = compute_accuracy_pct(self.stats[1]["cpl"])
            b_acc = compute_accuracy_pct(self.stats[-1]["cpl"])
            w_name, b_name = self._get_player_names()

            record_match_result(w_name, w_acc, b_name, b_acc, self.game_result)
            report = self._build_post_game_report(result_msg)

            def finish():
                if run_id != self.match_id:
                    return
                self.game_over = True
                self.bot_thinking = False
                self.legal_moves = []
                self._reset_button_styles()
                self.refresh_board()
                self.status_label.config(text=result_msg, fg="#f0c15c")
                self.log_move(f"\n=== POST-GAME REVIEW ===\n{report}\n", "!")
                messagebox.showinfo("Game Over — Accuracy Report", report)

            self.root.after(0, finish)
            return True
        return False

    def start_new_game(self, human_side=1, ext_engine_side=None):
        self.match_id += 1
        self.stop_event.set()

        run_id = self.match_id
        new_stop_event = threading.Event()
        self.stop_event = new_stop_event

        self.start_fen = None
        self.human_side = human_side
        self.ext_engine_side = ext_engine_side
        self.selected_sq = None
        self.last_move = None
        self.eval_cp = 0
        self.game_over = False
        self.move_number = 1
        self.uci_moves = []
        self.san_moves = []
        self.game_result = "*"

        if human_side == -1:
            self.board_canvas.flipped = True
        elif human_side == 1:
            self.board_canvas.flipped = False

        self.stats = {
            1:  {"cpl": [], "counts": {k: 0 for k in RATING_COLORS}},
            -1: {"cpl": [], "counts": {k: 0 for k in RATING_COLORS}},
        }

        self.move_log.config(state=tk.NORMAL)
        self.move_log.delete("1.0", tk.END)
        self.move_log.config(state=tk.DISABLED)
        self.eval_bar.update_score(0, flipped=self.board_canvas.flipped)
        self._reset_button_styles()

        if human_side == 1:
            with self.engine_lock:
                self.board.setup_start_position()
                self.engine.tt.clear()
                self.legal_moves = self.board.generate_legal_moves()

            self.bot_thinking = False
            self.status_label.config(text="Your Turn (White)", fg="#81b64c")
            self.refresh_board()
        else:
            self.legal_moves = []
            self.bot_thinking = True
            if ext_engine_side is not None:
                self.ext_engine_btn.config(text="Stop Engine Match", bg="#ca3431")
            elif human_side is None:
                self.exhibition_btn.config(text="Stop Exhibition", bg="#ca3431")

            threading.Thread(
                target=self._start_bot_worker,
                args=(run_id, new_stop_event, True),
                daemon=True
            ).start()

if __name__ == "__main__":
    root = tk.Tk()
    app = ChessGUI(root)
    root.mainloop()
