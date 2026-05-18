"""Dependency-free browser UI for playing against the built-in engine."""

from __future__ import annotations

import argparse
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import unquote, urlparse

from ..engine import Color, Move, MoveFlag, Piece, START_FEN
from ..game import EnginePlayer, GameController, GameStatus, HumanPlayer, SearchSettings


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
PIECE_CODES = {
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
    Piece.NONE: "",
}
REQUIRED_PIECES = frozenset(f"{name}.png" for name in PIECE_NAMES.values())


def available_piece_styles() -> list[str]:
    pieces_root = PROJECT_ROOT / "res" / "pieces"
    if not pieces_root.is_dir():
        return []
    styles = []
    for path in pieces_root.iterdir():
        if path.is_dir() and REQUIRED_PIECES.issubset({child.name for child in path.iterdir()}):
            styles.append(path.name)
    return sorted(styles)


def available_board_styles() -> list[str]:
    boards_root = PROJECT_ROOT / "res" / "boards"
    if not boards_root.is_dir():
        return []
    return sorted(path.stem for path in boards_root.glob("*.png"))


HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chessy</title>
  <style>
    :root {
      --light: #f0d9b5;
      --dark: #b58863;
      --selected: #f6f669;
      --target: #91c788;
      --last: 199, 215, 242;
      --page: #111316;
      --panel: #202329;
      --panel-2: #171a1f;
      --line: #343a44;
      --text: #f2f4f7;
      --muted: #aab2bf;
      --accent: #7fd1ae;
      --danger: #ff796f;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      background: var(--page);
      color: var(--text);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
    }
    main {
      display: grid;
      grid-template-columns: minmax(320px, 720px) minmax(300px, 380px);
      gap: 20px;
      align-items: start;
      width: min(1180px, 100%);
      margin: 0 auto;
      padding: 20px;
    }
    .table {
      display: grid;
      grid-template-columns: 48px 1fr;
      gap: 12px;
      align-items: stretch;
    }
    .eval {
      position: relative;
      overflow: hidden;
      border: 1px solid var(--line);
      background: #f2f4f7;
      min-height: 320px;
    }
    .eval-fill {
      position: absolute;
      left: 0;
      right: 0;
      bottom: 0;
      height: 50%;
      background: #1c2027;
      transition: height .28s ease;
    }
    .eval-score {
      position: absolute;
      inset: auto 0 10px 0;
      color: #f2f4f7;
      text-align: center;
      font-size: 12px;
      font-weight: 800;
      z-index: 1;
    }
    .board-stack {
      display: grid;
      gap: 10px;
    }
    .player-bar {
      min-height: 48px;
      display: grid;
      grid-template-columns: 1fr auto;
      align-items: center;
      gap: 10px;
      padding: 8px 10px;
      border: 1px solid var(--line);
      background: var(--panel);
    }
    .player-name {
      display: flex;
      align-items: center;
      gap: 9px;
      min-width: 0;
      font-weight: 800;
    }
    .avatar {
      width: 28px;
      height: 28px;
      border-radius: 50%;
      border: 1px solid var(--line);
      background: #f2f4f7;
      box-shadow: inset 0 0 0 5px #111316;
      flex: 0 0 auto;
    }
    .avatar.black {
      background: #111316;
      box-shadow: inset 0 0 0 5px #f2f4f7;
    }
    .clock {
      height: 30px;
      min-width: 78px;
      display: grid;
      place-items: center;
      border: 1px solid var(--line);
      background: var(--panel-2);
      color: var(--text);
      font-weight: 800;
      font-variant-numeric: tabular-nums;
    }
    .active-player {
      border-color: rgba(127, 209, 174, .72);
      box-shadow: inset 3px 0 0 var(--accent);
    }
    #board {
      width: 100%;
      aspect-ratio: 1;
      display: grid;
      grid-template-columns: repeat(8, 1fr);
      border: 1px solid #08090b;
      user-select: none;
      background-size: cover;
      background-position: center;
      box-shadow: 0 18px 46px rgba(0, 0, 0, .34);
    }
    .square {
      position: relative;
      display: grid;
      place-items: center;
      aspect-ratio: 1;
      cursor: pointer;
    }
    .light { background: var(--light); }
    .dark { background: var(--dark); }
    #board.has-board-image .light,
    #board.has-board-image .dark { background: transparent; }
    #board.has-board-image .selected { background: rgba(246, 246, 105, .78); }
    #board.has-board-image .target { background: rgba(145, 199, 136, .72); }
    .selected { background: var(--selected); }
    .target { background: var(--target); }
    .last::after {
      content: "";
      position: absolute;
      inset: 0;
      background: rgba(var(--last), .26);
      pointer-events: none;
      z-index: 1;
    }
    .target::before {
      content: "";
      width: 28%;
      aspect-ratio: 1;
      border-radius: 50%;
      background: rgba(18, 25, 24, .42);
      position: absolute;
      z-index: 2;
    }
    .target-occupied::before {
      width: 74%;
      background: transparent;
      border: 5px solid rgba(18, 25, 24, .42);
    }
    .square img {
      width: 88%;
      height: 88%;
      object-fit: contain;
      pointer-events: none;
      position: relative;
      z-index: 2;
      filter: drop-shadow(0 8px 7px rgba(0, 0, 0, .36));
      animation: piecePop .16s ease-out;
    }
    @keyframes piecePop {
      from { transform: translateY(-3px) scale(.96); opacity: .78; }
      to { transform: translateY(0) scale(1); opacity: 1; }
    }
    .coord {
      position: absolute;
      left: 5px;
      top: 3px;
      color: rgba(0,0,0,.65);
      font-size: 11px;
      font-weight: 700;
      z-index: 3;
    }
    aside {
      background: var(--panel);
      border: 1px solid var(--line);
      padding: 14px;
      display: grid;
      grid-template-rows: auto auto auto minmax(180px, 1fr);
      gap: 12px;
      min-height: 620px;
      overflow: hidden;
    }
    .brand {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 8px;
      align-items: start;
    }
    h1 { margin: 0; font-size: 24px; letter-spacing: 0; }
    #status {
      color: var(--muted);
      min-height: 38px;
      line-height: 1.35;
      font-size: 14px;
    }
    .pill {
      display: inline-grid;
      place-items: center;
      height: 26px;
      padding: 0 10px;
      border: 1px solid rgba(127, 209, 174, .5);
      color: var(--accent);
      background: rgba(127, 209, 174, .08);
      font-size: 12px;
      font-weight: 800;
      text-transform: uppercase;
    }
    .controls { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
    .theme-controls {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
      align-items: end;
    }
    .theme-controls label {
      display: grid;
      gap: 4px;
      color: var(--muted);
      font-size: 13px;
    }
    .theme-controls label:first-child,
    .theme-strip {
      grid-column: 1 / -1;
    }
    button, select {
      height: 34px;
      border: 1px solid #4a505b;
      background: #2f343c;
      color: var(--text);
      font: inherit;
      cursor: pointer;
      border-radius: 6px;
    }
    button:hover { background: #3a404a; }
    button.primary {
      background: #d7f6e6;
      color: #101317;
      border-color: #d7f6e6;
      font-weight: 800;
    }
    .theme-strip {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 8px;
    }
    .theme-tile {
      height: 44px;
      padding: 0;
      overflow: hidden;
      background-size: cover;
      background-position: center;
      border-color: var(--line);
    }
    .theme-tile.active {
      outline: 2px solid var(--accent);
      outline-offset: 1px;
    }
    .piece-tile {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 0;
      background: var(--panel-2);
    }
    .piece-tile img {
      width: 28px;
      height: 28px;
      object-fit: contain;
      filter: drop-shadow(0 4px 5px rgba(0, 0, 0, .34));
    }
    #moves {
      min-height: 0;
      overflow: auto;
      padding: 12px;
      background: var(--panel-2);
      border: 1px solid var(--line);
      color: #d8dde6;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 13px;
      line-height: 1.5;
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-content: flex-start;
      align-self: stretch;
    }
    .move-chip {
      min-width: 58px;
      height: 28px;
      display: inline-grid;
      place-items: center;
      padding: 0 8px;
      border: 1px solid #3b424d;
      background: #242933;
      color: #dce3ec;
      font-weight: 700;
    }
    .empty-moves {
      color: var(--muted);
      font-family: inherit;
    }
    .palette {
      position: fixed;
      inset: 0;
      display: none;
      place-items: start center;
      padding-top: 14vh;
      background: rgba(5, 7, 9, .58);
      z-index: 10;
    }
    .palette.open { display: grid; }
    .palette-panel {
      width: min(520px, calc(100vw - 32px));
      border: 1px solid var(--line);
      background: #20242b;
      box-shadow: 0 24px 70px rgba(0, 0, 0, .55);
    }
    .palette input {
      width: 100%;
      height: 52px;
      border: 0;
      border-bottom: 1px solid var(--line);
      background: #15181d;
      color: var(--text);
      padding: 0 14px;
      font: inherit;
      outline: 0;
    }
    .palette-list {
      display: grid;
      padding: 8px;
      gap: 6px;
    }
    .palette-item {
      height: 38px;
      border: 1px solid transparent;
      background: transparent;
      text-align: left;
      padding: 0 10px;
    }
    .palette-item:hover,
    .palette-item:focus {
      border-color: var(--line);
      background: #2f3540;
    }
    @media (max-width: 900px) {
      main { grid-template-columns: 1fr; }
      .table { grid-template-columns: 1fr; }
      .eval { display: none; }
      aside { height: auto !important; min-height: auto; overflow: visible; }
      .controls { grid-template-columns: repeat(2, 1fr); }
    }
  </style>
</head>
<body>
<main>
  <section id="gameTable" class="table" aria-label="Game table">
    <div class="eval" aria-hidden="true">
      <div id="evalFill" class="eval-fill"></div>
      <div id="evalScore" class="eval-score">0.0</div>
    </div>
    <div class="board-stack">
      <div id="topPlayer" class="player-bar">
        <div class="player-name"><span id="topAvatar" class="avatar"></span><span id="topName">Black</span></div>
        <div id="topClock" class="clock">10:00</div>
      </div>
      <section id="board" aria-label="Chess board"></section>
      <div id="bottomPlayer" class="player-bar">
        <div class="player-name"><span id="bottomAvatar" class="avatar"></span><span id="bottomName">White</span></div>
        <div id="bottomClock" class="clock">10:00</div>
      </div>
    </div>
  </section>
  <aside id="sidePanel">
    <div class="brand">
      <div>
        <h1>Chessy</h1>
        <div id="status">Loading...</div>
      </div>
      <span id="turnPill" class="pill">Live</span>
    </div>
    <div class="controls">
      <button id="newGame" class="primary" title="New game">New</button>
      <button id="flip" title="Flip board">Flip</button>
      <button id="fen" title="Copy FEN">FEN</button>
      <button id="command" title="Command palette">Ctrl K</button>
    </div>
    <div class="theme-controls">
      <label>
        <span><input id="soundEnabled" type="checkbox" checked> Sound</span>
      </label>
      <label>Board
        <select id="boardStyle"></select>
      </label>
      <label>Pieces
        <select id="pieceStyle"></select>
      </label>
      <div id="boardStrip" class="theme-strip"></div>
      <div id="pieceStrip" class="theme-strip"></div>
    </div>
    <div id="moves"></div>
  </aside>
</main>
<div id="palette" class="palette" role="dialog" aria-modal="true">
  <div class="palette-panel">
    <input id="paletteSearch" type="text" placeholder="Command">
    <div id="paletteList" class="palette-list"></div>
  </div>
</div>
<script>
const boardEl = document.getElementById("board");
const gameTableEl = document.getElementById("gameTable");
const sidePanelEl = document.getElementById("sidePanel");
const statusEl = document.getElementById("status");
const movesEl = document.getElementById("moves");
const boardStyleEl = document.getElementById("boardStyle");
const pieceStyleEl = document.getElementById("pieceStyle");
const soundEnabledEl = document.getElementById("soundEnabled");
const boardStripEl = document.getElementById("boardStrip");
const pieceStripEl = document.getElementById("pieceStrip");
const turnPillEl = document.getElementById("turnPill");
const evalFillEl = document.getElementById("evalFill");
const evalScoreEl = document.getElementById("evalScore");
const paletteEl = document.getElementById("palette");
const paletteSearchEl = document.getElementById("paletteSearch");
const paletteListEl = document.getElementById("paletteList");
const topPlayerEl = document.getElementById("topPlayer");
const bottomPlayerEl = document.getElementById("bottomPlayer");
const topAvatarEl = document.getElementById("topAvatar");
const bottomAvatarEl = document.getElementById("bottomAvatar");
const topNameEl = document.getElementById("topName");
const bottomNameEl = document.getElementById("bottomName");
const topClockEl = document.getElementById("topClock");
const bottomClockEl = document.getElementById("bottomClock");
let state = null;
let selected = null;
let legalByTarget = new Map();
let clockSeconds = {white: 600, black: 600};
let clockSide = null;
let lastClockTick = performance.now();
const pieceValues = {p: 1, n: 3, b: 3, r: 5, q: 9, k: 0};
const sounds = {
  move: new Audio("/assets/sounds/move.wav"),
  capture: new Audio("/assets/sounds/capture.wav"),
  check: new Audio("/assets/sounds/check.wav"),
  game_over: new Audio("/assets/sounds/game_over.wav"),
  illegal: new Audio("/assets/sounds/illegal.wav"),
};

function squareName(square) {
  const file = String.fromCharCode("a".charCodeAt(0) + square % 8);
  const rank = Math.floor(square / 8) + 1;
  return file + rank;
}

function squareFromDisplay(col, row) {
  if (state.boardOrientation === "white") return (7 - row) * 8 + col;
  return row * 8 + (7 - col);
}

function displayFromSquare(square) {
  const file = square % 8;
  const rank = Math.floor(square / 8);
  if (state.boardOrientation === "white") return [file, 7 - rank];
  return [7 - file, rank];
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: {"Content-Type": "application/json"},
    ...options
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || response.statusText);
  return payload;
}

