"""Balance numbers and other settings, plus the game's random number generator.

Other modules copy these with `from settings import NAME` when they load, so change
them here in the file. Assigning `settings.NAME = ...` while the game runs would not
reach modules that already imported the value.

`rng` is different: it is one shared object, so seeding it (`settings.rng.seed(n)`)
affects every module. Seed it, but never replace it with a new Random object."""

import random


# The game's own random number generator. Libraries (like the Gemini client's retries) use the
# shared `random` module, so keeping ours separate means a seed replays a dungeon exactly.
rng = random.Random()

# ---------- Balance constants ----------
PLAYER_HEALTH = 100
PLAYER_ATTACK = 10
PLAYER_DEFENSE = 5
PLAYER_SPEECH = 10  # how persuasive you are: talking enemies down, haggling, and drawing out boss stories

MIN_FLOORS = 3  # floors before the final boss floor
MAX_FLOORS = 5
MIN_ROOMS = 3
MAX_ROOMS = 6
EXTRA_DOOR_CHANCE = 25  # percent chance of a door between neighboring rooms beyond the ones needed, making loops
ROOM_TURNS = 3
ITEM_CHANCE = 60  # percent chance to find an artifact on inspect
ITEM_CHANCE_DROP = 20  # how much the chance drops after a find
CONSUMABLE_CHANCE = 25  # percent chance to find a consumable when no artifact turns up
GOLD_CHANCE = 35  # percent chance to find gold when a search turns up nothing else
GOLD_FIND = (5, 15)

# ---------- Rooms and enemies ----------
ENEMY_CHANCE = 30  # percent chance a room (not the start, a shrine or a merchant) has an enemy in it
ENEMY_SCALE_START = 0.6  # enemy health and attack on the first floor, as a fraction of their listed stats
ENEMY_SCALE_PER_FLOOR = 0.15  # added for each floor deeper
ENEMY_GOLD = (10, 25)  # gold dropped by a beaten enemy
ENEMY_DROP_CHANCE = 35  # percent chance a beaten enemy also drops a consumable
TRAP_CHANCE = 15  # percent chance a room is trapped
SHRINE_CHANCE = 10  # percent chance a room holds a healing shrine
MERCHANT_CHANCE = 10  # percent chance a room holds a merchant
TRAP_DAMAGE = 15
SHRINE_HEAL = 50

# ---------- Noise (a reason to keep moving) ----------
QUIET_SEARCHES = 6  # searches on a floor before the noise starts drawing monsters
AMBUSH_CHANCE_PER_SEARCH = 12  # percent chance of an ambush for each search past the quiet ones
NOISE_AFTER_AMBUSH = 3  # an ambush quiets the floor this much (the monster that heard you has come)

# ---------- Gold ----------
ARTIFACT_PRICE = 90  # a merchant's one artifact for sale
UPGRADE_MARKUP = 50  # percent added to an upgrade's price each time you buy it
MAX_DISCOUNT = 30  # percent; speech gives a third of its value as a discount, up to this
BRIBE_BASE = 15  # gold to bribe a minor enemy, plus a third of its health
PILFER_GOLD = (5, 15)

# ---------- Status effects ----------
DODGE_CAP = 60  # max percent chance to dodge, so dodge can't make anyone untouchable
BLIND_TURNS = 2  # how many of the target's attacks a blind lasts
BLIND_MISS_CHANCE = 50  # percent chance a blinded fighter misses
POISON_CAP = 30  # max poison damage per turn, however many stacks are applied
POISON_DECAY = 1  # poison loses this much each turn after it deals damage

# ---------- Player moves ----------
FOCUS_MULTIPLIER = 2  # focus skips your attack to double the next one
EXPOSED_DAMAGE = 150  # percent damage you take during an Orc's rampage
TALK_BASE = 20  # percent chance to talk a minor enemy down, plus half your speech
TALK_PENALTY = 15  # each failed attempt on the same enemy makes the next one this much harder
BOSS_TALK_BASE = 10  # percent chance to draw out the next chapter of a boss's story, plus half your speech
BOSS_TALK_PENALTY = 10  # each chapter already told makes the next one this much harder
STORY_DEFENSE_DROP = 40  # percent of its defense a boss loses once its whole story is told
RUMOR_TALK_BONUS = 15  # percent added to boss talks once a monster you talked down has told you the rumor
SPARE_AT = 30  # percent of health below which a boss whose whole story you know can be spared
PERSUADE_CHECKS = 3  # after its story, this many more successful talks convince a boss to stand aside at any health
PERSUADE_PENALTY = 20  # persuading is harder than drawing out its story: this much off the talk chance
PERSUADE_ATTACK_DROP = 15  # percent of its attack a boss loses with each successful persuasion

