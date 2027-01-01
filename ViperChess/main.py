import sys
from board import Board
from grader import SearchEngine
from pgn import move_to_san, save_pgn_file

def uci_loop(board, engine):
    limit_strength = False
    uci_elo = 1500

    print("id name ViperChess v1.2.0", flush=True)
    print("id author You", flush=True)
    print("option name UCI_LimitStrength type check default false", flush=True)
    print("option name UCI_Elo type spin default 1500 min 0 max 2500", flush=True)
    print("uciok", flush=True)

    while True:
        line = sys.stdin.readline()
        if not line:
            break
        tokens = line.strip().split()
        if not tokens:
            continue

        cmd = tokens[0]

        if cmd == "isready":
            print("readyok", flush=True)

        elif cmd == "setoption":
            if "name" in tokens and "value" in tokens:
                name_idx = tokens.index("name") + 1
                val_idx = tokens.index("value")
                opt_name = " ".join(tokens[name_idx:val_idx]).lower()
                opt_val = tokens[val_idx + 1].lower()

                if opt_name == "uci_limitstrength":
                    limit_strength = (opt_val == "true")
                elif opt_name == "uci_elo" and opt_val.isdigit():
                    uci_elo = int(opt_val)

        elif cmd == "ucinewgame":
            board.setup_start_position()
            engine.tt.clear()

        elif cmd == "position":
            if len(tokens) > 1 and tokens[1] == "startpos":
                board.setup_start_position()
                moves_idx = tokens.index("moves") + 1 if "moves" in tokens else len(tokens)
            elif len(tokens) > 1 and tokens[1] == "fen":
                moves_idx = tokens.index("moves") if "moves" in tokens else len(tokens)
                fen_str = " ".join(tokens[2:moves_idx])
                board.load_fen(fen_str)
                moves_idx = moves_idx + 1 if "moves" in tokens else len(tokens)
            else:
                moves_idx = len(tokens)

            for move_str in tokens[moves_idx:]:
                parsed = board.parse_uci_move(move_str)
                if parsed:
                    board.make_move(parsed)

        elif cmd == "go":
            if "perft" in tokens:
                idx = tokens.index("perft")
                d = int(tokens[idx + 1]) if idx + 1 < len(tokens) else 4
                board.run_divide(depth=d)
                continue

            max_depth = 11
            time_limit = 15.0

            if "depth" in tokens:
                idx = tokens.index("depth")
                if idx + 1 < len(tokens):
                    max_depth = int(tokens[idx + 1])
            if "movetime" in tokens:
                idx = tokens.index("movetime")
                if idx + 1 < len(tokens):
                    time_limit = int(tokens[idx + 1]) / 1000.0
            elif "wtime" in tokens and "btime" in tokens:
                my_time_key = "wtime" if board.turn == 1 else "btime"
                rem_ms = int(tokens[tokens.index(my_time_key) + 1])
                time_limit = min(15.0, max(0.5, (rem_ms / 1000.0) / 25.0))

            active_elo = uci_elo if limit_strength else None
            best_move, _ = engine.search(max_depth=max_depth, time_limit=time_limit, uci_mode=True, target_elo=active_elo)
            best_str = board.move_to_uci(best_move) if best_move is not None else "0000"
            print(f"bestmove {best_str}", flush=True)

        elif cmd == "quit":
            break

