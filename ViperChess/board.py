import random
import time

# ==========================================
# 1. CONSTANTS, PRIORITY LEADERBOARD & PST
# ==========================================
EMPTY = 0
PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING = 1, 2, 3, 4, 5, 6
OFFBOARD = -99

MATE_SCORE = 100000
MATE_THRESHOLD = 99000
INF = 200000

CASTLE_WK = 1
CASTLE_WQ = 2
CASTLE_BK = 4
CASTLE_BQ = 8

E1, G1, C1, H1, F1, A1, D1 = 95, 97, 93, 98, 96, 91, 94
E8, G8, C8, H8, F8, A8, D8 = 25, 27, 23, 28, 26, 21, 24

VALID_SQUARES = tuple((r + 2) * 10 + (c + 1) for r in range(8) for c in range(8))

PIECE_VALUES = {
    EMPTY: 0, PAWN: 100, KNIGHT: 320, BISHOP: 330, ROOK: 500, QUEEN: 900, KING: 20000
}

PHASE_WEIGHTS = {
    EMPTY: 0, PAWN: 0, KNIGHT: 1, BISHOP: 1, ROOK: 2, QUEEN: 4, KING: 0
}

PROTECTION_PRIORITY = {
    KING:   100,  # #1 Highest Priority (100/100)
    QUEEN:   90,  # #2 Priority (90/100)
    ROOK:    65,  # #3 Priority (65/100)
    BISHOP:  45,  # #4 Priority (45/100)
    KNIGHT:  40,  # #5 Priority (40/100)
    PAWN:    15,  # #6 Priority (15/100)
    EMPTY:    0,
}

# Passed Pawn Bonus indexed by relative rank (0=unused, 1=unused, 2..7 = 2nd..7th rank)
PASSED_PAWN_BONUS = (0, 0, 10, 20, 35, 60, 95, 145)
BISHOP_PAIR_BONUS = 35
ROOK_OPEN_FILE_BONUS = 25
ROOK_SEMI_OPEN_BONUS = 12
ROOK_SEVENTH_BONUS = 25
DOUBLED_PAWN_PENALTY = 15

PIECE_SYMBOLS = {
    EMPTY: ".", PAWN: "P", KNIGHT: "N", BISHOP: "B", ROOK: "R", QUEEN: "Q", KING: "K",
    -PAWN: "p", -KNIGHT: "n", -BISHOP: "b", -ROOK: "r", -QUEEN: "q", -KING: "k"
}

FEN_CHAR_TO_PIECE = {
    'P': PAWN, 'N': KNIGHT, 'B': BISHOP, 'R': ROOK, 'Q': QUEEN, 'K': KING,
    'p': -PAWN, 'n': -KNIGHT, 'b': -BISHOP, 'r': -ROOK, 'q': -QUEEN, 'k': -KING
}

PROMO_CHAR_TO_PIECE = {'q': QUEEN, 'r': ROOK, 'b': BISHOP, 'n': KNIGHT}
PROMO_PIECE_TO_CHAR = {QUEEN: 'q', ROOK: 'r', BISHOP: 'b', KNIGHT: 'n', None: ''}

KNIGHT_OFFSETS = [-21, -19, -12, -8, 8, 12, 19, 21]
BISHOP_OFFSETS = [-11, -9, 9, 11]
ROOK_OFFSETS   = [-10, -1, 1, 10]
QUEEN_OFFSETS  = [-11, -10, -9, -1, 1, 9, 10, 11]
KING_OFFSETS   = [-11, -10, -9, -1, 1, 9, 10, 11]

STARTPOS_PERFT = {
    1: 20,
    2: 400,
    3: 8902,
    4: 197281,
    5: 4865609,
    6: 119060324
}

PAWN_PST = [
     0,  0,  0,  0,  0,  0,  0,  0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
     5,  5, 10, 25, 25, 10,  5,  5,
     0,  0,  0, 20, 20,  0,  0,  0,
     5, -5,-10,  0,  0,-10, -5,  5,
     5, 10, 10,-20,-20, 10, 10,  5,
     0,  0,  0,  0,  0,  0,  0,  0
]

KNIGHT_PST = [
    -50,-40,-30,-30,-30,-30,-40,-50,
    -40,-20,  0,  0,  0,  0,-20,-40,
    -30,  0, 10, 15, 15, 10,  0,-30,
    -30,  5, 15, 20, 20, 15,  5,-30,
    -30,  0, 15, 20, 20, 15,  0,-30,
    -30,  5, 10, 15, 15, 10,  5,-30,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -50,-40,-30,-30,-30,-30,-40,-50
]