async function loadState() {
  state = await api("/api/state");
  selected = null;
  legalByTarget = new Map();
  render();
}

function render() {
  boardEl.innerHTML = "";
  boardEl.style.backgroundImage = state.boardStyle ? `url("/assets/boards/${state.boardStyle}.png")` : "";
  boardEl.classList.toggle("has-board-image", Boolean(state.boardStyle));
  renderThemeSelects();
  renderPlayers();
  renderEvaluation();
  syncClockSide();
  const last = new Set(state.lastMove ? [state.lastMove.from, state.lastMove.to] : []);
  for (let row = 0; row < 8; row++) {
    for (let col = 0; col < 8; col++) {
      const square = squareFromDisplay(col, row);
      const div = document.createElement("div");
      div.className = "square " + ((col + row) % 2 === 0 ? "light" : "dark");
      if (last.has(square)) div.classList.add("last");
      if (selected === square) div.classList.add("selected");
      if (legalByTarget.has(square)) div.classList.add("target");
      if (legalByTarget.has(square) && state.board[square]) div.classList.add("target-occupied");
      div.dataset.square = square;
      div.addEventListener("click", () => handleSquare(square));

      const coord = document.createElement("span");
      coord.className = "coord";
      coord.textContent = squareName(square);
      div.appendChild(coord);

      const piece = state.board[square];
      if (piece) {
        const img = document.createElement("img");
        img.src = `/assets/pieces/${state.pieceStyle}/${piece}.png`;
        img.alt = piece;
        div.appendChild(img);
      }
      boardEl.appendChild(div);
    }
  }
  statusEl.textContent = state.statusText;
  turnPillEl.textContent = state.gameOver ? "Done" : state.sideToMove;
  renderMoves();
  syncPanelHeight();
}

