"""Core game state and rule engine for Microscope RPG."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional

Tone = Literal["light", "dark"]
Phase = Literal[
    "setup_big_picture",
    "setup_bookends",
    "setup_palette",
    "setup_first_pass",
    "play_declare_focus",
    "play_turns",
    "play_legacy_choose",
    "play_legacy_explore",
]


def _uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class PaletteItem:
    id: str
    kind: Literal["yes", "no"]
    text: str
    author: str
    round_num: int


@dataclass
class SceneCharacter:
    player: str
    character: str
    is_time: bool = False
    stay_in_background: bool = False
    thought: Optional[str] = None


@dataclass
class SceneLogEntry:
    id: str
    speaker: str
    character: Optional[str]
    kind: Literal["action", "dialogue", "perception", "thought", "push", "system"]
    text: str
    timestamp: str = field(default_factory=_now_iso)


@dataclass
class PushProposal:
    id: str
    proposer: str
    text: str
    is_original: bool = False


@dataclass
class PushSession:
    id: str
    trigger_reason: str
    status: Literal["open", "resolved"]
    proposals: list[PushProposal] = field(default_factory=list)
    votes: dict[str, dict[str, int]] = field(default_factory=dict)  # voter -> {proposal_id: 1..5} or {"__rock__": 1}
    rock_voters: list[str] = field(default_factory=list)
    winner_id: Optional[str] = None
    resolution_mode: Optional[Literal["narrate", "play"]] = None


@dataclass
class Scene:
    id: str
    title: str  # Short label or Question summary
    question: str
    mode: Literal["played", "dictated"]
    author: str
    focus: Optional[str]
    stage: str = ""
    established_facts: str = ""
    required_characters: list[str] = field(default_factory=list)
    banned_characters: list[str] = field(default_factory=list)
    cast: list[SceneCharacter] = field(default_factory=list)
    logs: list[SceneLogEntry] = field(default_factory=list)
    active_push: Optional[PushSession] = None
    push_history: list[PushSession] = field(default_factory=list)
    answer: Optional[str] = None
    moot: bool = False
    tone: Optional[Tone] = None
    tone_reason: str = ""
    status: Literal["setup_cast", "setup_thoughts", "playing", "completed"] = "completed"
    legacy_tag: Optional[str] = None
    created_at: str = field(default_factory=_now_iso)


@dataclass
class Event:
    id: str
    title: str
    description: str
    outcome: str
    tone: Tone
    tone_reason: str
    author: str
    focus: Optional[str]
    legacy_tag: Optional[str] = None
    scenes: list[Scene] = field(default_factory=list)
    created_at: str = field(default_factory=_now_iso)


@dataclass
class Period:
    id: str
    title: str
    description: str
    tone: Tone
    tone_reason: str
    author: str
    focus: Optional[str] = None
    is_bookend: Optional[Literal["start", "end"]] = None
    events: list[Event] = field(default_factory=list)
    created_at: str = field(default_factory=_now_iso)


@dataclass
class Legacy:
    id: str
    name: str
    holder: str
    origin_focus: str
    description: str = ""
    created_at: str = field(default_factory=_now_iso)


@dataclass
class FocusRecord:
    number: int
    topic: str
    lens: str
    notes: str = ""
    created_at: str = field(default_factory=_now_iso)


@dataclass
class GameState:
    id: str
    title: str
    players: list[str]
    two_player_extended: bool = True
    phase: Phase = "setup_big_picture"
    big_picture: str = ""
    palette_yes: list[PaletteItem] = field(default_factory=list)
    palette_no: list[PaletteItem] = field(default_factory=list)
    palette_round: int = 1
    palette_acted_in_round: list[str] = field(default_factory=list)
    first_pass_done: list[str] = field(default_factory=list)
    periods: list[Period] = field(default_factory=list)
    lens_index: int = 0
    focus_number: int = 0
    current_focus: Optional[str] = None
    focus_history: list[FocusRecord] = field(default_factory=list)
    turn_sequence: list[dict[str, Any]] = field(default_factory=list)
    turn_cursor: int = 0
    legacies: list[Legacy] = field(default_factory=list)
    active_scene_loc: Optional[dict[str, str]] = None  # {"period_id": ..., "event_id": ..., "scene_id": ...}
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)

    def current_lens(self) -> str:
        return self.players[self.lens_index % len(self.players)]

    def player_to_right_of_lens(self) -> str:
        return self.players[(self.lens_index - 1) % len(self.players)]

    def player_to_left_of_lens(self) -> str:
        return self.players[(self.lens_index + 1) % len(self.players)]

    def current_turn_slot(self) -> Optional[dict[str, Any]]:
        if self.phase != "play_turns" or not self.turn_sequence:
            return None
        if self.turn_cursor >= len(self.turn_sequence):
            return None
        return self.turn_sequence[self.turn_cursor]

    def current_player(self) -> Optional[str]:
        if self.phase == "play_declare_focus":
            return self.current_lens()
        if self.phase == "play_turns":
            slot = self.current_turn_slot()
            return slot["player"] if slot else None
        if self.phase in ("play_legacy_choose", "play_legacy_explore"):
            return self.player_to_right_of_lens()
        return None


class RuleError(ValueError):
    """Raised when an action violates Microscope rules or current game phase."""


def _validate_tone(tone: str) -> Tone:
    t = tone.strip().lower()
    if t not in ("light", "dark"):
        raise RuleError(f"Tone must be 'light' or 'dark', got {tone!r}.")
    return t  # type: ignore[return-value]


def _check_player(game: GameState, player: str) -> str:
    for p in game.players:
        if p.lower() == player.strip().lower():
            return p
    raise RuleError(f"Unknown player {player!r}. Valid players: {', '.join(game.players)}")


def _check_palette_no(game: GameState, *texts: str) -> list[str]:
    """Return any Palette NO terms that appear as exact substrings (soft warning/check)."""
    combined = " ".join(t.lower() for t in texts if t)
    hits = []
    for item in game.palette_no:
        term = item.text.strip().lower()
        if term and term in combined:
            hits.append(item.text)
    return hits


def new_game(
    title: str,
    players: list[str],
    two_player_extended: bool = True,
) -> GameState:
    clean_players = [p.strip() for p in players if p.strip()]
    if not (2 <= len(clean_players) <= 5):
        raise RuleError("Microscope supports 2 to 5 players (3-4 recommended, 2 with extended Focus option).")
    if len(set(p.lower() for p in clean_players)) != len(clean_players):
        raise RuleError("Player names must be unique.")
    return GameState(
        id=_uid("game"),
        title=title.strip() or "Untitled History",
        players=clean_players,
        two_player_extended=two_player_extended and len(clean_players) == 2,
    )


def set_big_picture(game: GameState, sentence: str) -> GameState:
    if game.phase != "setup_big_picture":
        raise RuleError(f"Cannot set Big Picture during phase {game.phase}.")
    clean = sentence.strip()
    if not clean:
        raise RuleError("Big Picture cannot be empty.")
    game.big_picture = clean
    game.phase = "setup_bookends"
    game.updated_at = _now_iso()
    return game


def set_bookends(
    game: GameState,
    start_title: str,
    start_desc: str,
    start_tone: str,
    start_tone_reason: str,
    end_title: str,
    end_desc: str,
    end_tone: str,
    end_tone_reason: str,
) -> GameState:
    if game.phase != "setup_bookends":
        raise RuleError(f"Cannot set Bookends during phase {game.phase}.")
    st = _validate_tone(start_tone)
    et = _validate_tone(end_tone)
    start_period = Period(
        id=_uid("per"),
        title=start_title.strip(),
        description=start_desc.strip(),
        tone=st,
        tone_reason=start_tone_reason.strip() or f"Agreed {st} starting bookend.",
        author="Group",
        is_bookend="start",
    )
    end_period = Period(
        id=_uid("per"),
        title=end_title.strip(),
        description=end_desc.strip(),
        tone=et,
        tone_reason=end_tone_reason.strip() or f"Agreed {et} ending bookend.",
        author="Group",
        is_bookend="end",
    )
    game.periods = [start_period, end_period]
    game.phase = "setup_palette"
    game.palette_round = 1
    game.palette_acted_in_round = []
    game.updated_at = _now_iso()
    return game


def palette_add(game: GameState, player: str, kind: Literal["yes", "no"], text: str) -> GameState:
    if game.phase != "setup_palette":
        raise RuleError(f"Cannot edit Palette during phase {game.phase}.")
    p = _check_player(game, player)
    if p in game.palette_acted_in_round:
        raise RuleError(f"{p} already took a Palette turn in round {game.palette_round}.")
    clean = text.strip()
    if not clean:
        raise RuleError("Palette item text cannot be empty.")
    item = PaletteItem(id=_uid("pal"), kind=kind, text=clean, author=p, round_num=game.palette_round)
    if kind == "yes":
        game.palette_yes.append(item)
    elif kind == "no":
        game.palette_no.append(item)
    else:
        raise RuleError("Palette kind must be 'yes' or 'no'.")
    game.palette_acted_in_round.append(p)
    if len(game.palette_acted_in_round) == len(game.players):
        game.palette_round += 1
        game.palette_acted_in_round = []
    game.updated_at = _now_iso()
    return game


def palette_pass(game: GameState, player: str) -> GameState:
    """When any player passes on adding to the Palette, Palette setup ends."""
    if game.phase != "setup_palette":
        raise RuleError(f"Cannot pass Palette during phase {game.phase}.")
    _check_player(game, player)
    game.phase = "setup_first_pass"
    game.first_pass_done = []
    game.updated_at = _now_iso()
    return game


def _find_period(game: GameState, period_id: str) -> tuple[int, Period]:
    for idx, per in enumerate(game.periods):
        if per.id == period_id:
            return idx, per
    raise RuleError(f"Period {period_id!r} not found.")


def _find_event(game: GameState, event_id: str) -> tuple[Period, int, Event]:
    for per in game.periods:
        for idx, ev in enumerate(per.events):
            if ev.id == event_id:
                return per, idx, ev
    raise RuleError(f"Event {event_id!r} not found.")


def _find_scene(game: GameState, scene_id: str) -> tuple[Period, Event, int, Scene]:
    for per in game.periods:
        for ev in per.events:
            for idx, sc in enumerate(ev.scenes):
                if sc.id == scene_id:
                    return per, ev, idx, sc
    raise RuleError(f"Scene {scene_id!r} not found.")


def _build_turn_sequence(game: GameState) -> list[dict[str, Any]]:
    """Build turn slots for one Focus round."""
    n = len(game.players)
    order = [game.players[(game.lens_index + i) % n] for i in range(n)]
    lens = order[0]
    if n == 2 and game.two_player_extended:
        other = order[1]
        return [
            {"player": lens, "role": "lens_open", "allow_nested": True, "nested_used": False},
            {"player": other, "role": "turn", "allow_nested": False, "nested_used": False},
            {"player": lens, "role": "turn", "allow_nested": False, "nested_used": False},
            {"player": other, "role": "turn", "allow_nested": False, "nested_used": False},
            {"player": lens, "role": "lens_close", "allow_nested": True, "nested_used": False},
        ]
    slots = [{"player": lens, "role": "lens_open", "allow_nested": True, "nested_used": False}]
    for p in order[1:]:
        slots.append({"player": p, "role": "turn", "allow_nested": False, "nested_used": False})
    slots.append({"player": lens, "role": "lens_close", "allow_nested": True, "nested_used": False})
    return slots


def _advance_turn_after_creation(game: GameState, player: str, nested_parent_id: Optional[str] = None) -> None:
    if game.phase == "setup_first_pass":
        if player not in game.first_pass_done:
            game.first_pass_done.append(player)
        if len(game.first_pass_done) == len(game.players):
            game.phase = "play_declare_focus"
        return

    if game.phase == "play_turns":
        slot = game.current_turn_slot()
        if not slot:
            raise RuleError("No active turn slot.")
        if slot["player"] != player:
            raise RuleError(f"It is {slot['player']}'s turn, not {player}'s.")
        # If Lens is doing nested second card (handled explicitly via nest_into or auto-advance)
        if nested_parent_id is not None:
            # Completing the second half of a nested Lens turn
            slot["nested_pending_parent"] = None
            slot["nested_used"] = True
            game.turn_cursor += 1
        elif slot.get("nested_pending_parent"):
            # Wait: shouldn't happen unless nested second turn wasn't tagged
            slot["nested_pending_parent"] = None
            slot["nested_used"] = True
            game.turn_cursor += 1
        else:
            game.turn_cursor += 1

        if game.turn_cursor >= len(game.turn_sequence):
            game.phase = "play_legacy_choose"


def _assert_can_create(game: GameState, player: str, kind: Literal["period", "event", "scene"]) -> str:
    p = _check_player(game, player)
    if game.active_scene_loc is not None:
        raise RuleError("Finish the active Scene before creating new history cards.")
    if game.phase == "setup_first_pass":
        if p in game.first_pass_done:
            raise RuleError(f"{p} already made a First Pass card.")
        if kind == "scene":
            raise RuleError("First Pass only allows creating a Period or an Event (not a Scene).")
        return p
    if game.phase == "play_turns":
        slot = game.current_turn_slot()
        if not slot or slot["player"] != p:
            expected = slot["player"] if slot else "nobody"
            raise RuleError(f"It is currently {expected}'s turn, not {p}'s.")
        return p
    if game.phase == "play_legacy_explore":
        expected = game.player_to_right_of_lens()
        if p != expected:
            raise RuleError(f"Only {expected} may explore a Legacy right now.")
        if kind not in ("event", "scene"):
            raise RuleError("Exploring a Legacy must create an Event or a Dictated Scene (not a Period).")
        return p
    raise RuleError(f"Cannot create {kind} during phase {game.phase}.")


def start_focus(game: GameState, player: str, topic: str, notes: str = "") -> GameState:
    if game.phase != "play_declare_focus":
        raise RuleError(f"Cannot declare Focus during phase {game.phase}.")
    p = _check_player(game, player)
    lens = game.current_lens()
    if p != lens:
        raise RuleError(f"Only the current Lens ({lens}) can declare the Focus.")
    clean = topic.strip()
    if not clean:
        raise RuleError("Focus topic cannot be empty.")
    game.focus_number += 1
    game.current_focus = clean
    game.focus_history.append(
        FocusRecord(number=game.focus_number, topic=clean, lens=lens, notes=notes.strip())
    )
    game.turn_sequence = _build_turn_sequence(game)
    game.turn_cursor = 0
    game.phase = "play_turns"
    game.updated_at = _now_iso()
    return game


def add_period(
    game: GameState,
    player: str,
    title: str,
    description: str,
    tone: str,
    tone_reason: str,
    after_period_id: Optional[str] = None,
    before_period_id: Optional[str] = None,
    start_nested: bool = False,
) -> tuple[GameState, Period, list[str]]:
    p = _assert_can_create(game, player, "period")
    if len(game.periods) < 2:
        raise RuleError("Bookend Periods must exist before adding Periods.")
    t = _validate_tone(tone)

    # Determine insertion index (must be strictly between Start (0) and End (len-1))
    if after_period_id and before_period_id:
        idx_a, _ = _find_period(game, after_period_id)
        idx_b, _ = _find_period(game, before_period_id)
        if idx_b != idx_a + 1:
            raise RuleError("Periods must be inserted between two adjacent Periods.")
        insert_idx = idx_b
    elif after_period_id:
        idx_a, per_a = _find_period(game, after_period_id)
        if per_a.is_bookend == "end" or idx_a >= len(game.periods) - 1:
            raise RuleError("Cannot place a Period after the Ending Bookend Period.")
        insert_idx = idx_a + 1
    elif before_period_id:
        idx_b, per_b = _find_period(game, before_period_id)
        if per_b.is_bookend == "start" or idx_b <= 0:
            raise RuleError("Cannot place a Period before the Starting Bookend Period.")
        insert_idx = idx_b
    else:
        raise RuleError("Specify after_period_id or before_period_id to place the Period chronologically.")

    if start_nested:
        slot = game.current_turn_slot()
        if not slot or not slot["allow_nested"]:
            raise RuleError("Only the Lens on their opening or closing turn may start a nested pair.")

    warnings = _check_palette_no(game, title, description)
    period = Period(
        id=_uid("per"),
        title=title.strip(),
        description=description.strip(),
        tone=t,
        tone_reason=tone_reason.strip(),
        author=p,
        focus=game.current_focus if game.phase == "play_turns" else None,
    )
    game.periods.insert(insert_idx, period)

    if start_nested:
        slot = game.current_turn_slot()
        assert slot is not None
        slot["nested_pending_parent"] = {"kind": "period", "id": period.id}
    else:
        _advance_turn_after_creation(game, p)
    game.updated_at = _now_iso()
    return game, period, warnings


def add_event(
    game: GameState,
    player: str,
    period_id: str,
    title: str,
    description: str,
    outcome: str,
    tone: str,
    tone_reason: str,
    after_event_id: Optional[str] = None,
    before_event_id: Optional[str] = None,
    start_nested: bool = False,
    legacy_tag: Optional[str] = None,
) -> tuple[GameState, Event, list[str]]:
    p = _assert_can_create(game, player, "event")
    if not outcome.strip():
        raise RuleError("Microscope requires Events to declare their visible outcome, not just a starting situation.")
    t = _validate_tone(tone)
    _, period = _find_period(game, period_id)

    slot = game.current_turn_slot()
    nested_parent = slot.get("nested_pending_parent") if slot else None
    completing_nested = False
    if nested_parent:
        if nested_parent["kind"] != "period" or nested_parent["id"] != period_id:
            raise RuleError(f"Lens nested turn must place this Event inside Period {nested_parent['id']}.")
        if start_nested:
            raise RuleError("Cannot chain three nested levels (Period -> Event -> Scene) on one turn.")
        completing_nested = True
    elif start_nested:
        if not slot or not slot["allow_nested"]:
            raise RuleError("Only the Lens on their opening or closing turn may start a nested pair.")

    if after_event_id and before_event_id:
        raise RuleError("Specify either after_event_id or before_event_id, not both.")
    if after_event_id:
        idx = next((i for i, e in enumerate(period.events) if e.id == after_event_id), None)
        if idx is None:
            raise RuleError(f"Event {after_event_id!r} not in Period {period_id!r}.")
        insert_idx = idx + 1
    elif before_event_id:
        idx = next((i for i, e in enumerate(period.events) if e.id == before_event_id), None)
        if idx is None:
            raise RuleError(f"Event {before_event_id!r} not in Period {period_id!r}.")
        insert_idx = idx
    else:
        insert_idx = len(period.events)

    warnings = _check_palette_no(game, title, description, outcome)
    event = Event(
        id=_uid("ev"),
        title=title.strip(),
        description=description.strip(),
        outcome=outcome.strip(),
        tone=t,
        tone_reason=tone_reason.strip(),
        author=p,
        focus=game.current_focus if game.phase == "play_turns" else None,
        legacy_tag=legacy_tag,
    )
    period.events.insert(insert_idx, event)

    if game.phase == "play_legacy_explore":
        _finish_legacy_explore(game)
    elif start_nested:
        assert slot is not None
        slot["nested_pending_parent"] = {"kind": "event", "id": event.id}
    elif completing_nested:
        _advance_turn_after_creation(game, p, nested_parent_id=period_id)
    else:
        _advance_turn_after_creation(game, p)

    game.updated_at = _now_iso()
    return game, event, warnings


def dictate_scene(
    game: GameState,
    player: str,
    event_id: str,
    question: str,
    stage: str,
    established_facts: str,
    answer: str,
    tone: str,
    tone_reason: str,
    after_scene_id: Optional[str] = None,
    before_scene_id: Optional[str] = None,
    legacy_tag: Optional[str] = None,
) -> tuple[GameState, Scene, list[str]]:
    p = _assert_can_create(game, player, "scene")
    t = _validate_tone(tone)
    period, event, _ = _find_event_tuple(game, event_id)

    slot = game.current_turn_slot()
    nested_parent = slot.get("nested_pending_parent") if slot else None
    completing_nested = False
    if nested_parent:
        if nested_parent["kind"] != "event" or nested_parent["id"] != event_id:
            raise RuleError(f"Lens nested turn must place this Scene inside Event {nested_parent['id']}.")
        completing_nested = True

    insert_idx = _resolve_scene_insert_idx(event, after_scene_id, before_scene_id)
    warnings = _check_palette_no(game, question, stage, answer)
    scene = Scene(
        id=_uid("sc"),
        title=question.strip(),
        question=question.strip(),
        mode="dictated",
        author=p,
        focus=game.current_focus if game.phase == "play_turns" else None,
        stage=stage.strip(),
        established_facts=established_facts.strip(),
        answer=answer.strip(),
        tone=t,
        tone_reason=tone_reason.strip(),
        status="completed",
        legacy_tag=legacy_tag,
    )
    event.scenes.insert(insert_idx, scene)

    if game.phase == "play_legacy_explore":
        _finish_legacy_explore(game)
    elif completing_nested:
        _advance_turn_after_creation(game, p, nested_parent_id=event_id)
    else:
        _advance_turn_after_creation(game, p)

    game.updated_at = _now_iso()
    return game, scene, warnings


def _find_event_tuple(game: GameState, event_id: str) -> tuple[Period, Event, int]:
    per, idx, ev = _find_event(game, event_id)
    return per, ev, idx


def _resolve_scene_insert_idx(
    event: Event, after_scene_id: Optional[str], before_scene_id: Optional[str]
) -> int:
    if after_scene_id and before_scene_id:
        raise RuleError("Specify either after_scene_id or before_scene_id, not both.")
    if after_scene_id:
        idx = next((i for i, s in enumerate(event.scenes) if s.id == after_scene_id), None)
        if idx is None:
            raise RuleError(f"Scene {after_scene_id!r} not in Event {event.id!r}.")
        return idx + 1
    if before_scene_id:
        idx = next((i for i, s in enumerate(event.scenes) if s.id == before_scene_id), None)
        if idx is None:
            raise RuleError(f"Scene {before_scene_id!r} not in Event {event.id!r}.")
        return idx
    return len(event.scenes)


def start_played_scene(
    game: GameState,
    player: str,
    event_id: str,
    question: str,
    stage: str,
    established_facts: str = "",
    required_characters: Optional[list[str]] = None,
    banned_characters: Optional[list[str]] = None,
    after_scene_id: Optional[str] = None,
    before_scene_id: Optional[str] = None,
) -> tuple[GameState, Scene, list[str]]:
    if game.phase == "play_legacy_explore":
        raise RuleError("Exploring a Legacy only permits an Event or a Dictated Scene (not a Played Scene).")
    p = _assert_can_create(game, player, "scene")
    req = [c.strip() for c in (required_characters or []) if c.strip()]
    ban = [c.strip() for c in (banned_characters or []) if c.strip()]
    if len(req) > 2:
        raise RuleError("You may require at most 2 characters.")
    if len(ban) > 2:
        raise RuleError("You may ban at most 2 characters.")

    period, event, _ = _find_event_tuple(game, event_id)
    slot = game.current_turn_slot()
    nested_parent = slot.get("nested_pending_parent") if slot else None
    if nested_parent and (nested_parent["kind"] != "event" or nested_parent["id"] != event_id):
        raise RuleError(f"Lens nested turn must place this Scene inside Event {nested_parent['id']}.")

    insert_idx = _resolve_scene_insert_idx(event, after_scene_id, before_scene_id)
    warnings = _check_palette_no(game, question, stage, " ".join(req))
    scene = Scene(
        id=_uid("sc"),
        title=question.strip(),
        question=question.strip(),
        mode="played",
        author=p,
        focus=game.current_focus,
        stage=stage.strip(),
        established_facts=established_facts.strip(),
        required_characters=req,
        banned_characters=ban,
        status="setup_cast",
    )
    event.scenes.insert(insert_idx, scene)
    game.active_scene_loc = {"period_id": period.id, "event_id": event.id, "scene_id": scene.id}
    game.updated_at = _now_iso()
    return game, scene, warnings


def scene_reverse_order(game: GameState, scene_author: str) -> list[str]:
    """Steps marked with reverse-arrow go around the table to the right, starting to the right of scene_author."""
    idx = game.players.index(scene_author)
    n = len(game.players)
    return [game.players[(idx - 1 - i) % n] for i in range(n)]


def get_active_scene(game: GameState) -> tuple[Period, Event, Scene]:
    if not game.active_scene_loc:
        raise RuleError("There is no active Scene in progress.")
    _, ev, _, sc = _find_scene(game, game.active_scene_loc["scene_id"])
    per, _ = _find_period(game, game.active_scene_loc["period_id"])
    return per, ev, sc


def scene_pick_character(
    game: GameState,
    player: str,
    character: str,
    is_time: bool = False,
    stay_in_background: bool = False,
) -> GameState:
    _, _, sc = get_active_scene(game)
    if sc.status != "setup_cast":
        raise RuleError(f"Scene is in {sc.status}, not setup_cast.")
    p = _check_player(game, player)
    order = scene_reverse_order(game, sc.author)
    expected = order[len(sc.cast)]
    if p != expected:
        raise RuleError(f"Reverse-order character pick: expected {expected}, got {p}.")
    if is_time and any(c.is_time for c in sc.cast):
        raise RuleError("Only one player in a Scene may play Time.")
    sc.cast.append(
        SceneCharacter(
            player=p,
            character=character.strip(),
            is_time=is_time,
            stay_in_background=stay_in_background,
        )
    )
    if len(sc.cast) == len(game.players):
        sc.status = "setup_thoughts"
    game.updated_at = _now_iso()
    return game


def scene_reveal_thought(game: GameState, player: str, thought: str) -> GameState:
    _, _, sc = get_active_scene(game)
    if sc.status != "setup_thoughts":
        raise RuleError(f"Scene is in {sc.status}, not setup_thoughts.")
    p = _check_player(game, player)
    order = scene_reverse_order(game, sc.author)
    pending = [c for c in sc.cast if c.thought is None]
    expected = order[len(sc.cast) - len(pending)]
    if p != expected:
        raise RuleError(f"Reverse-order thought reveal: expected {expected}, got {p}.")
    char_entry = next(c for c in sc.cast if c.player == p)
    char_entry.thought = thought.strip()
    if all(c.thought is not None for c in sc.cast):
        sc.status = "playing"
    game.updated_at = _now_iso()
    return game


def scene_log(
    game: GameState,
    speaker: str,
    text: str,
    kind: Literal["action", "dialogue", "perception", "thought", "push", "system"] = "action",
    character: Optional[str] = None,
) -> GameState:
    _, _, sc = get_active_scene(game)
    if sc.status != "playing":
        raise RuleError(f"Scene must be in 'playing' state to log play (currently {sc.status}).")
    p = _check_player(game, speaker)
    if character is None:
        own = next((c for c in sc.cast if c.player == p), None)
        character = own.character if own else None
    sc.logs.append(SceneLogEntry(id=_uid("log"), speaker=p, character=character, kind=kind, text=text.strip()))
    game.updated_at = _now_iso()
    return game


def start_push(
    game: GameState,
    proposer: str,
    reason: str,
    original_idea: str,
    counter_idea: Optional[str] = None,
    original_author: Optional[str] = None,
) -> tuple[GameState, PushSession]:
    _, _, sc = get_active_scene(game)
    if sc.status != "playing":
        raise RuleError("Can only Push while playing a Scene.")
    if sc.active_push is not None:
        raise RuleError("A Push is already open in this Scene.")
    p = _check_player(game, proposer)
    orig_owner = _check_player(game, original_author) if original_author else p
    proposals = [PushProposal(id=_uid("prop"), proposer=orig_owner, text=original_idea.strip(), is_original=True)]
    if counter_idea:
        proposals.append(PushProposal(id=_uid("prop"), proposer=p, text=counter_idea.strip(), is_original=False))
    push = PushSession(id=_uid("push"), trigger_reason=reason.strip(), status="open", proposals=proposals)
    sc.active_push = push
    game.updated_at = _now_iso()
    return game, push


def add_push_proposal(game: GameState, proposer: str, text: str) -> GameState:
    _, _, sc = get_active_scene(game)
    if not sc.active_push or sc.active_push.status != "open":
        raise RuleError("No open Push to add a proposal to.")
    p = _check_player(game, proposer)
    sc.active_push.proposals.append(PushProposal(id=_uid("prop"), proposer=p, text=text.strip(), is_original=False))
    game.updated_at = _now_iso()
    return game


def vote_push(
    game: GameState,
    voter: str,
    allocations: Optional[dict[str, int]] = None,
    fist_of_solidarity: bool = False,
) -> GameState:
    """Record finger vote: up to 2 different proposals, 1-5 fingers each, or Fist of Solidarity."""
    _, _, sc = get_active_scene(game)
    if not sc.active_push or sc.active_push.status != "open":
        raise RuleError("No open Push to vote on.")
    p = _check_player(game, voter)
    push = sc.active_push
    if fist_of_solidarity:
        if p not in push.rock_voters:
            push.rock_voters.append(p)
        push.votes.pop(p, None)
    else:
        alloc = allocations or {}
        if not (1 <= len(alloc) <= 2):
            raise RuleError("Vote for 1 or 2 different proposals (1-5 fingers each), or use Fist of Solidarity.")
        valid_ids = {pr.id for pr in push.proposals}
        for pid, fingers in alloc.items():
            if pid not in valid_ids:
                raise RuleError(f"Unknown proposal id {pid!r}.")
            if not (1 <= fingers <= 5):
                raise RuleError("Fingers per proposal must be between 1 and 5.")
        push.votes[p] = dict(alloc)
        if p in push.rock_voters:
            push.rock_voters.remove(p)
    game.updated_at = _now_iso()
    return game


def resolve_push(
    game: GameState,
    resolution_mode: Literal["narrate", "play"] = "play",
) -> tuple[GameState, PushProposal, dict[str, int]]:
    _, _, sc = get_active_scene(game)
    if not sc.active_push or sc.active_push.status != "open":
        raise RuleError("No open Push to resolve.")
    push = sc.active_push
    totals: dict[str, int] = {pr.id: 0 for pr in push.proposals}
    for alloc in push.votes.values():
        for pid, fingers in alloc.items():
            totals[pid] += fingers
    # Tie-breaker: player who went first in Scene setup wins (or closest in reverse order)
    order = scene_reverse_order(game, sc.author)
    order_rank = {name: i for i, name in enumerate(order)}

    winner = max(
        push.proposals,
        key=lambda pr: (totals[pr.id], -order_rank.get(pr.proposer, 999)),
    )
    push.winner_id = winner.id
    push.resolution_mode = resolution_mode
    push.status = "resolved"
    sc.push_history.append(push)
    sc.active_push = None
    sc.logs.append(
        SceneLogEntry(
            id=_uid("log"),
            speaker=winner.proposer,
            character=None,
            kind="push",
            text=f"Push resolved ({resolution_mode}): {winner.text} [votes: {totals}]",
        )
    )
    game.updated_at = _now_iso()
    return game, winner, totals


def end_played_scene(
    game: GameState,
    answer: Optional[str],
    tone: str,
    tone_reason: str,
    moot: bool = False,
) -> tuple[GameState, Scene]:
    _, ev, sc = get_active_scene(game)
    if sc.active_push is not None:
        raise RuleError("Resolve the open Push before ending the Scene.")
    t = _validate_tone(tone)
    if not moot and not (answer and answer.strip()):
        raise RuleError("Provide the Answer to the Scene's Question (or mark moot=True if failed).")
    sc.moot = moot
    sc.answer = "(Moot — Question unanswered)" if moot else answer.strip()  # type: ignore[union-attr]
    sc.tone = t
    sc.tone_reason = tone_reason.strip()
    sc.status = "completed"
    game.active_scene_loc = None

    slot = game.current_turn_slot()
    nested_parent = slot.get("nested_pending_parent") if slot else None
    if nested_parent:
        _advance_turn_after_creation(game, sc.author, nested_parent_id=ev.id)
    else:
        _advance_turn_after_creation(game, sc.author)

    game.updated_at = _now_iso()
    return game, sc


def choose_legacy(
    game: GameState,
    player: str,
    name: str,
    description: str = "",
    adopt_dropped_by: Optional[str] = None,
) -> GameState:
    if game.phase != "play_legacy_choose":
        raise RuleError(f"Cannot choose a Legacy during phase {game.phase}.")
    p = _check_player(game, player)
    expected = game.player_to_right_of_lens()
    if p != expected:
        raise RuleError(f"Only {expected} (to the right of Lens) chooses a Legacy now.")

    existing = next((lg for lg in game.legacies if lg.holder == p), None)
    if existing:
        if adopt_dropped_by:
            adopter = _check_player(game, adopt_dropped_by)
            if adopter == p:
                raise RuleError("Cannot adopt your own dropped Legacy.")
            adopter_old = next((lg for lg in game.legacies if lg.holder == adopter), None)
            if adopter_old:
                game.legacies.remove(adopter_old)
            existing.holder = adopter
        else:
            game.legacies.remove(existing)

    game.legacies.append(
        Legacy(
            id=_uid("leg"),
            name=name.strip(),
            holder=p,
            origin_focus=game.current_focus or "",
            description=description.strip(),
        )
    )
    game.phase = "play_legacy_explore"
    game.updated_at = _now_iso()
    return game


def _finish_legacy_explore(game: GameState) -> None:
    game.lens_index = (game.lens_index + 1) % len(game.players)
    game.current_focus = None
    game.turn_sequence = []
    game.turn_cursor = 0
    game.phase = "play_declare_focus"


def export_chronological_deck(game: GameState) -> list[dict[str, Any]]:
    """Return cards stacked in Microscope's chronological storage order."""
    deck: list[dict[str, Any]] = []
    for per in game.periods:
        deck.append(
            {
                "type": "period",
                "id": per.id,
                "title": per.title,
                "description": per.description,
                "tone": per.tone,
                "bookend": per.is_bookend,
                "author": per.author,
            }
        )
        for ev in per.events:
            deck.append(
                {
                    "type": "event",
                    "id": ev.id,
                    "period_id": per.id,
                    "title": ev.title,
                    "description": ev.description,
                    "outcome": ev.outcome,
                    "tone": ev.tone,
                    "author": ev.author,
                }
            )
            for sc in ev.scenes:
                deck.append(
                    {
                        "type": "scene",
                        "id": sc.id,
                        "event_id": ev.id,
                        "mode": sc.mode,
                        "question": sc.question,
                        "stage": sc.stage,
                        "answer": sc.answer,
                        "tone": sc.tone,
                        "author": sc.author,
                    }
                )
    return deck


