import datetime
from board import (
    PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING, EMPTY,
    G1, G8, PROMO_PIECE_TO_CHAR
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
    """Formats SAN moves into a standard PGN string."""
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
    """Saves the PGN string to a .pgn file and returns the filename."""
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
