#!/usr/bin/env python3
"""Command-line interface for running a Microscope RPG session."""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Optional

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from board_renderer import PHASE_LABELS, render_markdown, write_html_board
from engine import (
    GameState,
    RuleError,
    add_event,
    add_period,
    add_push_proposal,
    choose_legacy,
    dictate_scene,
    end_played_scene,
    export_chronological_deck,
    get_active_scene,
    load_game,
    new_game,
    palette_add,
    palette_pass,
    resolve_push,
    save_game,
    scene_log,
    scene_pick_character,
    scene_reveal_thought,
    scene_reverse_order,
    set_big_picture,
    set_bookends,
    start_focus,
    start_played_scene,
    start_push,
    vote_push,
)
from rules_data import HISTORY_SEEDS, QUICK_REFERENCE, QUICK_START_SEEDS

DEFAULT_GAMES_DIR = THIS_DIR / "games"
DEFAULT_STATE_FILE = DEFAULT_GAMES_DIR / "current.json"
import os
DEFAULT_BOARD_HTML = Path(os.environ.get("MICROSCOPE_BOARD_HTML", str(DEFAULT_GAMES_DIR / "board.html")))


def _sync_outputs(game: GameState, state_path: Path, board_path: Optional[Path]) -> None:
    save_game(game, state_path)
    if board_path is not None:
        write_html_board(game, board_path)