def save_game(game: GameState, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(game), indent=2), encoding="utf-8")


def load_game(path: Path) -> GameState:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return _game_from_dict(raw)


def _game_from_dict(d: dict[str, Any]) -> GameState:
    periods = []
    for pd in d.get("periods", []):
        events = []
        for ed in pd.get("events", []):
            scenes = []
            for sd in ed.get("scenes", []):
                cast = [SceneCharacter(**c) for c in sd.get("cast", [])]
                logs = [SceneLogEntry(**lg) for lg in sd.get("logs", [])]
                active_push = _push_from_dict(sd["active_push"]) if sd.get("active_push") else None
                push_history = [_push_from_dict(p) for p in sd.get("push_history", [])]
                scenes.append(
                    Scene(
                        **{
                            **sd,
                            "cast": cast,
                            "logs": logs,
                            "active_push": active_push,
                            "push_history": push_history,
                        }
                    )
                )
            events.append(Event(**{**ed, "scenes": scenes}))
        periods.append(Period(**{**pd, "events": events}))

    return GameState(
        id=d["id"],
        title=d["title"],
        players=d["players"],
        two_player_extended=d.get("two_player_extended", True),
        phase=d["phase"],
        big_picture=d.get("big_picture", ""),
        palette_yes=[PaletteItem(**x) for x in d.get("palette_yes", [])],
        palette_no=[PaletteItem(**x) for x in d.get("palette_no", [])],
        palette_round=d.get("palette_round", 1),
        palette_acted_in_round=d.get("palette_acted_in_round", []),
        first_pass_done=d.get("first_pass_done", []),
        periods=periods,
        lens_index=d.get("lens_index", 0),
        focus_number=d.get("focus_number", 0),
        current_focus=d.get("current_focus"),
        focus_history=[FocusRecord(**f) for f in d.get("focus_history", [])],
        turn_sequence=d.get("turn_sequence", []),
        turn_cursor=d.get("turn_cursor", 0),
        legacies=[Legacy(**lg) for lg in d.get("legacies", [])],
        active_scene_loc=d.get("active_scene_loc"),
        created_at=d.get("created_at", _now_iso()),
        updated_at=d.get("updated_at", _now_iso()),
    )


def _push_from_dict(d: dict[str, Any]) -> PushSession:
    return PushSession(
        id=d["id"],
        trigger_reason=d["trigger_reason"],
        status=d["status"],
        proposals=[PushProposal(**p) for p in d.get("proposals", [])],
        votes=d.get("votes", {}),
        rock_voters=d.get("rock_voters", []),
        winner_id=d.get("winner_id"),
        resolution_mode=d.get("resolution_mode"),
    )