# ---------- Enemy AI (expectimax) ----------
BOSS_LOOKAHEAD = 3  # how many of its own turns the boss plans ahead
ENEMY_LOOKAHEAD = 2  # minor enemies plan less far ahead
CHARGE_MULTIPLIER = 3  # a charged attack's damage multiplier, paid for by skipping a turn
FEINT_MULTIPLIER = 1.5  # a feint looks like a charge, then strikes past a block for this multiplier
BLOCK_DIVISOR = 4  # blocking divides incoming attack by this, so a well-timed block beats a charge
PLAYER_BLOCK_IF_CHARGING = 0.6  # how often the boss first expects you to block a charged attack
PLAYER_BLOCK_OTHERWISE = 0.15  # how often it first expects you to block a normal turn
PRIOR_WEIGHT = 5  # how many observed turns those first guesses are worth before your habits take over
INSIGHT_MIN = 3  # turns the boss must see before it remarks on a habit
BOSS_SELF_DAMAGE_WEIGHT = 0.8  # how much the boss cares about its own health vs. hurting you
KILL_BONUS = 100  # extra value the boss puts on a hit that would finish you off
PHASE_TWO_AT = 50  # percent of health at which a boss enters its second phase

# ---------- Stellar (hidden theme) ----------
STELLAR = "Stellar"
STELLAR_CHANCE = 1  # percent chance the final floor is Stellar without the code
STELLAR_LAYOUT = [(0, 0), (0, -1), (1, 0), (-1, 0), (0, 1)]  # static: a center room and four arms
STELLAR_BOSS_ROOM = (0, -2)  # north of the north arm
STARFALL_DELAY = 2  # turns before a starfall mark explodes
GRAVITY_TURNS = 2  # turns a gravity hit stops the target from dodging
SUPERNOVA_AT = 25  # percent of health that sets off a supernova
CODE_LENGTH = 3  # words in the star code, each hidden on a different floor
FRAGMENT_CHANCE = 40  # percent chance per inspect to find the code word hidden in a room
CODE_WORDS = ["ORION", "VEGA", "LYRA", "DRACO", "SIRIUS", "ALTAIR", "RIGEL", "DENEB", "CYGNUS", "POLARIS"]

GEMINI_TIMEOUT = 15  # seconds to wait for the dungeon text before using the fallbacks
BOSS_LINES_WAIT = 5  # extra seconds to wait at the boss door for its lines (requested a whole floor earlier)
AUTO_STOP_HEALTH = 30  # auto-play hands control back below this percent of your health

THEMES = ["Fire", "Water", "Ground", "Nature", "Poison", "Tech", "Air", "Darkness", "Light", "Ice", "Blood", "Arcane",
          "Storm", "Crystal", "Bone", "Sand", "Metal", "Sound"]

# ---------- Secret endgame floors (like Stellar: hidden, static, and final) ----------
HUNGERING_DEEP = "Hungering Deep"  # bond with Brannoc, or bleed for two altars
MIRROR = "Mirror"  # find all three mirror shards
CHRONOS = "Chronos"  # finish three floors without ever getting loud
FAE_COURT = "Fae Court"  # bond with Briar (or be Fae), and talk three monsters down
DUNGEON_HEART = "Dungeon Heart"  # across runs: see all three boss endings (kill, mercy, talk down)
SECRET_THEMES = [HUNGERING_DEEP, MIRROR, CHRONOS, FAE_COURT, DUNGEON_HEART]
MIRROR_SHARDS = 3
ALTARS_FOR_DEEP = 2
QUIET_FLOORS_FOR_CHRONOS = 3
PACIFIED_FOR_COURT = 3
DEVOUR_EVERY = 3  # the Hunger Below swallows one of your artifacts every few rounds
CHRONOS_DOUBLE_EVERY = 3  # the Timekeeper acts twice every few rounds
HEART_SHIFT_EVERY = 3  # the Dungeon Heart becomes a different theme every few rounds
COURT_RESIST = 50  # percent less damage the Queen of Thorns takes from weapons
FAVOR_TALK_BONUS = 6  # percent added to talking at the Fae Court for each riddle answered
PROGRESS_FILE = "~/.mystery_dungeon_progress.json"  # endings seen across runs, for the Dungeon Heart

