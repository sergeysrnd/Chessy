# Chessy

Chessy is a local chess game prototype with a Python bitboard engine, a browser UI, a Tkinter UI, bundled board and piece themes, and small procedural sound effects.

The project started as an abandoned chess codebase and is being shaped into a clean, hackable desktop/web chess app: engine logic stays testable, UI layers stay thin, and assets are validated with repository tools.

## Features

- Python chess engine with bitboards, FEN/UCI support, legal move generation, castling, en passant, promotion, checkmate and draw detection.
- Local engine opponent with iterative deepening, alpha-beta search, move ordering and a transposition table.
- Browser UI with board flipping, piece/board theme selection, legal move hints, move history, clocks, sounds, FEN copy and a command palette.
- Tkinter UI for a native desktop-style fallback.
- CLI mode for quick engine testing.
- Dozens of bundled PNG board and piece themes in `res/`.
- Asset validation script for PNG integrity, board dimensions and complete piece sets.

## Quick Start

No external runtime dependencies are required for the current checks and built-in UIs.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m unittest
python tools/validate_assets.py
```

## Browser UI

```bash
python -m chess_engine.gui --human white --depth 3
```

Then open:

```text
http://127.0.0.1:8765/
```

You can choose board and piece themes from the UI, or pass defaults at startup:

```bash
python -m chess_engine.gui --board walnut --pieces neo --depth 3
```

## Tkinter UI

```bash
python -m chess_engine.tk_gui --board walnut --pieces neo --depth 3
```

## CLI

```bash
python -m chess_engine.play --human white --depth 3
```

Moves use UCI notation: `e2e4`, `g1f3`, `a7a8q`.

Useful commands in CLI:

- `fen` prints the current position.
- `quit` exits the game.

## Development Checks

Run these before committing changes:

```bash
python -m compileall chess_engine
python -m unittest
python tools/validate_assets.py
```

Current test suite:

- engine smoke tests;
- perft-style move generation checks;
- game controller tests;
- browser session regression tests.

## Project Structure

```text
chess_engine/engine/      chess rules, board state, moves, bitboards, perft
chess_engine/search/      engine search, move ordering, transposition table
chess_engine/evaluation/  position evaluation and piece-square tables
chess_engine/game/        game controller and player adapters
chess_engine/ui/          browser and Tkinter UI adapters
res/boards/               PNG board themes
res/pieces/               PNG piece themes
res/sounds/               generated WAV effects
tests/                    unittest suite
tools/                    asset and sound utilities
```

## Assets

Validate bundled assets with:

```bash
python tools/validate_assets.py
```

Known asset notes:

- `res/pieces/ichess/` contains 12 PNG files with non-standard names and is not treated as a complete loadable set.
- `res/boards/newpaper.png` appears to be a typo for `newspaper.png`, but is kept as-is to avoid breaking existing references.
- Some piece themes intentionally contain mixed PNG dimensions; UI code scales pieces into board squares.

## Sound Effects

The browser and Tkinter UIs use small procedural WAV files from `res/sounds/`.
Regenerate them with:

```bash
python tools/generate_sounds.py
```

## Repository Description

Suggested GitHub description:

```text
A local Python chess game with a bitboard engine, browser/Tkinter UIs, bundled themes, sounds, and validation tools.
```

## Status

Chessy is playable, but still a prototype. Good next steps are stronger perft coverage, time-control rules on the server side, move notation beyond UCI, and deeper UI polish.
