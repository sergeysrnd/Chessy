import unittest

from chess_engine.engine import Color, Move
from chess_engine.engine.constants import MoveFlag, PieceType
from chess_engine.game import EnginePlayer, GameController, HumanPlayer, SearchSettings


class GameControllerTest(unittest.TestCase):
    def test_human_move_is_resolved_against_legal_moves(self) -> None:
        game = GameController(black=HumanPlayer(Color.BLACK))

        move = game.play_uci("e2e4")

        self.assertEqual(move.to_uci(), "e2e4")
        self.assertEqual(game.board.side_to_move, Color.BLACK)

    def test_illegal_move_is_rejected_before_board_mutation(self) -> None:
        game = GameController(black=HumanPlayer(Color.BLACK))
        before = game.board.get_fen()

        with self.assertRaises(ValueError):
            game.play_uci("e2e5")

        self.assertEqual(game.board.get_fen(), before)

    def test_engine_player_returns_legal_move(self) -> None:
        game = GameController(
            white=EnginePlayer(Color.WHITE, SearchSettings(depth=1)),
            black=HumanPlayer(Color.BLACK),
        )

        move = game.play_engine_turn()

        self.assertIsNotNone(move)
        self.assertIn(move.to_uci(), [played.to_uci() for played in game.moves])

    def test_knight_promotion_uses_uci_n_suffix(self) -> None:
        move = Move(48, 56, MoveFlag.PROMOTION, PieceType.KNIGHT)

        self.assertEqual(move.to_uci(), "a7a8n")


if __name__ == "__main__":
    unittest.main()