function syncPanelHeight() {
  if (window.matchMedia("(max-width: 900px)").matches) {
    sidePanelEl.style.height = "";
    return;
  }
  const tableHeight = Math.ceil(gameTableEl.getBoundingClientRect().height);
  if (tableHeight > 0) sidePanelEl.style.height = `${tableHeight}px`;
}

function renderPlayers() {
  const bottomColor = state.boardOrientation;
  const topColor = bottomColor === "white" ? "black" : "white";
  topNameEl.textContent = topColor === state.humanColor ? "You" : "Engine";
  bottomNameEl.textContent = bottomColor === state.humanColor ? "You" : "Engine";
  topAvatarEl.classList.toggle("black", topColor === "black");
  bottomAvatarEl.classList.toggle("black", bottomColor === "black");
  topPlayerEl.classList.toggle("active-player", state.sideToMove === topColor);
  bottomPlayerEl.classList.toggle("active-player", state.sideToMove === bottomColor);
  topClockEl.textContent = formatClock(clockSeconds[topColor]);
  bottomClockEl.textContent = formatClock(clockSeconds[bottomColor]);
}

function formatClock(seconds) {
  const safeSeconds = Math.max(0, Math.ceil(seconds));
  const minutes = Math.floor(safeSeconds / 60);
  const remainder = safeSeconds % 60;
  return `${minutes}:${String(remainder).padStart(2, "0")}`;
}

