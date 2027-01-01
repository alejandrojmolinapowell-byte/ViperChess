# 🐍♟️ ViperChess v1.3.0 — The Grandmaster Update

**ViperChess** is a complete, zero-dependency Python chess engine, move analyzer, and UCI engine arena featuring a custom **10×12 mailbox board**, **Alpha-Beta search with History Heuristic & Delta Pruning**, **Grandmaster positional evaluation**, **real-time `??` to `!!` move grading**, **custom `.json` bot personalities**, **external UCI engine battles**, and **full FEN/PGN importing and exporting**.

---

## ✨ What's New in v1.3.0 ("The Grandmaster Update")

* ♟️ **Passed Pawn & Pawn Structure Evaluation:** Detects passed pawns by file and awards escalating rank bonuses up to **`+145 cp`** on the 7th rank, while penalizing doubled pawns (`-15 cp`).
* ♗ **Bishop Pair Bonus (`+35 cp`):** Rewards retaining both Bishops for superior long-range control in open middlegames and endgames.
* ♜ **Rook Activity (`+25 cp` Open File / `+12 cp` Semi-Open / `+25 cp` 7th Rank):** Teaches ViperChess to seize open files and infiltrate the opponent's 7th rank.
* ⚡ **History Heuristic Move Ordering:** Tracks quiet moves that repeatedly trigger Beta cutoffs across the search tree (`depth²` bonus with search-to-search aging), speeding up Alpha-Beta pruning to reach **1–2 plies deeper** in the same time limit.
* 🎯 **Quiescence Delta Pruning:** Prunes hopeless captures at the search horizon (automatically disabled in late endgames so pawn promotions are never skipped).

---

## 🧰 Complete Feature Suite

* 🤖 **Custom Bot `.json` Import & Export (`bot_profiles.py`):** Create, tweak, export, and share custom bot profiles (`.json`) with personalized **Elo (`0–2500`)**, **Max Depth**, **Time Limit**, **King Safety Multiplier (`king_safety_scale`)**, **Contempt (`contempt_cp`)**, and **Scripted Opening Moves** (includes `aggressive_viper.json`).
* ⚔️ **External UCI Engine Arena (`Watch vs Engine`):** Import **any** existing UCI chess engine (`.exe` or `.py`—including Stockfish, Leela Chess Zero, Komodo, Berserk, or custom Python engines), auto-detect its `id name`, and pit it against **ViperChess MAX**, **WorstFish (`0 Elo`)**, or an **imported `.json` bot**.
* 📋 **Full Position & Game Porting (`FEN` & `PGN`):**
  * **Import / Export FEN:** Load any custom puzzle, opening, or endgame position via FEN, or copy the live board FEN to your clipboard in one click.
  * **Import / Export PGN:** Load existing `.pgn` files onto the board to replay and continue from any move, or export Standard Algebraic Notation (SAN) PGNs with full piece disambiguation.
* 🏆 **Persistent `0–100` Accuracy Leaderboard:** Automatically tracks Average Accuracy (`out of 100`), Peak Accuracy, Games Played, and W-L-D records across humans, ViperChess personalities, and external UCI engines.
* 🛡️ **Tapered King Safety & Quiescence Check Evasions:** Smoothly scales middlegame King Safety by remaining attacking material, centralizes the King in endgames, and searches full legal check evasions at the quiescence horizon.
* 🖥️ **Dynamically Resizable Tkinter GUI:** Drag any window border or maximize the window to smoothly scale the 8×8 chessboard, Unicode pieces, legal-move indicators, and live evaluation bar.

---

## 📁 Project Architecture (9 Python Files + Sample Bot)

| File | Responsibility |
| :--- | :--- |
| **`board.py`** | 10×12 mailbox board, legal move generation, Zobrist hashing, `get_fen()`, Grandmaster positional evaluation (passed pawns, bishop pair, rook files), tapered endgame King PST, scaled King Safety, and Perft benchmarks. |
| **`search.py`** | Iterative-deepening Negamax + Alpha-Beta, PVS, Quiescence with check evasions & Delta Pruning, Transposition Table, Null-Move Pruning, LMR, History Heuristic, and Elo scaling (`0` WorstFish to `2500` MAX). |
| **`grader.py`** | Uniform-depth move classifier grading every move from **`??` (Blunder)** to **`!!` (Brilliant)** with centipawn-loss tracking. |
| **`bot_profiles.py`** | Validator, loader, and exporter for shareable custom `.json` bot personality files. |
| **`pgn.py`** | Standalone Standard Algebraic Notation (SAN) parser/generator and `.pgn` file importer/exporter. |
| **`leaderboard.py`** | Persistent `0–100` accuracy and W-L-D leaderboard manager. |
| **`gui_widgets.py`** | Dynamically resizable vertical Evaluation Bar, 8×8 Board Canvas, promotion picker, and accuracy math. |
| **`gui.py`** | Full graphical interface with Elo sliders, Bot `.json` porting, FEN/PGN porting, External UCI Engine Arena, and Accuracy Leaderboard. |
| **`main.py`** | Terminal CLI mode and standard **UCI protocol** (`uci`, `isready`, `ucinewgame`, `position`, `go`, `quit`) for external chess GUIs like Arena or CuteChess. |
| **`aggressive_viper.json`** | Sample custom bot profile ready to import via **Import Bot .json**. |

---

## 🚀 Quick Start

**Requirements:** Python **3.8+** (uses 100% Python standard library—no `pip install` needed).

### 1. Launch the GUI
```bash
python gui.py
