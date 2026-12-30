"""Render Microscope game state to Markdown, terminal summary, and self-contained HTML Tabletop Board."""

from __future__ import annotations

import json
from dataclasses import asdict
from html import escape
from pathlib import Path

from engine import GameState
from rules_data import HISTORY_SEEDS, QUICK_REFERENCE, QUICK_START_SEEDS

PHASE_LABELS = {
    "setup_big_picture": "Setup 1/4 · Big Picture",
    "setup_bookends": "Setup 2/4 · Bookend History",
    "setup_palette": "Setup 3/4 · Palette (Yes / No)",
    "setup_first_pass": "Setup 4/4 · First Pass",
    "play_declare_focus": "Focus · Declare Focus",
    "play_turns": "Play · Make History",
    "play_legacy_choose": "Legacy · Choose Legacy",
    "play_legacy_explore": "Legacy · Explore Legacy",
}


def render_markdown(game: GameState) -> str:
    lines: list[str] = []
    lines.append(f"# {game.title}")
    lines.append(f"- **Players:** {', '.join(game.players)}" + (" *(2P Extended AA-B-A-B-AA)*" if game.two_player_extended else ""))
    lines.append(f"- **Phase:** {PHASE_LABELS.get(game.phase, game.phase)}")
    if game.big_picture:
        lines.append(f"- **Big Picture:** {game.big_picture}")
    if game.current_focus:
        lines.append(f"- **Current Focus #{game.focus_number}:** {game.current_focus} *(Lens: {game.current_lens()})*")
    elif game.phase.startswith("play_"):
        lines.append(f"- **Current Lens:** {game.current_lens()}")

    lines.append("")
    lines.append("## Palette")
    yes_txt = ", ".join(f"{x.text} ({x.author})" for x in game.palette_yes) or "_None yet_"
    no_txt = ", ".join(f"{x.text} ({x.author})" for x in game.palette_no) or "_None yet_"
    lines.append(f"- **YES (Inclusions):** {yes_txt}")
    lines.append(f"- **NO (Bans):** {no_txt}")

    lines.append("")
    lines.append("## Legacies")
    if game.legacies:
        for lg in game.legacies:
            lines.append(f"- **{lg.name}** *(holder: {lg.holder}, from Focus: {lg.origin_focus})* — {lg.description}")
    else:
        lines.append("_No Legacies yet._")

    lines.append("")
    lines.append("## Timeline")
    if not game.periods:
        lines.append("_No Periods yet._")
    for p_idx, per in enumerate(game.periods, 1):
        tone_sym = "○ Light" if per.tone == "light" else "● Dark"
        bookend = f" [{per.is_bookend.upper()}]" if per.is_bookend else ""
        lines.append(f"### {p_idx}. {per.title}{bookend} ({tone_sym}) `{per.id}`")
        lines.append(f"{per.description}")
        lines.append(f"_Author: {per.author} · Tone reason: {per.tone_reason}_")
        for e_idx, ev in enumerate(per.events, 1):
            ev_tone = "○ Light" if ev.tone == "light" else "● Dark"
            lines.append(f"  - **{p_idx}.{e_idx} {ev.title}** ({ev_tone}) `{ev.id}`")
            lines.append(f"    {ev.description} **Outcome:** {ev.outcome}")
            lines.append(f"    _Author: {ev.author}" + (f" · Focus: {ev.focus}" if ev.focus else "") + (f" · Legacy: {ev.legacy_tag}" if ev.legacy_tag else "") + "_")
            for s_idx, sc in enumerate(ev.scenes, 1):
                sc_tone = "—" if sc.tone is None else ("○ Light" if sc.tone == "light" else "● Dark")
                lines.append(f"    - **Scene {p_idx}.{e_idx}.{s_idx} [{sc.mode.upper()} · {sc_tone}]** `{sc.id}` — **Q:** {sc.question}")
                if sc.stage:
                    lines.append(f"      Stage: {sc.stage}")
                if sc.answer:
                    lines.append(f"      **A:** {sc.answer}")
    return "\n".join(lines)


