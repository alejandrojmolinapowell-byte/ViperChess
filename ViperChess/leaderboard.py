import json
import os

LEADERBOARD_FILE = "leaderboard.json"

def load_leaderboard():
    if not os.path.exists(LEADERBOARD_FILE):
        return {}
    try:
        with open(LEADERBOARD_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_leaderboard(data):
    with open(LEADERBOARD_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def record_match_result(white_name, white_acc, black_name, black_acc, result_str):
    data = load_leaderboard()

    outcomes = {
        white_name: (white_acc, "W" if result_str == "1-0" else ("L" if result_str == "0-1" else "D")),
        black_name: (black_acc, "W" if result_str == "0-1" else ("L" if result_str == "1-0" else "D")),
    }

    for player, (acc, outcome) in outcomes.items():
        if player not in data:
            data[player] = {
                "games": 0,
                "wins": 0,
                "losses": 0,
                "draws": 0,
                "total_acc": 0.0,
                "best_acc": 0.0,
            }

        entry = data[player]
        entry["games"] += 1
        entry["total_acc"] += round(acc, 2)
        if acc > entry["best_acc"]:
            entry["best_acc"] = round(acc, 2)

        if outcome == "W":
            entry["wins"] += 1
        elif outcome == "L":
            entry["losses"] += 1
        else:
            entry["draws"] += 1

    save_leaderboard(data)

def get_ranked_rows():
    data = load_leaderboard()
    rows = []
    for name, stats in data.items():
        games = max(1, stats["games"])
        avg_acc = stats["total_acc"] / games
        rows.append((
            avg_acc,
            stats["best_acc"],
            name,
            stats["games"],
            stats["wins"],
            stats["losses"],
            stats["draws"]
        ))
    rows.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return rows

def reset_leaderboard():
    if os.path.exists(LEADERBOARD_FILE):
        os.remove(LEADERBOARD_FILE)
