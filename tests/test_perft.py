import unittest

from chess_engine.engine import Board, START_FEN, MoveGenerator, perft, perft_divide
from chess_engine.engine.board import MoveState
from chess_engine.engine.zobrist import Zobrist


class PerftTest(unittest.TestCase):
    def test_start_position_perft(self) -> None:
        board = Board(START_FEN)

        self.assertEqual(perft(board, 0), 1)
        self.assertEqual(perft(board, 1), 20)
        self.assertEqual(perft(board, 2), 400)
        self.assertEqual(perft(board, 3), 8902)

    def test_position_with_en_passant_discovered_checks(self) -> None:
        board = Board("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1")

        self.assertEqual(perft(board, 1), 14)
        self.assertEqual(perft(board, 2), 191)
        self.assertEqual(perft(board, 3), 2812)

    def test_position_with_castling_and_promotions(self) -> None:
        board = Board("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1")

        self.assertEqual(perft(board, 1), 6)
        self.assertEqual(perft(board, 2), 264)

    def test_position_with_promotions_and_castling_rights(self) -> None:
        board = Board("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8")

        self.assertEqual(perft(board, 1), 44)
        self.assertEqual(perft(board, 2), 1486)

    def test_complex_middlegame_position(self) -> None:
        board = Board("r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10")

        self.assertEqual(perft(board, 1), 46)
        self.assertEqual(perft(board, 2), 2079)

    def test_en_passant_perft(self) -> None:
        board = Board("rnbqkbnr/ppp1pppp/8/3pP3/8/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 3")

        divide = perft_divide(board, 1)

        self.assertIn("e5d6", divide)

    def test_promotion_perft(self) -> None:
        board = Board("4k3/P7/8/8/8/8/7p/4K3 w - - 0 1")

        moves = {move.to_uci() for move in MoveGenerator(board).generate_legal()}

        self.assertIn("a7a8q", moves)
        self.assertIn("a7a8r", moves)
        self.assertIn("a7a8b", moves)
        self.assertIn("a7a8n", moves)

    def test_promotion_capture_is_not_generated_as_normal_capture(self) -> None:
        board = Board("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8")
        moves = {move.to_uci() for move in MoveGenerator(board).generate_legal()}

        self.assertNotIn("d7c8", moves)
        self.assertIn("d7c8q", moves)
        self.assertIn("d7c8r", moves)
        self.assertIn("d7c8b", moves)
        self.assertIn("d7c8n", moves)

    def test_generating_legal_moves_does_not_mutate_history(self) -> None:
        board = Board()
        before_positions = board.position_history.copy()
        before_moves = board.move_history.copy()

        list(MoveGenerator(board).generate_legal())

        self.assertEqual(board.position_history, before_positions)
        self.assertEqual(board.move_history, before_moves)

    def test_make_unmake_round_trips_full_state(self) -> None:
        board = Board()
        moves = ["e2e4", "e7e5", "g1f3", "b8c6"]
        snapshots = []

        for uci in moves:
            snapshots.append(_snapshot(board))
            move = next(move for move in MoveGenerator(board).generate_legal() if move.to_uci() == uci)
            self.assertTrue(board.make_move(move))

        for uci in reversed(moves):
            last_move = board.move_history[-1]
            self.assertEqual(last_move.to_uci(), uci)
            board.unmake_move(last_move)
            self.assertEqual(_snapshot(board), snapshots.pop())

    def test_make_unmake_round_trips_special_moves(self) -> None:
        positions = [
            ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1"),
            ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6"),
            ("4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8q"),
        ]

        for fen, uci in positions:
            with self.subTest(uci=uci):
                board = Board(fen)
                before = _snapshot(board)
                move = next(move for move in MoveGenerator(board).generate_legal() if move.to_uci() == uci)

                self.assertTrue(board.make_move(move))
                board.unmake_move(move)

                self.assertEqual(_snapshot(board), before)

    def test_unmake_stack_uses_compact_move_state(self) -> None:
        board = Board()
        move = next(move for move in MoveGenerator(board).generate_legal() if move.to_uci() == "e2e4")

        self.assertTrue(board.make_move(move))

        state = board._state_stack[-1]
        self.assertIsInstance(state, MoveState)
        self.assertLessEqual(len(state.changed_squares), 3)
        self.assertFalse(hasattr(state, "pieces"))
        self.assertFalse(hasattr(state, "white_pieces"))
        self.assertFalse(hasattr(state, "black_pieces"))

    def test_zobrist_matches_position_after_special_moves(self) -> None:
        positions = [
            Board(),
            Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"),
            Board("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1"),
            Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1"),
        ]

        for board in positions:
            for move in list(MoveGenerator(board).generate_legal()):
                with self.subTest(fen=board.get_fen(), move=move.to_uci()):
                    self.assertTrue(board.make_move(move))
                    self.assertEqual(board.zobrist_key, Zobrist.compute_hash(board))
                    board.unmake_move(move)

    def test_castling_updates_fen_state(self) -> None:
        board = Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
        move = next(move for move in MoveGenerator(board).generate_legal() if move.to_uci() == "e1g1")

        self.assertTrue(board.make_move(move))

        self.assertEqual(board.get_fen(), "r3k2r/8/8/8/8/8/8/R4RK1 b kq - 1 1")


def _snapshot(board: Board) -> tuple:
    return (
        board.get_fen(),
        tuple(board.pieces),
        tuple(board.white_pieces),
        tuple(board.black_pieces),
        board.side_to_move,
        board.castling_rights,
        board.en_passant_square,
        board.halfmove_clock,
        board.fullmove_number,
        board.zobrist_key,
        tuple(board.position_history),
        tuple(move.to_uci() for move in board.move_history),
    )


if __name__ == "__main__":
    unittest.main()