def terminal_play(board, engine, time_limit=15.0):
    print("\n=== ViperChess v1.2.0 ===")
    print("  0         = Pure WorstFish (0 jitter, tries to get mated ASAP)")
    print("  1-99      = Noisy WorstFish (tries to lose with increasing randomness)")
    print("  100-2500  = Scaled human-like Elo")
    print("  Enter     = MAX Strength (Depth 11)")
    elo_input = input("Choose Bot Elo: ").strip()
    target_elo = int(elo_input) if elo_input.isdigit() else None
    last_search_eval = None

    san_moves = []
    game_result = "*"

    def bot_name():
        if target_elo is not None and 0 <= target_elo <= 99:
            return f"ViperChess WorstFish ({target_elo} Elo)"
        elif target_elo is not None:
            return f"ViperChess (~{target_elo} Elo)"
        return "ViperChess MAX (Depth 11)"

    while True:
        board.display(last_search_eval)
        legal_moves = board.generate_legal_moves()

        if not legal_moves:
            if board.is_in_check(board.turn):
                winner = "Black" if board.turn == 1 else "White"
                game_result = "0-1" if board.turn == 1 else "1-0"
                print(f"Checkmate! {winner} wins!")
            else:
                game_result = "1/2-1/2"
                print("Stalemate! It's a draw.")
            break

        if board.is_repetition(count_needed=3):
            game_result = "1/2-1/2"
            print("Draw by Threefold Repetition!")
            break

        if board.is_fifty_move_draw():
            game_result = "1/2-1/2"
            print("Draw by 50-Move Rule!")
            break

        if board.is_insufficient_material():
            game_result = "1/2-1/2"
            print("Draw by Insufficient Material!")
            break

        if board.turn == 1:
            while True:
                user_input = input("Your move (e.g., e2e4), 'elo <num>', 'pgn', 'perft [d]', or 'quit': ").strip().lower()
                if user_input == "quit":
                    if san_moves:
                        fname = save_pgn_file(san_moves, "Human", bot_name(), game_result)
                        print(f"Saved PGN to {fname}")
                    return
                if user_input == "uci":
                    uci_loop(board, engine)
                    return

                if user_input.startswith("pgn"):
                    parts = user_input.split(maxsplit=1)
                    custom_name = parts[1] if len(parts) > 1 else None
                    fname = save_pgn_file(san_moves, "Human", bot_name(), game_result, filename=custom_name)
                    print(f"Exported current game to {fname}!")
                    continue

                if user_input.startswith("elo"):
                    parts = user_input.split()
                    if len(parts) > 1 and parts[1].isdigit():
                        target_elo = int(parts[1])
                        print(f"Bot strength updated to {bot_name()}!")
                    else:
                        target_elo = None
                        print("Bot strength set to MAX!")
                    continue

                if user_input.startswith("perft"):
                    parts = user_input.split()
                    d = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 4
                    board.run_perft_benchmark(max_depth=d)
                    continue

                chosen_move = board.parse_uci_move(user_input)
                if chosen_move:
                    sym, label, cp_loss, best_m, played_white_eval = engine.classify_move(chosen_move, eval_depth=4)
                    san_str = move_to_san(board, chosen_move)
                    best_str = board.move_to_uci(best_m)
                    hint = f" (Best was {best_str}, -{cp_loss/100:.2f})" if sym in ("?!", "?", "??") and best_m != chosen_move else ""
                    print(f"\n>>> You played: {san_str}{sym} [{label}]{hint}")

                    san_moves.append(san_str)
                    last_search_eval = played_white_eval
                    board.make_move(chosen_move)
                    break
                print("Illegal move! Try again.")
        else:
            print(f"Bot thinking ({bot_name()})...")
            bot_move, _ = engine.search(max_depth=11, time_limit=time_limit, uci_mode=False, target_elo=target_elo)

            sym, move_label, cp_loss, best_m, played_white_eval = engine.classify_move(bot_move, eval_depth=4)
            san_str = move_to_san(board, bot_move)
            best_str = board.move_to_uci(best_m)
            hint = f" (Best was {best_str})" if sym in ("?!", "?", "??") and best_m != bot_move else ""
            print(f"\n>>> Bot plays: {san_str}{sym} [{move_label}]{hint}")

            san_moves.append(san_str)
            last_search_eval = played_white_eval
            board.make_move(bot_move)

    if san_moves:
        fname = save_pgn_file(san_moves, "Human", bot_name(), game_result)
        print(f"Game saved automatically as {fname}!")

def main():
    board = Board()
    engine = SearchEngine(board)

    if not sys.stdin.isatty():
        first_line = sys.stdin.readline().strip()
        if first_line == "uci":
            uci_loop(board, engine)
            return

    terminal_play(board, engine, time_limit=15.0)

if __name__ == "__main__":
    main()
