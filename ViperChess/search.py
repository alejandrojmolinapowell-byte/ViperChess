import random
import time
from board import (
    EMPTY, PAWN, MATE_SCORE, MATE_THRESHOLD, INF,
    PIECE_VALUES, PROTECTION_PRIORITY
)

TT_EXACT = 0
TT_ALPHA = 1
TT_BETA  = 2

DELTA_MARGIN = 200

class SearchTimeout(Exception):
    pass

class BaseSearchEngine:
    def __init__(self, board):
        self.board = board
        self.tt = {}
        self.nodes = 0
        self.killer_moves = [[None, None] for _ in range(64)]
        self.history_table = [[0] * 120 for _ in range(120)]
        self.start_time = 0.0
        self.time_limit = 15.0
        self.stop_event = None

    def _check_time(self):
        if (self.nodes & 2047) == 0:
            if self.stop_event is not None and self.stop_event.is_set():
                raise SearchTimeout()
            if time.time() - self.start_time >= self.time_limit:
                raise SearchTimeout()

    def _worst_elo_to_params(self, target_elo):
        if target_elo <= 0:
            return 11, 0
        depth = max(1, 5 - (target_elo // 20))
        jitter_cp = target_elo * 15
        return depth, jitter_cp

    def _elo_to_params(self, target_elo):
        if target_elo is None or target_elo >= 2400:
            return 11, 0, 0.0
        elif target_elo >= 2000:
            return 7, 15, 0.02
        elif target_elo >= 1600:
            return 5, 45, 0.06
        elif target_elo >= 1200:
            return 3, 110, 0.14
        elif target_elo >= 800:
            return 2, 220, 0.25
        elif target_elo >= 400:
            return 1, 400, 0.45
        else:
            return 1, 800, 0.75

    def score_move(self, move, tt_move, ply):
        if move == tt_move:
            return 1000000
        start, end, promo = move
        victim = abs(self.board.board[end])
        attacker = abs(self.board.board[start])

        if victim != EMPTY:
            victim_prio = PROTECTION_PRIORITY[victim]
            attacker_prio = PROTECTION_PRIORITY[attacker]
            return 100000 + (victim_prio * 100 - attacker_prio)
        if attacker == PAWN and end == self.board.ep_square:
            return 100000 + (PROTECTION_PRIORITY[PAWN] * 100 - PROTECTION_PRIORITY[PAWN])
        if promo:
            return 90000 + PROTECTION_PRIORITY[promo] * 10
        if ply < 64:
            if move == self.killer_moves[ply][0]:
                return 80000
            if move == self.killer_moves[ply][1]:
                return 70000
        # History heuristic bonus for quiet moves that caused prior cutoffs
        return min(65000, self.history_table[start][end])

    def get_pv_line(self, max_len=12):
        pv = []
        seen_hashes = set()

        for _ in range(max_len):
            z_key = self.board.zobrist_key
            if z_key in seen_hashes:
                break
            seen_hashes.add(z_key)

            entry = self.tt.get(z_key)
            if not entry or not entry[3]:
                break

            move = entry[3]
            if move not in self.board.generate_legal_moves():
                break

            pv.append(move)
            self.board.make_move(move)

        for move in reversed(pv):
            self.board.unmake_move(move)

        return pv

    def quiescence(self, alpha, beta, ply=0):
        self.nodes += 1
        self._check_time()

        side = self.board.turn
        in_check = self.board.is_in_check(side)

        if in_check:
            moves = self.board.generate_pseudo_legal_moves(captures_only=False)
            moves.sort(key=lambda m: self.score_move(m, None, min(ply, 63)), reverse=True)
            legal_evasions = 0

            for move in moves:
                self.board.make_move(move)
                if self.board.is_in_check(side):
                    self.board.unmake_move(move)
                    continue

                legal_evasions += 1
                try:
                    score = -self.quiescence(-beta, -alpha, ply + 1)
                finally:
                    self.board.unmake_move(move)

                if score >= beta:
                    return beta
                if score > alpha:
                    alpha = score

            if legal_evasions == 0:
                return -MATE_SCORE + ply
            return alpha

        stand_pat = self.board.evaluate_cp() * side
        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat

        # Disable delta pruning in late endgames (when total phase <= 4) so pawn promos aren't skipped
        total_phase = self.board.phase_by_side[1] + self.board.phase_by_side[-1]
        can_delta_prune = (total_phase > 4)

        captures = self.board.generate_pseudo_legal_moves(captures_only=True)
        captures.sort(key=lambda m: self.score_move(m, None, min(ply, 63)), reverse=True)

        for move in captures:
            start, end, promo = move
            if can_delta_prune and promo is None:
                victim_type = abs(self.board.board[end])
                gain = PIECE_VALUES[victim_type] if victim_type != EMPTY else PIECE_VALUES[PAWN]
                if stand_pat + gain + DELTA_MARGIN < alpha:
                    continue

            self.board.make_move(move)
            if self.board.is_in_check(side):
                self.board.unmake_move(move)
                continue

            try:
                score = -self.quiescence(-beta, -alpha, ply + 1)
            finally:
                self.board.unmake_move(move)

            if score >= beta:
                return beta
            if score > alpha:
                alpha = score

        return alpha

    def negamax(self, depth, alpha, beta, ply, allow_null=True):
        self.nodes += 1
        self._check_time()

        if ply > 0:
            if (self.board.is_fifty_move_draw() or
                    self.board.is_insufficient_material() or
                    self.board.is_repetition(count_needed=2)):
                contempt = getattr(self.board, "contempt_cp", 0)
                return -contempt if (ply % 2 == 1) else contempt

        alpha_orig = alpha
        z_key = self.board.zobrist_key
        tt_move = None
        is_pv_node = (beta - alpha) > 1

        tt_entry = self.tt.get(z_key)
        if tt_entry is not None:
            tt_depth, tt_score, tt_flag, tt_move = tt_entry
            if tt_depth >= depth and not is_pv_node:
                if tt_score > MATE_THRESHOLD:
                    tt_score -= ply
                elif tt_score < -MATE_THRESHOLD:
                    tt_score += ply

                if tt_flag == TT_EXACT:
                    return tt_score
                elif tt_flag == TT_ALPHA and tt_score <= alpha:
                    return alpha
                elif tt_flag == TT_BETA and tt_score >= beta:
                    return beta

        if depth <= 0:
            return self.quiescence(alpha, beta, ply)

        side = self.board.turn
        in_check = self.board.is_in_check(side)

        if (allow_null and not in_check and not is_pv_node and
                depth >= 3 and self.board.has_non_pawn_material(side)):
            R = 3 if depth >= 6 else 2
            self.board.make_null_move()
            try:
                null_score = -self.negamax(depth - 1 - R, -beta, -beta + 1, ply + 1, allow_null=False)
            finally:
                self.board.unmake_null_move()

            if null_score >= beta:
                return beta if null_score >= MATE_THRESHOLD else null_score

        moves = self.board.generate_pseudo_legal_moves()
        moves.sort(key=lambda m: self.score_move(m, tt_move, ply), reverse=True)

        legal_count = 0
        best_score = -INF
        best_move = None

        for move in moves:
            is_capture = (self.board.board[move[1]] != EMPTY) or (abs(self.board.board[move[0]]) == PAWN and move[1] == self.board.ep_square)
            is_promo = move[2] is not None

            self.board.make_move(move)
            if self.board.is_in_check(side):
                self.board.unmake_move(move)
                continue

            legal_count += 1
            gives_check = self.board.is_in_check(-side)

            try:
                if legal_count == 1:
                    score = -self.negamax(depth - 1, -beta, -alpha, ply + 1, allow_null=True)
                else:
                    reduction = 0
                    if (depth >= 3 and legal_count >= 4 and
                            not in_check and not gives_check and
                            not is_capture and not is_promo):
                        reduction = 2 if (depth >= 6 and legal_count >= 8) else 1

                    score = -self.negamax(depth - 1 - reduction, -alpha - 1, -alpha, ply + 1, allow_null=True)

                    if reduction > 0 and score > alpha:
                        score = -self.negamax(depth - 1, -alpha - 1, -alpha, ply + 1, allow_null=True)

                    if alpha < score < beta:
                        score = -self.negamax(depth - 1, -beta, -alpha, ply + 1, allow_null=True)
            finally:
                self.board.unmake_move(move)

            if score > best_score:
                best_score = score
                best_move = move
                if score > alpha:
                    alpha = score
                    if alpha >= beta:
                        if not is_capture and not is_promo:
                            if ply < 64 and move != self.killer_moves[ply][0]:
                                self.killer_moves[ply][1] = self.killer_moves[ply][0]
                                self.killer_moves[ply][0] = move
                            s_sq, e_sq, _ = move
                            self.history_table[s_sq][e_sq] = min(65000, self.history_table[s_sq][e_sq] + depth * depth)
                        break

        if legal_count == 0:
            if in_check:
                return -MATE_SCORE + ply
            return 0

        store_score = best_score
        if store_score > MATE_THRESHOLD:
            store_score += ply
        elif store_score < -MATE_THRESHOLD:
            store_score -= ply

        if best_score <= alpha_orig:
            flag = TT_ALPHA
        elif best_score >= beta:
            flag = TT_BETA
        else:
            flag = TT_EXACT

        if len(self.tt) > 500000:
            self.tt.clear()
        self.tt[z_key] = (depth, store_score, flag, best_move)

        return best_score

    def search(self, max_depth=11, time_limit=15.0, uci_mode=False, target_elo=None, stop_event=None):
        self.nodes = 0
        self.start_time = time.time()
        self.time_limit = time_limit
        self.stop_event = stop_event
        self.killer_moves = [[None, None] for _ in range(64)]

        # Age history scores between searches so recent tactical patterns stay prioritized
        for r in range(120):
            row = self.history_table[r]
            for c in range(120):
                row[c] >>= 1

        legal_moves = self.board.generate_legal_moves()
        if not legal_moves:
            return None, 0

        is_worst_mode = (target_elo is not None and 0 <= target_elo <= 99)

        if is_worst_mode:
            max_depth, noise_cp = self._worst_elo_to_params(target_elo)
            blunder_rate = 0.0
        else:
            eff_depth, noise_cp, blunder_rate = self._elo_to_params(target_elo)
            if target_elo is not None:
                max_depth = eff_depth

        best_move = legal_moves[0]
        best_score = 0
        true_best_score = 0

        for current_depth in range(1, max_depth + 1):
            try:
                if is_worst_mode:
                    move_results = []
                    for move in legal_moves:
                        self.board.make_move(move)
                        try:
                            opp_moves = self.board.generate_legal_moves()
                            if not opp_moves:
                                raw_score = (MATE_SCORE - 1) if self.board.is_in_check(self.board.turn) else 0
                                full_pv = [move]
                            else:
                                raw_score = -self.negamax(current_depth - 1, -INF, INF, 1, allow_null=True)
                                opp_pv = self.get_pv_line(max_len=current_depth)
                                full_pv = [move] + opp_pv
                        finally:
                            self.board.unmake_move(move)

                        jitter = random.gauss(0, noise_cp) if noise_cp > 0 else 0
                        noisy_score = raw_score + jitter
                        move_results.append(((noisy_score, len(full_pv)), raw_score, full_pv, move))

                    true_best_score = max(item[1] for item in move_results)
                    move_results.sort(key=lambda x: x[0])
                    worst_key = move_results[0][0]
                    tied_worst = [item for item in move_results if item[0] == worst_key]
                    _, best_score, pv_moves, best_move = random.choice(tied_worst)

                elif noise_cp == 0:
                    score = self.negamax(current_depth, -INF, INF, 0, allow_null=True)
                    entry = self.tt.get(self.board.zobrist_key)
                    if entry and entry[3]:
                        best_move = entry[3]
                        best_score = score
                        true_best_score = score
                    pv_moves = self.get_pv_line(max_len=current_depth)

                else:
                    scored_moves = []
                    for move in legal_moves:
                        self.board.make_move(move)
                        try:
                            opp_moves = self.board.generate_legal_moves()
                            if not opp_moves:
                                raw_score = (MATE_SCORE - 1) if self.board.is_in_check(self.board.turn) else 0
                            else:
                                raw_score = -self.negamax(current_depth - 1, -INF, INF, 1, allow_null=True)
                        finally:
                            self.board.unmake_move(move)

                        if raw_score >= MATE_SCORE - 1 and target_elo >= 600:
                            noisy_score = raw_score
                        else:
                            jitter = random.gauss(0, noise_cp)
                            if random.random() < blunder_rate:
                                jitter -= abs(random.gauss(noise_cp * 1.5, noise_cp))
                            noisy_score = raw_score + jitter

                        scored_moves.append((noisy_score, raw_score, move))

                    scored_moves.sort(key=lambda x: x[0], reverse=True)
                    _, best_score, best_move = scored_moves[0]
                    true_best_score = max(x[1] for x in scored_moves)
                    pv_moves = [best_move]

                elapsed = max(0.001, time.time() - self.start_time)
                nps = int(self.nodes / elapsed)
                pv_str = " ".join(self.board.move_to_uci(m) for m in pv_moves) if pv_moves else self.board.move_to_uci(best_move)

                if uci_mode:
                    report_score = best_score if is_worst_mode else true_best_score
                    if abs(report_score) >= MATE_THRESHOLD:
                        plies = MATE_SCORE - abs(report_score)
                        mate_moves = (plies + 1) // 2
                        mate_val = mate_moves if report_score > 0 else -mate_moves
                        score_str = f"mate {mate_val}"
                    else:
                        score_str = f"cp {report_score}"
                    print(f"info depth {current_depth} score {score_str} nodes {self.nodes} nps {nps} time {int(elapsed * 1000)} pv {pv_str}", flush=True)
                else:
                    white_eval = true_best_score * self.board.turn
                    eval_str = self._format_score(white_eval)
                    elo_tag = f"WorstFish {target_elo}" if is_worst_mode else (f"Elo {target_elo}" if target_elo else "MAX")
                    print(f"[{elo_tag}] Depth {current_depth:>2}/{max_depth} | True Eval: {eval_str:>6} | Nodes: {self.nodes:>6} | Time: {elapsed:.2f}s | PV: {pv_str}")

                if abs(best_score) >= MATE_THRESHOLD:
                    break

            except SearchTimeout:
                if not uci_mode:
                    print(f"Time limit ({time_limit:.1f}s) reached — using Depth {current_depth - 1} result.")
                break

        return best_move, true_best_score * self.board.turn

    def _format_score(self, white_score_cp):
        if abs(white_score_cp) >= MATE_THRESHOLD:
            plies = MATE_SCORE - abs(white_score_cp)
            moves = (plies + 1) // 2
            return f"M{moves}" if white_score_cp > 0 else f"-M{moves}"
        return f"{white_score_cp / 100.0:+.2f}"
