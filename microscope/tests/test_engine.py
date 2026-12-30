"""Automated tests for the Microscope RPG engine, CLI, and board renderer."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from board_renderer import build_html_board, render_markdown
from cli import main as cli_main
from engine import (
    RuleError,
    add_event,
    add_period,
    choose_legacy,
    dictate_scene,
    end_played_scene,
    export_chronological_deck,
    load_game,
    new_game,
    palette_add,
    palette_pass,
    resolve_push,
    save_game,
    scene_log,
    scene_pick_character,
    scene_reveal_thought,
    set_big_picture,
    set_bookends,
    start_focus,
    start_played_scene,
    start_push,
    vote_push,
)


class MicroscopeEngineTests(unittest.TestCase):
    def _setup_two_player_ready(self):
        g = new_game("Stellar Diaspora", ["User", "Antigravity"], two_player_extended=True)
        set_big_picture(g, "Mankind leaves the sick Earth behind and spreads out to the stars.")
        set_bookends(
            g,
            start_title="Mankind Makes New Life Among Stars",
            start_desc="Earth is failing, but humanity unites to launch the colony fleets.",
            start_tone="light",
            start_tone_reason="Hope and unity in the face of crisis.",
            end_title="Humanity Stagnates Isolated & Alone",
            end_desc="Scattered across myriad star systems with no central identity, humanity fades.",
            end_tone="dark",
            end_tone_reason="Lonely decline without connection.",
        )
        palette_add(g, "User", "yes", "Aliens")
        palette_add(g, "Antigravity", "no", "Communication with aliens")
        palette_pass(g, "User")
        self.assertEqual(g.phase, "setup_first_pass")

        start_id = g.periods[0].id
        end_id = g.periods[1].id
        _, mid_per, _ = add_period(
            g,
            "User",
            "Mass Settlement of Alien Dyson-Sphere",
            "Colony ships converge on a vast ancient ring-habitat.",
            "light",
            "An awe-inspiring new home.",
            after_period_id=start_id,
        )
        self.assertEqual(g.periods[1].id, mid_per.id)
        self.assertEqual(g.periods[2].id, end_id)

        _, ev1, warnings = add_event(
            g,
            "Antigravity",
            mid_per.id,
            "Survey Ship Meadowlark Discovers Sphere",
            "The Meadowlark drops out of warp beside an impossible megastructure.",
            "The crew broadcasts coordinates back to the core worlds.",
            "light",
            "Triumphant discovery.",
        )
        self.assertEqual(warnings, [])
        self.assertEqual(g.phase, "play_declare_focus")
        return g, mid_per, ev1

    def test_full_2p_extended_cycle_with_nested_scene_push_and_legacy(self):
        g, mid_per, ev1 = self._setup_two_player_ready()
        self.assertEqual(g.current_lens(), "User")

        # User declares Focus
        start_focus(g, "User", "The Meadowlark Crew")
        self.assertEqual(g.phase, "play_turns")
        # AA-B-A-B-AA -> 5 slots
        self.assertEqual(len(g.turn_sequence), 5)

        # Slot 0 (User lens_open, nested Event -> Played Scene)
        _, ev_nested, _ = add_event(
            g,
            "User",
            mid_per.id,
            "Mutiny Aboard the Meadowlark",
            "Half the crew demands turning back before entering the Sphere.",
            "Captain Vance locks the bridge and takes the ship inside.",
            "dark",
            "Brother turns against brother.",
            before_event_id=ev1.id,
            start_nested=True,
        )
        self.assertEqual(g.turn_cursor, 0)

        # Nested Played Scene inside ev_nested
        _, sc, _ = start_played_scene(
            g,
            "User",
            ev_nested.id,
            "Why does the Captain risk everyone's life to enter the Sphere?",
            "Night watch on the Meadowlark bridge just before the lockdown.",
            required_characters=["Captain Vance"],
            banned_characters=["Aliens"],
        )
        # Reverse order: User is author, so Antigravity picks first, then User
        with self.assertRaises(RuleError):
            scene_pick_character(g, "User", "Captain Vance")
        scene_pick_character(g, "Antigravity", "Chief Engineer Mora")
        scene_pick_character(g, "User", "Captain Vance")

        # Reverse order thoughts
        scene_reveal_thought(g, "Antigravity", "Mora thinks Vance is hiding orders from Earth.")
        scene_reveal_thought(g, "User", "Vance knows Earth's sun is already dying.")

        scene_log(g, "Antigravity", "Mora slams the bulkhead override.", kind="action")
        scene_log(g, "User", "Vance watches the Sphere's outer gate iris open.", kind="perception")

        # Push test
        _, push = start_push(
            g,
            "Antigravity",
            "What the outer gate actually looks like",
            "The gate irises open smoothly.",
            counter_idea="The gate is shattered, revealing ancient battle scars.",
            original_author="User",
        )
        p0, p1 = push.proposals[0].id, push.proposals[1].id
        vote_push(g, "User", allocations={p0: 2})
        vote_push(g, "Antigravity", allocations={p1: 4})
        _, winner, _ = resolve_push(g, resolution_mode="play")
        self.assertEqual(winner.id, p1)

        end_played_scene(
            g,
            answer="Earth's sun is failing faster than anyone knows; the Sphere is humanity's only ark.",
            tone="light",
            tone_reason="Desperate act born of selfless resolve.",
        )
        # Now cursor advances to slot 1 (Antigravity)
        self.assertEqual(g.turn_cursor, 1)
        self.assertEqual(g.current_player(), "Antigravity")

        # Slot 1: Antigravity dictates a scene
        dictate_scene(
            g,
            "Antigravity",
            ev1.id,
            "Who receives the Meadowlark's broadcast?",
            "Orbital relay around Titan, three months later.",
            "Meadowlark entered the Sphere.",
            "A corporate syndicate intercepts it and erases the public log.",
            "dark",
            "Hope is monopolized.",
        )
        self.assertEqual(g.turn_cursor, 2)

        # Slot 2: User
        add_period(
            g,
            "User",
            "Era of the Gate Barons",
            "Syndicates control access to the Sphere.",
            "dark",
            "Feudal monopoly.",
            after_period_id=mid_per.id,
        )
        # Slot 3: Antigravity
        dictate_scene(
            g,
            "Antigravity",
            ev1.id,
            "Did Mora survive the lockdown?",
            "Medbay after docking.",
            "",
            "Yes, she becomes the Sphere's first chronicler.",
            "light",
            "Survival and purpose.",
        )
        # Slot 4: User (lens_close)
        add_event(
            g,
            "User",
            mid_per.id,
            "Vance Vanishes Into the Core",
            "Vance walks into the central spire alone.",
            "He never returns, leaving only his logbook.",
            "dark",
            "Lonely disappearance.",
        )
        self.assertEqual(g.phase, "play_legacy_choose")
        self.assertEqual(g.current_player(), "Antigravity")

        # Legacy choose -> Legacy explore -> New Lens (Antigravity)
        choose_legacy(g, "Antigravity", "Vance's Logbook", "The hidden record of Earth's true fate.")
        self.assertEqual(g.phase, "play_legacy_explore")
        dictate_scene(
            g,
            "Antigravity",
            ev1.id,
            "Who preserves Vance's Logbook during the Gate Baron era?",
            "Hidden vault in New Geneva.",
            "",
            "Mora's apprentices copy it by hand in secret.",
            "light",
            "Truth endures.",
            legacy_tag="Vance's Logbook",
        )
        self.assertEqual(g.phase, "play_declare_focus")
        self.assertEqual(g.current_lens(), "Antigravity")

        # Persistence & rendering checks
        deck = export_chronological_deck(g)
        self.assertGreaterEqual(len(deck), 7)
        md = render_markdown(g)
        self.assertIn("Stellar Diaspora", md)
        html = build_html_board(g)
        self.assertIn("Mankind Makes New Life Among Stars", html)
        self.assertIn("Vance&#x27;s Logbook" if False else "Vance's Logbook", html)

    def test_rule_validations(self):
        g, mid_per, ev1 = self._setup_two_player_ready()
        start_focus(g, "User", "Testing Rules")
        # Cannot place period before Start
        with self.assertRaises(RuleError):
            add_period(g, "User", "Before", "No", "light", "No", before_period_id=g.periods[0].id)
        # Cannot place period after End
        with self.assertRaises(RuleError):
            add_period(g, "User", "After", "No", "light", "No", after_period_id=g.periods[-1].id)
        # Cannot require >2 chars
        with self.assertRaises(RuleError):
            start_played_scene(
                g, "User", ev1.id, "Q?", "Stage", required_characters=["A", "B", "C"]
            )
        # Event must declare visible outcome
        with self.assertRaises(RuleError):
            add_event(g, "User", mid_per.id, "Cliffhanger", "Hero draws sword.", "", "light", "No outcome")
        # Palette NO check triggers soft warning
        _, _, warnings = add_event(
            g,
            "User",
            mid_per.id,
            "First Contact",
            "Communication with aliens begins over radio.",
            "Peace treaty signed.",
            "light",
            "Unity.",
        )
        self.assertIn("Communication with aliens", warnings)

    def test_cli_roundtrip_and_board_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_file = Path(tmp) / "game.json"
            board_file = Path(tmp) / "board.html"
            rc = cli_main(["--state", str(state_file), "--board", str(board_file), "new", "--title", "CLI Test", "--players", "User", "Antigravity"])
            self.assertEqual(rc, 0)
            self.assertTrue(state_file.exists())
            self.assertTrue(board_file.exists())

            rc = cli_main(["--state", str(state_file), "--board", str(board_file), "big-picture", "--sentence", "Dragons rule until magic fades."])
            self.assertEqual(rc, 0)
            loaded = load_game(state_file)
            self.assertEqual(loaded.phase, "setup_bookends")

            save_game(loaded, state_file)
            self.assertEqual(cli_main(["--state", str(state_file), "--board", str(board_file), "seeds", "--random"]), 0)


if __name__ == "__main__":
    unittest.main()
