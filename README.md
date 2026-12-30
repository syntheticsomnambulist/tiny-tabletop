# Tiny Tabletop

A small collection of cozy, rule-aware utilities for running tabletop RPGs—starting with **Microscope**.

## Included Tools

### `microscope/` — Fractal History Engine & Tabletop Board
A CLI, Python engine, and self-contained interactive HTML board for playing Ben Robbins' *Microscope*.

- **Rule-aware state machine** (`microscope/engine.py`):
  - Setup phases: Big Picture → Bookends → Palette (`Yes` / `No`) → First Pass
  - Standard and 2-player extended Focus loops (`AA → B → A → B → AA`)
  - Lens nested turns (`Period + Event` or `Event + Scene`)
  - Played & Dictated Scenes (reverse-order character picks & Revealed Thoughts, `Time` & `Background` options, max 2 required/banned characters)
  - Push creative conflict voting (`1–5` fingers or Fist of Solidarity)
  - Legacy tracking (1 per player, adoption on replacement)
- **CLI** (`microscope/cli.py`): Manage turns, query History Seeds & quick rules, export chronological decks, and auto-render the visual board.
- **Interactive HTML Board** (`microscope/board_renderer.py`): Left-to-right Periods, top-to-bottom Events & Scenes, Light/Dark tones, Palette & Legacies panels, Focus/Tone filters, move drafter, and chronological export.

#### Quick Start
```bash
# Run tests
python3 -m unittest discover -s microscope/tests -v

# Start a new 2-player game
python3 microscope/cli.py new --title "Our Chronicle" --players "Alice" "Bob"

# Check status, rules, or seeds
python3 microscope/cli.py status
python3 microscope/cli.py rules
python3 microscope/cli.py seeds
```
