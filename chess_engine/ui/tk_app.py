"""Tkinter desktop UI for playing against the built-in engine."""

from __future__ import annotations

import argparse
import queue
import shutil
import subprocess
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from ..engine import Color, Move, MoveFlag, Piece, START_FEN, get_piece_color
from ..game import EnginePlayer, GameController, GameStatus, HumanPlayer, SearchSettings
from .web_app import available_board_styles, available_piece_styles


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PIECE_NAMES = {
    Piece.WHITE_PAWN: "wp",
    Piece.WHITE_KNIGHT: "wn",
    Piece.WHITE_BISHOP: "wb",
    Piece.WHITE_ROOK: "wr",
    Piece.WHITE_QUEEN: "wq",
    Piece.WHITE_KING: "wk",
    Piece.BLACK_PAWN: "bp",
    Piece.BLACK_KNIGHT: "bn",
    Piece.BLACK_BISHOP: "bb",
    Piece.BLACK_ROOK: "br",
    Piece.BLACK_QUEEN: "bq",
    Piece.BLACK_KING: "bk",
}
PROMOTION_SUFFIXES = {
    "Queen": "q",
    "Rook": "r",
    "Bishop": "b",
    "Knight": "n",
}
SOUND_FILES = {
    "move": PROJECT_ROOT / "res" / "sounds" / "move.wav",
    "capture": PROJECT_ROOT / "res" / "sounds" / "capture.wav",
    "check": PROJECT_ROOT / "res" / "sounds" / "check.wav",
    "game_over": PROJECT_ROOT / "res" / "sounds" / "game_over.wav",
    "illegal": PROJECT_ROOT / "res" / "sounds" / "illegal.wav",
}


