import math
import tkinter as tk
from board import (
    EMPTY, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    MATE_SCORE, MATE_THRESHOLD
)

UNICODE_PIECES = {
    KING: "♔", QUEEN: "♕", ROOK: "♖", BISHOP: "♗", KNIGHT: "♘", PAWN: "♙",
    -KING: "♚", -QUEEN: "♛", -ROOK: "♜", -BISHOP: "♝", -KNIGHT: "♞", -PAWN: "♟",
    EMPTY: ""
}

BG_DARK      = "#1e1e1e"
PANEL_BG     = "#262421"
LIGHT_SQ     = "#eeeed2"
DARK_SQ      = "#769656"
HIGHLIGHT_SQ = "#f6f669"
LAST_MOVE_L  = "#f5f682"
LAST_MOVE_D  = "#baca44"
CHECK_SQ     = "#e74c3c"

RATING_COLORS = {
    "!!": "#1baca6",  # Brilliant
    "!":  "#5c8bb0",  # Great Move
    "!?": "#9b59b6",  # Interesting
    "✓":  "#81b64c",  # Best / Good
    "?!": "#f0c15c",  # Inaccuracy
    "?":  "#e6912c",  # Mistake
    "??": "#ca3431",  # Blunder
}

def compute_accuracy_pct(cp_loss_list):
    """Converts a list of centipawn losses into a 0-100% Lichess-style accuracy score."""
    if not cp_loss_list:
        return 100.0
    move_accs = []
    for cpl in cp_loss_list:
        capped = min(1000, max(0, cpl))
        acc = 103.1668 * math.exp(-0.004354 * capped) - 3.1669
        move_accs.append(max(0.0, min(100.0, acc)))
    return sum(move_accs) / len(move_accs)

class EvalBarWidget(tk.Frame):
    def __init__(self, parent, height, width=28):
        super().__init__(parent, bg=BG_DARK)
        self.bar_height = height
        self.bar_width = width

        self.label = tk.Label(
            self, text="0.00", font=("Consolas", 11, "bold"),
            fg="white", bg=BG_DARK, width=6
        )
        self.label.pack(pady=(0, 4))

        self.canvas = tk.Canvas(
            self, width=width, height=height,
            bg="#333333", highlightthickness=1, highlightbackground="#555555"
        )
        self.canvas.pack()

    def update_score(self, white_score_cp, flipped=False):
        self.canvas.delete("all")
        h, w = self.bar_height, self.bar_width

        if abs(white_score_cp) >= MATE_THRESHOLD:
            plies = MATE_SCORE - abs(white_score_cp)
            moves = (plies + 1) // 2
            if white_score_cp > 0:
                white_h = h
                text = f"M{moves}"
            else:
                white_h = 0
                text = f"-M{moves}"
        else:
            eval_pawns = white_score_cp / 100.0
            clamped = max(-10.0, min(10.0, eval_pawns))
            white_ratio = (clamped + 10.0) / 20.0
            white_h = int(round(white_ratio * h))
            sign = "+" if eval_pawns > 0 else ""
            text = f"{sign}{eval_pawns:.2f}"

        if not flipped:
            # White at bottom, Black at top
            self.canvas.create_rectangle(0, 0, w, h - white_h, fill="#2c2b29", outline="")
            self.canvas.create_rectangle(0, h - white_h, w, h, fill="#f0f0f0", outline="")
        else:
            # White at top, Black at bottom
            self.canvas.create_rectangle(0, 0, w, white_h, fill="#f0f0f0", outline="")
            self.canvas.create_rectangle(0, white_h, w, h, fill="#2c2b29", outline="")

        self.label.config(text=text)