function resetClocks() {
  clockSeconds = {white: 600, black: 600};
  lastClockTick = performance.now();
  syncClockSide();
  renderPlayers();
}

function syncClockSide(overrideSide = null) {
  clockSide = state && !state.gameOver ? (overrideSide || state.sideToMove) : null;
  lastClockTick = performance.now();
}

function tickClocks() {
  if (!state || !clockSide || state.gameOver) return;
  const now = performance.now();
  const elapsedSeconds = (now - lastClockTick) / 1000;
  lastClockTick = now;
  clockSeconds[clockSide] = Math.max(0, clockSeconds[clockSide] - elapsedSeconds);
  renderPlayers();
}

function renderEvaluation() {
  let score = 0;
  for (const piece of state.board) {
    if (!piece) continue;
    const value = pieceValues[piece[1]] || 0;
    score += piece[0] === "w" ? value : -value;
  }
  const whiteShare = Math.max(8, Math.min(92, 50 + score * 3));
  evalFillEl.style.height = `${100 - whiteShare}%`;
  evalScoreEl.textContent = score === 0 ? "0.0" : `${score > 0 ? "+" : ""}${score.toFixed(1)}`;
}

function renderMoves() {
  movesEl.innerHTML = "";
  if (!state.moves.length) {
    const empty = document.createElement("span");
    empty.className = "empty-moves";
    empty.textContent = "No moves yet.";
    movesEl.appendChild(empty);
    return;
  }
  for (let index = 0; index < state.moves.length; index++) {
    const chip = document.createElement("span");
    chip.className = "move-chip";
    chip.textContent = `${Math.floor(index / 2) + 1}${index % 2 === 0 ? "." : "..."} ${state.moves[index]}`;
    movesEl.appendChild(chip);
  }
}

