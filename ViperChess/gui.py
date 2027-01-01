import threading
import time
import tkinter as tk
from tkinter import messagebox
from board import Board
from grader import SearchEngine
from gui_widgets import (
    BG_DARK, PANEL_BG, RATING_COLORS,
    EvalBarWidget, BoardCanvasWidget,
    ask_promotion_dialog, compute_accuracy_pct
)

class ChessGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("ViperChess Adjustable-Elo Chess")
        self.root.configure(bg=BG_DARK)
        self.root.resizable(False, False)

        self.board = Board()
        self.engine = SearchEngine(self.board)

        self.sq_size = 76
        self.human_side = 1
        self.selected_sq = None
        self.legal_moves = self.board.generate_legal_moves()
        self.last_move = None
        self.eval_cp = 0
        self.bot_thinking = False
        self.game_over = False
        self.move_number = 1

        # Thread-safety primitives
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

    def _format_elo_label(self, elo):
        if elo == 0:
            return "0 (WorstFish)", "#ca3431"
        elif elo <= 99:
            return f"{elo} (Noisy Worst)", "#e6912c"
        elif elo >= 2500:
            return "MAX (Depth 11)", "#1baca6"
        return f"~{elo} Elo", "#f0c15c"

    def _build_ui(self):
        main_frame = tk.Frame(self.root, bg=BG_DARK, padx=14, pady=14)
        main_frame.pack()

        bar_height = self.sq_size * 8
        self.eval_bar = EvalBarWidget(main_frame, height=bar_height, width=28)
        self.eval_bar.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 12))

        self.board_canvas = BoardCanvasWidget(main_frame, self.sq_size, self.on_square_click)
        self.board_canvas.pack(side=tk.LEFT)

        side_panel = tk.Frame(main_frame, bg=PANEL_BG, width=310, height=bar_height + 28, padx=14, pady=10)
        side_panel.pack(side=tk.LEFT, fill=tk.Y, padx=(14, 0))
        side_panel.pack_propagate(False)

        tk.Label(
            side_panel, text="ViperChess Engine", font=("Segoe UI", 15, "bold"),
            fg="white", bg=PANEL_BG
        ).pack(anchor="w")

        self.status_label = tk.Label(
            side_panel, text="Your Turn (White)", font=("Segoe UI", 10, "bold"),
            fg="#81b64c", bg=PANEL_BG
        )
        self.status_label.pack(anchor="w", pady=(1, 8))

        # White Bot Elo Slider
        w_header = tk.Frame(side_panel, bg=PANEL_BG)
        w_header.pack(fill=tk.X)
        tk.Label(w_header, text="White Bot Elo:", font=("Segoe UI", 9, "bold"), fg="#cccccc", bg=PANEL_BG).pack(side=tk.LEFT)
        self.w_elo_display = tk.Label(w_header, text="MAX (Depth 11)", font=("Segoe UI", 9, "bold"), fg="#1baca6", bg=PANEL_BG)
        self.w_elo_display.pack(side=tk.RIGHT)

        self.w_elo_var = tk.IntVar(value=2500)
        tk.Scale(
            side_panel, from_=0, to=2500, orient=tk.HORIZONTAL,
            variable=self.w_elo_var, showvalue=False, bg=PANEL_BG, fg="white",
            troughcolor="#444444", highlightthickness=0, command=self.on_w_elo_change
        ).pack(fill=tk.X, pady=(2, 6))

        # Black Bot Elo Slider
        b_header = tk.Frame(side_panel, bg=PANEL_BG)
        b_header.pack(fill=tk.X)
        tk.Label(b_header, text="Black Bot Elo:", font=("Segoe UI", 9, "bold"), fg="#cccccc", bg=PANEL_BG).pack(side=tk.LEFT)
        self.b_elo_display = tk.Label(b_header, text="~1200 Elo", font=("Segoe UI", 9, "bold"), fg="#f0c15c", bg=PANEL_BG)
        self.b_elo_display.pack(side=tk.RIGHT)

        self.b_elo_var = tk.IntVar(value=1200)
        tk.Scale(
            side_panel, from_=0, to=2500, orient=tk.HORIZONTAL,
            variable=self.b_elo_var, showvalue=False, bg=PANEL_BG, fg="white",
            troughcolor="#444444", highlightthickness=0, command=self.on_b_elo_change
        ).pack(fill=tk.X, pady=(2, 4))

        preset_frame = tk.Frame(side_panel, bg=PANEL_BG)
        preset_frame.pack(fill=tk.X, pady=(0, 8))
        for label, w_v, b_v in [("MAX vs 0", 2500, 0), ("800", 800, 800), ("1500", 1500, 1500), ("MAX", 2500, 2500)]:
            tk.Button(
                preset_frame, text=label, font=("Segoe UI", 8, "bold"),
                bg="#3a3835", fg="white", relief=tk.FLAT, padx=4, pady=2,
                command=lambda w=w_v, b=b_v: self.apply_preset(w, b)
            ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

        tk.Label(
            side_panel, text="Move Analysis (?? to !!)", font=("Segoe UI", 9, "bold"),
            fg="#cccccc", bg=PANEL_BG
        ).pack(anchor="w", pady=(2, 3))

        log_frame = tk.Frame(side_panel, bg="#1b1a18")
        log_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = tk.Scrollbar(log_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.move_log = tk.Text(
            log_frame, bg="#1b1a18", fg="#eeeeee", font=("Consolas", 9),
            wrap=tk.WORD, state=tk.DISABLED, relief=tk.FLAT, padx=6, pady=6,
            yscrollcommand=scrollbar.set
        )
        self.move_log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.move_log.yview)

        for sym, color in RATING_COLORS.items():
            self.move_log.tag_configure(sym, foreground=color, font=("Consolas", 9, "bold"))
        self.move_log.tag_configure("dim", foreground="#888888", font=("Consolas", 8))

        btn_row1 = tk.Frame(side_panel, bg=PANEL_BG)
        btn_row1.pack(fill=tk.X, pady=(8, 4))

        tk.Button(
            btn_row1, text="Play White", font=("Segoe UI", 9, "bold"),
            bg="#81b64c", fg="white", relief=tk.FLAT, pady=4,
            command=lambda: self.start_new_game(human_side=1)
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 3))

        tk.Button(
            btn_row1, text="Play Black", font=("Segoe UI", 9, "bold"),
            bg="#3a3835", fg="white", relief=tk.FLAT, pady=4,
            command=lambda: self.start_new_game(human_side=-1)
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=3)

        tk.Button(
            btn_row1, text="Flip", font=("Segoe UI", 9, "bold"),
            bg="#3a3835", fg="white", relief=tk.FLAT, pady=4,
            command=self.flip_board
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(3, 0))

        btn_row2 = tk.Frame(side_panel, bg=PANEL_BG)
        btn_row2.pack(fill=tk.X)

        self.exhibition_btn = tk.Button(
            btn_row2, text="Watch Bot vs Bot", font=("Segoe UI", 9, "bold"),
            bg="#5c8bb0", fg="white", relief=tk.FLAT, pady=5,
            command=self.toggle_bot_vs_bot
        )
        self.exhibition_btn.pack(fill=tk.X)

    def on_w_elo_change(self, val):
        txt, col = self._format_elo_label(int(val))
        self.w_elo_display.config(text=txt, fg=col)

    def on_b_elo_change(self, val):
        txt, col = self._format_elo_label(int(val))
        self.b_elo_display.config(text=txt, fg=col)

    def apply_preset(self, w_elo, b_elo):
        self.w_elo_var.set(w_elo)
        self.b_elo_var.set(b_elo)
        self.on_w_elo_change(w_elo)
        self.on_b_elo_change(b_elo)

    def get_bot_elo_for_side(self, side):
        val = self.w_elo_var.get() if side == 1 else self.b_elo_var.get()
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

    # ==========================================
    # THREAD-SAFE GAMEPLAY & EXHIBITION WORKERS
    # ==========================================
    def toggle_bot_vs_bot(self):
        if self.human_side is None and self.bot_thinking and not self.game_over:
            self.match_id += 1
            self.stop_event.set()
            self.bot_thinking = False
            self.game_over = True
            self.exhibition_btn.config(text="Watch Bot vs Bot", bg="#5c8bb0")
            self.status_label.config(text="Exhibition Stopped", fg="#e6912c")
            return

        self.start_new_game(human_side=None)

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
            sym, label, cp_loss, best_m, played_eval = self.engine.classify_move(human_move, eval_depth=5, stop_event=stop_evt)
            if run_id != self.match_id or stop_evt.is_set():
                return

            self._record_move_stat(mover, sym, cp_loss)
            move_uci = self.board.move_to_uci(human_move)
            best_uci = self.board.move_to_uci(best_m)
            self.board.make_move(human_move)
            self.last_move = human_move
            self.eval_cp = played_eval

            def after_human_ui():
                if run_id != self.match_id:
                    return
                prefix = f"{self.move_number}. " if mover == 1 else "   ..."
                self.log_move(f"{prefix}{move_uci}")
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
        """Acquires engine_lock before resetting or mutating self.board."""
        with self.engine_lock:
            if run_id != self.match_id or stop_evt.is_set():
                return

            if reset_board:
                self.board.setup_start_position()
                self.engine.tt.clear()
                self.root.after(0, self.refresh_board)

            self._bot_loop_locked(run_id, stop_evt)

    def _bot_loop_locked(self, run_id, stop_evt):
        """Runs inside self.engine_lock so only one thread ever touches self.board."""
        while run_id == self.match_id and not stop_evt.is_set():
            bot_side = self.board.turn
            side_str = "White Bot" if bot_side == 1 else "Black Bot"
            target_elo = self.get_bot_elo_for_side(bot_side)

            def set_thinking(s=side_str, e=target_elo):
                if run_id != self.match_id:
                    return
                tag = f"WorstFish {e}" if (e is not None and e <= 99) else (f"Elo {e}" if e else "MAX")
                self.status_label.config(text=f"{s} thinking ({tag})...", fg="#e6912c")
            self.root.after(0, set_thinking)

            cap = 4.0 if self.human_side is None else 10.0
            bot_move, _ = self.engine.search(max_depth=11, time_limit=cap, uci_mode=True, target_elo=target_elo, stop_event=stop_evt)

            if run_id != self.match_id or stop_evt.is_set() or bot_move is None:
                return

            b_sym, b_label, b_cpl, b_best, b_eval = self.engine.classify_move(bot_move, eval_depth=5, stop_event=stop_evt)
            if run_id != self.match_id or stop_evt.is_set():
                return

            self._record_move_stat(bot_side, b_sym, b_cpl)
            b_uci = self.board.move_to_uci(bot_move)
            b_best_uci = self.board.move_to_uci(b_best)
            self.board.make_move(bot_move)
            self.last_move = bot_move
            self.eval_cp = b_eval

            def after_bot_ui(bs=bot_side, uci=b_uci, sym=b_sym, lbl=b_label, best=b_best, best_u=b_best_uci, mv=bot_move, ev=b_eval):
                if run_id != self.match_id:
                    return
                prefix = f"{self.move_number}. " if bs == 1 else "   ..."
                self.log_move(f"{prefix}{uci}")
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

    def _build_post_game_report(self, result_msg):
        w_acc = compute_accuracy_pct(self.stats[1]["cpl"])
        b_acc = compute_accuracy_pct(self.stats[-1]["cpl"])
        wc = self.stats[1]["counts"]
        bc = self.stats[-1]["counts"]

        return (
            f"{result_msg}\n\n"
            f"White Accuracy: {w_acc:.1f}%\n"
            f"  !! {wc['!!']} | ! {wc['!']} | !? {wc['!?']} | ✓ {wc['✓']} | ?! {wc['?!']} | ? {wc['?']} | ?? {wc['??']}\n\n"
            f"Black Accuracy: {b_acc:.1f}%\n"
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
                result_msg = f"Checkmate! {winner} wins!"
            else:
                result_msg = "Stalemate! It's a draw."
        elif self.board.is_repetition(count_needed=3):
            result_msg = "Draw by Threefold Repetition!"
        elif self.board.is_fifty_move_draw():
            result_msg = "Draw by 50-Move Rule!"
        elif self.board.is_insufficient_material():
            result_msg = "Draw by Insufficient Material!"

        if result_msg:
            report = self._build_post_game_report(result_msg)
            def finish():
                if run_id != self.match_id:
                    return
                self.game_over = True
                self.bot_thinking = False
                self.legal_moves = []
                self.exhibition_btn.config(text="Watch Bot vs Bot", bg="#5c8bb0")
                self.refresh_board()
                self.status_label.config(text=result_msg, fg="#f0c15c")
                self.log_move(f"\n=== POST-GAME REVIEW ===\n{report}\n", "!")
                messagebox.showinfo("Game Over — Accuracy Report", report)

            self.root.after(0, finish)
            return True
        return False

    def start_new_game(self, human_side=1):
        self.match_id += 1
        self.stop_event.set()

        run_id = self.match_id
        new_stop_event = threading.Event()
        self.stop_event = new_stop_event

        self.human_side = human_side
        self.selected_sq = None
        self.last_move = None
        self.eval_cp = 0
        self.game_over = False
        self.move_number = 1
        self.board_canvas.flipped = (human_side == -1)

        self.stats = {
            1:  {"cpl": [], "counts": {k: 0 for k in RATING_COLORS}},
            -1: {"cpl": [], "counts": {k: 0 for k in RATING_COLORS}},
        }

        self.move_log.config(state=tk.NORMAL)
        self.move_log.delete("1.0", tk.END)
        self.move_log.config(state=tk.DISABLED)
        self.eval_bar.update_score(0, flipped=self.board_canvas.flipped)

        if human_side == 1:
            with self.engine_lock:
                self.board.setup_start_position()
                self.engine.tt.clear()
                self.legal_moves = self.board.generate_legal_moves()

            self.bot_thinking = False
            self.exhibition_btn.config(text="Watch Bot vs Bot", bg="#5c8bb0")
            self.status_label.config(text="Your Turn (White)", fg="#81b64c")
            self.refresh_board()
        else:
            self.legal_moves = []
            self.bot_thinking = True
            btn_txt = "Stop Exhibition" if human_side is None else "Watch Bot vs Bot"
            btn_col = "#ca3431" if human_side is None else "#5c8bb0"
            self.exhibition_btn.config(text=btn_txt, bg=btn_col)

            threading.Thread(
                target=self._start_bot_worker,
                args=(run_id, new_stop_event, True),
                daemon=True
            ).start()

if __name__ == "__main__":
    root = tk.Tk()
    app = ChessGUI(root)
    root.mainloop()
