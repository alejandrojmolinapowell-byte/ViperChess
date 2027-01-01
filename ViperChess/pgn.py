import datetime
import re
from board import (
    PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING, EMPTY,
    G1, G8, PROMO_CHAR_TO_PIECE, PROMO_PIECE_TO_CHAR
)

SAN_PIECE_LETTERS = {
    KNIGHT: "N", BISHOP: "B", ROOK: "R", QUEEN: "Q", KING: "K"
}

def move_to_san(board, move):
    """Converts a legal (start, end, promo) move on 'board' into Standard Algebraic Notation."""
    start, end, promo = move
    piece = board.board[start]
    p_type = abs(piece)
    captured = board.board[end]
    is_ep = (p_type == PAWN and end == board.ep_square)
    is_capture = (captured != EMPTY) or is_ep

    if p_type == KING and abs(end - start) == 2:
        san = "O-O" if end in (G1, G8) else "O-O-O"
    elif p_type == PAWN:
        start_file = chr((start % 10) - 1 + ord('a'))
        dest_alg = board.sq_to_algebraic(end)
        san = f"{start_file}x{dest_alg}" if is_capture else dest_alg
        if promo:
            san += f"={PROMO_PIECE_TO_CHAR[promo].upper()}"
    else:
        letter = SAN_PIECE_LETTERS[p_type]
        same_file = False
        same_rank = False
        ambiguous = False

        for other in board.generate_legal_moves():
            if other != move and other[1] == end and board.board[other[0]] == piece:
                ambiguous = True
                if (other[0] % 10) == (start % 10):
                    same_file = True
                if (other[0] // 10) == (start // 10):
                    same_rank = True

        disambig = ""
        if ambiguous:
            start_file = chr((start % 10) - 1 + ord('a'))
            start_rank = str(10 - (start // 10))
            if not same_file:
                disambig = start_file
            elif not same_rank:
                disambig = start_rank
            else:
                disambig = start_file + start_rank

        cap_str = "x" if is_capture else ""
        san = f"{letter}{disambig}{cap_str}{board.sq_to_algebraic(end)}"

    board.make_move(move)
    try:
        if board.is_in_check(board.turn):
            if not board.generate_legal_moves():
                san += "#"
            else:
                san += "+"
    finally:
        board.unmake_move(move)

    return san

def parse_san_move(board, san_token):
    """Parses a single SAN token (e.g. 'Nf3', 'O-O', 'exd5', 'e8=Q+') into a legal move tuple."""
    clean = san_token.strip().rstrip("+#!?")
    legal = board.generate_legal_moves()

    if clean in ("O-O", "0-0"):
        for m in legal:
            if abs(board.board[m[0]]) == KING and m[1] - m[0] == 2:
                return m
        return None
    if clean in ("O-O-O", "0-0-0"):
        for m in legal:
            if abs(board.board[m[0]]) == KING and m[0] - m[1] == 2:
                return m
        return None

    promo = None
    if "=" in clean:
        clean, promo_ch = clean.split("=", 1)
        promo = PROMO_CHAR_TO_PIECE.get(promo_ch.lower())

    if len(clean) < 2:
        return None

    dest_sq = board.algebraic_to_sq(clean[-2:])
    if dest_sq is None:
        return None

    prefix = clean[:-2].replace("x", "")
    letter_to_type = {"N": KNIGHT, "B": BISHOP, "R": ROOK, "Q": QUEEN, "K": KING}

    if prefix and prefix[0] in letter_to_type:
        want_type = letter_to_type[prefix[0]]
        disambig = prefix[1:]
    else:
        want_type = PAWN
        disambig = prefix

    for m in legal:
        start, end, m_promo = m
        if end != dest_sq or m_promo != promo:
            continue
        if abs(board.board[start]) != want_type:
            continue
        start_alg = board.sq_to_algebraic(start)
        if disambig:
            if len(disambig) == 1:
                if disambig.isalpha() and start_alg[0] != disambig:
                    continue
                if disambig.isdigit() and start_alg[1] != disambig:
                    continue
            elif len(disambig) == 2 and start_alg != disambig:
                continue
        return m

    return None

def load_pgn_file(filepath, board):
    """Loads a .pgn file into 'board' and returns (headers_dict, uci_moves_list, san_moves_list)."""
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read()

    headers = {}
    for match in re.finditer(r'\[(\w+)\s+"([^"]*)"\]', text):
        headers[match.group(1)] = match.group(2)

    body = re.sub(r'\[[^\]]*\]', ' ', text)
    body = re.sub(r'\{[^}]*\}', ' ', body)
    body = re.sub(r';[^\n]*', ' ', body)

    if "FEN" in headers:
        board.load_fen(headers["FEN"])
    else:
        board.setup_start_position()

    uci_moves = []
    san_moves = []
    tokens = body.split()

    for tok in tokens:
        if tok in ("1-0", "0-1", "1/2-1/2", "*"):
            break
        if re.match(r'^\d+\.+$', tok):
            continue
        tok = re.sub(r'^\d+\.+', '', tok)
        if not tok:
            continue
        move = parse_san_move(board, tok)
        if move is None:
            break
        uci_moves.append(board.move_to_uci(move))
        san_moves.append(move_to_san(board, move))
        board.make_move(move)

    return headers, uci_moves, san_moves

def build_pgn_string(
    san_moves,
    white_name="White",
    black_name="Black",
    result="*",
    event="ViperChess Game",
    start_fen=None,
    start_move_num=1,
    start_turn=1
):
    today = datetime.date.today().strftime("%Y.%m.%d")
    headers = [
        f'[Event "{event}"]',
        '[Site "ViperChess Local"]',
        f'[Date "{today}"]',
        '[Round "1"]',
        f'[White "{white_name}"]',
        f'[Black "{black_name}"]',
        f'[Result "{result}"]',
    ]

    if start_fen:
        headers.append('[SetUp "1"]')
        headers.append(f'[FEN "{start_fen}"]')

    move_tokens = []
    move_num = start_move_num
    turn = start_turn

    for idx, san in enumerate(san_moves):
        if turn == 1:
            move_tokens.append(f"{move_num}. {san}")
        else:
            if idx == 0:
                move_tokens.append(f"{move_num}... {san}")
            else:
                move_tokens.append(san)
            move_num += 1
        turn = -turn

    move_tokens.append(result)

    lines = []
    curr_line = ""
    for tok in move_tokens:
        if len(curr_line) + len(tok) + 1 > 80:
            lines.append(curr_line)
            curr_line = tok
        else:
            curr_line = f"{curr_line} {tok}".strip()
    if curr_line:
        lines.append(curr_line)

    return "\n".join(headers) + "\n\n" + "\n".join(lines) + "\n"

def save_pgn_file(
    san_moves,
    white_name="White",
    black_name="Black",
    result="*",
    event="ViperChess Game",
    filename=None,
    start_fen=None,
    start_move_num=1,
    start_turn=1
):
    if not filename:
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"viperchess_{stamp}.pgn"
    pgn_text = build_pgn_string(
        san_moves, white_name, black_name, result,
        event, start_fen, start_move_num, start_turn
    )
    with open(filename, "w", encoding="utf-8") as f:
        f.write(pgn_text)
    return filename