BISHOP_PST = [
    -20,-10,-10,-10,-10,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5, 10, 10,  5,  0,-10,
    -10,  5,  5, 10, 10,  5,  5,-10,
    -10,  0, 10, 10, 10, 10,  0,-10,
    -10, 10, 10, 10, 10, 10, 10,-10,
    -10,  5,  0,  0,  0,  0,  5,-10,
    -20,-10,-10,-10,-10,-10,-10,-20
]

ROOK_PST = [
      0,  0,  0,  0,  0,  0,  0,  0,
      5, 10, 10, 10, 10, 10, 10,  5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
      0,  0,  0,  5,  5,  0,  0,  0
]

QUEEN_PST = [
    -20,-10,-10, -5, -5,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5,  5,  5,  5,  0,-10,
     -5,  0,  5,  5,  5,  5,  0, -5,
      0,  0,  5,  5,  5,  5,  0, -5,
    -10,  5,  5,  5,  5,  5,  0,-10,
    -10,  0,  5,  0,  0,  0,  0,-10,
    -20,-10,-10, -5, -5,-10,-10,-20
]

KING_MG_PST = [
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -20,-30,-30,-40,-40,-30,-30,-20,
    -10,-20,-20,-20,-20,-20,-20,-10,
     20, 20,  0,  0,  0,  0, 20, 20,
     20, 30, 10,  0,  0, 10, 30, 20
]

KING_EG_PST = [
    -50,-40,-30,-20,-20,-30,-40,-50,
    -30,-20,-10,  0,  0,-10,-20,-30,
    -30,-10, 20, 30, 30, 20,-10,-30,
    -30,-10, 30, 40, 40, 30,-10,-30,
    -30,-10, 30, 40, 40, 30,-10,-30,
    -30,-10, 20, 30, 30, 20,-10,-30,
    -30,-30,  0,  0,  0,  0,-30,-30,
    -50,-30,-30,-30,-30,-30,-30,-50
]

RAW_PST = {
    PAWN: PAWN_PST, KNIGHT: KNIGHT_PST, BISHOP: BISHOP_PST,
    ROOK: ROOK_PST, QUEEN: QUEEN_PST, KING: KING_MG_PST
}

PIECE_SQ_TABLE = {piece: [0] * 120 for piece in range(-6, 7)}
KING_EG_TABLE = {1: [0] * 120, -1: [0] * 120}

for p_type, table64 in RAW_PST.items():
    base_val = PIECE_VALUES[p_type]
    for r in range(8):
        for c in range(8):
            sq120 = (r + 2) * 10 + (c + 1)
            PIECE_SQ_TABLE[p_type][sq120] = base_val + table64[r * 8 + c]
            PIECE_SQ_TABLE[-p_type][sq120] = -(base_val + table64[(7 - r) * 8 + c])

for r in range(8):
    for c in range(8):
        sq120 = (r + 2) * 10 + (c + 1)
        KING_EG_TABLE[1][sq120] = KING_EG_PST[r * 8 + c]
        KING_EG_TABLE[-1][sq120] = -KING_EG_PST[(7 - r) * 8 + c]

rng = random.Random(42)
ZOBRIST_PIECES = {piece: [rng.getrandbits(64) for _ in range(120)] for piece in range(-6, 7) if piece != 0}
ZOBRIST_CASTLING = [rng.getrandbits(64) for _ in range(16)]
ZOBRIST_EP = [rng.getrandbits(64) for _ in range(120)]
ZOBRIST_TURN = rng.getrandbits(64)