def build_html_board(game: GameState) -> str:
    """Build a self-contained interactive tabletop HTML board for Microscope."""
    state_json = json.dumps(asdict(game), ensure_ascii=False)
    ref_json = json.dumps(
        {
            "quick_start_seeds": QUICK_START_SEEDS,
            "history_seeds": HISTORY_SEEDS,
            "quick_reference": QUICK_REFERENCE,
            "phase_labels": PHASE_LABELS,
        },
        ensure_ascii=False,
    )
    title_escaped = escape(game.title or "Microscope Tabletop")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title_escaped} — Microscope Tabletop</title>
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
  <style>
    * {{ box-sizing: border-box; }}
    .tone-light-ring {{
      display: inline-block;
      width: 12px;
      height: 12px;
      border-radius: 9999px;
      border: 2px solid var(--foreground);
      background: transparent;
      flex-shrink: 0;
    }}
    .tone-dark-dot {{
      display: inline-block;
      width: 12px;
      height: 12px;
      border-radius: 9999px;
      background: var(--foreground);
      border: 2px solid var(--foreground);
      flex-shrink: 0;
    }}
    .card-period {{
      width: 280px;
      min-width: 280px;
    }}
    .density-compact .card-period {{
      width: 224px;
      min-width: 224px;
    }}
    .density-overview .card-period {{
      width: 196px;
      min-width: 196px;
    }}
    .scrollbar-thin::-webkit-scrollbar {{
      height: 8px;
      width: 8px;
    }}
    .scrollbar-thin::-webkit-scrollbar-thumb {{
      background: var(--border);
      border-radius: 9999px;
    }}
  </style>
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased m-0 p-0 min-h-screen">
  <div id="app" class="flex flex-col min-h-screen">
    <!-- Top Bar -->
    <header class="sticky top-0 z-20 bg-[var(--card)] border-b border-[var(--border)] px-4 py-3">
      <div class="max-w-[1600px] mx-auto flex flex-col gap-2.5">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-xs uppercase tracking-wider font-semibold px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)]">Microscope</span>
              <span id="phase-badge" class="text-xs font-medium px-2 py-0.5 rounded border border-[var(--border)] text-[var(--muted-foreground)]"></span>
              <span id="turn-badge" class="text-xs font-medium px-2 py-0.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] hidden"></span>
            </div>
            <h1 id="game-title" class="text-lg font-semibold tracking-tight mt-1 truncate"></h1>
            <p id="big-picture" class="text-sm text-[var(--muted-foreground)] mt-0.5"></p>
          </div>
          <div class="flex flex-wrap items-center gap-2 text-xs">
            <div class="inline-flex rounded-md border border-[var(--border)] overflow-hidden" role="group" aria-label="Board density">
              <button data-density="standard" class="density-btn px-2.5 py-1.5 font-medium">Standard</button>
              <button data-density="compact" class="density-btn px-2.5 py-1.5 font-medium border-l border-[var(--border)]">Compact</button>
              <button data-density="overview" class="density-btn px-2.5 py-1.5 font-medium border-l border-[var(--border)]">Overview</button>
            </div>
            <button id="btn-draft" class="px-3 py-1.5 rounded-md font-medium bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90">+ Draft Move</button>
            <button id="btn-rules" class="px-2.5 py-1.5 rounded-md font-medium border border-[var(--border)] bg-[var(--card)] hover:bg-[var(--secondary)]">Rules & Seeds</button>
            <button id="btn-export" class="px-2.5 py-1.5 rounded-md font-medium border border-[var(--border)] bg-[var(--card)] hover:bg-[var(--secondary)]">Export Chronicle</button>
          </div>
        </div>

        <!-- Secondary strip: Focus, Turn Track, Filters -->
        <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--card-border)] text-xs">
          <div class="flex flex-wrap items-center gap-3">
            <div id="focus-pill" class="flex items-center gap-1.5"></div>
            <div id="turn-track" class="flex items-center gap-1 flex-wrap"></div>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <label class="flex items-center gap-1 text-[var(--muted-foreground)]">
              Tone:
              <select id="filter-tone" class="bg-[var(--background)] border border-[var(--border)] rounded px-2 py-1 text-xs text-[var(--foreground)]">
                <option value="all">All</option>
                <option value="light">Light ○</option>
                <option value="dark">Dark ●</option>
              </select>
            </label>
            <label class="flex items-center gap-1 text-[var(--muted-foreground)]">
              Focus:
              <select id="filter-focus" class="bg-[var(--background)] border border-[var(--border)] rounded px-2 py-1 text-xs text-[var(--foreground)]">
                <option value="all">All Focuses</option>
              </select>
            </label>
            <input id="search-input" type="search" placeholder="Search cards..." class="bg-[var(--background)] border border-[var(--border)] rounded px-2.5 py-1 text-xs text-[var(--foreground)] w-40" />
          </div>
        </div>
      </div>
    </header>

    <!-- Main Workspace -->
    <main class="flex-1 max-w-[1600px] w-full mx-auto px-4 py-4 flex flex-col gap-4">
      <!-- Active Scene Spotlight -->
      <section id="active-scene-banner" class="hidden rounded-lg border border-[var(--primary)] bg-[var(--card)] p-4"></section>

      <!-- Palette, Legacies, Players strip -->
      <section class="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div class="rounded-lg border border-[var(--border)] bg-[var(--card)] p-3">
          <div class="flex items-center justify-between mb-2">
            <h2 class="text-xs uppercase tracking-wider font-semibold text-[var(--muted-foreground)]">Palette · Yes (Allowed)</h2>
            <span id="yes-count" class="text-xs text-[var(--muted-foreground)]"></span>
          </div>
          <ul id="palette-yes-list" class="space-y-1 text-xs"></ul>
        </div>
        <div class="rounded-lg border border-[var(--border)] bg-[var(--card)] p-3">
          <div class="flex items-center justify-between mb-2">
            <h2 class="text-xs uppercase tracking-wider font-semibold text-[var(--muted-foreground)]">Palette · No (Strictly Banned)</h2>
            <span id="no-count" class="text-xs text-[var(--muted-foreground)]"></span>
          </div>
          <ul id="palette-no-list" class="space-y-1 text-xs"></ul>
        </div>
        <div class="rounded-lg border border-[var(--border)] bg-[var(--card)] p-3">
          <div class="flex items-center justify-between mb-2">
            <h2 class="text-xs uppercase tracking-wider font-semibold text-[var(--muted-foreground)]">Legacies & Focus Log</h2>
            <span id="legacy-count" class="text-xs text-[var(--muted-foreground)]"></span>
          </div>
          <ul id="legacies-list" class="space-y-1.5 text-xs"></ul>
        </div>
      </section>

      <!-- Horizontal Fractal Timeline -->
      <section class="flex-1 flex flex-col min-w-0">
        <div class="flex items-center justify-between mb-2 text-xs text-[var(--muted-foreground)]">
          <span>Chronological Timeline · Periods flow Left → Right · Events & Scenes flow Top → Bottom</span>
          <span id="timeline-stats"></span>
        </div>
        <div id="timeline-scroll" class="scrollbar-thin overflow-x-auto pb-4">
          <div id="timeline-grid" class="flex items-start gap-4 min-h-[320px]"></div>
        </div>
      </section>
    </main>
  </div>

  <!-- Detail / Rules / Draft Modal -->
  <div id="modal-backdrop" class="hidden fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
    <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl max-w-2xl w-full max-h-[88vh] flex flex-col overflow-hidden shadow-xl">
      <div class="flex items-center justify-between px-4 py-3 border-b border-[var(--border)]">
        <h3 id="modal-title" class="text-base font-semibold"></h3>
        <button id="modal-close" class="text-xs px-2.5 py-1 rounded border border-[var(--border)] hover:bg-[var(--secondary)]">Close</button>
      </div>
      <div id="modal-body" class="p-4 overflow-y-auto text-sm space-y-3"></div>
    </div>
  </div>

  <script>
    const GAME = {state_json};
    const REF = {ref_json};

    let density = "standard";
    let filterTone = "all";
    let filterFocus = "all";
    let searchQuery = "";

    function esc(s) {{
      return String(s ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }}

    function toneBadge(tone, label = true) {{
      if (!tone) return '<span class="text-xs text-[var(--muted-foreground)]">Tone pending</span>';
      const dot = tone === "light" ? '<span class="tone-light-ring"></span>' : '<span class="tone-dark-dot"></span>';
      const txt = label ? `<span class="capitalize">${{tone}}</span>` : "";
      return `<span class="inline-flex items-center gap-1.5 text-xs font-medium">${{dot}}${{txt}}</span>`;
    }}

    function currentLens() {{
      if (!GAME.players.length) return "—";
      return GAME.players[GAME.lens_index % GAME.players.length];
    }}

    function currentPlayer() {{
      if (GAME.phase === "play_declare_focus") return currentLens();
      if (GAME.phase === "play_turns" && GAME.turn_sequence && GAME.turn_cursor < GAME.turn_sequence.length) {{
        return GAME.turn_sequence[GAME.turn_cursor].player;
      }}
      if (GAME.phase === "play_legacy_choose" || GAME.phase === "play_legacy_explore") {{
        const idx = (GAME.lens_index - 1 + GAME.players.length) % GAME.players.length;
        return GAME.players[idx];
      }}
      return null;
    }}

    function renderHeader() {{
      document.getElementById("game-title").textContent = GAME.title || "Microscope History";
      document.getElementById("big-picture").textContent = GAME.big_picture
        ? `Big Picture: "${{GAME.big_picture}}"`
        : "Big Picture not set yet — start by choosing a one-sentence concept.";
      document.getElementById("phase-badge").textContent = REF.phase_labels[GAME.phase] || GAME.phase;

      const cp = currentPlayer();
      const turnBadge = document.getElementById("turn-badge");
      if (cp) {{
        turnBadge.textContent = `Active: ${{cp}}`;
        turnBadge.classList.remove("hidden");
      }} else {{
        turnBadge.classList.add("hidden");
      }}

      const focusPill = document.getElementById("focus-pill");
      if (GAME.current_focus) {{
        focusPill.innerHTML = `<span class="text-[var(--muted-foreground)]">Focus #${{GAME.focus_number}}:</span> <strong class="text-[var(--foreground)]">${{esc(GAME.current_focus)}}</strong> <span class="text-[var(--muted-foreground)]">(Lens: ${{esc(currentLens())}})</span>`;
      }} else {{
        focusPill.innerHTML = `<span class="text-[var(--muted-foreground)]">Lens:</span> <strong>${{esc(currentLens())}}</strong> <span class="text-[var(--muted-foreground)]">· Players: ${{GAME.players.map(esc).join(" · ")}}</span>`;
      }}

      const track = document.getElementById("turn-track");
      if (GAME.phase === "play_turns" && GAME.turn_sequence && GAME.turn_sequence.length) {{
        track.innerHTML = GAME.turn_sequence.map((slot, idx) => {{
          const active = idx === GAME.turn_cursor;
          const done = idx < GAME.turn_cursor;
          const nested = slot.allow_nested ? "²" : "";
          const cls = active
            ? "bg-[var(--primary)] text-[var(--primary-foreground)] font-semibold"
            : done
            ? "bg-[var(--secondary)] text-[var(--muted-foreground)] line-through opacity-70"
            : "border border-[var(--border)] text-[var(--muted-foreground)]";
          return `<span class="px-2 py-0.5 rounded text-xs ${{cls}}">${{esc(slot.player)}}${{nested}}</span>`;
        }}).join('<span class="text-[var(--muted-foreground)]">→</span>');
      }} else {{
        track.innerHTML = "";
      }}

      // Populate Focus filter
      const focusSelect = document.getElementById("filter-focus");
      const currentVal = focusSelect.value;
      focusSelect.innerHTML = '<option value="all">All Focuses</option>' +
        (GAME.focus_history || []).map(f => `<option value="${{esc(f.topic)}}">#${{f.number}}: ${{esc(f.topic)}}</option>`).join("");
      focusSelect.value = currentVal || "all";

      // Update density buttons
      document.querySelectorAll(".density-btn").forEach(btn => {{
        const active = btn.dataset.density === density;
        btn.className = "density-btn px-2.5 py-1.5 font-medium " +
          (btn.dataset.density !== "standard" ? "border-l border-[var(--border)] " : "") +
          (active ? "bg-[var(--primary)] text-[var(--primary-foreground)]" : "bg-[var(--card)] text-[var(--foreground)] hover:bg-[var(--secondary)]");
      }});
    }}

    function renderPaletteAndLegacies() {{
      const yesList = document.getElementById("palette-yes-list");
      const noList = document.getElementById("palette-no-list");
      const legList = document.getElementById("legacies-list");

      document.getElementById("yes-count").textContent = `${{GAME.palette_yes.length}} items`;
      document.getElementById("no-count").textContent = `${{GAME.palette_no.length}} banned`;
      document.getElementById("legacy-count").textContent = `${{GAME.legacies.length}}/${{GAME.players.length}} slots`;

      yesList.innerHTML = GAME.palette_yes.length
        ? GAME.palette_yes.map(i => `<li class="flex justify-between gap-2"><span class="text-[var(--foreground)]">+ ${{esc(i.text)}}</span><span class="text-[var(--muted-foreground)]">${{esc(i.author)}}</span></li>`).join("")
        : '<li class="text-[var(--muted-foreground)] italic">No unexpected inclusions yet.</li>';

      noList.innerHTML = GAME.palette_no.length
        ? GAME.palette_no.map(i => `<li class="flex justify-between gap-2"><span class="text-[var(--error)]">✕ ${{esc(i.text)}}</span><span class="text-[var(--muted-foreground)]">${{esc(i.author)}}</span></li>`).join("")
        : '<li class="text-[var(--muted-foreground)] italic">No bans added yet.</li>';

      const legItems = GAME.legacies.map(lg =>
        `<li class="border-l-2 border-[var(--primary)] pl-2">
          <div class="font-medium text-[var(--foreground)]">${{esc(lg.name)}} <span class="text-[var(--muted-foreground)] font-normal">(${{esc(lg.holder)}})</span></div>
          ${{lg.description ? `<div class="text-[var(--muted-foreground)]">${{esc(lg.description)}}</div>` : ""}}
        </li>`
      );
      const focusItems = (GAME.focus_history || []).slice().reverse().slice(0, 3).map(f =>
        `<li class="text-[var(--muted-foreground)]">Focus #${{f.number}}: <span class="text-[var(--foreground)]">${{esc(f.topic)}}</span> (${{esc(f.lens)}})</li>`
      );
      legList.innerHTML = (legItems.length ? legItems.join("") : '<li class="text-[var(--muted-foreground)] italic">No Legacies claimed yet.</li>') +
        (focusItems.length ? `<li class="pt-1.5 mt-1.5 border-t border-[var(--card-border)] text-[var(--muted-foreground)] font-semibold">Recent Focuses</li>` + focusItems.join("") : "");
    }}

    function renderActiveSceneBanner() {{
      const banner = document.getElementById("active-scene-banner");
      if (!GAME.active_scene_loc) {{
        banner.classList.add("hidden");
        banner.innerHTML = "";
        return;
      }}
      let found = null;
      for (const per of GAME.periods) {{
        for (const ev of per.events) {{
          for (const sc of ev.scenes) {{
            if (sc.id === GAME.active_scene_loc.scene_id) found = {{ per, ev, sc }};
          }}
        }}
      }}
      if (!found) {{
        banner.classList.add("hidden");
        return;
      }}
      const {{ per, ev, sc }} = found;
      banner.classList.remove("hidden");
      banner.innerHTML = `
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="space-y-1 flex-1 min-w-0">
            <div class="flex items-center gap-2 text-xs">
              <span class="px-2 py-0.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] font-semibold">Active Scene · ${{esc(sc.status)}}</span>
              <span class="text-[var(--muted-foreground)]">${{esc(per.title)}} → ${{esc(ev.title)}}</span>
            </div>
            <div class="text-base font-semibold">Question: ${{esc(sc.question)}}</div>
            <div class="text-xs text-[var(--muted-foreground)]">Stage: ${{esc(sc.stage)}}</div>
          </div>
          <button onclick="openSceneModal('${{sc.id}}')" class="text-xs px-3 py-1.5 rounded border border-[var(--border)] bg-[var(--secondary)] text-[var(--secondary-foreground)] hover:opacity-90">Inspect Scene & Log</button>
        </div>
        <div class="mt-3 pt-2 border-t border-[var(--card-border)] flex flex-wrap gap-3 text-xs">
          ${{sc.required_characters.length ? `<span><strong>Required:</strong> ${{sc.required_characters.map(esc).join(", ")}}</span>` : ""}}
          ${{sc.banned_characters.length ? `<span><strong>Banned:</strong> ${{sc.banned_characters.map(esc).join(", ")}}</span>` : ""}}
          ${{sc.cast.map(c => `<span class="px-2 py-0.5 rounded bg-[var(--secondary)]"><strong>${{esc(c.player)}}</strong>: ${{esc(c.character)}}${{c.is_time ? " [TIME]" : ""}}${{c.thought ? ` — <em>"${{esc(c.thought)}}"</em>` : ""}}</span>`).join("")}}
        </div>
      `;
    }}

    function matchesFilters(item) {{
      if (filterTone !== "all" && item.tone && item.tone !== filterTone) return false;
      if (filterFocus !== "all" && item.focus !== filterFocus) return false;
      if (searchQuery) {{
        const hay = JSON.stringify(item).toLowerCase();
        if (!hay.includes(searchQuery)) return false;
      }}
      return true;
    }}

    function renderTimeline() {{
      const grid = document.getElementById("timeline-grid");
      grid.className = `flex items-start gap-4 min-h-[320px] density-${{density}}`;

      const eventCount = GAME.periods.reduce((acc, p) => acc + p.events.length, 0);
      const sceneCount = GAME.periods.reduce((acc, p) => acc + p.events.reduce((a, e) => a + e.scenes.length, 0), 0);
      document.getElementById("timeline-stats").textContent = `${{GAME.periods.length}} Periods · ${{eventCount}} Events · ${{sceneCount}} Scenes`;

      if (!GAME.periods.length) {{
        grid.innerHTML = `
          <div class="w-full rounded-lg border border-dashed border-[var(--border)] p-8 text-center text-sm text-[var(--muted-foreground)]">
            <p class="font-medium text-[var(--foreground)] mb-1">The table is clear.</p>
            <p>Once we choose our Big Picture and Bookend Periods, Period cards will appear left-to-right here, with Events and Scenes cascading beneath them.</p>
          </div>`;
        return;
      }}

      grid.innerHTML = GAME.periods.map((per, pIdx) => {{
        const bookendTag = per.is_bookend
          ? `<span class="text-xs uppercase font-semibold px-1.5 py-0.5 rounded bg-[var(--secondary)] text-[var(--secondary-foreground)]">${{per.is_bookend}}</span>`
          : `<span class="text-xs text-[var(--muted-foreground)]">P${{pIdx + 1}}</span>`;

        const perHighlight = matchesFilters(per) ? "" : "opacity-40";
        const eventsHtml = per.events.map((ev, eIdx) => {{
          const evOpacity = matchesFilters(ev) ? "" : "opacity-45";
          const scenesHtml = ev.scenes.map((sc, sIdx) => {{
            const scOpacity = matchesFilters(sc) ? "" : "opacity-45";
            const isActive = GAME.active_scene_loc && GAME.active_scene_loc.scene_id === sc.id;
            return `
              <button onclick="openSceneModal('${{sc.id}}')" class="w-full text-left ml-3 pl-3 border-l-2 ${{isActive ? "border-[var(--primary)]" : "border-[var(--border)]"}} rounded-r-lg border border-[var(--card-border)] bg-[var(--background)] p-2.5 hover:border-[var(--primary)] transition ${{scOpacity}}">
                <div class="flex items-center justify-between gap-2 mb-1">
                  <span class="text-xs font-medium text-[var(--muted-foreground)]">${{sc.mode === "dictated" ? "Dictated Scene" : "Played Scene"}} · S${{sIdx + 1}}</span>
                  ${{toneBadge(sc.tone, false)}}
                </div>
                <div class="text-xs font-semibold text-[var(--foreground)] leading-snug">Q: ${{esc(sc.question)}}</div>
                ${{density !== "overview" && sc.answer ? `<div class="text-xs text-[var(--muted-foreground)] mt-1 line-clamp-2">A: ${{esc(sc.answer)}}</div>` : ""}}
              </button>`;
          }}).join("");

          return `
            <div class="space-y-2 ${{evOpacity}}">
              <button onclick="openEventModal('${{ev.id}}')" class="w-full text-left rounded-lg border border-[var(--border)] bg-[var(--card)] p-3 hover:border-[var(--primary)] transition shadow-sm">
                <div class="flex items-center justify-between gap-2 mb-1">
                  <span class="text-xs text-[var(--muted-foreground)]">Event ${{pIdx + 1}}.${{eIdx + 1}} · ${{esc(ev.author)}}</span>
                  ${{toneBadge(ev.tone)}}
                </div>
                <div class="text-sm font-semibold leading-snug">${{esc(ev.title)}}</div>
                ${{density === "standard" ? `<p class="text-xs text-[var(--muted-foreground)] mt-1 leading-relaxed">${{esc(ev.description)}}</p><p class="text-xs mt-1"><span class="font-medium text-[var(--foreground)]">Outcome:</span> <span class="text-[var(--muted-foreground)]">${{esc(ev.outcome)}}</span></p>` : ""}}
                ${{density === "compact" ? `<p class="text-xs text-[var(--muted-foreground)] mt-1 line-clamp-2">${{esc(ev.outcome)}}</p>` : ""}}
                ${{ev.focus ? `<div class="mt-1.5 text-xs text-[var(--muted-foreground)]">Focus: ${{esc(ev.focus)}}</div>` : ""}}
              </button>
              ${{scenesHtml ? `<div class="space-y-1.5 pr-2">${{scenesHtml}}</div>` : ""}}
            </div>`;
        }}).join("");

        return `
          <div class="card-period flex flex-col gap-3">
            <!-- Tall Period Card -->
            <button onclick="openPeriodModal('${{per.id}}')" class="text-left rounded-xl border-2 border-[var(--border)] bg-[var(--card)] p-3.5 min-h-[156px] flex flex-col justify-between hover:border-[var(--primary)] transition shadow-sm ${{perHighlight}}">
              <div>
                <div class="flex items-center justify-between gap-2 mb-2">
                  ${{bookendTag}}
                  ${{toneBadge(per.tone)}}
                </div>
                <div class="text-base font-semibold leading-snug">${{esc(per.title)}}</div>
                ${{density !== "overview" ? `<p class="text-xs text-[var(--muted-foreground)] mt-1.5 leading-relaxed">${{esc(per.description)}}</p>` : ""}}
              </div>
              <div class="pt-2 mt-2 border-t border-[var(--card-border)] flex items-center justify-between text-xs text-[var(--muted-foreground)]">
                <span>${{esc(per.author)}}</span>
                <span>${{per.events.length}} Event${{per.events.length === 1 ? "" : "s"}}</span>
              </div>
            </button>
            <!-- Events Column -->
            <div class="space-y-3">
              ${{eventsHtml || '<div class="text-xs text-[var(--muted-foreground)] italic px-2 py-2 border border-dashed border-[var(--card-border)] rounded-lg">No Events in this Period yet</div>'}}
            </div>
          </div>`;
      }}).join("");
    }}

    function showModal(title, html) {{
      document.getElementById("modal-title").textContent = title;
      document.getElementById("modal-body").innerHTML = html;
      document.getElementById("modal-backdrop").classList.remove("hidden");
    }}

    function closeModal() {{
      document.getElementById("modal-backdrop").classList.add("hidden");
    }}

    window.openPeriodModal = function(id) {{
      const per = GAME.periods.find(p => p.id === id);
      if (!per) return;
      showModal(`Period: ${{per.title}}`, `
        <div class="flex items-center gap-3 text-xs text-[var(--muted-foreground)]">
          ${{toneBadge(per.tone)}}
          <span>Author: <strong>${{esc(per.author)}}</strong></span>
          <span>ID: <code>${{esc(per.id)}}</code></span>
        </div>
        <p class="leading-relaxed">${{esc(per.description)}}</p>
        <div class="rounded-lg bg-[var(--secondary)] p-3 text-xs">
          <strong>Tone Justification:</strong> ${{esc(per.tone_reason)}}
        </div>
      `);
    }};

    window.openEventModal = function(id) {{
      let ev = null, per = null;
      for (const p of GAME.periods) {{
        const found = p.events.find(e => e.id === id);
        if (found) {{ ev = found; per = p; break; }}
      }}
      if (!ev) return;
      showModal(`Event: ${{ev.title}}`, `
        <div class="flex flex-wrap items-center gap-3 text-xs text-[var(--muted-foreground)]">
          ${{toneBadge(ev.tone)}}
          <span>Period: <strong>${{esc(per.title)}}</strong></span>
          <span>Author: <strong>${{esc(ev.author)}}</strong></span>
          <span>ID: <code>${{esc(ev.id)}}</code></span>
        </div>
        <p class="leading-relaxed">${{esc(ev.description)}}</p>
        <div class="rounded-lg border border-[var(--border)] p-3 text-xs">
          <strong>Visible Outcome:</strong> ${{esc(ev.outcome)}}
        </div>
        <div class="rounded-lg bg-[var(--secondary)] p-3 text-xs">
          <strong>Tone Justification:</strong> ${{esc(ev.tone_reason)}}
        </div>
      `);
    }};

    window.openSceneModal = function(id) {{
      let sc = null, ev = null, per = null;
      for (const p of GAME.periods) {{
        for (const e of p.events) {{
          const found = e.scenes.find(s => s.id === id);
          if (found) {{ sc = found; ev = e; per = p; break; }}
        }}
      }}
      if (!sc) return;
      const castHtml = sc.cast.length
        ? `<div class="space-y-1.5"><div class="text-xs font-semibold uppercase tracking-wider text-[var(--muted-foreground)]">Cast & Revealed Thoughts</div>` +
          sc.cast.map(c => `<div class="rounded border border-[var(--border)] p-2 text-xs"><strong>${{esc(c.player)}}</strong> as <strong>${{esc(c.character)}}</strong>${{c.is_time ? " [TIME]" : ""}}${{c.stay_in_background ? " [Background]" : ""}}${{c.thought ? `<div class="text-[var(--muted-foreground)] mt-1">Thought: "${{esc(c.thought)}}"</div>` : ""}}</div>`).join("") + `</div>`
        : "";
      const logHtml = sc.logs.length
        ? `<div class="space-y-1.5"><div class="text-xs font-semibold uppercase tracking-wider text-[var(--muted-foreground)]">Scene Log</div>` +
          sc.logs.map(l => `<div class="text-xs border-l-2 border-[var(--border)] pl-2"><span class="font-semibold">${{esc(l.character || l.speaker)}}</span> <span class="text-[var(--muted-foreground)]">[${{esc(l.kind)}}]</span>: ${{esc(l.text)}}</div>`).join("") + `</div>`
        : "";
      showModal(`${{sc.mode === "dictated" ? "Dictated" : "Played"}} Scene`, `
        <div class="flex flex-wrap items-center gap-3 text-xs text-[var(--muted-foreground)]">
          ${{toneBadge(sc.tone)}}
          <span>Event: <strong>${{esc(ev.title)}}</strong></span>
          <span>Author: <strong>${{esc(sc.author)}}</strong></span>
        </div>
        <div class="rounded-lg border border-[var(--primary)] p-3">
          <div class="text-xs uppercase tracking-wider text-[var(--muted-foreground)]">Question</div>
          <div class="font-semibold mt-0.5">${{esc(sc.question)}}</div>
        </div>
        ${{sc.stage ? `<div class="text-xs"><strong>Stage:</strong> ${{esc(sc.stage)}}</div>` : ""}}
        ${{sc.established_facts ? `<div class="text-xs"><strong>Established Facts:</strong> ${{esc(sc.established_facts)}}</div>` : ""}}
        ${{castHtml}}
        ${{logHtml}}
        ${{sc.answer ? `<div class="rounded-lg bg-[var(--secondary)] p-3 text-xs"><strong>Answer:</strong> ${{esc(sc.answer)}}${{sc.tone_reason ? `<div class="mt-1 text-[var(--muted-foreground)]">Tone reason: ${{esc(sc.tone_reason)}}</div>` : ""}}</div>` : ""}}
      `);
    }};

    function openRulesModal() {{
      const qr = REF.quick_reference;
      const section = (title, items) => `
        <div>
          <h4 class="font-semibold text-sm mb-1">${{esc(title)}}</h4>
          <ul class="list-disc pl-5 space-y-1 text-xs text-[var(--muted-foreground)]">
            ${{items.map(i => `<li>${{esc(i)}}</li>`).join("")}}
          </ul>
        </div>`;
      const seedsHtml = REF.quick_start_seeds.map(s => `
        <div class="rounded border border-[var(--border)] p-2.5 text-xs">
          <div class="font-semibold">"${{esc(s.title)}}"</div>
          <ul class="list-disc pl-4 mt-1 text-[var(--muted-foreground)]">${{s.questions.map(q => `<li>${{esc(q)}}</li>`).join("")}}</ul>
        </div>`).join("");
      const moreSeeds = `<div class="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-xs text-[var(--muted-foreground)]">${{REF.history_seeds.map(s => `<div class="rounded border border-[var(--card-border)] px-2 py-1">${{esc(s)}}</div>`).join("")}}</div>`;
      showModal("Microscope Rules & History Seeds", `
        ${{section("Game Setup", qr.setup)}}
        ${{section("Round Loop", qr.round_loop)}}
        ${{section("Making History", qr.making_history)}}
        ${{section("Push: Creative Conflict", qr.push_rules)}}
        <div>
          <h4 class="font-semibold text-sm mb-1.5">Quick Start History Seeds</h4>
          <div class="space-y-2">${{seedsHtml}}</div>
        </div>
        <div>
          <h4 class="font-semibold text-sm mb-1.5">21 History Seeds</h4>
          ${{moreSeeds}}
        </div>
      `);
    }}

    function openDraftModal() {{
      const periodOpts = GAME.periods.map(p => `<option value="${{p.id}}">${{esc(p.title)}} (${{p.id}})</option>`).join("");
      const eventOpts = GAME.periods.flatMap(p => p.events.map(e => `<option value="${{e.id}}">${{esc(p.title)}} → ${{esc(e.title)}} (${{e.id}})</option>`)).join("");
      showModal("Draft a Microscope Card / Move", `
        <p class="text-xs text-[var(--muted-foreground)]">Compose a card using Microscope's checklist, then copy and paste it into chat on your turn.</p>
        <div class="space-y-3 text-xs">
          <div>
            <label class="block font-medium mb-1">Card Type</label>
            <select id="draft-type" class="w-full bg-[var(--background)] border border-[var(--border)] rounded px-2.5 py-1.5">
              <option value="period">Period (broad sweep between two Periods)</option>
              <option value="event">Event (specific incident + visible outcome inside a Period)</option>
              <option value="scene_played">Played Scene (Question + Stage + Req/Ban)</option>
              <option value="scene_dictated">Dictated Scene (Question + Stage + Narrated Answer)</option>
            </select>
          </div>
          <div id="draft-parent-wrap">
            <label class="block font-medium mb-1">Placement / Parent</label>
            <select id="draft-parent" class="w-full bg-[var(--background)] border border-[var(--border)] rounded px-2.5 py-1.5">
              ${{periodOpts}}
            </select>
          </div>
          <div>
            <label class="block font-medium mb-1">Title / Question</label>
            <input id="draft-title" type="text" placeholder="Concise card title or Scene Question" class="w-full bg-[var(--background)] border border-[var(--border)] rounded px-2.5 py-1.5" />
          </div>
          <div>
            <label class="block font-medium mb-1">Description / Stage</label>
            <textarea id="draft-desc" rows="3" placeholder="Bird's-eye visual description (or Scene setting & established facts)" class="w-full bg-[var(--background)] border border-[var(--border)] rounded px-2.5 py-1.5"></textarea>
          </div>
          <div>
            <label class="block font-medium mb-1">Outcome / Answer (required for Events & Dictated Scenes)</label>
            <input id="draft-outcome" type="text" placeholder="What visibly happens at the end?" class="w-full bg-[var(--background)] border border-[var(--border)] rounded px-2.5 py-1.5" />
          </div>
          <div class="grid grid-cols-2 gap-2">
            <div>
              <label class="block font-medium mb-1">Tone</label>
              <select id="draft-tone" class="w-full bg-[var(--background)] border border-[var(--border)] rounded px-2.5 py-1.5">
                <option value="light">Light ○</option>
                <option value="dark">Dark ●</option>
              </select>
            </div>
            <div>
              <label class="block font-medium mb-1">Tone Justification</label>
              <input id="draft-reason" type="text" placeholder="Why Light or Dark?" class="w-full bg-[var(--background)] border border-[var(--border)] rounded px-2.5 py-1.5" />
            </div>
          </div>
          <div class="flex items-center gap-2 pt-1">
            <button id="draft-copy" class="px-3 py-1.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] font-medium">Copy Formatted Move</button>
            <span id="draft-status" class="text-[var(--success)]"></span>
          </div>
          <textarea id="draft-preview" readonly rows="5" class="w-full font-mono text-xs bg-[var(--background)] border border-[var(--border)] rounded p-2 text-[var(--muted-foreground)]"></textarea>
        </div>
      `);
      const typeEl = document.getElementById("draft-type");
      const parentEl = document.getElementById("draft-parent");
      const previewEl = document.getElementById("draft-preview");
      function buildDraftMsg() {{
        return [
          `[${{typeEl.value.toUpperCase()}}] Placement: ${{parentEl.options[parentEl.selectedIndex]?.text || "N/A"}}`,
          `Title/Question: ${{document.getElementById("draft-title").value}}`,
          `Description/Stage: ${{document.getElementById("draft-desc").value}}`,
          `Outcome/Answer: ${{document.getElementById("draft-outcome").value}}`,
          `Tone: ${{document.getElementById("draft-tone").value}} — ${{document.getElementById("draft-reason").value}}`,
        ].join("\\n");
      }}
      function syncPreview() {{ previewEl.value = buildDraftMsg(); }}
      typeEl.addEventListener("change", () => {{
        if (typeEl.value === "period") {{
          parentEl.innerHTML = GAME.periods.slice(0, -1).map((p, i) => `<option value="between:${{p.id}}:${{GAME.periods[i+1].id}}">Between "${{esc(p.title)}}" and "${{esc(p.title) === esc(GAME.periods[i+1].title) ? esc(GAME.periods[i+1].title) : esc(GAME.periods[i+1].title)}}"</option>`).join("") || "<option>Need Bookends first</option>";
        }} else if (typeEl.value === "event") {{
          parentEl.innerHTML = periodOpts || "<option>No Periods yet</option>";
        }} else {{
          parentEl.innerHTML = eventOpts || "<option>No Events yet</option>";
        }}
        syncPreview();
      }});
      ["draft-parent", "draft-title", "draft-desc", "draft-outcome", "draft-tone", "draft-reason"].forEach(id => {{
        document.getElementById(id).addEventListener("input", syncPreview);
        document.getElementById(id).addEventListener("change", syncPreview);
      }});
      typeEl.dispatchEvent(new Event("change"));
      document.getElementById("draft-copy").addEventListener("click", async () => {{
        const msg = buildDraftMsg();
        previewEl.value = msg;
        try {{
          await navigator.clipboard.writeText(msg);
          document.getElementById("draft-status").textContent = "Copied to clipboard!";
        }} catch {{
          previewEl.select();
          document.getElementById("draft-status").textContent = "Selected below — press Ctrl/Cmd+C to copy.";
        }}
      }});
    }}

    function openExportModal() {{
      const deck = [];
      for (const per of GAME.periods) {{
        deck.push(`=== PERIOD [${{per.tone.toUpperCase()}}]${{per.is_bookend ? " (" + per.is_bookend.toUpperCase() + ")" : ""}}: ${{per.title}} ===\\n${{per.description}}\\n`);
        for (const ev of per.events) {{
          deck.push(`  -- EVENT [${{ev.tone.toUpperCase()}}]: ${{ev.title}}\\n     ${{ev.description}}\\n     Outcome: ${{ev.outcome}}\\n`);
          for (const sc of ev.scenes) {{
            deck.push(`     * SCENE [${{sc.mode.toUpperCase()}} · ${{(sc.tone || "pending").toUpperCase()}}] Q: ${{sc.question}}\\n       A: ${{sc.answer || "(in progress)"}}\\n`);
          }}
        }}
      }}
      const txt = deck.join("\\n") || "No cards yet.";
      showModal("Chronological Chronicle Export", `
        <p class="text-xs text-[var(--muted-foreground)]">Microscope deck stacked in chronological order.</p>
        <textarea readonly rows="14" class="w-full font-mono text-xs bg-[var(--background)] border border-[var(--border)] rounded p-3">${{esc(txt)}}</textarea>
        <div class="flex gap-2">
          <button id="dl-json" class="px-3 py-1.5 rounded bg-[var(--primary)] text-[var(--primary-foreground)] text-xs font-medium">Download game.json</button>
        </div>
      `);
      document.getElementById("dl-json").addEventListener("click", () => {{
        const blob = new Blob([JSON.stringify(GAME, null, 2)], {{ type: "application/json" }});
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `${{GAME.id || "microscope"}}.json`;
        a.click();
      }});
    }}

    // Wire UI
    document.querySelectorAll(".density-btn").forEach(btn => {{
      btn.addEventListener("click", () => {{
        density = btn.dataset.density;
        renderHeader();
        renderTimeline();
      }});
    }});
    document.getElementById("filter-tone").addEventListener("change", e => {{ filterTone = e.target.value; renderTimeline(); }});
    document.getElementById("filter-focus").addEventListener("change", e => {{ filterFocus = e.target.value; renderTimeline(); }});
    document.getElementById("search-input").addEventListener("input", e => {{ searchQuery = e.target.value.trim().toLowerCase(); renderTimeline(); }});
    document.getElementById("btn-rules").addEventListener("click", openRulesModal);
    document.getElementById("btn-draft").addEventListener("click", openDraftModal);
    document.getElementById("btn-export").addEventListener("click", openExportModal);
    document.getElementById("modal-close").addEventListener("click", closeModal);
    document.getElementById("modal-backdrop").addEventListener("click", e => {{
      if (e.target.id === "modal-backdrop") closeModal();
    }});

    renderHeader();
    renderPaletteAndLegacies();
    renderActiveSceneBanner();
    renderTimeline();
  </script>
</body>
</html>
"""


def write_html_board(game: GameState, target_path: Path) -> Path:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(build_html_board(game), encoding="utf-8")
    return target_path
