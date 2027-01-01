import time
from board import (
    EMPTY, PAWN, VALID_SQUARES,
    MATE_SCORE, MATE_THRESHOLD, INF, PIECE_VALUES
)
from search import BaseSearchEngine, SearchTimeout

class SearchEngine(BaseSearchEngine):
    def _max_hanging_value(self, side):
        """Returns the highest net value of any Knight/Bishop/Rook/Queen currently en prise for 'side'."""
        enemy = -side
        max_hang = 0
        for sq in VALID_SQUARES:
            p = self.board.board[sq]
            if p != EMPTY and (p > 0) == (side > 0):
                p_val = PIECE_VALUES[abs(p)]
                if p_val >= 320 and self.board.is_square_attacked(sq, enemy):
                    defended = self.board.is_square_attacked(sq, side)
                    net_loss = p_val if not defended else max(0, p_val - 100)
                    if net_loss > max_hang:
                        max_hang = net_loss
        return max_hang

    def _has_hanging_sacrifice(self, move):
        """Only flags true NEW sacrifices created by 'move', accounting for en passant."""
        mover_side = self.board.turn
        captured_val = PIECE_VALUES[abs(self.board.board[move[1]])]
        if captured_val == 0 and abs(self.board.board[move[0]]) == PAWN and move[1] == self.board.ep_square:
            captured_val = PIECE_VALUES[PAWN]

        pre_hang = self._max_hanging_value(mover_side)

        self.board.make_move(move)
        try:
            post_hang = self._max_hanging_value(mover_side)
        finally:
            self.board.unmake_move(move)

        new_sacrifice_value = (post_hang - pre_hang) - captured_val
        return new_sacrifice_value >= 200

    def classify_move(self, played_move, eval_depth=5, stop_event=None):
        """
        Grades any move from '??' (Blunder) to '!!' (Brilliant).
        Returns: (symbol, label, cp_loss, best_move, played_eval_white_cp)
        """
        legal_moves = self.board.generate_legal_moves()
        if not legal_moves:
            return "", "None", 0, None, 0

        self.nodes = 0
        self.start_time = time.time()
        self.time_limit = 3.0
        self.stop_event = stop_event
        self.killer_moves = [[None, None] for _ in range(64)]

        scored = []
        for m in legal_moves:
            if stop_event is not None and stop_event.is_set():
                return "", "Aborted", 0, played_move, self.board.evaluate_cp()

            self.board.make_move(m)
            try:
                opp_moves = self.board.generate_legal_moves()
                if not opp_moves:
                    s = (MATE_SCORE - 1) if self.board.is_in_check(self.board.turn) else 0
                else:
                    s = -self.negamax(eval_depth - 1, -INF, INF, 1, allow_null=True)
            except SearchTimeout:
                if stop_event is not None and stop_event.is_set():
                    return "", "Aborted", 0, played_move, self.board.evaluate_cp()
                s = self.board.evaluate_cp() * (-self.board.turn)
            finally:
                self.board.unmake_move(m)
            scored.append((s, m))

        scored.sort(key=lambda x: x[0], reverse=True)
        best_score, best_move = scored[0]
        second_score = scored[1][0] if len(scored) > 1 else -INF

        played_score = best_score
        for s, m in scored:
            if m == played_move:
                played_score = s
                break

        played_eval_white = played_score * self.board.turn

        if played_score >= MATE_THRESHOLD:
            if len(scored) > 1 and second_score < MATE_THRESHOLD - 500:
                if self._has_hanging_sacrifice(played_move):
                    return "!!", "Brilliant", 0, best_move, played_eval_white
                return "!", "Great Move", 0, best_move, played_eval_white
            return "!", "Forced Mate", 0, best_move, played_eval_white

        if best_score >= MATE_THRESHOLD and played_score < MATE_THRESHOLD:
            return "??", "Missed Mate (Blunder)", 999, best_move, played_eval_white

        if played_score <= -MATE_THRESHOLD and best_score > -MATE_THRESHOLD:
            return "??", "Blunder (Walked into Mate)", 999, best_move, played_eval_white

        eff_best = max(-2000, min(2000, best_score))
        eff_played = max(-2000, min(2000, played_score))
        cp_loss = max(0, eff_best - eff_played)

        is_capture = (self.board.board[played_move[1]] != EMPTY) or (
            abs(self.board.board[played_move[0]]) == PAWN and played_move[1] == self.board.ep_square
        )
        is_promo = played_move[2] is not None

        if cp_loss >= 250:
            return "??", "Blunder", cp_loss, best_move, played_eval_white
        elif cp_loss >= 100:
            return "?", "Mistake", cp_loss, best_move, played_eval_white
        elif cp_loss >= 50:
            return "?!", "Inaccuracy", cp_loss, best_move, played_eval_white

        if cp_loss <= 10 and self._has_hanging_sacrifice(played_move) and played_score > -150:
            return "!!", "Brilliant", cp_loss, best_move, played_eval_white

        if cp_loss <= 15 and len(scored) > 1 and (best_score - second_score) >= 120:
            return "!", "Great Move", cp_loss, best_move, played_eval_white

        if 15 <= cp_loss < 50 and (is_capture or is_promo):
            return "!?", "Interesting", cp_loss, best_move, played_eval_white

        if cp_loss <= 10:
            return "✓", "Best", cp_loss, best_move, played_eval_white

        return "✓", "Good", cp_loss, best_move, played_eval_white
