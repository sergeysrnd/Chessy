import unittest

from chess_engine.engine import Color, START_FEN
from chess_engine.ui.web_app import WebGame


class WebGameTest(unittest.TestCase):
    def test_flip_only_changes_board_orientation(self) -> None:
        game = WebGame(
            human_color=Color.WHITE,
            depth=1,
            fen=START_FEN,
            piece_style="classic",
            board_style="brown",
        )
        game.play_human_turn("e2e4")
        before = game.state()

        game.flip()
        after = game.state()

        self.assertEqual(after["fen"], before["fen"])
        self.assertEqual(after["moves"], before["moves"])
        self.assertEqual(after["humanColor"], before["humanColor"])
        self.assertEqual(after["boardOrientation"], "black")


if __name__ == "__main__":
    unittest.main()