function renderThemeSelects() {
  syncSelect(boardStyleEl, state.boardStyles, state.boardStyle);
  syncSelect(pieceStyleEl, state.pieceStyles, state.pieceStyle);
  renderBoardStrip();
  renderPieceStrip();
}

function syncSelect(select, options, selected) {
  const currentOptions = Array.from(select.options).map(option => option.value);
  if (currentOptions.join("\\n") !== options.join("\\n")) {
    select.innerHTML = "";
    for (const value of options) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = value;
      select.appendChild(option);
    }
  }
  select.value = selected;
}

function preferredThemes(items, selected, fallback) {
  const wanted = [selected, ...fallback];
  const result = [];
  for (const value of wanted) {
    if (items.includes(value) && !result.includes(value)) result.push(value);
  }
  for (const value of items) {
    if (result.length >= 4) break;
    if (!result.includes(value)) result.push(value);
  }
  return result;
}

function renderBoardStrip() {
  boardStripEl.innerHTML = "";
  for (const style of preferredThemes(state.boardStyles, state.boardStyle, ["brown", "green", "glass", "neon"])) {
    const button = document.createElement("button");
    button.className = "theme-tile";
    button.classList.toggle("active", style === state.boardStyle);
    button.title = style;
    button.style.backgroundImage = `url("/assets/boards/${style}.png")`;
    button.addEventListener("click", () => setTheme({boardStyle: style}));
    boardStripEl.appendChild(button);
  }
}

function renderPieceStrip() {
  pieceStripEl.innerHTML = "";
  for (const style of preferredThemes(state.pieceStyles, state.pieceStyle, ["classic", "neo", "glass", "spatial"])) {
    const button = document.createElement("button");
    button.className = "theme-tile piece-tile";
    button.classList.toggle("active", style === state.pieceStyle);
    button.title = style;
    for (const piece of ["wk", "wq", "bk"]) {
      const img = document.createElement("img");
      img.src = `/assets/pieces/${style}/${piece}.png`;
      img.alt = "";
      button.appendChild(img);
    }
    button.addEventListener("click", () => setTheme({pieceStyle: style}));
    pieceStripEl.appendChild(button);
  }
}

async function setTheme(payload) {
  state = await api("/api/theme", {method: "POST", body: JSON.stringify(payload)});
  selected = null;
  legalByTarget = new Map();
  render();
}

function playSound(name) {
  if (!soundEnabledEl.checked || !sounds[name]) return;
  const audio = sounds[name].cloneNode();
  audio.volume = 0.75;
  audio.play().catch(() => {});
}

function playSoundEvents(events) {
  for (const event of events || []) playSound(event);
}