def _print_status(game: GameState) -> None:
    print(f"Game: {game.title} ({game.id})")
    print(f"Phase: {PHASE_LABELS.get(game.phase, game.phase)}")
    print(f"Players: {', '.join(game.players)}" + (" [2P Extended AA-B-A-B-AA]" if game.two_player_extended else ""))
    if game.big_picture:
        print(f"Big Picture: {game.big_picture}")
    if game.phase.startswith("play_"):
        print(f"Lens: {game.current_lens()} | Focus #{game.focus_number}: {game.current_focus or '(none yet)'}")
        print(f"Active Player: {game.current_player()}")
    if game.phase == "setup_palette":
        acted = ", ".join(game.palette_acted_in_round) or "none"
        print(f"Palette Round {game.palette_round} (acted: {acted})")
    if game.phase == "setup_first_pass":
        remaining = [p for p in game.players if p not in game.first_pass_done]
        print(f"First Pass remaining: {', '.join(remaining) or 'none'}")
    if game.active_scene_loc:
        per, ev, sc = get_active_scene(game)
        print(f"Active Scene [{sc.status}] in '{per.title}' -> '{ev.title}':")
        print(f"  Question: {sc.question}")
        order = scene_reverse_order(game, sc.author)
        if sc.status == "setup_cast":
            print(f"  Next to pick character (reverse order): {order[len(sc.cast)]}")
        elif sc.status == "setup_thoughts":
            done = sum(1 for c in sc.cast if c.thought is not None)
            print(f"  Next to reveal thought (reverse order): {order[done]}")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Microscope RPG Tabletop CLI")
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE_FILE, help="Path to game JSON state")
    parser.add_argument("--board", type=Path, default=DEFAULT_BOARD_HTML, help="Path to rendered HTML board")
    parser.add_argument("--no-board", action="store_true", help="Skip updating HTML board")

    sub = parser.add_subparsers(dest="cmd", required=True)

    # new
    p_new = sub.add_parser("new", help="Start a new Microscope game")
    p_new.add_argument("--title", default="New Microscope History")
    p_new.add_argument("--players", nargs="+", required=True)
    p_new.add_argument("--standard-2p", action="store_true", help="Use standard AA-B-AA instead of extended 2P")

    # status / show / render / seeds / rules
    sub.add_parser("status", help="Show current phase, Lens, Focus, and active turn")
    sub.add_parser("show", help="Print Markdown overview of timeline")
    sub.add_parser("render", help="Re-render HTML board from current state")

    p_seeds = sub.add_parser("seeds", help="Show History Seeds")
    p_seeds.add_argument("--random", action="store_true", help="Pick one random History Seed")

    sub.add_parser("rules", help="Show Microscope quick reference")

    # Setup commands
    p_bp = sub.add_parser("big-picture", help="Set Big Picture one-sentence concept")
    p_bp.add_argument("--sentence", required=True)

    p_bk = sub.add_parser("bookends", help="Set Start and End Bookend Periods")
    p_bk.add_argument("--start-title", required=True)
    p_bk.add_argument("--start-desc", required=True)
    p_bk.add_argument("--start-tone", required=True, choices=["light", "dark"])
    p_bk.add_argument("--start-reason", default="")
    p_bk.add_argument("--end-title", required=True)
    p_bk.add_argument("--end-desc", required=True)
    p_bk.add_argument("--end-tone", required=True, choices=["light", "dark"])
    p_bk.add_argument("--end-reason", default="")

    p_pa = sub.add_parser("palette-add", help="Add a Yes or No item to the Palette")
    p_pa.add_argument("--player", required=True)
    p_pa.add_argument("--kind", required=True, choices=["yes", "no"])
    p_pa.add_argument("--text", required=True)

    p_pp = sub.add_parser("palette-pass", help="Pass on adding to the Palette (finishes Palette step)")
    p_pp.add_argument("--player", required=True)

    # Play commands
    p_foc = sub.add_parser("focus", help="Lens declares a new Focus")
    p_foc.add_argument("--player", required=True)
    p_foc.add_argument("--topic", required=True)
    p_foc.add_argument("--notes", default="")

    p_per = sub.add_parser("add-period", help="Create a new Period between two Periods")
    p_per.add_argument("--player", required=True)
    p_per.add_argument("--title", required=True)
    p_per.add_argument("--desc", required=True)
    p_per.add_argument("--tone", required=True, choices=["light", "dark"])
    p_per.add_argument("--reason", required=True)
    p_per.add_argument("--after", dest="after_id")
    p_per.add_argument("--before", dest="before_id")
    p_per.add_argument("--nested", action="store_true", help="Lens starts a nested Period+Event turn")

    p_ev = sub.add_parser("add-event", help="Create a new Event inside a Period")
    p_ev.add_argument("--player", required=True)
    p_ev.add_argument("--period", required=True)
    p_ev.add_argument("--title", required=True)
    p_ev.add_argument("--desc", required=True)
    p_ev.add_argument("--outcome", required=True)
    p_ev.add_argument("--tone", required=True, choices=["light", "dark"])
    p_ev.add_argument("--reason", required=True)
    p_ev.add_argument("--after", dest="after_id")
    p_ev.add_argument("--before", dest="before_id")
    p_ev.add_argument("--nested", action="store_true", help="Lens starts a nested Event+Scene turn")
    p_ev.add_argument("--legacy-tag")

    p_ds = sub.add_parser("dictate-scene", help="Create a Dictated Scene inside an Event")
    p_ds.add_argument("--player", required=True)
    p_ds.add_argument("--event", required=True)
    p_ds.add_argument("--question", required=True)
    p_ds.add_argument("--stage", required=True)
    p_ds.add_argument("--facts", default="")
    p_ds.add_argument("--answer", required=True)
    p_ds.add_argument("--tone", required=True, choices=["light", "dark"])
    p_ds.add_argument("--reason", required=True)
    p_ds.add_argument("--after", dest="after_id")
    p_ds.add_argument("--before", dest="before_id")
    p_ds.add_argument("--legacy-tag")

    p_ss = sub.add_parser("start-scene", help="Start a Played Scene inside an Event")
    p_ss.add_argument("--player", required=True)
    p_ss.add_argument("--event", required=True)
    p_ss.add_argument("--question", required=True)
    p_ss.add_argument("--stage", required=True)
    p_ss.add_argument("--facts", default="")
    p_ss.add_argument("--require", nargs="*", default=[])
    p_ss.add_argument("--ban", nargs="*", default=[])
    p_ss.add_argument("--after", dest="after_id")
    p_ss.add_argument("--before", dest="before_id")

    p_sc = sub.add_parser("scene-cast", help="Pick a character for the active Played Scene")
    p_sc.add_argument("--player", required=True)
    p_sc.add_argument("--character", required=True)
    p_sc.add_argument("--time", action="store_true")
    p_sc.add_argument("--background", action="store_true")

    p_st = sub.add_parser("scene-thought", help="Reveal character thought in active Played Scene")
    p_st.add_argument("--player", required=True)
    p_st.add_argument("--thought", required=True)

    p_sl = sub.add_parser("scene-log", help="Log dialogue/action/perception during active Played Scene")
    p_sl.add_argument("--player", required=True)
    p_sl.add_argument("--kind", default="action", choices=["action", "dialogue", "perception", "thought", "system"])
    p_sl.add_argument("--character")
    p_sl.add_argument("--text", required=True)

    p_es = sub.add_parser("end-scene", help="Finish the active Played Scene with Answer & Tone")
    p_es.add_argument("--answer", default="")
    p_es.add_argument("--moot", action="store_true")
    p_es.add_argument("--tone", required=True, choices=["light", "dark"])
    p_es.add_argument("--reason", required=True)

    # Push commands
    p_ps = sub.add_parser("push-start", help="Open a Push creative conflict in the active Scene")
    p_ps.add_argument("--player", required=True)
    p_ps.add_argument("--reason", required=True)
    p_ps.add_argument("--original", required=True)
    p_ps.add_argument("--original-author")
    p_ps.add_argument("--counter")

    p_ppr = sub.add_parser("push-propose", help="Add a counter-proposal to the open Push")
    p_ppr.add_argument("--player", required=True)
    p_ppr.add_argument("--text", required=True)

    p_pv = sub.add_parser("push-vote", help="Cast finger vote or Fist of Solidarity on open Push")
    p_pv.add_argument("--player", required=True)
    p_pv.add_argument("--vote", nargs="*", help="proposal_id=fingers (1-5), up to 2")
    p_pv.add_argument("--rock", action="store_true", help="Fist of Solidarity")

    p_pres = sub.add_parser("push-resolve", help="Tally votes and resolve the open Push")
    p_pres.add_argument("--mode", default="play", choices=["narrate", "play"])

    # Legacy commands
    p_lp = sub.add_parser("legacy-pick", help="Choose a Legacy at the end of a Focus")
    p_lp.add_argument("--player", required=True)
    p_lp.add_argument("--name", required=True)
    p_lp.add_argument("--desc", default="")
    p_lp.add_argument("--adopt-by")

    sub.add_parser("export-deck", help="Output JSON chronological deck of all cards")

    args = parser.parse_args(argv)
    board_path = None if args.no_board else args.board

    try:
        if args.cmd == "seeds":
            if args.random:
                print(random.choice(HISTORY_SEEDS))
            else:
                print("=== QUICK START HISTORY SEEDS ===")
                for i, s in enumerate(QUICK_START_SEEDS, 1):
                    print(f"{i}. {s['title']}")
                    for q in s["questions"]:
                        print(f"   - {q}")
                print("\n=== 21 HISTORY SEEDS ===")
                for i, s in enumerate(HISTORY_SEEDS, 1):
                    print(f"{i:2d}. {s}")
            return 0

        if args.cmd == "rules":
            for sec, items in QUICK_REFERENCE.items():
                print(f"=== {sec.upper().replace('_', ' ')} ===")
                for it in items:
                    print(f"  {it}")
                print()
            return 0

        if args.cmd == "new":
            game = new_game(args.title, args.players, two_player_extended=not args.standard_2p)
            _sync_outputs(game, args.state, board_path)
            _print_status(game)
            return 0

        if not args.state.exists():
            print(f"No game state found at {args.state}. Run 'new' first.", file=sys.stderr)
            return 1
        game = load_game(args.state)

        if args.cmd == "status":
            _print_status(game)
            return 0
        if args.cmd == "show":
            print(render_markdown(game))
            return 0
        if args.cmd == "render":
            if board_path:
                write_html_board(game, board_path)
                print(f"Rendered board to {board_path}")
            return 0
        if args.cmd == "export-deck":
            print(json.dumps(export_chronological_deck(game), indent=2))
            return 0

        warnings: list[str] = []
        if args.cmd == "big-picture":
            set_big_picture(game, args.sentence)
        elif args.cmd == "bookends":
            set_bookends(
                game,
                args.start_title,
                args.start_desc,
                args.start_tone,
                args.start_reason,
                args.end_title,
                args.end_desc,
                args.end_tone,
                args.end_reason,
            )
        elif args.cmd == "palette-add":
            palette_add(game, args.player, args.kind, args.text)
        elif args.cmd == "palette-pass":
            palette_pass(game, args.player)
        elif args.cmd == "focus":
            start_focus(game, args.player, args.topic, args.notes)
        elif args.cmd == "add-period":
            _, per, warnings = add_period(
                game, args.player, args.title, args.desc, args.tone, args.reason,
                after_period_id=args.after_id, before_period_id=args.before_id, start_nested=args.nested,
            )
            print(f"Created Period {per.id}: {per.title}")
        elif args.cmd == "add-event":
            _, ev, warnings = add_event(
                game, args.player, args.period, args.title, args.desc, args.outcome, args.tone, args.reason,
                after_event_id=args.after_id, before_event_id=args.before_id,
                start_nested=args.nested, legacy_tag=args.legacy_tag,
            )
            print(f"Created Event {ev.id}: {ev.title}")
        elif args.cmd == "dictate-scene":
            _, sc, warnings = dictate_scene(
                game, args.player, args.event, args.question, args.stage, args.facts, args.answer,
                args.tone, args.reason, after_scene_id=args.after_id, before_scene_id=args.before_id,
                legacy_tag=args.legacy_tag,
            )
            print(f"Created Dictated Scene {sc.id}: {sc.question}")
        elif args.cmd == "start-scene":
            _, sc, warnings = start_played_scene(
                game, args.player, args.event, args.question, args.stage, args.facts,
                required_characters=args.require, banned_characters=args.ban,
                after_scene_id=args.after_id, before_scene_id=args.before_id,
            )
            print(f"Started Played Scene {sc.id}: {sc.question}")
        elif args.cmd == "scene-cast":
            scene_pick_character(game, args.player, args.character, is_time=args.time, stay_in_background=args.background)
        elif args.cmd == "scene-thought":
            scene_reveal_thought(game, args.player, args.thought)
        elif args.cmd == "scene-log":
            scene_log(game, args.player, args.text, kind=args.kind, character=args.character)
        elif args.cmd == "end-scene":
            _, sc = end_played_scene(game, args.answer, args.tone, args.reason, moot=args.moot)
            print(f"Completed Scene {sc.id} ({sc.tone})")
        elif args.cmd == "push-start":
            _, push = start_push(game, args.player, args.reason, args.original, args.counter, args.original_author)
            print(f"Opened Push {push.id} with {len(push.proposals)} proposal(s).")
            for pr in push.proposals:
                print(f"  {pr.id}: {pr.text} (by {pr.proposer})")
        elif args.cmd == "push-propose":
            add_push_proposal(game, args.player, args.text)
        elif args.cmd == "push-vote":
            alloc: dict[str, int] = {}
            for item in args.vote or []:
                pid, cnt = item.split("=", 1)
                alloc[pid] = int(cnt)
            vote_push(game, args.player, allocations=alloc, fist_of_solidarity=args.rock)
        elif args.cmd == "push-resolve":
            _, winner, totals = resolve_push(game, resolution_mode=args.mode)
            print(f"Push winner ({winner.id}): {winner.text} | Totals: {totals}")
        elif args.cmd == "legacy-pick":
            choose_legacy(game, args.player, args.name, args.desc, adopt_dropped_by=args.adopt_by)

        _sync_outputs(game, args.state, board_path)
        for w in warnings:
            print(f"WARNING (Palette NO match): '{w}'", file=sys.stderr)
        _print_status(game)
        return 0

    except RuleError as exc:
        print(f"Rule Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