class BoardCanvasWidget(tk.Canvas):
    def __init__(self, parent, sq_size, on_click_callback):
        super().__init__(
            parent, width=sq_size * 8, height=sq_size * 8,
            highlightthickness=2, highlightbackground="#444444"
        )
        self.sq_size = sq_size
        self.on_click_callback = on_click_callback
        self.flipped = False
        self.bind("<Button-1>", self._handle_click)

    def _handle_click(self, event):
        c = event.x // self.sq_size
        r = event.y // self.sq_size
        if 0 <= r < 8 and 0 <= c < 8:
            board_r = (7 - r) if self.flipped else r
            board_c = (7 - c) if self.flipped else c
            sq120 = (board_r + 2) * 10 + (board_c + 1)
            self.on_click_callback(sq120)

    def render(self, board, selected_sq, legal_moves, last_move):
        self.delete("all")
        valid_targets = {}
        if selected_sq is not None:
            for m in legal_moves:
                if m[0] == selected_sq:
                    valid_targets[m[1]] = m

        in_check_side = board.turn if board.is_in_check(board.turn) else None
        king_in_check_sq = board.king_sq[in_check_side] if in_check_side else None

        for vis_r in range(8):
            for vis_c in range(8):
                board_r = (7 - vis_r) if self.flipped else vis_r
                board_c = (7 - vis_c) if self.flipped else vis_c
                sq120 = (board_r + 2) * 10 + (board_c + 1)

                x1, y1 = vis_c * self.sq_size, vis_r * self.sq_size
                x2, y2 = x1 + self.sq_size, y1 + self.sq_size

                is_light = ((board_r + board_c) % 2 == 0)
                color = LIGHT_SQ if is_light else DARK_SQ

                if last_move and sq120 in (last_move[0], last_move[1]):
                    color = LAST_MOVE_L if is_light else LAST_MOVE_D
                if sq120 == selected_sq:
                    color = HIGHLIGHT_SQ
                if sq120 == king_in_check_sq:
                    color = CHECK_SQ

                self.create_rectangle(x1, y1, x2, y2, fill=color, outline="")

                label_color = DARK_SQ if is_light else LIGHT_SQ
                if vis_c == 0:
                    self.create_text(
                        x1 + 6, y1 + 10, text=str(8 - board_r),
                        font=("Segoe UI", 9, "bold"), fill=label_color
                    )
                if vis_r == 7:
                    self.create_text(
                        x2 - 8, y2 - 10, text=chr(ord('a') + board_c),
                        font=("Segoe UI", 9, "bold"), fill=label_color
                    )

                piece = board.board[sq120]
                if piece != EMPTY:
                    symbol = UNICODE_PIECES[piece]
                    self.create_text(
                        x1 + self.sq_size // 2 + 1, y1 + self.sq_size // 2 + 1,
                        text=symbol, font=("Segoe UI Symbol", 44), fill="#222222"
                    )
                    p_color = "#ffffff" if piece > 0 else "#111111"
                    self.create_text(
                        x1 + self.sq_size // 2, y1 + self.sq_size // 2,
                        text=symbol, font=("Segoe UI Symbol", 44), fill=p_color
                    )

                if sq120 in valid_targets:
                    cx, cy = x1 + self.sq_size // 2, y1 + self.sq_size // 2
                    if piece == EMPTY:
                        rad = 10
                        self.create_oval(
                            cx - rad, cy - rad, cx + rad, cy + rad,
                            fill="#444444", outline="", stipple="gray50"
                        )
                    else:
                        rad = self.sq_size // 2 - 4
                        self.create_oval(
                            cx - rad, cy - rad, cx + rad, cy + rad,
                            outline="#333333", width=4
                        )

def ask_promotion_dialog(root, is_white=True):
    dialog = tk.Toplevel(root)
    dialog.title("Promote Pawn")
    dialog.configure(bg=PANEL_BG)
    dialog.resizable(False, False)
    dialog.grab_set()

    choice = tk.IntVar(value=QUEEN)
    tk.Label(dialog, text="Choose Promotion:", font=("Segoe UI", 10, "bold"), fg="white", bg=PANEL_BG).pack(pady=(8, 4))

    btn_frame = tk.Frame(dialog, bg=PANEL_BG, padx=10, pady=8)
    btn_frame.pack()

    symbols = [("♕", QUEEN), ("♖", ROOK), ("♗", BISHOP), ("♘", KNIGHT)] if is_white else [("♛", QUEEN), ("♜", ROOK), ("♝", BISHOP), ("♞", KNIGHT)]
    for sym, p_type in symbols:
        tk.Button(
            btn_frame, text=sym, font=("Segoe UI Symbol", 28),
            bg="#3a3835", fg="white", width=3, relief=tk.FLAT,
            command=lambda p=p_type: (choice.set(p), dialog.destroy())
        ).pack(side=tk.LEFT, padx=4)

    root.wait_window(dialog)
    return choice.get()