class ChessTkApp(tk.Tk):
    """Small playable desktop chess UI."""

    def __init__(
        self,
        human_color: Color = Color.WHITE,
        depth: int = 3,
        fen: str = START_FEN,
        piece_style: str = "classic",
        board_style: str = "brown",
    ):
        super().__init__()
        self.title("Chessy")
        self.resizable(False, False)

        self.human_color = human_color
        self.board_orientation = human_color
        self.depth = depth
        self.fen = fen
        self.square_size = 75
        self.piece_styles = available_piece_styles()
        self.board_styles = available_board_styles()
        self.piece_style = piece_style if piece_style in self.piece_styles else self._default_piece_style()
        self.board_style = board_style if board_style in self.board_styles else self._default_board_style()
        self.selected_square: int | None = None
        self.legal_targets: dict[int, list[Move]] = {}
        self.last_move: Move | None = None
        self.last_move_opacity = 0.0
        self.last_move_fade_job: str | None = None
        self.thinking = False
        self.sound_enabled = tk.BooleanVar(value=True)
        self.engine_queue: queue.Queue[tuple[str, str | Exception | None, str]] = queue.Queue()
        self.clock_seconds: dict[Color, float] = {Color.WHITE: 600.0, Color.BLACK: 600.0}
        self.clock_side: Color | None = None
        self.last_clock_tick = time.monotonic()

        self.light_square = "#f0d9b5"
        self.dark_square = "#b58863"
        self.selected_color = "#f6f669"
        self.target_color = "#91c788"
        self.last_move_color = "#c7d7f2"

        self.images = self._load_piece_images(self.piece_style)
        self.board_image: tk.PhotoImage | None = self._load_board_image(self.board_style)
        self.game = self._new_controller(fen)

        self._build_layout()
        self._draw_board()
        self._update_move_history()
        self._update_status()
        self._sync_clock_side()
        self.after(250, self._tick_clocks)
        self.after(100, self._maybe_engine_turn)

    def _default_piece_style(self) -> str:
        if "classic" in self.piece_styles:
            return "classic"
        return self.piece_styles[0] if self.piece_styles else ""

    def _default_board_style(self) -> str:
        if "brown" in self.board_styles:
            return "brown"
        return self.board_styles[0] if self.board_styles else ""

    def _new_controller(self, fen: str) -> GameController:
        engine_color = Color.BLACK if self.human_color == Color.WHITE else Color.WHITE
        settings = SearchSettings(depth=self.depth)
        players = {
            self.human_color: HumanPlayer(self.human_color),
            engine_color: EnginePlayer(engine_color, settings),
        }
        return GameController(fen=fen, white=players[Color.WHITE], black=players[Color.BLACK])

    def _build_layout(self) -> None:
        outer = ttk.Frame(self, padding=10)
        outer.grid(row=0, column=0)
        outer.columnconfigure(0, weight=0)
        outer.columnconfigure(1, weight=1)
        outer.rowconfigure(0, weight=1)

        board_column = ttk.Frame(outer)
        board_column.grid(row=0, column=0, sticky="nsew")

        self.top_player_var = tk.StringVar(value="Engine")
        self.bottom_player_var = tk.StringVar(value="You")
        self.top_clock_var = tk.StringVar(value="10:00")
        self.bottom_clock_var = tk.StringVar(value="10:00")

        top_bar = ttk.Frame(board_column, padding=(0, 0, 0, 6))
        top_bar.grid(row=0, column=0, sticky="we")
        top_bar.columnconfigure(0, weight=1)
        ttk.Label(top_bar, textvariable=self.top_player_var, font=("TkDefaultFont", 10, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(top_bar, textvariable=self.top_clock_var, font=("TkFixedFont", 12, "bold")).grid(
            row=0, column=1, sticky="e"
        )

        self.canvas = tk.Canvas(
            board_column,
            width=self.square_size * 8,
            height=self.square_size * 8,
            highlightthickness=1,
            highlightbackground="#2f2f2f",
        )
        self.canvas.grid(row=1, column=0)
        self.canvas.bind("<Button-1>", self._on_board_click)

        bottom_bar = ttk.Frame(board_column, padding=(0, 6, 0, 0))
        bottom_bar.grid(row=2, column=0, sticky="we")
        bottom_bar.columnconfigure(0, weight=1)
        ttk.Label(bottom_bar, textvariable=self.bottom_player_var, font=("TkDefaultFont", 10, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(bottom_bar, textvariable=self.bottom_clock_var, font=("TkFixedFont", 12, "bold")).grid(
            row=0, column=1, sticky="e"
        )

        side = ttk.Frame(outer, padding=(12, 0, 0, 0), width=300)
        side.grid(row=0, column=1, sticky="nsew")
        side.grid_propagate(False)
        side.columnconfigure(0, weight=1)
        side.rowconfigure(5, weight=1)

        ttk.Label(side, text="Chessy", font=("TkDefaultFont", 16, "bold")).grid(row=0, column=0, sticky="w")

        self.status_var = tk.StringVar()
        ttk.Label(side, textvariable=self.status_var, wraplength=280).grid(
            row=1, column=0, sticky="we", pady=(4, 10)
        )

        buttons = ttk.Frame(side)
        buttons.grid(row=2, column=0, sticky="we")
        for col in range(4):
            buttons.columnconfigure(col, weight=1)
        ttk.Button(buttons, text="New", command=self._new_game).grid(row=0, column=0, sticky="we")
        ttk.Button(buttons, text="Flip", command=self._flip_board).grid(row=0, column=1, sticky="we")
        ttk.Button(buttons, text="FEN", command=self._show_fen).grid(row=0, column=2, sticky="we")
        ttk.Button(buttons, text="Quit", command=self.destroy).grid(row=0, column=3, sticky="we")

        themes = ttk.Frame(side)
        themes.grid(row=3, column=0, sticky="we", pady=(10, 0))
        themes.columnconfigure(1, weight=1)

        ttk.Label(themes, text="Board").grid(row=0, column=0, sticky="w")
        self.board_var = tk.StringVar(value=self.board_style)
        board_select = ttk.Combobox(
            themes,
            textvariable=self.board_var,
            values=self.board_styles,
            state="readonly",
            width=22,
        )
        board_select.grid(row=0, column=1, sticky="we", padx=(8, 0))
        board_select.bind("<<ComboboxSelected>>", self._on_board_style_changed)

        ttk.Label(themes, text="Pieces").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.piece_var = tk.StringVar(value=self.piece_style)
        piece_select = ttk.Combobox(
            themes,
            textvariable=self.piece_var,
            values=self.piece_styles,
            state="readonly",
            width=22,
        )
        piece_select.grid(row=1, column=1, sticky="we", padx=(8, 0), pady=(6, 0))
        piece_select.bind("<<ComboboxSelected>>", self._on_piece_style_changed)

        ttk.Checkbutton(side, text="Sound", variable=self.sound_enabled).grid(
            row=4, column=0, sticky="w", pady=(8, 8)
        )

        history_frame = ttk.LabelFrame(side, text="Move history", padding=6)
        history_frame.grid(row=5, column=0, sticky="nsew")
        history_frame.columnconfigure(0, weight=1)
        history_frame.rowconfigure(0, weight=1)
        self.move_history = tk.Listbox(history_frame, height=20, activestyle="none")
        self.move_history.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(history_frame, orient="vertical", command=self.move_history.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.move_history.configure(yscrollcommand=scrollbar.set)

    def _load_piece_images(self, style: str) -> dict[Piece, tk.PhotoImage]:
        style_dir = PROJECT_ROOT / "res" / "pieces" / style
        images: dict[Piece, tk.PhotoImage] = {}
        for piece, name in PIECE_NAMES.items():
            path = style_dir / f"{name}.png"
            image = tk.PhotoImage(file=str(path))
            if image.width() >= self.square_size * 2 and image.height() >= self.square_size * 2:
                image = image.subsample(2, 2)
            images[piece] = image
        return images

    def _load_board_image(self, style: str) -> tk.PhotoImage | None:
        path = PROJECT_ROOT / "res" / "boards" / f"{style}.png"
        if not path.is_file():
            return None
        image = tk.PhotoImage(file=str(path))
        target = self.square_size * 8
        if image.width() == target and image.height() == target:
            return image
        if image.width() % target == 0 and image.height() % target == 0:
            factor = image.width() // target
            if factor > 1 and image.height() // target == factor:
                return image.subsample(factor, factor)
        return None

    def _display_to_square(self, col: int, row: int) -> int:
        if self.board_orientation == Color.WHITE:
            file = col
            rank = 7 - row
        else:
            file = 7 - col
            rank = row
        return rank * 8 + file

    def _square_to_display(self, square: int) -> tuple[int, int]:
        file = square % 8
        rank = square // 8
        if self.board_orientation == Color.WHITE:
            return file, 7 - rank
        return 7 - file, rank

    def _draw_board(self) -> None:
        self.canvas.delete("all")
        if self.board_image is not None:
            self.canvas.create_image(0, 0, image=self.board_image, anchor="nw")

        last_squares = set()
        if self.last_move is not None:
            last_squares = {self.last_move.from_sq, self.last_move.to_sq}

        for row in range(8):
            for col in range(8):
                square = self._display_to_square(col, row)
                x1 = col * self.square_size
                y1 = row * self.square_size
                x2 = x1 + self.square_size
                y2 = y1 + self.square_size
                color = self.light_square if (col + row) % 2 == 0 else self.dark_square
                if square in last_squares and self.last_move_opacity > 0:
                    color = self._blend_hex(color, self.last_move_color, self.last_move_opacity)
                if square == self.selected_square:
                    color = self.selected_color
                elif square in self.legal_targets:
                    color = self.target_color
                if self.board_image is None or color in {
                    self.selected_color,
                    self.target_color,
                } or (square in last_squares and self.last_move_opacity > 0):
                    self.canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline=color)

                piece = self.game.board.pieces[square]
                if piece != Piece.NONE:
                    self.canvas.create_image(
                        x1 + self.square_size // 2,
                        y1 + self.square_size // 2,
                        image=self.images[piece],
                    )

        self._draw_coordinates()

    def _draw_coordinates(self) -> None:
        for idx in range(8):
            file_label = chr(ord("a") + (idx if self.board_orientation == Color.WHITE else 7 - idx))
            rank_label = str(8 - idx if self.board_orientation == Color.WHITE else idx + 1)
            self.canvas.create_text(
                idx * self.square_size + self.square_size - 8,
                self.square_size * 8 - 8,
                text=file_label,
                fill="#202020",
                font=("Arial", 9, "bold"),
            )
            self.canvas.create_text(
                8,
                idx * self.square_size + 8,
                text=rank_label,
                fill="#202020",
                font=("Arial", 9, "bold"),
            )

    def _on_board_click(self, event: tk.Event) -> None:
        if self.thinking or self.game.result().status != GameStatus.ACTIVE:
            return
        if self.game.side_to_move != self.human_color:
            return

        col = int(event.x // self.square_size)
        row = int(event.y // self.square_size)
        if not (0 <= col < 8 and 0 <= row < 8):
            return

        square = self._display_to_square(col, row)
        if self.selected_square is None:
            self._select_square(square)
            return

        if square in self.legal_targets:
            self._play_human_move(square)
            return

        self._select_square(square)

    def _select_square(self, square: int) -> None:
        piece = self.game.board.pieces[square]
        if piece == Piece.NONE or get_piece_color(piece) != self.human_color:
            self.selected_square = None
            self.legal_targets = {}
            self._draw_board()
            return

        moves = [move for move in self.game.legal_moves() if move.from_sq == square]
        self.selected_square = square
        self.legal_targets = {}
        for move in moves:
            self.legal_targets.setdefault(move.to_sq, []).append(move)
        self._draw_board()

    def _play_human_move(self, to_square: int) -> None:
        moves = self.legal_targets[to_square]
        move = self._choose_promotion(moves)
        if move is None:
            return
        try:
            sound = self._sound_for_move(move)
            self.game.play_uci(move.to_uci())
        except ValueError as exc:
            self._play_sound("illegal")
            messagebox.showerror("Illegal move", str(exc), parent=self)
            return

        self.last_move = move
        self._start_last_move_fade()
        self._play_sound(sound)
        for event in self._position_sound_events():
            self._play_sound(event)
        self.selected_square = None
        self.legal_targets = {}
        self._draw_board()
        self._update_move_history()
        self._update_status()
        self._sync_clock_side()
        self.after(100, self._maybe_engine_turn)

    def _choose_promotion(self, moves: list[Move]) -> Move | None:
        promotion_moves = [move for move in moves if move.promotion_piece is not None]
        if not promotion_moves:
            return moves[0]
        if len(promotion_moves) == 1:
            return promotion_moves[0]

        choice = tk.StringVar(value="Queen")
        dialog = tk.Toplevel(self)
        dialog.title("Promotion")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()
        ttk.Label(dialog, text="Promote to:").grid(row=0, column=0, columnspan=4, padx=12, pady=(12, 4))
        for idx, label in enumerate(PROMOTION_SUFFIXES):
            ttk.Radiobutton(dialog, text=label, value=label, variable=choice).grid(
                row=1, column=idx, padx=8, pady=4
            )

        selected: list[str | None] = [None]

        def accept() -> None:
            selected[0] = choice.get()
            dialog.destroy()

        ttk.Button(dialog, text="OK", command=accept).grid(row=2, column=0, columnspan=4, sticky="we", padx=12, pady=12)
        dialog.wait_window()

        if selected[0] is None:
            return None
        suffix = PROMOTION_SUFFIXES[selected[0]]
        for move in promotion_moves:
            if move.to_uci().endswith(suffix):
                return move
        return promotion_moves[0]

    def _maybe_engine_turn(self) -> None:
        self._poll_engine_queue()
        if self.thinking or self.game.result().status != GameStatus.ACTIVE:
            return
        if self.game.side_to_move == self.human_color:
            return

        self.thinking = True
        self._update_status("Engine thinking...")
        fen = self.game.board.get_fen()
        side_to_move = self.game.side_to_move
        worker = threading.Thread(target=self._engine_worker, args=(fen, side_to_move), daemon=True)
        worker.start()
        self.after(100, self._poll_engine_queue)

    def _engine_worker(self, fen: str, side_to_move: Color) -> None:
        try:
            analysis_players = {
                Color.WHITE: HumanPlayer(Color.WHITE),
                Color.BLACK: HumanPlayer(Color.BLACK),
            }
            analysis_game = GameController(
                fen=fen,
                white=analysis_players[Color.WHITE],
                black=analysis_players[Color.BLACK],
            )
            engine = EnginePlayer(side_to_move, SearchSettings(depth=self.depth))
            move = engine.choose_move(analysis_game)
            self.engine_queue.put(("ok", move.to_uci() if move is not None else None, fen))
        except Exception as exc:  # pragma: no cover - surfaced in UI
            self.engine_queue.put(("error", exc, fen))

    def _poll_engine_queue(self) -> None:
        try:
            status, payload, fen = self.engine_queue.get_nowait()
        except queue.Empty:
            if self.thinking:
                self.after(100, self._poll_engine_queue)
            return

        self.thinking = False
        if status == "error":
            self._play_sound("illegal")
            messagebox.showerror("Engine error", str(payload), parent=self)
        elif isinstance(payload, str):
            if self.game.board.get_fen() != fen:
                self._draw_board()
                self._update_status()
                return
            move = self.game.resolve_uci(payload)
            if move is None:
                self._play_sound("illegal")
                messagebox.showerror("Engine error", f"Engine returned illegal move: {payload}", parent=self)
                self._draw_board()
                self._update_status()
                return

            sound = self._sound_for_move(move)
            self.game.play_move(move)
            self.last_move = move
            self._start_last_move_fade()
            self._play_sound(sound)
            for event in self._position_sound_events():
                self._play_sound(event)
        self._draw_board()
        self._update_move_history()
        self._update_status()
        self._sync_clock_side()

    def _sound_for_move(self, move: Move) -> str:
        if move.flag == MoveFlag.EN_PASSANT or self.game.board.pieces[move.to_sq] != Piece.NONE:
            return "capture"
        return "move"

    def _position_sound_events(self) -> list[str]:
        result = self.game.result()
        if result.status != GameStatus.ACTIVE:
            return ["game_over"]
        if self.game.board.is_in_check(self.game.side_to_move):
            return ["check"]
        return []

    def _update_move_history(self) -> None:
        self.move_history.delete(0, tk.END)
        moves = [move.to_uci() for move in self.game.moves]
        if not moves:
            self.move_history.insert(tk.END, "No moves yet.")
            return

        for index in range(0, len(moves), 2):
            move_no = index // 2 + 1
            white_move = moves[index]
            black_move = moves[index + 1] if index + 1 < len(moves) else ""
            self.move_history.insert(tk.END, f"{move_no:>2}. {white_move:<6} {black_move}")
        self.move_history.see(tk.END)

    def _format_clock(self, seconds: float) -> str:
        safe_seconds = max(0, int(seconds + 0.999))
        minutes, remainder = divmod(safe_seconds, 60)
        return f"{minutes}:{remainder:02d}"

    def _update_player_bars(self) -> None:
        bottom_color = self.board_orientation
        top_color = Color.BLACK if bottom_color == Color.WHITE else Color.WHITE
        self.top_player_var.set(self._player_label(top_color))
        self.bottom_player_var.set(self._player_label(bottom_color))
        self.top_clock_var.set(self._format_clock(self.clock_seconds[top_color]))
        self.bottom_clock_var.set(self._format_clock(self.clock_seconds[bottom_color]))

    def _player_label(self, color: Color) -> str:
        color_name = "White" if color == Color.WHITE else "Black"
        role = "You" if color == self.human_color else "Engine"
        active = " •" if color == self.clock_side else ""
        return f"{role} ({color_name}){active}"

    def _sync_clock_side(self) -> None:
        result = self.game.result()
        self.clock_side = self.game.side_to_move if result.status == GameStatus.ACTIVE else None
        self.last_clock_tick = time.monotonic()
        self._update_player_bars()

    def _tick_clocks(self) -> None:
        now = time.monotonic()
        if self.clock_side is not None:
            elapsed = now - self.last_clock_tick
            self.clock_seconds[self.clock_side] = max(0.0, self.clock_seconds[self.clock_side] - elapsed)
        self.last_clock_tick = now
        self._update_player_bars()
        self.after(250, self._tick_clocks)

    def _reset_clocks(self) -> None:
        self.clock_seconds = {Color.WHITE: 600.0, Color.BLACK: 600.0}
        self._sync_clock_side()

    def _play_sound(self, name: str) -> None:
        if not self.sound_enabled.get():
            return
        path = SOUND_FILES.get(name)
        if path is None or not path.is_file():
            self.bell()
            return

        player = shutil.which("paplay") or shutil.which("aplay") or shutil.which("afplay")
        if player is None:
            try:
                import winsound

                winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
            except Exception:
                self.bell()
            return

        def run_player() -> None:
            subprocess.run([player, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        threading.Thread(target=run_player, daemon=True).start()

    def _start_last_move_fade(self) -> None:
        if self.last_move_fade_job is not None:
            self.after_cancel(self.last_move_fade_job)
            self.last_move_fade_job = None
        self.last_move_opacity = 0.28
        self._draw_board()
        self.last_move_fade_job = self.after(90, self._fade_last_move)

    def _fade_last_move(self) -> None:
        self.last_move_opacity = max(0.0, self.last_move_opacity - 0.018)
        self._draw_board()
        if self.last_move_opacity > 0:
            self.last_move_fade_job = self.after(90, self._fade_last_move)
        else:
            self.last_move_fade_job = None

    def _blend_hex(self, base: str, overlay: str, opacity: float) -> str:
        base_rgb = self._hex_to_rgb(base)
        overlay_rgb = self._hex_to_rgb(overlay)
        mixed = tuple(
            round(base_channel * (1 - opacity) + overlay_channel * opacity)
            for base_channel, overlay_channel in zip(base_rgb, overlay_rgb)
        )
        return "#{:02x}{:02x}{:02x}".format(*mixed)

    def _hex_to_rgb(self, value: str) -> tuple[int, int, int]:
        normalized = value.lstrip("#")
        return (
            int(normalized[0:2], 16),
            int(normalized[2:4], 16),
            int(normalized[4:6], 16),
        )

    def _update_status(self, override: str | None = None) -> None:
        if override is not None:
            self.status_var.set(override)
            self._update_player_bars()
            return

        result = self.game.result()
        if result.status == GameStatus.CHECKMATE:
            winner = "White" if result.winner == Color.WHITE else "Black"
            self.status_var.set(f"Checkmate. {winner} wins.")
        elif result.status == GameStatus.DRAW:
            self.status_var.set("Draw.")
        else:
            side = "White" if self.game.side_to_move == Color.WHITE else "Black"
            suffix = "your move" if self.game.side_to_move == self.human_color else "engine to move"
            self.status_var.set(f"{side} to move - {suffix}")
        self._update_player_bars()

    def _new_game(self) -> None:
        if self.last_move_fade_job is not None:
            self.after_cancel(self.last_move_fade_job)
            self.last_move_fade_job = None
        self.game = self._new_controller(self.fen)
        self.selected_square = None
        self.legal_targets = {}
        self.last_move = None
        self.last_move_opacity = 0.0
        self.thinking = False
        self._reset_clocks()
        self._draw_board()
        self._update_move_history()
        self._update_status()
        self.after(100, self._maybe_engine_turn)

    def _flip_board(self) -> None:
        self.board_orientation = (
            Color.BLACK if self.board_orientation == Color.WHITE else Color.WHITE
        )
        self.selected_square = None
        self.legal_targets = {}
        self._draw_board()
        self._update_status()

    def _show_fen(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.game.board.get_fen())
        messagebox.showinfo("FEN", self.game.board.get_fen(), parent=self)

    def _on_board_style_changed(self, event: tk.Event) -> None:
        self.board_style = self.board_var.get()
        self.board_image = self._load_board_image(self.board_style)
        self._draw_board()

    def _on_piece_style_changed(self, event: tk.Event) -> None:
        self.piece_style = self.piece_var.get()
        self.images = self._load_piece_images(self.piece_style)
        self._draw_board()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Play Chessy with a Tkinter board.")
    parser.add_argument("--fen", default=START_FEN, help="Start from a custom FEN.")
    parser.add_argument("--human", choices=["white", "black"], default="white")
    parser.add_argument("--depth", type=int, default=3, help="Engine fixed search depth.")
    parser.add_argument("--pieces", default="classic", help="Piece style from res/pieces.")
    parser.add_argument("--board", default="brown", help="Board style from res/boards.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    human_color = Color.WHITE if args.human == "white" else Color.BLACK
    app = ChessTkApp(
        human_color=human_color,
        depth=args.depth,
        fen=args.fen,
        piece_style=args.pieces,
        board_style=args.board,
    )
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