# ---------- Bleeding, affinity, attunement, legendaries ----------
BLEED_TURNS = 3  # a bleed lasts this many turns after the last cut; it doesn't fade, and it halves healing
BLEED_CAP = 20
SAP_CAP = 8  # the most attack sapping can take from one fighter in a fight
AFFINITY_BONUS = 15  # percent more damage on your race's home floor
BANE_PENALTY = 10  # percent less damage on your race's bane floor
ATTUNE_AT = 3  # artifacts of one theme that attune you to it
LEGENDARY_CHANCE = 2  # percent chance a search turns up the floor's legendary
ELITE_LEGENDARY_CHANCE = 8  # percent chance an elite drops one
REVIVE_HEALTH = 30  # percent of max HP you come back with when you cheat death

# ---------- Merchants and difficulty ----------
SPECIALTY_DISCOUNT = 20  # percent off what a merchant specializes in
KIN_DISCOUNT = 10  # percent off for a customer of the merchant's own race
HARD_ELITE_BONUS = 10  # percent more elites in hard mode, where the boss also plans with MCTS

# ---------- New stats and consumables ----------
CRIT_MULTIPLIER = 2
POTION_HEAL = 40
WARD = 30  # damage a Ward Scroll absorbs
FIRE_BOMB_DAMAGE = 20

# ---------- Elites and packs ----------
ELITE_CHANCE = 8  # percent chance a monster is an elite, plus ELITE_CHANCE_PER_FLOOR per floor down
ELITE_CHANCE_PER_FLOOR = 4
ELITE_HEALTH = 1.4  # elites have this much more health
ELITE_ARTIFACT_CHANCE = 30  # percent chance an elite drops an artifact
PACK_CHANCE = 25  # percent chance a guarded room holds two monsters, from the second floor down

# ---------- Event rooms ----------
EVENT_CHANCE = 15  # percent chance a room holds an event
ALTAR_COST = 12  # max HP the cursed altar takes for an artifact
FOUNTAIN_COST = 10
TRAVELER_GOLD = 20  # gold it costs to help the wounded traveler without a potion
CHEST_GOLD = (30, 60)
MIMIC_CHANCE = 15
CHEST_TRAP_DAMAGE = 10
SMASH_NOISE = 3

# ---------- Companions ----------
COMPANION_PRICE = 60  # gold to hire a companion who won't join for free
COMPANION_TALK_BASE = 25  # percent chance to win one over, plus half your speech
COMPANION_COOLDOWN = 3  # rounds between a companion's abilities (one fewer once bonded)
COMPANION_TARGET_CHANCE = 25  # percent chance a monster swings at your companion instead of you
COMPANION_GROWTH = {"attack": 2, "max_health": 8}  # each floor a companion travels with you
COMPANION_BOND = {"attack": 3, "max_health": 15, "defense": 2}

# ---------- Artifact upgrades ----------
ARTIFACT_UPGRADE_PRICE = 45  # gold per level at a merchant
MAX_ARTIFACT_LEVEL = 2

# ---------- Boss memory ----------
BOSS_MEMORY_WEIGHT = 0.5  # how much the boss trusts what its servants saw, compared to its own eyes
BOSS_MEMORY_CAP = 16  # at most this many of their observations, so the fight itself still matters

# ---------- Monte Carlo tree search boss (python main.py --boss-ai mcts) ----------
MCTS_ITERATIONS = 150  # simulated futures per decision
MCTS_HORIZON = 4  # rounds each simulated future runs
MCTS_EXPLORATION = 1.4  # UCT exploration constant (rewards are normalized to 0-1)
