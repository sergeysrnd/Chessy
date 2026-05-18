"""Минимальный CLI для игры человека против встроенного движка."""

from __future__ import annotations

import argparse

from .engine import Color, START_FEN
from .game import EnginePlayer, GameController, GameStatus, HumanPlayer, SearchSettings


def _color_name(color: Color) -> str:
    return "white" if color == Color.WHITE else "black"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Play Chessy against the local engine.")
    parser.add_argument("--fen", default=None, help="Start from a custom FEN.")
    parser.add_argument("--human", choices=["white", "black"], default="white")
    parser.add_argument("--depth", type=int, default=3, help="Engine fixed search depth.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    human_color = Color.WHITE if args.human == "white" else Color.BLACK
    engine_color = Color.BLACK if human_color == Color.WHITE else Color.WHITE

    settings = SearchSettings(depth=args.depth)
    players = {
        human_color: HumanPlayer(human_color),
        engine_color: EnginePlayer(engine_color, settings),
    }
    game = GameController(
        fen=args.fen or START_FEN,
        white=players[Color.WHITE],
        black=players[Color.BLACK],
    )

    print(game.board)
    while game.result().status == GameStatus.ACTIVE:
        if game.side_to_move == human_color:
            raw = input(f"{_color_name(human_color)} move> ").strip()
            if raw in {"quit", "exit"}:
                return 0
            if raw == "fen":
                print(game.board.get_fen())
                continue
            try:
                move = game.play_uci(raw)
            except ValueError as exc:
                print(exc)
                print("Legal moves:", " ".join(game.legal_uci_moves()))
                continue
            print(f"you played {move.to_uci()}")
        else:
            move = game.play_engine_turn()
            if move is None:
                break
            print(f"engine played {move.to_uci()}")

        print(game.board)

    result = game.result()
    if result.status == GameStatus.CHECKMATE and result.winner is not None:
        print(f"checkmate: {_color_name(result.winner)} wins")
    elif result.status == GameStatus.DRAW:
        print("draw")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
