"""Story director: turns one short idea into several rich, film-like shots.

Video models paint what the words describe; they don't follow instructions ("create a video
of..."). So we (1) strip instruction words, (2) find the theme and culture, (3) write 3-6 shots
with concrete people, places, light and action, each with its own camera move.

Rule-based and free (no LLM yet). A local LLM (Ollama) can replace `plan_story` later
behind the same function (docs/PRO_STUDIO_PLAN.md, Phase 12).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Words that are instructions to us, not things to film.
FILLER = re.compile(
    r"\b(please|pls|create|make|generate|give|show|me|us|one|a|an|some|cinematic|cinema|"
    r"video|videos|film|clip|reel|beautiful+|beautifull|nice|good|it|with|and other|other|"
    r"in the|on the|like|style|type|kind of|should|be|can|you|want|need|i)\b",
    re.IGNORECASE,
)
TYPOS = {
    "weddding": "wedding",
    "wedding's": "wedding",
    "marrige": "marriage",
    "peoples": "people",
    "celebrating": "celebrating",
    "inda": "India",
    "indain": "Indian",
    "mandapam": "mandapam",
    "birthay": "birthday",
    "diwaali": "Diwali",
}


@dataclass(frozen=True)
class PlannedShot:
    prompt: str
    camera: str


def clean_idea(text: str) -> str:
    """'create one cinematic weddding video with peoples' -> 'wedding people'."""
    words = [TYPOS.get(w.lower(), w) for w in re.findall(r"[\w'&-]+", text)]
    kept = FILLER.sub(" ", " ".join(words))
    return " ".join(kept.split())


def _has(text: str, *words: str) -> bool:
    return any(re.search(rf"\b{w}", text, re.IGNORECASE) for w in words)


def _culture(text: str) -> dict[str, str]:
    """Visual details for the region the idea mentions (default: North Indian)."""
    if _has(
        text, "south", "telugu", "tamil", "kerala", "kannada", "mandapam", "andhra", "hyderabad"
    ):
        return {
            "bride": "a South Indian bride in a red and gold Kanjeevaram silk saree with temple "
            "jewellery and jasmine flowers in her hair",
            "groom": "the groom in a white silk veshti and angavastram",
            "venue": "a grand mandapam decorated with marigold garlands, banana leaves and "
            "brass lamps",
            "music": "nadaswaram and thavil musicians playing",
            "ritual": "the groom tying the mangalsutra while guests shower akshata rice",
        }
    return {
        "bride": "an Indian bride in a deep red lehenga with gold embroidery and kundan jewellery",
        "groom": "the groom in an ivory sherwani and safa turban",
        "venue": "a mandap decorated with marigold and rose garlands, glowing diyas and drapes",
        "music": "dhol players drumming",
        "ritual": "the couple walking around the sacred fire during the pheras",
    }


def _wedding(text: str) -> list[PlannedShot]:
    c = _culture(text)
    return [
        PlannedShot(
            f"Wide establishing shot of {c['venue']}, hundreds of guests in colourful silk "
            "sarees and kurtas, string lights and flower decorations everywhere, evening",
            "drone",
        ),
        PlannedShot(
            "Women of the family laughing while applying mehendi and haldi, bright yellow and "
            "orange decorations, morning light",
            "pan_right",
        ),
        PlannedShot(
            f"{c['groom']} arriving at the venue, relatives cheering and dancing around him",
            "pull_out",
        ),
        PlannedShot(
            f"A joyful crowd of relatives dancing in a wedding procession, {c['music']}, "
            "people laughing and clapping, flower petals in the air",
            "handheld",
        ),
        PlannedShot(
            f"{c['ritual']}, family members smiling around them, warm firelight", "orbit_left"
        ),
        PlannedShot(
            f"Close-up of {c['bride']}, smiling shyly with happy tears, guests blessing her",
            "push_in",
        ),
        PlannedShot(
            "Elders of the family blessing the couple with folded hands, emotional smiles, "
            "flower garlands",
            "orbit_right",
        ),
        PlannedShot(
            "A long table of wedding feast served on banana leaves, families eating and "
            "laughing together",
            "pan_left",
        ),
        PlannedShot(
            f"{c['bride']} and {c['groom']} standing together as family throws rose petals, "
            "fireworks in the night sky behind them",
            "crane_up",
        ),
    ]


THEMES: list[tuple[tuple[str, ...], list[PlannedShot]]] = [
    (
        ("birthday", "bday", "cake"),
        [
            PlannedShot(
                "A living room decorated with colourful balloons and fairy lights, "
                "family and friends gathering, evening party",
                "pan_right",
            ),
            PlannedShot(
                "A birthday cake with glowing candles carried through a smiling crowd, "
                "everyone singing",
                "push_in",
            ),
            PlannedShot(
                "A child blowing out candles while friends cheer and confetti falls", "slow_motion"
            ),
            PlannedShot(
                "Friends and family laughing and dancing together at the party", "handheld"
            ),
        ],
    ),
    (
        ("diwali", "deepavali", "diya"),
        [
            PlannedShot(
                "An Indian street at night glowing with thousands of diyas and string "
                "lights, families in festive clothes walking",
                "drone",
            ),
            PlannedShot(
                "Hands lighting rows of clay diyas on a rangoli, tiny flames flickering",
                "slow_motion",
            ),
            PlannedShot(
                "A family laughing together while sharing sweets on a decorated balcony",
                "orbit_right",
            ),
            PlannedShot(
                "Colourful fireworks bursting over rooftops while children cheer", "crane_up"
            ),
        ],
    ),
    (
        ("holi",),
        [
            PlannedShot(
                "A crowd of people throwing bright pink, yellow and green colour powder "
                "into the air, festival of Holi, sunny day",
                "drone",
            ),
            PlannedShot(
                "Friends laughing with faces covered in colours, dancing to drums", "handheld"
            ),
            PlannedShot("A cloud of coloured powder exploding in the sunlight", "slow_motion"),
        ],
    ),
    (
        ("christmas", "xmas"),
        [
            PlannedShot(
                "A cosy home with a glowing Christmas tree and fairy lights, snow falling "
                "outside the window",
                "push_in",
            ),
            PlannedShot("A family opening presents and laughing by the tree", "orbit_left"),
            PlannedShot(
                "Friends singing carols with candles on a festive street at night", "pan_right"
            ),
        ],
    ),
    (
        ("eid", "ramzan", "ramadan"),
        [
            PlannedShot(
                "A crescent moon over a softly lit mosque at dusk, lanterns glowing", "crane_up"
            ),
            PlannedShot(
                "A family in festive clothes embracing and greeting each other, Eid Mubarak",
                "orbit_right",
            ),
            PlannedShot("A long table of festive food shared by a large happy family", "pan_left"),
        ],
    ),
]


def plan_story(idea: str, shots: int = 4) -> list[PlannedShot]:
    """One idea -> `shots` detailed shots (theme library, else a generic film of the idea)."""
    text = clean_idea(idea) or idea
    scene = strip_instruction(idea).rstrip(". ")  # natural wording for generic shots
    if _has(text, "wedding", "marriage", "shaadi", "vivah", "pelli", "kalyanam", "bride", "groom"):
        plan = _wedding(text)
    else:
        plan = next((p for keys, p in THEMES if _has(text, *keys)), [])
    people = bool(plan)  # our theme stories are about families and friends
    if not plan:
        plan = [
            PlannedShot(
                f"Wide establishing shot, {scene}, beautiful scenery, golden light", "drone"
            ),
            PlannedShot(f"{scene}, natural movement, rich detail", "pan_right"),
            PlannedShot(f"Close-up detail shot, {scene}, shallow depth of field", "push_in"),
            PlannedShot(f"People enjoying the moment, {scene}, candid and natural", "handheld"),
            PlannedShot(f"{scene}, at golden hour, warm sunlight and long shadows", "orbit_right"),
            PlannedShot(f"{scene}, final wide shot as the light glows", "pull_out"),
        ]
    shots = max(1, min(shots, MAX_PLANNED))
    if shots <= len(plan):
        # keep the first and last shot (opening + ending), fill the middle in order
        picked = plan[: shots - 1] + [plan[-1]] if shots < len(plan) else plan
        return picked[:shots]
    return _expand(plan, shots, people)


MAX_PLANNED = 36  # 3 minutes of 5 s shots

# How a film crew covers one moment from several angles (prefix, camera).
COVERAGE: list[tuple[str, str]] = [
    ("Medium shot", "pan_left"),
    ("Close-up of happy faces", "push_in"),
    ("Detail shot of hands, flowers and decorations", "static"),
    ("Slow motion moment", "slow_motion"),
    ("Handheld shot moving among the people", "handheld"),
    ("High wide view from above", "drone"),
    ("Reaction shot of family members smiling", "orbit_left"),
]
# For ideas without people (a tiger, a temple at dawn...): neutral angles only.
NEUTRAL_COVERAGE: list[tuple[str, str]] = [
    ("Medium shot", "pan_left"),
    ("Close-up", "push_in"),
    ("Detail shot", "static"),
    ("Slow motion moment", "slow_motion"),
    ("Handheld shot", "handheld"),
    ("High wide view from above", "drone"),
    ("Side angle", "orbit_left"),
]
SHOT_TYPE = re.compile(
    r"^(wide establishing shot|close-up detail shot|close-up|wide shot|medium shot)\s*(of|,)?\s*",
    re.IGNORECASE,
)


def _expand(plan: list[PlannedShot], shots: int, people: bool = True) -> list[PlannedShot]:
    """More shots than story moments: film each moment from several angles, in story order.
    Extra shots go to the middle moments; the opening and the finale stay single and first/last."""
    per = [1] * len(plan)
    middle = list(range(1, len(plan) - 1)) or list(range(len(plan)))
    for i in range(shots - len(plan)):
        per[middle[i % len(middle)]] += 1
    coverage = COVERAGE if people else NEUTRAL_COVERAGE
    out: list[PlannedShot] = []
    for beat, count in zip(plan, per, strict=True):
        out.append(beat)
        subject = SHOT_TYPE.sub("", beat.prompt).strip(" ,")
        subject = subject[:1].lower() + subject[1:]  # "Medium shot, a joyful crowd ..."
        for k in range(count - 1):
            prefix, camera = coverage[(len(out) + k) % len(coverage)]
            out.append(PlannedShot(f"{prefix}, {subject}", camera))
    return out


LEADING_INSTRUCTION = re.compile(
    r"^\s*(please\s+)?(create|make|generate|give\s+me|show\s+me)\b[^,.:]*?"
    r"\b(video|videos|film|clip|reel)s?\b\s*(of|on|about|for|with|showing)?\s*",
    re.IGNORECASE,
)


def strip_instruction(prompt: str) -> str:
    """'Create a cinematic video of a temple at dawn' -> 'a temple at dawn'."""
    return LEADING_INSTRUCTION.sub("", prompt).strip() or prompt


def looks_like_idea(prompt: str) -> bool:
    """True for short ideas / instructions that should become a whole story."""
    return len(clean_idea(strip_instruction(prompt)).split()) < 10


def auto_story(shots: list[dict[str, str]], count: int = 4) -> list[dict[str, str]]:
    """One shot that is really an idea -> a planned story. Real descriptions stay as written."""
    if len(shots) == 1 and looks_like_idea(shots[0]["prompt"]):
        return [
            {"prompt": p.prompt, "camera": p.camera} for p in plan_story(shots[0]["prompt"], count)
        ]
    return [{**sh, "prompt": strip_instruction(sh["prompt"])} for sh in shots]