function selectSquare(square) {
  selected = null;
  legalByTarget = new Map();
  const piece = state.board[square];
  if (!piece || !piece.startsWith(state.humanColor[0])) {
    render();
    return;
  }
  const moves = state.legalMoves.filter(move => move.from === square);
  if (!moves.length) {
    render();
    return;
  }
  selected = square;
  for (const move of moves) {
    if (!legalByTarget.has(move.to)) legalByTarget.set(move.to, []);
    legalByTarget.get(move.to).push(move);
  }
  render();
}

async function handleSquare(square) {
  if (!state || state.gameOver || state.thinking || state.sideToMove !== state.humanColor) return;
  if (selected === null) {
    selectSquare(square);
    return;
  }
  if (!legalByTarget.has(square)) {
    selectSquare(square);
    return;
  }
  const move = chooseMove(legalByTarget.get(square));
  if (!move) return;
  statusEl.textContent = "Engine thinking...";
  syncClockSide(state.humanColor === "white" ? "black" : "white");
  try {
    state = await api("/api/move", {method: "POST", body: JSON.stringify({uci: move.uci})});
    playSoundEvents(state.soundEvents);
    selected = null;
    legalByTarget = new Map();
    render();
  } catch (error) {
    playSound("illegal");
    alert(error.message);
    await loadState();
  }
}

function chooseMove(moves) {
  const promotions = moves.filter(move => move.promotion);
  if (!promotions.length) return moves[0];
  const choice = (prompt("Promote to q, r, b, or n", "q") || "q").toLowerCase();
  return promotions.find(move => move.uci.endsWith(choice)) || promotions[0];
}

document.getElementById("newGame").addEventListener("click", async () => {
  state = await api("/api/new", {method: "POST", body: "{}"});
  selected = null;
  legalByTarget = new Map();
  resetClocks();
  render();
});
document.getElementById("flip").addEventListener("click", async () => {
  state = await api("/api/flip", {method: "POST", body: "{}"});
  selected = null;
  legalByTarget = new Map();
  render();
});
document.getElementById("fen").addEventListener("click", async () => {
  await navigator.clipboard?.writeText(state.fen);
  alert(state.fen);
});
boardStyleEl.addEventListener("change", async () => {
  await setTheme({boardStyle: boardStyleEl.value});
});
pieceStyleEl.addEventListener("change", async () => {
  await setTheme({pieceStyle: pieceStyleEl.value});
});

const commands = [
  ["New game", async () => document.getElementById("newGame").click()],
  ["Flip board", async () => document.getElementById("flip").click()],
  ["Copy FEN", async () => document.getElementById("fen").click()],
  ["Refresh", loadState],
  ["Classic pieces", async () => setTheme({pieceStyle: "classic"})],
  ["Neon board", async () => setTheme({boardStyle: "neon"})],
  ["Glass board", async () => setTheme({boardStyle: "glass"})],
];

function openPalette() {
  paletteSearchEl.value = "";
  paletteEl.classList.add("open");
  renderPalette();
  paletteSearchEl.focus();
}

function closePalette() {
  paletteEl.classList.remove("open");
}

function renderPalette() {
  const query = paletteSearchEl.value.toLowerCase().trim();
  paletteListEl.innerHTML = "";
  for (const [label, run] of commands.filter(([label]) => label.toLowerCase().includes(query))) {
    const button = document.createElement("button");
    button.className = "palette-item";
    button.textContent = label;
    button.addEventListener("click", async () => {
      closePalette();
      await run();
    });
    paletteListEl.appendChild(button);
  }
}