# ==========================================
# 2. BOARD, RULES, FEN & GRANDMASTER EVAL
# ==========================================
class Board:
    def __init__(self):
        self.board = [OFFBOARD] * 120
        self.turn = 1
        self.castling = CASTLE_WK | CASTLE_WQ | CASTLE_BK | CASTLE_BQ
        self.ep_square = None
        self.halfmove_clock = 0
        self.fullmove_number = 1
        self.king_sq = {1: E1, -1: E8}
        self.eval_score = 0
        self.phase_by_side = {1: 12, -1: 12}
        self.king_safety_scale = 1.0
        self.contempt_cp = 0
        self.history = []
        self.position_history = []
        self.zobrist_key = 0
        self.is_startpos = True
        self.setup_start_position()

    def setup_start_position(self):
        self.load_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        self.is_startpos = True

    def load_fen(self, fen):
        parts = fen.strip().split()
        if len(parts) < 2:
            raise ValueError("Invalid FEN: missing board or turn fields.")
        rows = parts[0].split('/')
        if len(rows) != 8:
            raise ValueError("Invalid FEN: board must have 8 ranks.")

        temp_board = [OFFBOARD] * 120
        for sq in VALID_SQUARES:
            temp_board[sq] = EMPTY

        temp_phase = {1: 0, -1: 0}
        temp_kings = {}

        for r, row_str in enumerate(rows):
            c = 0
            for ch in row_str:
                if ch.isdigit():
                    c += int(ch)
                elif ch in FEN_CHAR_TO_PIECE:
                    if c >= 8:
                        raise ValueError(f"Invalid FEN: too many squares on rank {8 - r}.")
                    sq120 = (r + 2) * 10 + (c + 1)
                    piece = FEN_CHAR_TO_PIECE[ch]
                    temp_board[sq120] = piece
                    side = 1 if piece > 0 else -1
                    temp_phase[side] += PHASE_WEIGHTS[abs(piece)]
                    if piece == KING:
                        temp_kings[1] = sq120
                    elif piece == -KING:
                        temp_kings[-1] = sq120
                    c += 1
                else:
                    raise ValueError(f"Invalid FEN character: '{ch}'")
            if c != 8:
                raise ValueError(f"Invalid FEN: rank {8 - r} does not sum to 8 files.")

        if 1 not in temp_kings or -1 not in temp_kings:
            raise ValueError("Invalid FEN: both White and Black must have a King.")

        self.is_startpos = False
        self.board = temp_board
        self.phase_by_side = temp_phase
        self.king_sq = temp_kings
        self.turn = 1 if parts[1] == 'w' else -1

        self.castling = 0
        if len(parts) > 2:
            if 'K' in parts[2] and self.board[H1] == ROOK and self.board[E1] == KING:
                self.castling |= CASTLE_WK
            if 'Q' in parts[2] and self.board[A1] == ROOK and self.board[E1] == KING:
                self.castling |= CASTLE_WQ
            if 'k' in parts[2] and self.board[H8] == -ROOK and self.board[E8] == -KING:
                self.castling |= CASTLE_BK
            if 'q' in parts[2] and self.board[A8] == -ROOK and self.board[E8] == -KING:
                self.castling |= CASTLE_BQ

        self.ep_square = None
        if len(parts) > 3 and parts[3] != '-':
            self.ep_square = self.algebraic_to_sq(parts[3])

        self.halfmove_clock = int(parts[4]) if len(parts) > 4 and parts[4].isdigit() else 0
        self.fullmove_number = int(parts[5]) if len(parts) > 5 and parts[5].isdigit() else 1

        self.history.clear()
        self.eval_score = self._compute_full_eval()
        self.zobrist_key = self.compute_zobrist()
        self.position_history = [self.zobrist_key]

    def get_fen(self):
        fen_rows = []
        for r in range(2, 10):
            empty_run = 0
            row_chars = []
            for c in range(1, 9):
                p = self.board[r * 10 + c]
                if p == EMPTY:
                    empty_run += 1
                else:
                    if empty_run > 0:
                        row_chars.append(str(empty_run))
                        empty_run = 0
                    row_chars.append(PIECE_SYMBOLS[p])
            if empty_run > 0:
                row_chars.append(str(empty_run))
            fen_rows.append("".join(row_chars))

        turn_str = "w" if self.turn == 1 else "b"
        castle_str = ""
        if self.castling & CASTLE_WK: castle_str += "K"
        if self.castling & CASTLE_WQ: castle_str += "Q"
        if self.castling & CASTLE_BK: castle_str += "k"
        if self.castling & CASTLE_BQ: castle_str += "q"
        if not castle_str:
            castle_str = "-"

        ep_str = self.sq_to_algebraic(self.ep_square) if self.ep_square else "-"
        return f"{'/'.join(fen_rows)} {turn_str} {castle_str} {ep_str} {self.halfmove_clock} {self.fullmove_number}"

    def _compute_full_eval(self):
        score = 0
        board = self.board
        for sq in VALID_SQUARES:
            piece = board[sq]
            if piece != EMPTY:
                score += PIECE_SQ_TABLE[piece][sq]
        return score

    def compute_zobrist(self):
        h = 0
        board = self.board
        for sq in VALID_SQUARES:
            p = board[sq]
            if p != EMPTY:
                h ^= ZOBRIST_PIECES[p][sq]
        h ^= ZOBRIST_CASTLING[self.castling]
        if self.ep_square:
            h ^= ZOBRIST_EP[self.ep_square]
        if self.turn == -1:
            h ^= ZOBRIST_TURN
        return h

    def sq_to_algebraic(self, sq):
        return chr((sq % 10) - 1 + ord('a')) + str(10 - (sq // 10))

    def algebraic_to_sq(self, alg):
        if len(alg) != 2 or not alg[1].isdigit():
            return None
        col = ord(alg[0].lower()) - ord('a') + 1
        row = 10 - int(alg[1])
        return row * 10 + col if (1 <= col <= 8 and 2 <= row <= 9) else None

    def move_to_uci(self, move):
        start, end, promo = move
        return self.sq_to_algebraic(start) + self.sq_to_algebraic(end) + PROMO_PIECE_TO_CHAR[promo]

    def parse_uci_move(self, uci_str):
        if len(uci_str) not in (4, 5):
            return None
        start = self.algebraic_to_sq(uci_str[:2])
        end = self.algebraic_to_sq(uci_str[2:4])
        promo = PROMO_CHAR_TO_PIECE.get(uci_str[4].lower()) if len(uci_str) == 5 else None
        legal = self.generate_legal_moves()
        if (start, end, promo) in legal:
            return (start, end, promo)
        if len(uci_str) == 4 and (start, end, QUEEN) in legal:
            return (start, end, QUEEN)
        return None

    def has_non_pawn_material(self, side):
        return self.phase_by_side[side] > 0

    def is_repetition(self, count_needed=3):
        limit = max(0, len(self.position_history) - self.halfmove_clock - 1)
        occurrences = 0
        key = self.zobrist_key
        for i in range(len(self.position_history) - 1, limit - 1, -1):
            if self.position_history[i] == key:
                occurrences += 1
                if occurrences >= count_needed:
                    return True
        return False

    def is_fifty_move_draw(self):
        return self.halfmove_clock >= 100

    def is_insufficient_material(self):
        board = self.board
        minors = []
        for sq in VALID_SQUARES:
            p = board[sq]
            if p == EMPTY:
                continue
            p_type = abs(p)
            if p_type in (PAWN, ROOK, QUEEN):
                return False
            if p_type in (KNIGHT, BISHOP):
                minors.append((p, sq))
                if len(minors) > 2:
                    return False

        if len(minors) <= 1:
            return True

        (p1, sq1), (p2, sq2) = minors
        if abs(p1) == BISHOP and abs(p2) == BISHOP and (p1 > 0) != (p2 > 0):
            color1 = ((sq1 // 10) + (sq1 % 10)) & 1
            color2 = ((sq2 // 10) + (sq2 % 10)) & 1
            return color1 == color2

        return False

    def is_square_attacked(self, sq, attacker_side):
        board = self.board
        pawn_dir = -10 if attacker_side == 1 else 10
        if board[sq - (pawn_dir - 1)] == PAWN * attacker_side or board[sq - (pawn_dir + 1)] == PAWN * attacker_side:
            return True

        target_n = KNIGHT * attacker_side
        for offset in KNIGHT_OFFSETS:
            if board[sq + offset] == target_n:
                return True

        target_k = KING * attacker_side
        for offset in KING_OFFSETS:
            if board[sq + offset] == target_k:
                return True

        target_r, target_q = ROOK * attacker_side, QUEEN * attacker_side
        for offset in ROOK_OFFSETS:
            curr = sq + offset
            while board[curr] != OFFBOARD:
                p = board[curr]
                if p != EMPTY:
                    if p == target_r or p == target_q:
                        return True
                    break
                curr += offset

        target_b = BISHOP * attacker_side
        for offset in BISHOP_OFFSETS:
            curr = sq + offset
            while board[curr] != OFFBOARD:
                p = board[curr]
                if p != EMPTY:
                    if p == target_b or p == target_q:
                        return True
                    break
                curr += offset

        return False

    def is_in_check(self, side):
        return self.is_square_attacked(self.king_sq[side], -side)

    def _add_pawn_move(self, moves, start, end, captures_only=False):
        promo_rank = 2 if self.turn == 1 else 9
        if (end // 10) == promo_rank:
            moves.append((start, end, QUEEN))
            if not captures_only:
                moves.append((start, end, KNIGHT))
                moves.append((start, end, ROOK))
                moves.append((start, end, BISHOP))
        else:
            moves.append((start, end, None))

    def generate_pseudo_legal_moves(self, captures_only=False):
        moves = []
        board = self.board
        turn = self.turn
        enemy = -turn

        for sq in VALID_SQUARES:
            piece = board[sq]
            if piece == EMPTY or (piece > 0) != (turn > 0):
                continue

            p_type = abs(piece)

            if p_type == PAWN:
                direction = -10 if turn == 1 else 10
                start_row = 8 if turn == 1 else 3
                promo_rank = 2 if turn == 1 else 9

                if board[sq + direction] == EMPTY:
                    if not captures_only or ((sq + direction) // 10) == promo_rank:
                        self._add_pawn_move(moves, sq, sq + direction, captures_only=captures_only)
                    if not captures_only and (sq // 10) == start_row and board[sq + 2 * direction] == EMPTY:
                        moves.append((sq, sq + 2 * direction, None))

                for cap_offset in (direction - 1, direction + 1):
                    target_sq = sq + cap_offset
                    target = board[target_sq]
                    if target != OFFBOARD and target != EMPTY and (target > 0) != (turn > 0):
                        self._add_pawn_move(moves, sq, target_sq, captures_only=captures_only)
                    elif target_sq == self.ep_square:
                        moves.append((sq, target_sq, None))

            elif p_type in (KNIGHT, KING):
                offsets = KNIGHT_OFFSETS if p_type == KNIGHT else KING_OFFSETS
                for offset in offsets:
                    target = board[sq + offset]
                    if target != OFFBOARD:
                        if target == EMPTY:
                            if not captures_only:
                                moves.append((sq, sq + offset, None))
                        elif (target > 0) != (turn > 0):
                            moves.append((sq, sq + offset, None))

                if not captures_only and p_type == KING:
                    if turn == 1 and sq == E1:
                        if (self.castling & CASTLE_WK) and board[H1] == ROOK and board[F1] == EMPTY and board[G1] == EMPTY:
                            if not self.is_square_attacked(E1, enemy) and not self.is_square_attacked(F1, enemy) and not self.is_square_attacked(G1, enemy):
                                moves.append((E1, G1, None))
                        if (self.castling & CASTLE_WQ) and board[A1] == ROOK and board[D1] == EMPTY and board[C1] == EMPTY and board[92] == EMPTY:
                            if not self.is_square_attacked(E1, enemy) and not self.is_square_attacked(D1, enemy) and not self.is_square_attacked(C1, enemy):
                                moves.append((E1, C1, None))
                    elif turn == -1 and sq == E8:
                        if (self.castling & CASTLE_BK) and board[H8] == -ROOK and board[F8] == EMPTY and board[G8] == EMPTY:
                            if not self.is_square_attacked(E8, enemy) and not self.is_square_attacked(F8, enemy) and not self.is_square_attacked(G8, enemy):
                                moves.append((E8, G8, None))
                        if (self.castling & CASTLE_BQ) and board[A8] == -ROOK and board[D8] == EMPTY and board[C8] == EMPTY and board[22] == EMPTY:
                            if not self.is_square_attacked(E8, enemy) and not self.is_square_attacked(D8, enemy) and not self.is_square_attacked(C8, enemy):
                                moves.append((E8, C8, None))

            elif p_type in (BISHOP, ROOK, QUEEN):
                offsets = (BISHOP_OFFSETS if p_type == BISHOP else
                           ROOK_OFFSETS if p_type == ROOK else QUEEN_OFFSETS)
                for offset in offsets:
                    curr = sq + offset
                    while board[curr] != OFFBOARD:
                        target = board[curr]
                        if target == EMPTY:
                            if not captures_only:
                                moves.append((sq, curr, None))
                        elif (target > 0) != (turn > 0):
                            moves.append((sq, curr, None))
                            break
                        else:
                            break
                        curr += offset
        return moves

    def generate_legal_moves(self):
        legal_moves = []
        side = self.turn
        for move in self.generate_pseudo_legal_moves():
            self.make_move(move)
            if not self.is_in_check(side):
                legal_moves.append(move)
            self.unmake_move(move)
        return legal_moves

    def make_null_move(self):
        self.history.append((EMPTY, self.castling, self.ep_square, self.halfmove_clock, self.fullmove_number, self.zobrist_key, self.eval_score))
        h = self.zobrist_key
        if self.ep_square:
            h ^= ZOBRIST_EP[self.ep_square]
            self.ep_square = None
        h ^= ZOBRIST_TURN
        self.zobrist_key = h
        self.turn = -self.turn

    def unmake_null_move(self):
        _, self.castling, self.ep_square, self.halfmove_clock, self.fullmove_number, self.zobrist_key, self.eval_score = self.history.pop()
        self.turn = -self.turn

    def make_move(self, move):
        start, end, promo = move
        piece = self.board[start]
        captured = self.board[end]

        self.history.append((captured, self.castling, self.ep_square, self.halfmove_clock, self.fullmove_number, self.zobrist_key, self.eval_score))

        if abs(piece) == PAWN or captured != EMPTY:
            self.halfmove_clock = 0
        else:
            self.halfmove_clock += 1

        if self.turn == -1:
            self.fullmove_number += 1

        h = self.zobrist_key
        score = self.eval_score

        h ^= ZOBRIST_CASTLING[self.castling]
        if self.ep_square:
            h ^= ZOBRIST_EP[self.ep_square]

        h ^= ZOBRIST_PIECES[piece][start]
        score -= PIECE_SQ_TABLE[piece][start]

        if captured != EMPTY:
            h ^= ZOBRIST_PIECES[captured][end]
            score -= PIECE_SQ_TABLE[captured][end]
            self.phase_by_side[-self.turn] -= PHASE_WEIGHTS[abs(captured)]

        if abs(piece) == PAWN and end == self.ep_square:
            cap_sq = end + (10 if self.turn == 1 else -10)
            ep_pawn = self.board[cap_sq]
            h ^= ZOBRIST_PIECES[ep_pawn][cap_sq]
            score -= PIECE_SQ_TABLE[ep_pawn][cap_sq]
            self.board[cap_sq] = EMPTY

        placed_piece = (promo * self.turn) if promo else piece
        if promo:
            self.phase_by_side[self.turn] += PHASE_WEIGHTS[promo]

        self.board[end] = placed_piece
        self.board[start] = EMPTY
        h ^= ZOBRIST_PIECES[placed_piece][end]
        score += PIECE_SQ_TABLE[placed_piece][end]

        if abs(piece) == KING:
            self.king_sq[self.turn] = end
            if abs(end - start) == 2:
                if end == G1:
                    self.board[F1], self.board[H1] = ROOK, EMPTY
                    h ^= ZOBRIST_PIECES[ROOK][H1] ^ ZOBRIST_PIECES[ROOK][F1]
                    score += PIECE_SQ_TABLE[ROOK][F1] - PIECE_SQ_TABLE[ROOK][H1]
                elif end == C1:
                    self.board[D1], self.board[A1] = ROOK, EMPTY
                    h ^= ZOBRIST_PIECES[ROOK][A1] ^ ZOBRIST_PIECES[ROOK][D1]
                    score += PIECE_SQ_TABLE[ROOK][D1] - PIECE_SQ_TABLE[ROOK][A1]
                elif end == G8:
                    self.board[F8], self.board[H8] = -ROOK, EMPTY
                    h ^= ZOBRIST_PIECES[-ROOK][H8] ^ ZOBRIST_PIECES[-ROOK][F8]
                    score += PIECE_SQ_TABLE[-ROOK][F8] - PIECE_SQ_TABLE[-ROOK][H8]
                elif end == C8:
                    self.board[D8], self.board[A8] = -ROOK, EMPTY
                    h ^= ZOBRIST_PIECES[-ROOK][A8] ^ ZOBRIST_PIECES[-ROOK][D8]
                    score += PIECE_SQ_TABLE[-ROOK][D8] - PIECE_SQ_TABLE[-ROOK][A8]

        if abs(piece) == PAWN and abs(end - start) == 20:
            self.ep_square = (start + end) // 2
            h ^= ZOBRIST_EP[self.ep_square]
        else:
            self.ep_square = None

        if start == E1 or end == E1:
            self.castling &= ~(CASTLE_WK | CASTLE_WQ)
        if start == E8 or end == E8:
            self.castling &= ~(CASTLE_BK | CASTLE_BQ)
        if start == H1 or end == H1:
            self.castling &= ~CASTLE_WK
        if start == A1 or end == A1:
            self.castling &= ~CASTLE_WQ
        if start == H8 or end == H8:
            self.castling &= ~CASTLE_BK
        if start == A8 or end == A8:
            self.castling &= ~CASTLE_BQ

        h ^= ZOBRIST_CASTLING[self.castling]
        h ^= ZOBRIST_TURN

        self.eval_score = score
        self.zobrist_key = h
        self.turn = -self.turn
        self.position_history.append(self.zobrist_key)

    def unmake_move(self, move):
        start, end, promo = move
        captured, self.castling, self.ep_square, self.halfmove_clock, self.fullmove_number, self.zobrist_key, self.eval_score = self.history.pop()
        self.position_history.pop()
        self.turn = -self.turn

        if captured != EMPTY:
            self.phase_by_side[-self.turn] += PHASE_WEIGHTS[abs(captured)]
        if promo:
            self.phase_by_side[self.turn] -= PHASE_WEIGHTS[promo]

        piece = (PAWN * self.turn) if promo else self.board[end]
        self.board[start] = piece
        self.board[end] = captured

        if abs(piece) == PAWN and end == self.ep_square:
            cap_sq = end + (10 if self.turn == 1 else -10)
            self.board[cap_sq] = -PAWN * self.turn

        if abs(piece) == KING:
            self.king_sq[self.turn] = start
            if abs(end - start) == 2:
                if end == G1:
                    self.board[H1], self.board[F1] = ROOK, EMPTY
                elif end == C1:
                    self.board[A1], self.board[D1] = ROOK, EMPTY
                elif end == G8:
                    self.board[H8], self.board[F8] = -ROOK, EMPTY
                elif end == C8:
                    self.board[A8], self.board[D8] = -ROOK, EMPTY

    def perft(self, depth):
        if depth == 0:
            return 1
        nodes = 0
        side = self.turn
        for move in self.generate_pseudo_legal_moves():
            self.make_move(move)
            if not self.is_in_check(side):
                nodes += self.perft(depth - 1)
            self.unmake_move(move)
        return nodes

    def run_perft_benchmark(self, max_depth=5):
        print(f"\n--- PERFT ACCURACY & NPS BENCHMARK (Depth 1 to {max_depth}) ---")
        check_expected = (self.is_startpos and len(self.history) == 0)

        for d in range(1, max_depth + 1):
            t0 = time.time()
            nodes = self.perft(d)
            elapsed = max(0.0001, time.time() - t0)
            nps = int(nodes / elapsed)

            status = ""
            if check_expected and d in STARTPOS_PERFT:
                expected = STARTPOS_PERFT[d]
                status = " [PASS]" if nodes == expected else f" [FAIL - expected {expected}]"

            print(f"Depth {d}: {nodes:>10,} nodes | {elapsed:>6.2f}s | {nps:>9,} NPS{status}")
        print("-" * 62 + "\n")

    def run_divide(self, depth=4):
        print(f"\n--- PERFT DIVIDE (Depth {depth}) ---")
        t0 = time.time()
        total_nodes = 0
        legal_moves = self.generate_legal_moves()
        legal_moves.sort(key=lambda m: self.move_to_uci(m))

        for move in legal_moves:
            self.make_move(move)
            nodes = self.perft(depth - 1)
            self.unmake_move(move)
            total_nodes += nodes
            print(f"{self.move_to_uci(move)}: {nodes:,}")

        elapsed = max(0.0001, time.time() - t0)
        nps = int(total_nodes / elapsed)
        print(f"\nTotal Moves: {len(legal_moves)} | Total Nodes: {total_nodes:,} | Time: {elapsed:.2f}s | {nps:,} NPS\n")

    # ==========================================
    # GRANDMASTER POSITIONAL & KING SAFETY EVAL
    # ==========================================
    def _king_safety_side(self, side):
        enemy = -side
        enemy_phase = min(12, max(0, self.phase_by_side[enemy]))
        if enemy_phase <= 1 or self.king_safety_scale <= 0.0:
            return 0

        board = self.board
        ksq = self.king_sq[side]
        k_row = ksq // 10
        k_col = ksq % 10
        penalty = 0

        friendly_pawn = PAWN * side
        enemy_rook = ROOK * enemy
        enemy_queen = QUEEN * enemy
        forward = -10 if side == 1 else 10
        home_row = 9 if side == 1 else 2

        if k_row != home_row or (4 <= k_col <= 6):
            penalty -= 50

        for dc in (-1, 0, 1):
            col = k_col + dc
            if not (1 <= col <= 8):
                continue

            sq1 = ksq + forward + dc
            sq2 = ksq + 2 * forward + dc
            has_shield = (board[sq1] == friendly_pawn) or (board[sq2] == friendly_pawn)
            if not has_shield:
                penalty -= 15

            file_has_friendly_pawn = False
            for r in range(2, 10):
                if board[r * 10 + col] == friendly_pawn:
                    file_has_friendly_pawn = True
                    break
            if not file_has_friendly_pawn:
                penalty -= 25

        for offset in KING_OFFSETS:
            z_sq = ksq + offset
            if board[z_sq] == OFFBOARD:
                continue
            for r_off in ROOK_OFFSETS:
                curr = z_sq + r_off
                while board[curr] != OFFBOARD:
                    p = board[curr]
                    if p != EMPTY:
                        if p == enemy_queen:
                            penalty -= 45
                        elif p == enemy_rook:
                            penalty -= 30
                        break
                    curr += r_off
            for b_off in BISHOP_OFFSETS:
                curr = z_sq + b_off
                while board[curr] != OFFBOARD:
                    p = board[curr]
                    if p != EMPTY:
                        if p == enemy_queen:
                            penalty -= 45
                        break
                    curr += b_off

        scaled = int(penalty * self.king_safety_scale)
        return (scaled * enemy_phase) // 12

    def _positional_grandmaster_eval(self):
        """
        Single-pass Grandmaster positional evaluator:
        - Passed Pawns (escalating bonus up to +145 cp on 7th rank)
        - Doubled Pawns (-15 cp penalty per extra pawn on same file)
        - Bishop Pair (+35 cp bonus)
        - Rook on Open File (+25 cp), Semi-Open File (+12 cp), and 7th Rank (+25 cp)
        """
        board = self.board
        score = 0

        w_pawn_files = [0] * 10
        b_pawn_files = [0] * 10
        w_pawns = []
        b_pawns = []
        w_rooks = []
        b_rooks = []
        w_bishops = 0
        b_bishops = 0

        for sq in VALID_SQUARES:
            p = board[sq]
            if p == EMPTY:
                continue
            col = sq % 10
            if p == PAWN:
                w_pawn_files[col] += 1
                w_pawns.append(sq)
            elif p == -PAWN:
                b_pawn_files[col] += 1
                b_pawns.append(sq)
            elif p == ROOK:
                w_rooks.append(sq)
            elif p == -ROOK:
                b_rooks.append(sq)
            elif p == BISHOP:
                w_bishops += 1
            elif p == -BISHOP:
                b_bishops += 1

        # 1. Bishop Pair Bonus
        if w_bishops >= 2:
            score += BISHOP_PAIR_BONUS
        if b_bishops >= 2:
            score -= BISHOP_PAIR_BONUS

        # 2. Doubled Pawn Penalties
        for col in range(1, 9):
            if w_pawn_files[col] > 1:
                score -= DOUBLED_PAWN_PENALTY * (w_pawn_files[col] - 1)
            if b_pawn_files[col] > 1:
                score += DOUBLED_PAWN_PENALTY * (b_pawn_files[col] - 1)

        # 3. Passed Pawns (White)
        for sq in w_pawns:
            r = sq // 10
            c = sq % 10
            is_passed = True
            for b_sq in b_pawns:
                if (b_sq // 10) < r and abs((b_sq % 10) - c) <= 1:
                    is_passed = False
                    break
            if is_passed:
                rel_rank = 10 - r
                score += PASSED_PAWN_BONUS[rel_rank]

        # 4. Passed Pawns (Black)
        for sq in b_pawns:
            r = sq // 10
            c = sq % 10
            is_passed = True
            for w_sq in w_pawns:
                if (w_sq // 10) > r and abs((w_sq % 10) - c) <= 1:
                    is_passed = False
                    break
            if is_passed:
                rel_rank = r - 1
                score -= PASSED_PAWN_BONUS[rel_rank]

        # 5. Rook Activity (Open / Semi-Open Files & 7th Rank)
        for sq in w_rooks:
            r = sq // 10
            c = sq % 10
            if w_pawn_files[c] == 0:
                score += ROOK_OPEN_FILE_BONUS if b_pawn_files[c] == 0 else ROOK_SEMI_OPEN_BONUS
            if r == 3:
                score += ROOK_SEVENTH_BONUS

        for sq in b_rooks:
            r = sq // 10
            c = sq % 10
            if b_pawn_files[c] == 0:
                score -= ROOK_OPEN_FILE_BONUS if w_pawn_files[c] == 0 else ROOK_SEMI_OPEN_BONUS
            if r == 8:
                score -= ROOK_SEVENTH_BONUS

        return score

    def evaluate_cp(self):
        total_phase = min(24, max(0, self.phase_by_side[1] + self.phase_by_side[-1]))
        eg_weight = 24 - total_phase

        w_ksq = self.king_sq[1]
        b_ksq = self.king_sq[-1]
        mg_king = (PIECE_SQ_TABLE[KING][w_ksq] - PIECE_VALUES[KING]) + (PIECE_SQ_TABLE[-KING][b_ksq] + PIECE_VALUES[KING])
        eg_king = KING_EG_TABLE[1][w_ksq] + KING_EG_TABLE[-1][b_ksq]
        tapered_king_pst = ((eg_king - mg_king) * eg_weight) // 24

        return (
            self.eval_score
            + tapered_king_pst
            + self._king_safety_side(1)
            - self._king_safety_side(-1)
            + self._positional_grandmaster_eval()
        )

    def render_eval_bar(self, white_score_cp=None, width=30):
        if white_score_cp is None:
            white_score_cp = self.evaluate_cp()

        if abs(white_score_cp) >= MATE_THRESHOLD:
            plies_to_mate = MATE_SCORE - abs(white_score_cp)
            moves_to_mate = (plies_to_mate + 1) // 2
            if white_score_cp > 0:
                bar = "█" * width
                label = f"M{moves_to_mate}"
            else:
                bar = "░" * width
                label = f"-M{moves_to_mate}"
            print(f"Eval: [{bar}] {label}")
            return

        eval_pawns = white_score_cp / 100.0
        clamped = max(-10.0, min(10.0, eval_pawns))
        white_ratio = (clamped + 10.0) / 20.0
        white_blocks = int(round(white_ratio * width))
        black_blocks = width - white_blocks

        bar = "█" * white_blocks + "░" * black_blocks
        sign = "+" if eval_pawns > 0 else ""
        print(f"Eval: [{bar}] {sign}{eval_pawns:.2f}")

    def display(self, white_score_cp=None):
        print()
        self.render_eval_bar(white_score_cp)
        print("  +-----------------+")
        for r in range(2, 10):
            rank_num = 10 - r
            row_str = f"{rank_num} | "
            for c in range(1, 9):
                piece = self.board[r * 10 + c]
                row_str += PIECE_SYMBOLS[piece] + " "
            print(row_str + "|")
        print("  +-----------------+")
        print("    a b c d e f g h\n")
