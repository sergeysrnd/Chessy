import unittest

from chess_engine.engine import Board, Move, MoveGenerator, START_FEN


class EngineSmokeTest(unittest.TestCase):
    def test_start_position_round_trips_to_fen(self) -> None:
        self.assertEqual(Board().get_fen(), START_FEN)

    def test_start_position_has_20_legal_moves(self) -> None:
        board = Board()
        moves = {move.to_uci() for move in MoveGenerator(board).generate_legal()}

        self.assertEqual(len(moves), 20)
        self.assertIn("e2e4", moves)
        self.assertIn("g1f3", moves)

    def test_make_simple_move_updates_fen(self) -> None:
        board = Board()

        self.assertTrue(board.make_move(Move.from_uci("e2e4")))
        self.assertEqual(
            board.get_fen(),
            "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
        )

    def test_checking_move_is_legal(self) -> None:
        board = Board("4k3/8/8/8/8/8/4R3/K7 w - - 0 1")
        moves = {move.to_uci() for move in MoveGenerator(board).generate_legal()}

        self.assertIn("e2e7", moves)

    def test_move_exposing_own_king_is_illegal(self) -> None:
        board = Board("4r3/8/8/8/8/8/4R3/4K3 w - - 0 1")
        moves = {move.to_uci() for move in MoveGenerator(board).generate_legal()}

        self.assertNotIn("e2a2", moves)


if __name__ == "__main__":
    unittest.main()
