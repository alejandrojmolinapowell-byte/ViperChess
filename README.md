# 🐍♟️ ViperChess v1.0.0

An open-source, zero-dependency Python chess engine and desktop GUI featuring Depth 11 Alpha-Beta search, adjustable Elo (0–2500), WorstFish self-sabotage mode (0–99 Elo), and live move analysis (`??` to `!!`).

## ✨ Features
* **100% Free & Open Source:** Built in pure Python using only the standard library—no `pip install` or external packages required.
* **Full FIDE Rules:** Castling, en passant, underpromotions, threefold repetition, 50-move rule, and insufficient material (`perft` verified).
* **Fast Search Engine (`search.py`):** 120-square mailbox board, $O(1)$ incremental Piece-Square Table evaluation, Zobrist Transposition Table, Quiescence Search, Null Move Pruning (NMP), and Late Move Reductions (LMR).
* **Adjustable Elo (`0–2500` + `MAX`):**
  * **0 Elo:** Pure WorstFish (actively calculates the fastest way to get checkmated).
  * **1–99 Elo:** Noisy WorstFish with increasing centipawn jitter.
  * **100–2499 Elo:** Scaled human-like play with realistic evaluation noise.
  * **MAX:** Full Depth-11 engine.
* **Live Move Ratings & Accuracy Report (`grader.py`):** Grades every move (`!!`, `!`, `!?`, `✓`, `?!`, `?`, `??`) in real time and calculates Lichess-style `0–100%` accuracy scores after every game.
* **Built-in GUI + Plug-and-Play UCI Support (`gui.py` / `main.py`):** Play in the included `tkinter` desktop app, or plug `main.py` into any external UCI-compatible chess GUI (such as Arena, BanksiaGUI, or Cutechess).

## 🚀 How to Run

Requires **Python 3**:

```bash
# Launch the built-in Desktop GUI
python gui.py

# Or launch Terminal / UCI mode
python main.py

🛠️ How to Customize & Extend ViperChess

ViperChess is split into 6 modular files so anyone can easily tweak its playing style, swap out the UI, or build new features on top:
• Plug In Your Own GUI (main.py): Implements the standard UCI protocol (uci, isready, setoption, position, go, bestmove), including UCI_LimitStrength and UCI_Elo (0–2500). Point any third-party chess GUI—or your own custom Pygame/web frontend—directly at python main.py --uci.
• Change Piece Values & Positioning (board.py): Edit PIECE_VALUES or the Piece-Square Tables (PAWN_PST, KNIGHT_PST, etc.) in board.py to alter how the engine evaluates positions.
• Adjust Bot Elo Strength & Blunder Rates (search.py): Tweak _elo_to_params() or _worst_elo_to_params() in search.py to change search depth, Gaussian jitter, or blunder frequency for any rating tier.
• Tune Move Rating Thresholds (grader.py): Modify classify_move() in grader.py to adjust how strict the engine is when awarding !!, !, ?, or ?? badges.
• Customize Board Colors & Sizes (gui_widgets.py & gui.py): Swap out LIGHT_SQ, DARK_SQ, or RATING_COLORS in gui_widgets.py for custom themes, or change self.sq_size = 76 in gui.py to resize the window.

📁 Project Structure

• board.py — 120-square mailbox board, move generator, incremental eval & perft
• search.py — Alpha-Beta search (BaseSearchEngine), NMP, LMR, WorstFish & Elo scaling
• grader.py — Move classifier (?? to !!) & sacrifice detection (SearchEngine)
• main.py — Terminal interface & UCI protocol handler
• gui_widgets.py — Board canvas, vertical eval bar, promotion popup & accuracy math
• gui.py — Main tkinter application window & Bot-vs-Bot exhibition mode

📄 License

This project is open source and available under the MIT License.
