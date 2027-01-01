import json
import os

DEFAULT_BOT_PROFILE = {
    "name": "ViperChess MAX",
    "author": "ViperChess",
    "elo": 2500,
    "max_depth": 11,
    "time_limit": 15.0,
    "king_safety_scale": 1.0,
    "contempt_cp": 0,
    "opening_moves": []
}

STARTER_PROFILES = {
    "aggressive_viper": {
        "name": "Aggressive Viper",
        "author": "ViperChess",
        "elo": 2500,
        "max_depth": 11,
        "time_limit": 12.0,
        "king_safety_scale": 1.4,
        "contempt_cp": 40,
        "opening_moves": ["e2e4", "g1f3", "f1c4"]
    },
    "iron_fortress": {
        "name": "Iron Fortress",
        "author": "ViperChess",
        "elo": 2500,
        "max_depth": 11,
        "time_limit": 12.0,
        "king_safety_scale": 1.8,
        "contempt_cp": -15,
        "opening_moves": ["d2d4", "g1f3", "c2c4"]
    },
    "chaos_gambiteer": {
        "name": "Chaos Gambiteer",
        "author": "ViperChess",
        "elo": 1600,
        "max_depth": 6,
        "time_limit": 8.0,
        "king_safety_scale": 0.6,
        "contempt_cp": 60,
        "opening_moves": ["e2e4", "f2f4"]
    }
}

def sanitize_profile(raw_data):
    """Validates and clamps a loaded dictionary into a safe ViperChess bot profile."""
    profile = dict(DEFAULT_BOT_PROFILE)
    if not isinstance(raw_data, dict):
        return profile

    if isinstance(raw_data.get("name"), str) and raw_data["name"].strip():
        profile["name"] = raw_data["name"].strip()[:32]
    if isinstance(raw_data.get("author"), str) and raw_data["author"].strip():
        profile["author"] = raw_data["author"].strip()[:32]

    if isinstance(raw_data.get("elo"), (int, float)):
        profile["elo"] = max(0, min(2500, int(raw_data["elo"])))
    if isinstance(raw_data.get("max_depth"), (int, float)):
        profile["max_depth"] = max(1, min(15, int(raw_data["max_depth"])))
    if isinstance(raw_data.get("time_limit"), (int, float)):
        profile["time_limit"] = max(0.5, min(60.0, float(raw_data["time_limit"])))
    if isinstance(raw_data.get("king_safety_scale"), (int, float)):
        profile["king_safety_scale"] = max(0.0, min(2.5, float(raw_data["king_safety_scale"])))
    if isinstance(raw_data.get("contempt_cp"), (int, float)):
        profile["contempt_cp"] = max(-200, min(200, int(raw_data["contempt_cp"])))

    if isinstance(raw_data.get("opening_moves"), list):
        clean_moves = []
        for m in raw_data["opening_moves"]:
            if isinstance(m, str) and len(m.strip()) in (4, 5):
                clean_moves.append(m.strip().lower())
        profile["opening_moves"] = clean_moves[:12]

    return profile

def load_bot_profile(filepath):
    """Loads and validates a custom .json bot configuration file."""
    with open(filepath, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return sanitize_profile(raw)

def save_bot_profile(filepath, profile):
    """Exports a bot configuration dictionary to a formatted .json file."""
    clean = sanitize_profile(profile)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(clean, f, indent=2)
    return filepath

def apply_profile_to_board(board, profile):
    """Applies personality multipliers from a bot profile onto the active Board."""
    board.king_safety_scale = profile.get("king_safety_scale", 1.0)
    board.contempt_cp = profile.get("contempt_cp", 0)
