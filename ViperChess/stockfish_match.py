import subprocess
import sys
import time
from board import Board

# ==========================================
# 1. CONFIGURE YOUR MATCH HERE
# ==========================================
STOCKFISH_EXE = r"C:\Users\Alejandro\Downloads\stockfish-windows-x86-64-universal\stockfish\stockfish-windows-x86-64-universal.exe"  # <-- Paste your Stockfish .exe path here
VIPER_CMD     = [sys.executable, "-u", "main.py"]              # "-u" disables Python output buffering!

VIPER_SIDE    = 1       # 1 = ViperChess plays White, -1 = ViperChess plays Black
MOVE_TIME_MS  = 3000    # 3000 ms (3 seconds) per move for both engines
STOCKFISH_ELO = None    # Set to e.g. 1500 or 2000 to test ViperChess's Elo, or None for FULL ~3600 Stockfish!

# ==========================================
# 2. UCI SUBPROCESS WRAPPER
# ==========================================
class UCIEngineProcess:
    def __init__(self, name, cmd):
        self.name = name
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1
        )
        self._handshake()

    def send(self, command):
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()

    def _handshake(self):
        self.send("uci")
        while True:
            line = self.proc.stdout.readline()
            if not line or line.strip() == "uciok":
                break
        self.send("isready")
        while True:
            line = self.proc.stdout.readline()
            if not line or line.strip() == "readyok":
                break

    def set_elo(self, elo):
        if elo is not None:
            self.send("setoption name UCI_LimitStrength value true")
            self.send(f"setoption name UCI_Elo value {elo}")
            self.send("isready")
            while self.proc.stdout.readline().strip() != "readyok":
                pass

    def get_best_move(self, moves_history, movetime_ms):
        moves_str = (" moves " + " ".join(moves_history)) if moves_history else ""
        self.send(f"position startpos{moves_str}")
        self.send(f"go movetime {movetime_ms}")

        last_info = ""
        while True:
            line = self.proc.stdout.readline()
            if not line:
                return None, last_info
            line = line.strip()
            if line.startswith("info ") and "score " in line:
                last_info = line
            elif line.startswith("bestmove"):
                parts = line.split()
                return parts[1], last_info

    def quit(self):
        try:
            self.send("quit")
            self.proc.terminate()
        except Exception:
            pass

# ==========================================
# 3. MATCH REFEREE LOOP
# ==========================================
def run_match():
    print("Launching ViperChess MAX and Stockfish...")
    viper = UCIEngineProcess("ViperChess MAX", VIPER_CMD)
    stockfish = UCIEngineProcess("Stockfish", [STOCKFISH_EXE])

    if STOCKFISH_ELO is not None:
        stockfish.set_elo(STOCKFISH_ELO)
        sf_label = f"Stockfish ({STOCKFISH_ELO} Elo)"
    else:
        sf_label = "Stockfish (FULL ~3600 Elo)"

    white_eng = viper if VIPER_SIDE == 1 else stockfish
    black_eng = stockfish if VIPER_SIDE == 1 else viper
    white_name = "ViperChess MAX" if VIPER_SIDE == 1 else sf_label
    black_name = sf_label if VIPER_SIDE == 1 else "ViperChess MAX"

    print(f"\n=== MATCH START: {white_name} (White) vs. {black_name} (Black) ===\n")

    board = Board()
    uci_moves = []
    full_move = 1

    try:
        while True:
            legal = board.generate_legal_moves()
            if not legal:
                if board.is_in_check(board.turn):
                    winner = black_name if board.turn == 1 else white_name
                    print(f"\n>>> CHECKMATE! {winner} wins! <<<")
                else:
                    print("\n>>> STALEMATE! Draw. <<<")
                break

            if board.is_repetition(count_needed=3):
                print("\n>>> DRAW by Threefold Repetition! <<<")
                break
            if board.is_fifty_move_draw():
                print("\n>>> DRAW by 50-Move Rule! <<<")
                break
            if board.is_insufficient_material():
                print("\n>>> DRAW by Insufficient Material! <<<")
                break

            active_eng = white_eng if board.turn == 1 else black_eng
            active_name = white_name if board.turn == 1 else black_name

            best_uci, info_line = active_eng.get_best_move(uci_moves, MOVE_TIME_MS)
            parsed = board.parse_uci_move(best_uci)
            if not parsed:
                print(f"Illegal move from {active_name}: {best_uci}")
                break

            # Extract depth and score from UCI info string
            depth_str, score_str = "?", "?"
            tokens = info_line.split()
            if "depth" in tokens:
                depth_str = tokens[tokens.index("depth") + 1]
            if "score" in tokens:
                s_idx = tokens.index("score")
                score_str = f"{tokens[s_idx + 1]} {tokens[s_idx + 2]}"

            prefix = f"{full_move:>2}. " if board.turn == 1 else "    ..."
            print(f"{prefix}{best_uci:<6} | {active_name:<26} | Depth {depth_str:<2} | Score: {score_str}")

            board.make_move(parsed)
            uci_moves.append(best_uci)
            if board.turn == 1:
                full_move += 1

    finally:
        viper.quit()
        stockfish.quit()
        print("\nGame Moves (UCI):", " ".join(uci_moves))

if __name__ == "__main__":
    run_match()
