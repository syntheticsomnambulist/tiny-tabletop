"""Microscope RPG reference data: History Seeds and Quick Reference rules."""

QUICK_START_SEEDS = [
    {
        "title": "Three nations are united as a single empire",
        "questions": [
            "What kind of nations are they? Feudal kingdoms, primitive tribes, modern superpowers, stellar clusters, or colonies on an alien world?",
            "Do the people of these nations share the same culture? Are they even the same race?",
        ],
    },
    {
        "title": "Refugees carve out a new life in a distant land",
        "questions": [
            "Where is the distant land? A continent across the sea, a planet circling a lonely star, or a hidden magical realm?",
            "What are they fleeing? Religious persecution, environmental collapse, zombie hordes, or the oppressive hand of a dark overlord?",
        ],
    },
    {
        "title": "A new force changes society, wiping away the old values",
        "questions": [
            "What is the force? Technology, a spreading religion, emerging superheroes, thought-police?",
            "If it's technology, what kind? Steam, gunpowder, industrialization, nanotech, warp gates, Atlantean alchemy, or the alphabet?",
        ],
    },
]

HISTORY_SEEDS = [
    "Long-separated branches of humanity stumble upon each other again in the depths of space",
    "Explorers settle a new land, displacing the native people",
    "Secret societies carefully steer the course of civilization",
    "Primitives leave their caves and found the first cities",
    "Superheroes protect society, undermining the rule of law",
    "A race of machines unearth their organic origins",
    "How the West was won (alternate history America)",
    "Gods play with heroes' fates until Doom takes them all",
    "The teachings of the Prophet are embraced by many, but bitterly rejected by others",
    "Technology brings humanity into a golden age",
    "The ancient Enemy spreads its dark hand across the land",
    "Battle of the Planets",
    "Renaissance: society shakes off the shackles of ignorance and embraces art and learning",
    "Colonists tame a new world, but are cut off from the old",
    "The health of the kingdom is bound to the life of the king",
    "Atlantis sinks and her secrets are lost with her",
    "Evolution of a species",
    "Captains of Industry: corporations dominate society",
    "A brilliant world-conqueror leaves behind a fractured and feuding empire",
    "Scattered refugees struggle to rebuild after the Apocalypse",
    "The last Magic passes from the world",
]

QUICK_REFERENCE = {
    "setup": [
        "1. Big Picture: Pick a one-sentence overview of the history.",
        "2. Bookend History: Agree on Start and End Periods, each with Light (○) or Dark (●) Tone.",
        "3. Palette (Yes / No): Take turns adding unexpected inclusions (Yes) or strict bans (No). Stop when anyone passes. Group decisions end here.",
        "4. First Pass: Each player adds one Period or Event in any order.",
    ],
    "round_loop": [
        "1. Declare the Focus: The Lens announces the current Focus (a concrete person, place, object, incident, or theme).",
        "2. Make History: Starting with the Lens and going around, each player adds a Period, Event, or Scene relating to the Focus. The Lens may add two nested items (Period + Event inside it, or Event + Scene inside it).",
        "3. Extended 2-Player Option: AA -> B -> A -> B -> AA (Lens opens with up to 2 nested, B takes 1, Lens takes 1 non-nested, B takes 1, Lens closes with up to 2 nested).",
        "4. Lens Finishes the Focus: The Lens takes a final turn (up to 2 nested items).",
        "5. Choose & Explore a Legacy: The player to the right of the Lens picks something from this Focus as a Legacy (max 1 per player), then makes an Event or Dictated Scene about any Legacy.",
        "6. New Lens: The next player becomes the Lens and chooses a new Focus.",
    ],
    "making_history": [
        "Periods: Tall cards left-to-right. Place between any two adjacent Periods. Broad sweep of decades/centuries + Light/Dark justification.",
        "Events: Wide cards top-to-bottom under a Period. Specific time & place, bird's-eye visual description, must include visible outcome + Light/Dark.",
        "Played Scenes: Tall cards under an Event. (1) State Question, (2) Set Stage & review facts, (3) Require/Ban up to 2 chars & pick chars in reverse order (incl. Time or Background), (4) Reveal Thoughts in reverse order, (5) Play until Question is answered, (6) Discuss Tone (Light/Dark; neutral = opposite of Event).",
        "Dictated Scenes: State Question, place in Event & review facts, narrate answer concisely, discuss Tone.",
        "Golden Rules: Don't contradict established facts. Relate to the Focus. Never use anything in the Palette NO column. Don't suggest ideas on another player's turn—ask clarifying questions only.",
    ],
    "push_rules": [
        "Push when someone describes the world outside their character, something no one can see, a secondary character's actions, or 'You Already Knew That' retroactive knowledge.",
        "You cannot Push to change another player's main character's actions or thoughts (only what happens to them or what they perceive).",
        "Steps: Original idea + Counter-proposals (no negotiation) -> Simultaneous finger vote (1–5 fingers or Fist of Solidarity) -> Highest wins (ties go to first-to-pick in Scene setup).",
    ],
}