document.getElementById("command").addEventListener("click", openPalette);
paletteSearchEl.addEventListener("input", renderPalette);
paletteEl.addEventListener("click", event => {
  if (event.target === paletteEl) closePalette();
});
document.addEventListener("keydown", event => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    openPalette();
  }
  if (event.key === "Escape") closePalette();
});
window.addEventListener("resize", syncPanelHeight);
if ("ResizeObserver" in window) {
  new ResizeObserver(syncPanelHeight).observe(gameTableEl);
}
setInterval(tickClocks, 250);
loadState().catch(error => statusEl.textContent = error.message);
</script>
</body>
</html>
"""


class WebGame:
    """Stateful game session served over HTTP."""

    def __init__(
        self,
        human_color: Color,
        depth: int,
        fen: str,
        piece_style: str,
        board_style: str,
    ):
        self.human_color = human_color
        self.depth = depth
        self.fen = fen
        self.piece_styles = available_piece_styles()
        self.board_styles = available_board_styles()
        self.piece_style = piece_style if piece_style in self.piece_styles else self._default_piece_style()
        self.board_style = board_style if board_style in self.board_styles else self._default_board_style()
        self.lock = Lock()
        self.last_move: Move | None = None
        self.board_orientation = human_color
        self.game = self._new_controller()

    def _default_piece_style(self) -> str:
        if "classic" in self.piece_styles:
            return "classic"
        return self.piece_styles[0] if self.piece_styles else ""

    def _default_board_style(self) -> str:
        if "brown" in self.board_styles:
            return "brown"
        return self.board_styles[0] if self.board_styles else ""

    def _new_controller(self) -> GameController:
        engine_color = Color.BLACK if self.human_color == Color.WHITE else Color.WHITE
        settings = SearchSettings(depth=self.depth)
        players = {
            self.human_color: HumanPlayer(self.human_color),
            engine_color: EnginePlayer(engine_color, settings),
        }
        return GameController(self.fen, white=players[Color.WHITE], black=players[Color.BLACK])

    def reset(self) -> None:
        self.last_move = None
        self.game = self._new_controller()
        self._play_engine_if_needed()

    def flip(self) -> None:
        self.board_orientation = (
            Color.BLACK if self.board_orientation == Color.WHITE else Color.WHITE
        )

    def set_theme(self, piece_style: str | None = None, board_style: str | None = None) -> None:
        if piece_style is not None:
            if piece_style not in self.piece_styles:
                raise ValueError(f"Unknown piece style: {piece_style}")
            self.piece_style = piece_style
        if board_style is not None:
            if board_style not in self.board_styles:
                raise ValueError(f"Unknown board style: {board_style}")
            self.board_style = board_style

    def play_human_move(self, uci: str) -> None:
        if self.game.side_to_move != self.human_color:
            raise ValueError("It is not the human side to move.")
        self.last_move = self.game.play_uci(uci)
        self._play_engine_if_needed()

    def play_human_turn(self, uci: str) -> list[str]:
        if self.game.side_to_move != self.human_color:
            raise ValueError("It is not the human side to move.")

        move = self.game.resolve_uci(uci)
        if move is None:
            raise ValueError(f"Illegal move: {uci}")

        sound_events = [self._sound_for_move(move)]
        self.game.play_move(move)
        self.last_move = move
        sound_events.extend(self._position_sound_events())

        if self.game.result().status == GameStatus.ACTIVE and self.game.side_to_move != self.human_color:
            engine_move = self.game.players[self.game.side_to_move].choose_move(self.game)
            if engine_move is not None:
                sound_events.append(self._sound_for_move(engine_move))
                self.game.play_move(engine_move)
                self.last_move = engine_move
                sound_events.extend(self._position_sound_events())

        return sound_events

    def state(self) -> dict:
        self._play_engine_if_needed()
        result = self.game.result()
        side = "white" if self.game.side_to_move == Color.WHITE else "black"
        human = "white" if self.human_color == Color.WHITE else "black"
        orientation = "white" if self.board_orientation == Color.WHITE else "black"
        status_text = self._status_text(result)
        legal_moves = []
        if result.status == GameStatus.ACTIVE and self.game.side_to_move == self.human_color:
            legal_moves = [self._move_payload(move) for move in self.game.legal_moves()]
        return {
            "fen": self.game.board.get_fen(),
            "board": [PIECE_CODES[piece] for piece in self.game.board.pieces],
            "sideToMove": side,
            "humanColor": human,
            "boardOrientation": orientation,
            "pieceStyle": self.piece_style,
            "boardStyle": self.board_style,
            "pieceStyles": self.piece_styles,
            "boardStyles": self.board_styles,
            "legalMoves": legal_moves,
            "moves": [move.to_uci() for move in self.game.moves],
            "lastMove": self._move_payload(self.last_move) if self.last_move else None,
            "gameOver": result.status != GameStatus.ACTIVE,
            "thinking": False,
            "statusText": status_text,
            "soundEvents": [],
        }

    def _play_engine_if_needed(self) -> None:
        result = self.game.result()
        if result.status != GameStatus.ACTIVE:
            return
        if self.game.side_to_move == self.human_color:
            return
        self.last_move = self.game.play_engine_turn()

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

    def _status_text(self, result) -> str:
        if result.status == GameStatus.CHECKMATE:
            winner = "White" if result.winner == Color.WHITE else "Black"
            return f"Checkmate. {winner} wins."
        if result.status == GameStatus.DRAW:
            return "Draw."
        side = "White" if self.game.side_to_move == Color.WHITE else "Black"
        suffix = "your move" if self.game.side_to_move == self.human_color else "engine to move"
        return f"{side} to move - {suffix}"

    def _move_payload(self, move: Move) -> dict:
        return {
            "uci": move.to_uci(),
            "from": move.from_sq,
            "to": move.to_sq,
            "promotion": move.promotion_piece is not None,
        }


class ChessRequestHandler(BaseHTTPRequestHandler):
    server: ChessHTTPServer

    def do_HEAD(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_headers(len(HTML.encode("utf-8")), "text/html; charset=utf-8")
        elif parsed.path.startswith("/assets/"):
            self._serve_asset(parsed.path, head_only=True)
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_bytes(HTML.encode("utf-8"), "text/html; charset=utf-8")
        elif parsed.path == "/api/state":
            self._send_json(self._locked_state())
        elif parsed.path.startswith("/assets/"):
            self._serve_asset(parsed.path)
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            payload = self._read_json()
            with self.server.game.lock:
                sound_events: list[str] = []
                if parsed.path == "/api/move":
                    sound_events = self.server.game.play_human_turn(str(payload.get("uci", "")))
                elif parsed.path == "/api/new":
                    self.server.game.reset()
                elif parsed.path == "/api/flip":
                    self.server.game.flip()
                elif parsed.path == "/api/theme":
                    self.server.game.set_theme(
                        piece_style=payload.get("pieceStyle"),
                        board_style=payload.get("boardStyle"),
                    )
                else:
                    self._send_error(HTTPStatus.NOT_FOUND, "Not found")
                    return
                state = self.server.game.state()
                state["soundEvents"] = sound_events
                self._send_json(state)
        except ValueError as exc:
            self._send_error(HTTPStatus.BAD_REQUEST, str(exc))

    def log_message(self, format: str, *args) -> None:
        return

    def _locked_state(self) -> dict:
        with self.server.game.lock:
            return self.server.game.state()

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _serve_asset(self, path: str, head_only: bool = False) -> None:
        relative = Path(unquote(path.removeprefix("/assets/")))
        if relative.is_absolute() or ".." in relative.parts:
            self._send_error(HTTPStatus.BAD_REQUEST, "Invalid asset path")
            return
        asset_path = PROJECT_ROOT / "res" / relative
        if not asset_path.is_file():
            self._send_error(HTTPStatus.NOT_FOUND, "Asset not found")
            return
        content_type = mimetypes.guess_type(asset_path.name)[0] or "application/octet-stream"
        if head_only:
            self._send_headers(asset_path.stat().st_size, content_type)
        else:
            self._send_bytes(asset_path.read_bytes(), content_type)

    def _send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send_bytes(
            json.dumps(payload).encode("utf-8"),
            "application/json; charset=utf-8",
            status,
        )

    def _send_error(self, status: HTTPStatus, message: str) -> None:
        self._send_json({"error": message}, status)

    def _send_bytes(
        self,
        body: bytes,
        content_type: str,
        status: HTTPStatus = HTTPStatus.OK,
    ) -> None:
        self._send_headers(len(body), content_type, status)
        self.wfile.write(body)

    def _send_headers(
        self,
        content_length: int,
        content_type: str,
        status: HTTPStatus = HTTPStatus.OK,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(content_length))
        self.end_headers()


class ChessHTTPServer(ThreadingHTTPServer):
    def __init__(self, server_address, game: WebGame):
        super().__init__(server_address, ChessRequestHandler)
        self.game = game


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Serve the Chessy browser UI.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--fen", default=START_FEN)
    parser.add_argument("--human", choices=["white", "black"], default="white")
    parser.add_argument("--depth", type=int, default=3)
    parser.add_argument("--pieces", default="classic")
    parser.add_argument("--board", default="brown")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    human_color = Color.WHITE if args.human == "white" else Color.BLACK
    game = WebGame(human_color, args.depth, args.fen, args.pieces, args.board)
    server = ChessHTTPServer((args.host, args.port), game)
    print(f"Chessy UI: http://{args.host}:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
