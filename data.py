"""The game's content: races, artifacts, synergies, consumables, enemies, bosses and text."""

from settings import STELLAR


# ---------- Races ----------
# "address" is how bosses talk down to you; "prompt" describes you to Gemini.
RACES = {
    "Human": {
        "description": "Balanced and adaptable: a little tougher, and a smooth talker. Move: Rally.",
        "stats": {"speech": 15, "max_health": 15},
        "address": "soft-skinned human",
        "prompt": "a human adventurer",
    },
    "Kobold (Western)": {
        "description": "Small, scaled and greedy. More attack, a nose for loot and a haggler's tongue, but thin armor. Move: Pilfer.",
        "stats": {"attack": 5, "defense": -3, "loot_bonus": 15, "speech": 10},
        "address": "scaly little thief",
        "prompt": "a small, scaled, lizard-like kobold adventurer with a nose for treasure",
    },
    "Kobold (Eastern)": {
        "description": "Small, furred and quick. More attack and dodge, but frail. Move: Scamper.",
        "stats": {"attack": 5, "max_health": -15, "dodge": 10},
        "address": "flea-bitten furball",
        "prompt": "a small, furred, dog-like kobold adventurer, quick and nimble",
    },
    "Orc": {
        "description": "Huge and tough. High attack and defense, but too big to dodge, and blunt. Move: Rampage.",
        "stats": {"attack": 8, "defense": 6, "dodge": -15, "speech": -5},
        "address": "lumbering orc",
        "prompt": "a hulking orc adventurer, strong and heavily built",
    },
    "Elf": {
        "description": "Graceful and hard to hit, but poison hurts them 50% more. Move: Aimed Shot.",
        "stats": {"dodge": 20, "poison_weakness": 50, "speech": 5},
        "address": "fragile little elf",
        "prompt": "a graceful elf adventurer, light on their feet",
    },
    "Dwarf": {
        "description": "Stout and stubborn. More health and armor, shrugs off poison, but slow and gruff. Move: Shield Bash.",
        "stats": {"max_health": 10, "defense": 4, "dodge": -10, "poison_weakness": -50, "speech": -2},
        "address": "stunted little dwarf",
        "prompt": "a stout, bearded dwarf adventurer in heavy armor",
    },
    "Halfling": {
        "description": "Small and quiet. Searches make less noise, spots traps, a little lucky, but frail. Move: Slip Away.",
        "stats": {"quiet": 2, "trap_sense": 50, "dodge": 10, "loot_bonus": 5, "max_health": -5},
        "address": "barefoot little halfling",
        "prompt": "a small, barefoot halfling adventurer who moves without a sound",
    },
    "Half-Troll": {
        "description": "Huge and hard to kill. Regenerates and hits harder when hurt, but thin-skinned and inarticulate. Move: Frenzy.",
        "stats": {"max_health": 5, "heal_per_turn": 1, "berserk": 10, "defense": -6, "speech": -8},
        "address": "lumpy half-troll",
        "prompt": "a towering, mossy-skinned half-troll adventurer whose wounds close on their own",
    },
    "Gnome": {
        "description": "Clever tinkerer. Consumables work 50% better and they start with two potions, but weak in a brawl. Move: Brew.",
        "stats": {"consumable_power": 50, "speech": 5, "attack": -2, "max_health": -10},
        "start_items": ["Health Potion", "Health Potion"],
        "address": "pocket-sized gnome",
        "prompt": "a tiny gnome adventurer with a bandolier of bubbling vials",
    },
    "Fae": {
        "description": "Enchanting and elusive: a gifted talker and hard to hit, but no fighter. Move: Beguile.",
        "stats": {"speech": 20, "dodge": 15},
        "address": "flittering little fae",
        "prompt": "a slender fae adventurer with dragonfly wings and an unsettling smile",
    },
}

# ---------- Artifacts ----------
# theme -> item name -> {"description": str, "stats": {stat: amount}}
# Stats:
#   attack, defense, max_health   - flat changes
#   heal_per_turn                 - healing each turn (negative values reduce other healing)
#   self_damage_per_turn          - damage you take each turn
#   enemy_defense_down            - ignores this much of the enemy's defense
#   poison_per_hit                - each hit adds this much stacking poison damage per turn
#   dodge                         - percent chance to dodge an attack
#   blind_chance                  - percent chance a hit blinds the target
#   pierce                        - damage that always goes through, however high the defense
#   loot_bonus                    - added to the chance of finding artifacts
#   poison_weakness               - percent extra damage taken from poison
#   nightshade                    - poison stacks twice as fast on blinded targets
#   speech                        - talking enemies down, haggling, and drawing out boss stories
#   freeze_chance                 - percent chance a hit freezes the target, so it loses its next turn
#   lifesteal                     - percent of damage dealt that heals the attacker
#   crit_chance                   - percent chance a hit does double damage
#   thorns                        - damage an attacker takes each time it hits you
#   riposte                       - when you dodge, you counter for this percent of your attack
#   berserk                       - percent bonus attack at zero health, scaling with how hurt you are
#   haste                         - special moves come back this many rounds sooner
#   focus_power                   - percent added to the focus multiplier
#   consumable_power              - percent stronger potions, bombs and wards
#   quiet                         - extra searches a floor allows before the noise draws monsters
#   trap_sense                    - percent chance to spot a trap and step around it
#   rot                           - heal half the poison on your enemies each turn
# Stellar effects:
#   constellation                 - percent bonus damage per different theme you carry
#   starfall                      - a hit marks the target; it explodes for this percent of your attack later
#   gravity                       - a hit stops the target from dodging for a few turns
#   supernova                     - once per fight, at low health, burst for this percent of your attack
#   orbit                         - percent of damage reflected while guarding (blocking, or a boss charging)
#   wildcard                      - Stellar artifacts stand in for one missing theme in each synergy
ITEMS = {
    "Fire": {
        "Ember Gauntlet": {
            "description": "A glove that never cools. Your knuckles glow when you punch.",
            "stats": {"attack": 15, "self_damage_per_turn": 2},
        },
        "Molten Edge": {
            "description": "A blade still dripping with lava from the forge.",
            "stats": {"attack": 20, "self_damage_per_turn": 3},
        },
        "Scorch Sigil": {
            "description": "A rune that melts armor it touches.",
            "stats": {"enemy_defense_down": 5, "attack": 5, "self_damage_per_turn": 1},
        },
        "Firebrand Torc": {
            "description": "A collar of hot iron. Every word you speak comes out as a rallying cry.",
            "stats": {"speech": 8, "attack": 5, "self_damage_per_turn": 1},
        },
        "Berserker's Brand": {
            "description": "A burn scar that glows hotter the more you bleed.",
            "stats": {"berserk": 40, "self_damage_per_turn": 1},
        },
    },
    "Water": {
        "Tide Charm": {
            "description": "A seashell that hums with the rhythm of the waves.",
            "stats": {"heal_per_turn": 4, "attack": -2},
        },
        "Spring Flask": {
            "description": "A flask that refills itself from somewhere unseen.",
            "stats": {"heal_per_turn": 6, "attack": -3},
        },
        "Coral Ring": {
            "description": "A ring of living coral. It is cool and calming.",
            "stats": {"heal_per_turn": 3, "defense": 2, "attack": -1},
        },
        "Siren Shell": {
            "description": "Hold it to your lips and your voice flows like a calm tide.",
            "stats": {"speech": 10, "heal_per_turn": 2, "attack": -1},
        },
        "Alchemist's Bandolier": {
            "description": "Vials of distilled river water make every brew go further.",
            "stats": {"consumable_power": 50, "heal_per_turn": 1, "attack": -1},
        },
    },
    "Ground": {
        "Granite Plate": {
            "description": "Armor cut from one slab of mountain stone.",
            "stats": {"defense": 10, "heal_per_turn": -2},
        },
        "Clay Shield": {
            "description": "Heavy, and it hardens when struck.",
            "stats": {"defense": 7, "heal_per_turn": -1},
        },
        "Bedrock Boots": {
            "description": "You feel rooted. Nothing can knock you over.",
            "stats": {"defense": 5, "max_health": 10, "heal_per_turn": -1},
        },
        "Oathstone": {
            "description": "A stone that hums when you speak the truth. People can tell you mean it.",
            "stats": {"speech": 8, "defense": 4, "heal_per_turn": -1},
        },
        "Spiked Pauldrons": {
            "description": "Stone spikes on your shoulders. Whatever hits you bleeds for it.",
            "stats": {"thorns": 6, "defense": 3, "heal_per_turn": -1},
        },
    },
    "Nature": {
        "Heartwood Amulet": {
            "description": "Carved from the core of an ancient oak. Its sap seeps into your wounds.",
            "stats": {"heal_per_turn": 8, "defense": -6},
        },
        "Bloom Crown": {
            "description": "Flowers that open wider the more you bleed.",
            "stats": {"heal_per_turn": 10, "defense": -8},
        },
        "Mossy Cloak": {
            "description": "Soft moss that mends you, though it tears like paper.",
            "stats": {"heal_per_turn": 6, "max_health": 10, "defense": -5},
        },
        "Whispering Seed": {
            "description": "A seed that sprouts words. Even monsters lean in to listen.",
            "stats": {"speech": 8, "heal_per_turn": 4, "defense": -3},
        },
    },
    "Poison": {
        "Venom Vial": {
            "description": "One drop is enough. Coat your weapon carefully.",
            "stats": {"poison_per_hit": 4, "defense": -2},
        },
        "Blight Fang": {
            "description": "The tooth of a creature best left unnamed.",
            "stats": {"poison_per_hit": 3, "attack": 4},
        },
        "Miasma Mask": {
            "description": "It filters the air for you and poisons it for them.",
            "stats": {"poison_per_hit": 2, "defense": -1},
        },
        "Honeyed Venom": {
            "description": "Sweet on the tongue, deadly on the blade. Your lies go down just as easily.",
            "stats": {"speech": 10, "poison_per_hit": 1, "defense": -1},
        },
    },
    "Tech": {
        "Plasma Cannon": {
            "description": "Overclocked well past its safety rating.",
            "stats": {"attack": 30, "defense": -8},
        },
        "Overclock Chip": {
            "description": "It makes you faster and stronger, and burns out your reflexes.",
            "stats": {"attack": 20, "defense": -5},
        },
        "Exo Frame": {
            "description": "A powered skeleton built for hitting, not for taking hits.",
            "stats": {"attack": 15, "defense": -4},
        },
        "Vox Amplifier": {
            "description": "A throat implant that makes every threat sound like an announcement.",
            "stats": {"speech": 10, "attack": 6, "defense": -3},
        },
        "Overclock Capacitor": {
            "description": "It recharges your tricks faster than they were ever meant to.",
            "stats": {"haste": 1, "attack": 4, "defense": -3},
        },
    },
    "Air": {
        "Feather Cloak": {
            "description": "So light you forget you're wearing it. So do your enemies.",
            "stats": {"dodge": 15, "defense": -3},
        },
        "Gale Boots": {
            "description": "Every step lands half a second before you meant it to.",
            "stats": {"dodge": 20, "defense": -5},
        },
        "Zephyr Charm": {
            "description": "A breeze that follows you everywhere and nudges blades aside.",
            "stats": {"dodge": 10, "defense": -2},
        },
        "Herald's Horn": {
            "description": "The wind carries your voice to every corner of the room.",
            "stats": {"speech": 8, "dodge": 8, "defense": -2},
        },
        "Riposte Feather": {
            "description": "Every blade that misses you leaves an opening, and the feather finds it.",
            "stats": {"riposte": 60, "dodge": 5, "defense": -2},
        },
    },
    "Darkness": {
        "Shadow Veil": {
            "description": "It swallows the light around you, and a little of your life too.",
            "stats": {"blind_chance": 25, "max_health": -15},
        },
        "Umbral Dagger": {
            "description": "Each cut leaves a smear of darkness across the eyes.",
            "stats": {"blind_chance": 15, "attack": 5, "max_health": -10},
        },
        "Eclipse Eye": {
            "description": "Look into it too long and the world goes dim.",
            "stats": {"blind_chance": 20, "max_health": -10},
        },
        "Whisper Mask": {
            "description": "A mask of smoke that tells you the secrets people fear most.",
            "stats": {"speech": 10, "blind_chance": 10, "max_health": -10},
        },
        "Silent Shroud": {
            "description": "A cloak of hush. Your footsteps and your searching make no sound.",
            "stats": {"quiet": 3, "blind_chance": 5, "max_health": -5},
        },
    },
    "Light": {
        "Sunlance": {
            "description": "A spear of pure light. No armor can stop all of it.",
            "stats": {"pierce": 6},
        },
        "Prism Shard": {
            "description": "It splits each blow into a thin ray that slips through any gap.",
            "stats": {"pierce": 4},
        },
        "Dawn Halo": {
            "description": "A ring of soft light that finds the weak point in everything.",
            "stats": {"pierce": 5},
        },
        "Halo of Truth": {
            "description": "Lies wither in its glow, and your own words shine.",
            "stats": {"speech": 8, "pierce": 3},
        },
        "Lens of Precision": {
            "description": "A crystal lens that shows you exactly where to strike.",
            "stats": {"crit_chance": 15, "pierce": 1},
        },
    },
    "Ice": {  # control: freeze enemies out of their turns, at the cost of your own speed
        "Frost Brand": {
            "description": "A blade so cold it leaves wounds rimed with frost.",
            "stats": {"freeze_chance": 12, "attack": 4, "dodge": -5},
        },
        "Glacier Mail": {
            "description": "Armor of blue ice that never melts. Heavy, and very hard.",
            "stats": {"defense": 6, "freeze_chance": 5, "dodge": -8},
        },
        "Rime Crown": {
            "description": "A circlet of frost. Your gaze alone makes enemies stiffen.",
            "stats": {"freeze_chance": 18, "attack": -3},
        },
        "Winter's Whisper": {
            "description": "Your breath comes out as frost, and your words come out as calm.",
            "stats": {"speech": 8, "freeze_chance": 6, "dodge": -3},
        },
    },
    "Blood": {  # lifesteal: hit hard and heal from it, paid for in your own life
        "Leech Blade": {
            "description": "A red sword that drinks what it cuts and shares it with you.",
            "stats": {"lifesteal": 20, "attack": 5, "max_health": -10},
        },
        "Crimson Chalice": {
            "description": "Whatever you spill, the chalice gives back. Ordinary healing tastes like ash.",
            "stats": {"lifesteal": 15, "heal_per_turn": -2},
        },
        "Sanguine Pact": {
            "description": "A contract signed in your own blood. The closer to death, the stronger you get.",
            "stats": {"berserk": 50, "max_health": -10},
        },
        "Bloodsworn Oath": {
            "description": "Swear on your blood and people believe you. So does your blade.",
            "stats": {"speech": 8, "lifesteal": 10, "max_health": -5},
        },
    },
    "Arcane": {  # tricks: special moves come back faster, and focus hits harder
        "Runed Focus": {
            "description": "A crystal etched with runes of concentration.",
            "stats": {"focus_power": 50, "attack": -1},
        },
        "Hourglass Pendant": {
            "description": "The sand falls upward. Your tricks come back sooner.",
            "stats": {"haste": 1, "attack": -2},
        },
        "Spellweave Robe": {
            "description": "Thread spun from spells. Light as thought, thin as paper.",
            "stats": {"haste": 1, "focus_power": 25, "defense": -4},
        },
        "Grimoire of Tongues": {
            "description": "Every language ever spoken, including the ones monsters use.",
            "stats": {"speech": 10, "focus_power": 20, "defense": -2},
        },
    },
    # Hidden theme: each item borrows from several themes, and together they cover the original nine.
    STELLAR: {
        "Starforged Blade": {
            "description": "Hammered from a fallen star. It burns, it cuts, and light pours through the wound.",
            "stats": {"attack": 18, "pierce": 4, "self_damage_per_turn": 2,  # Fire, Tech, Light
                      "starfall": 100, "wildcard": 1},
        },
        "Nebula Mantle": {
            "description": "A cloak of drifting stardust that mends you as it swirls.",
            "stats": {"dodge": 15, "heal_per_turn": 4, "defense": -3,  # Air, Water, Nature
                      "orbit": 30, "wildcard": 1},
        },
        "Comet Shard": {
            "description": "A sliver of comet ice, toxic and dark as the space between stars.",
            "stats": {"poison_per_hit": 3, "enemy_defense_down": 4, "blind_chance": 10, "max_health": -10,
                      "supernova": 200, "wildcard": 1},  # Poison, Fire, Darkness
        },
        "Gravity Well": {
            "description": "A tiny black orb that pulls blows off course and holds you together.",
            "stats": {"defense": 8, "heal_per_turn": 3, "dodge": -5, "wildcard": 1},  # Ground, Water
        },
        "Eclipse Crown": {
            "description": "Half shadow, half sunlight. Your enemies can't decide which to fear.",
            "stats": {"blind_chance": 15, "pierce": 3, "attack": 8, "defense": -2, "wildcard": 1},  # Darkness, Light, Tech
        },
    },
}


# ---------- Synergies ----------
# Owning at least one artifact from each listed theme unlocks the bonus.
SYNERGIES = {
    "Wildfire": {
        "themes": ("Fire", "Air"),
        "description": "The wind fans your flames outward instead of onto you.",
        "stats": {"attack": 8, "self_damage_per_turn": -2},
    },
    "Nightshade": {
        "themes": ("Darkness", "Poison"),
        "description": "Poison stacks twice as fast on blinded enemies.",
        "stats": {"nightshade": 1},
    },
    "Steam": {
        "themes": ("Fire", "Water"),
        "description": "Clouds of scalding steam leave your enemies blinded.",
        "stats": {"blind_chance": 15},
    },
    "Overgrowth": {
        "themes": ("Water", "Nature"),
        "description": "Rain and roots together. Your wounds close even faster.",
        "stats": {"heal_per_turn": 5},
    },
    "Siege Engine": {
        "themes": ("Ground", "Tech"),
        "description": "Stone plating bolted onto your machinery.",
        "stats": {"defense": 8},
    },
    "Laser": {
        "themes": ("Tech", "Light"),
        "description": "Focused light that cuts through anything.",
        "stats": {"pierce": 6},
    },
    "Twilight": {
        "themes": ("Light", "Darkness"),
        "description": "Light and shadow at once. Hard to see, harder to stop.",
        "stats": {"pierce": 3, "blind_chance": 10},
    },
    "Deep Roots": {
        "themes": ("Ground", "Nature"),
        "description": "You are as hard to fell as an old tree.",
        "stats": {"max_health": 25},
    },
    "Blizzard": {
        "themes": ("Ice", "Water"),
        "description": "Water freezes the moment it touches your enemies.",
        "stats": {"freeze_chance": 8},
    },
    "Frostwind": {
        "themes": ("Ice", "Air"),
        "description": "A freezing gale that carries you out of harm's way.",
        "stats": {"dodge": 8, "freeze_chance": 4},
    },
    "Vampirism": {
        "themes": ("Blood", "Darkness"),
        "description": "You drink from the dark, and the dark drinks from them.",
        "stats": {"lifesteal": 10},
    },
    "Toxic Blood": {
        "themes": ("Blood", "Poison"),
        "description": "Your blood is poison now. Anything that cuts you regrets it.",
        "stats": {"thorns": 4, "poison_per_hit": 1},
    },
    "Radiance": {
        "themes": ("Arcane", "Light"),
        "description": "Spells and light refracted together. Your blows find every weak point.",
        "stats": {"crit_chance": 10},
    },
    "Runic Circuit": {
        "themes": ("Arcane", "Tech"),
        "description": "Runes etched onto circuit boards. Everything recharges faster.",
        "stats": {"haste": 1},
    },
    "Rot": {
        "themes": ("Poison", "Nature"),
        "description": "What poisons them feeds you, like leaves rotting into soil.",
        "stats": {"rot": 1},
    },
    "Jet Thrusters": {
        "themes": ("Air", "Tech"),
        "description": "Bolted-on thrusters. You strike from above and are gone before they turn.",
        "stats": {"attack": 4, "dodge": 5},
    },
    "Mirage": {
        "themes": ("Air", "Light"),
        "description": "Heat haze and bent light. They never quite see where you are.",
        "stats": {"dodge": 5, "blind_chance": 10},
    },
}

# ---------- Consumables ----------
CONSUMABLES = {  # "price" is in gold at a merchant
    "Health Potion": {"description": "Restores 40 HP.", "price": 30},
    "Antidote": {"description": "Cures all poison.", "price": 20},
    "Eye Drops": {"description": "Cures blindness.", "price": 15},
    "Flash Bomb": {"description": "Blinds the enemy. Only useful in a fight.", "price": 25},
    "Compass": {"description": "Points the way to the exit.", "price": 15},
    "Fire Bomb": {"description": "Burns every enemy in the fight for 20, through any armor.", "price": 25},
    "Smoke Bomb": {"description": "Escape any fight except the final one, even an ambush.", "price": 20},
    "Ward Scroll": {"description": "A shimmering ward that absorbs the next 30 damage.", "price": 25},
    "Focus Tonic": {"description": "Focuses you and clears your eyes. Only useful in a fight.", "price": 20},
}

# ---------- Upgrades ----------
# Permanent stat boosts a merchant sells. Each one costs more every time you buy it.
UPGRADES = {
    "Whetstone": {"description": "Sharpen your weapon. +3 attack.", "price": 40, "stats": {"attack": 3}},
    "Armor Patch": {"description": "Rivet new plates on. +2 defense.", "price": 40, "stats": {"defense": 2}},
    "Hearty Stew": {"description": "A meal that sticks to your ribs. +10 max HP.", "price": 35, "stats": {"max_health": 10}},
    "Phrasebook": {"description": "Monster idioms, annotated. +6 speech.", "price": 35, "stats": {"speech": 6}},
}

# ---------- Special moves ----------
# "source" is the race or synergy that grants the move. "cooldown" is how many rounds you
# wait before using it again; 0 means once per fight.
MOVES = {
    # Race moves
    "Rally": {"source": "Human", "cooldown": 0,
              "description": "Recover 25% of your max HP and shake off poison and blindness."},
    "Pilfer": {"source": "Kobold (Western)", "cooldown": 2,
               "description": "A quick jab for 75% damage that steals some gold."},
    "Scamper": {"source": "Kobold (Eastern)", "cooldown": 3,
                "description": "Dart aside. The enemy's next attack misses, even a feint."},
    "Rampage": {"source": "Orc", "cooldown": 2,
                "description": "Hit for double damage, but take 50% more damage this round."},
    "Aimed Shot": {"source": "Elf", "cooldown": 2,
                   "description": "A shot that can't miss and ignores armor."},
    "Shield Bash": {"source": "Dwarf", "cooldown": 2,
                    "description": "Block. If you block a charged attack, the bash staggers it out of its next turn."},
    "Slip Away": {"source": "Halfling", "cooldown": 0,
                  "description": "Vanish from any fight except the final one, even an ambush."},
    "Frenzy": {"source": "Half-Troll", "cooldown": 3,
               "description": "Hit for 1.25x damage and heal a third of what you deal."},
    "Brew": {"source": "Gnome", "cooldown": 0,
             "description": "Mix a random consumable from whatever's in your pockets."},
    "Beguile": {"source": "Fae", "cooldown": 3,
                "description": "Charm the enemy so it loses its next turn. The chance grows with speech."},
    # Synergy moves
    "Firestorm": {"source": "Wildfire", "cooldown": 3,
                  "description": "Hit for 1.5x damage and set the enemy burning (5 poison)."},
    "Toxic Eclipse": {"source": "Nightshade", "cooldown": 3,
                      "description": "Blind the enemy and pump 6 poison into it."},
    "Scald": {"source": "Steam", "cooldown": 2,
              "description": "Hit and always blind the enemy."},
    "Regrowth": {"source": "Overgrowth", "cooldown": 4,
                 "description": "Recover 35% of your max HP."},
    "Bulwark": {"source": "Siege Engine", "cooldown": 2,
                "description": "Block and throw half the blocked hit back at the enemy."},
    "Lance": {"source": "Laser", "cooldown": 2,
              "description": "Hit for 1.5x damage, ignoring armor."},
    "Dusk Step": {"source": "Twilight", "cooldown": 3,
                  "description": "Vanish: the enemy's next attack misses, and your next hit is focused."},
    "Entrench": {"source": "Deep Roots", "cooldown": 3,
                 "description": "Block, and gain 4 defense for the rest of the fight."},
    "Whiteout": {"source": "Blizzard", "cooldown": 3,
                 "description": "Hit every enemy for 80% damage, with a 50% chance to freeze each."},
    "Frost Step": {"source": "Frostwind", "cooldown": 4,
                   "description": "Hit and freeze the enemy, so it loses its next turn."},
    "Drain": {"source": "Vampirism", "cooldown": 2,
              "description": "Hit and heal everything you deal."},
    "Hemotoxin": {"source": "Toxic Blood", "cooldown": 3,
                  "description": "Pump 8 poison into the enemy and heal 8."},
    "Prism Burst": {"source": "Radiance", "cooldown": 3,
                    "description": "Hit every enemy, ignoring armor."},
    "Overload": {"source": "Runic Circuit", "cooldown": 3,
                 "description": "Hit for 2.5x damage, but the surge burns you for 10."},
    "Blight": {"source": "Rot", "cooldown": 3,
               "description": "Double the poison in the enemy (at least +4)."},
    "Dive Bomb": {"source": "Jet Thrusters", "cooldown": 3,
                  "description": "A 1.5x hit that can't miss, then you're out of reach for the round."},
    "Mirror Image": {"source": "Mirage", "cooldown": 3,
                     "description": "Blind the enemy and slip out of reach for the round."},
}

# ---------- Companions ----------
# One wanderer of every race, met at campfires. Each fights beside you, has an ability it uses
# when it helps, and a story it tells one chapter per floor you travel together. Finishing the
# story bonds you: the companion gets stronger and its ability comes back sooner.
COMPANIONS = {
    "Sera": {"race": "Human", "title": "a knight stripped of her title", "ability": "guard",
             "ability_text": "Shield Wall: wards you against the next 15 damage.",
             "intro": "She is polishing a dented shield. The crest on it has been scratched away.",
             "health": 70, "attack": 9, "defense": 4,
             "story": ["I was a knight of the River Court. I swore to protect the prince, and I meant it.",
                       "The night the palace burned, I carried out a stable girl instead of him. The court never forgave me.",
                       "I don't regret it. I came down here to find out if she was worth it. I think she grew up to be someone like you."],
             "bond": "Sera paints a new crest on her shield: yours."},
    "Nix": {"race": "Kobold (Western)", "title": "a treasure hunter with sticky claws", "ability": "snatch",
            "ability_text": "Snatch: a quick hit that steals gold.",
            "intro": "He is counting coins into a jar and hissing at anyone who looks.",
            "health": 55, "attack": 10, "defense": 2,
            "story": ["Every coin I steal goes in this jar. Don't ask me why. Okay, ask me.",
                      "My warren starved one winter because the chieftain hoarded the stores. I swore no one I cared about would go hungry again.",
                      "The jar's for them. I send it home every spring. Don't tell anyone I'm sentimental."],
            "bond": "Nix drops a single gold coin in your hand. \"Jar money. You've earned a share.\""},
    "Pip": {"race": "Kobold (Eastern)", "title": "a scout who never stops sniffing the air", "ability": "distract",
            "ability_text": "Distract: darts in and blinds the enemy.",
            "intro": "Pip's ears swivel toward you long before you see the fire.",
            "health": 50, "attack": 9, "defense": 2,
            "story": ["I can smell a trap three rooms away. Also lunch. Mostly lunch.",
                      "My pack left me behind in these tunnels when I was a pup. I learned the dark by nose.",
                      "I kept scouting because I hoped I'd catch their scent again. Now I think I'd rather keep yours."],
            "bond": "Pip curls up at your feet by the fire, tail thumping. You've been adopted."},
    "Grukka": {"race": "Orc", "title": "a retired arena champion", "ability": "cleave",
               "ability_text": "Cleave: one swing that hits every enemy.",
               "intro": "Grukka is sharpening an axe as long as you are tall.",
               "health": 80, "attack": 11, "defense": 4,
               "story": ["Forty fights in the pit. Forty wins. The crowd chanted my name like a prayer.",
                         "The forty-first was against my brother. They wouldn't let either of us leave until one fell.",
                         "I walked out of that arena and never stopped walking. Down here, at least, the monsters choose to fight."],
               "bond": "Grukka hums an old war song under his breath. It sounds, for once, like a lullaby."},
    "Lirien": {"race": "Elf", "title": "a ranger exiled from her forest", "ability": "volley",
               "ability_text": "Volley: a shot that can't miss and ignores armor.",
               "intro": "Lirien has an arrow on the string before you've said a word.",
               "health": 55, "attack": 11, "defense": 2,
               "story": ["My people say an elf who leaves the forest loses her name. I've been 'the ranger' for twenty years.",
                         "I left to hunt the thing that burned our oldest tree. I found it. It was one of us.",
                         "I could go home if I lied about what I saw. I'd rather keep walking with someone honest."],
               "bond": "Lirien tells you her true name. You promise never to share it."},
    "Brannoc": {"race": "Dwarf", "title": "a miner who lost his crew", "ability": "hammerfall",
                "ability_text": "Hammerfall: a heavy blow with a 50% chance to stun.",
                "intro": "Brannoc is carving names into the wall by firelight.",
                "health": 75, "attack": 10, "defense": 5,
                "story": ["I dug the first tunnel of this dungeon. Did you know that? Nobody knows that.",
                          "We broke into something old and hungry. My crew ran deeper instead of up. I never understood why.",
                          "I carve their names into the walls as I go. When I find the last one, I'll stop."],
                "bond": "Brannoc carves your name into the wall beside his own. \"For the living,\" he says."},
    "Tamsin": {"race": "Halfling", "title": "a cook who follows adventurers for the stories", "ability": "snack",
               "ability_text": "Snack: hands you something warm that heals 15.",
               "intro": "Something smells wonderful. Tamsin waves you over with a ladle.",
               "health": 50, "attack": 7, "defense": 2,
               "story": ["Everyone thinks halflings are just hungry. We're curious. Hunger is a kind of curiosity.",
                         "I've cooked for nine parties down here. Seven didn't come back up.",
                         "I write down each one's favorite meal. I'd like to cook yours at the surface, if you'll let me."],
               "bond": "Tamsin writes down your favorite meal and underlines it twice."},
    "Mosk": {"race": "Half-Troll", "title": "a gentle giant who hates fighting", "ability": "roar",
             "ability_text": "Roar: every enemy loses 2 attack for the fight.",
             "intro": "Mosk is trying very hard to look small. It isn't working.",
             "health": 90, "attack": 9, "defense": 3,
             "story": ["People run when they see me. So I learned to roar first, so nobody has to fight.",
                       "A village once paid me to guard their bridge. Then they paid hunters to chase me off it.",
                       "You're the first one who asked my name before my price. I'll roar for you."],
             "bond": "Mosk tucks a flower behind your ear. It's slightly crushed. It's perfect."},
    "Fizzwick": {"race": "Gnome", "title": "an alchemist with singed eyebrows", "ability": "tincture",
                 "ability_text": "Tincture: cures your poison and blindness and heals 8.",
                 "intro": "A small explosion lights up the corridor, followed by a satisfied \"Aha!\"",
                 "health": 45, "attack": 7, "defense": 2,
                 "story": ["Ninety percent of my potions work. The other ten percent are why I have no eyebrows.",
                           "The Academy expelled me for brewing a cure they didn't want sold cheap.",
                           "I came down here for rare ingredients. I stayed because you keep needing patching up."],
                 "bond": "Fizzwick names a potion after you. It glows a very confident green."},
    "Briar": {"race": "Fae", "title": "a fae who lost her way home", "ability": "glamour",
              "ability_text": "Glamour: charms the enemy out of its next turn.",
              "intro": "Briar is sitting in the fire, perfectly unbothered, humming.",
              "health": 45, "attack": 8, "defense": 1,
              "story": ["Fae can't lie. So when I say I'm lost, I mean it in every way there is.",
                        "I once traded my way home for a mortal's freedom. It seemed a fair bargain at the time.",
                        "I don't want to go back anymore. Mortals are so brief, and so very bright."],
              "bond": "Briar weaves you a ring of glamour. It looks like nothing, and it feels like home."},
}

# ---------- Event rooms ----------
EVENTS = {
    "altar": "A cracked altar drips with something dark. Carved letters read: BLOOD FOR POWER.",
    "fountain": "A fountain of clear water bubbles in the middle of the room. Coins glint at the bottom.",
    "traveler": "A wounded traveler slumps against the wall, clutching a bloody bandage.",
    "chest": "A heavy iron chest sits in the corner, its lock rusted shut.",
    "forge": "An ancient anvil sits under a hood of black stone. The coals beneath it are still warm.",
    "campfire": "A small campfire crackles in the middle of the room.",
}

# ---------- Minor enemies ----------
# One per theme, a small version of that theme's boss. They use the same AI as the bosses.
ENEMIES = {
    "Fire": {"name": "the Ember Imp", "intro": "A cackling imp of living flame drops from the ceiling.",
             "health": 60, "attack": 16, "defense": 2, "stats": {"enemy_defense_down": 2}},
    "Water": {"name": "the Drowned Sailor", "intro": "A waterlogged corpse in a rotting coat lurches out of the pool.",
              "health": 70, "attack": 13, "defense": 3, "stats": {"heal_per_turn": 4}},
    "Ground": {"name": "the Rock Golem", "intro": "A pile of rubble pulls itself together into a hulking shape.",
               "health": 80, "attack": 12, "defense": 10, "stats": {}},
    "Nature": {"name": "the Thornling", "intro": "A knot of thorny vines unfurls into something with teeth.",
               "health": 65, "attack": 12, "defense": 0, "stats": {"heal_per_turn": 5}},
    "Poison": {"name": "the Bloated Toad", "intro": "A toad the size of a cart croaks, green slime dripping from its mouth.",
               "health": 60, "attack": 11, "defense": 2, "stats": {"poison_per_hit": 2}},
    "Tech": {"name": "the Sentry Drone", "intro": "A hovering drone locks onto you with a red targeting laser.",
             "health": 50, "attack": 18, "defense": 0, "stats": {}},
    "Air": {"name": "the Gust Sprite", "intro": "A giggling sprite made of wind whirls around you.",
            "health": 50, "attack": 13, "defense": 2, "stats": {"dodge": 30}},
    "Darkness": {"name": "the Shadow Stalker", "intro": "Your shadow peels off the wall and turns to face you.",
                 "health": 60, "attack": 13, "defense": 2, "stats": {"blind_chance": 25}},
    "Light": {"name": "the Lantern Wisp", "intro": "A floating light drifts closer, and its glow burns.",
              "health": 55, "attack": 11, "defense": 4, "stats": {"pierce": 5}},
    "Ice": {"name": "the Frost Wight", "intro": "A hunched figure of ice crawls out of a frozen wall.",
            "health": 60, "attack": 12, "defense": 4, "stats": {"freeze_chance": 10}},
    "Blood": {"name": "the Blood Leech", "intro": "A leech the size of a dog drops from the ceiling, already swollen.",
              "health": 55, "attack": 12, "defense": 2, "stats": {"lifesteal": 30}},
    "Arcane": {"name": "the Rune Wisp", "intro": "A flickering glyph peels off the wall and starts chanting.",
               "health": 50, "attack": 13, "defense": 3, "stats": {"pierce": 3}},
}
MIMIC = {"name": "the Mimic", "intro": "The chest yawns open, and keeps opening. It has teeth.",
         "health": 70, "attack": 14, "defense": 5, "stats": {}}

# Elite enemies are tougher, carry one of these traits, and drop better loot.
ELITE_AFFIXES = {
    "Raging": {"attack": 5},
    "Armored": {"defense": 5},
    "Venomous": {"poison_per_hit": 3},
    "Swift": {"dodge": 20},
    "Vampiric": {"lifesteal": 30},
    "Frostbound": {"freeze_chance": 15},
    "Spiked": {"thorns": 4},
}

TRAP_TEXT = {
    "Fire": "Jets of flame burst from the floor!",
    "Water": "The floor tilts and dumps you into freezing water!",
    "Ground": "The ceiling collapses in a shower of rocks!",
    "Nature": "Vines whip out of the walls and lash at you!",
    "Poison": "Needles shoot from the walls!",
    "Tech": "A hidden turret opens fire!",
    "Air": "A sudden gust slams you into the wall!",
    "Darkness": "Something in the dark lunges at you!",
    "Light": "A searing beam sweeps across the room!",
    "Ice": "The floor turns to slick ice and you slam into the wall!",
    "Blood": "Rusted hooks swing down from the ceiling!",
    "Arcane": "A rune on the floor flares and blasts you!",
}

# ---------- Persuasion ----------
# What you argue as you talk a boss out of fighting, in order ({name} is the boss).
PERSUASIONS = [
    "You tell {name} that whatever it was guarding down here is long gone.",
    "You remind {name} of who it was before the dark took hold.",
]
# ---------- Bosses ----------
# The final floor's theme picks the boss. "stats" uses the same keys as artifacts.
# "taunt" is the fallback if Gemini doesn't write one; {address} is filled in from the player's race.
# "story" is told one chapter at a time when you talk to the boss and your speech wins out;
# "last_words" is what it says when it falls (if Gemini doesn't write something for this run).
# "rumor" is what a monster you talk down tells you about it; "epilogue" is how it ends if you spare it
# when it's beaten (mercy); "accord" is how it ends if you talk it out of fighting at all.
BOSSES = {
    "Fire": {
        "name": "the Inferno Wyrm",
        "intro": "A dragon of living magma uncoils from the lava, its breath melting the stone at your feet.",
        "taunt": "Another {address} come to warm my lair? You'll burn like all the rest.",
        "health": 520, "attack": 36, "defense": 5,
        "stats": {"enemy_defense_down": 5},
        "phase_two": {"text": "The Wyrm's scales crack open, and raw magma pours through the gaps!",
                      "stats": {"attack": 10}},
        "story": ["I was a hatchling once, curled in a forge-fire the dwarves kept burning for a thousand years.",
                  "When they let the fire die, I ate the forge to stay warm. Then the mountain. Then the dwarves.",
                  "I am not cruel. I am only cold, and I have never once stopped being cold."],
        "last_words": "The fire goes out... and still, I am so cold.",
        "rumor": "They say the Inferno Wyrm hatched in a dwarven forge, and has been cold ever since the fire died.",
        "epilogue": "The Wyrm curls up in the embers of its lair, and for the first time in an age, it sleeps warm.",
        "accord": "The Wyrm lowers its head and lets you walk past untouched. Behind you, it starts stoking the old forge back to life.",
    },
    "Water": {
        "name": "the Tidal Leviathan",
        "intro": "The water rises, and a serpent the size of a ship rises with it. Its wounds close as it moves.",
        "taunt": "The tide has carried many a {address} down here. None ever floated back up.",
        "health": 540, "attack": 42, "defense": 8,
        "stats": {"heal_per_turn": 12},
        "phase_two": {"text": "The Leviathan dives and resurfaces, the whole lake flowing into its wounds!",
                      "stats": {"heal_per_turn": 8}},
        "story": ["This lake was a sea, once. I swam its whole width in a day and never touched the bottom.",
                  "Men dammed the rivers that fed it. Year by year the shore crept closer, and I grew to fill what was left.",
                  "Every wound I heal is the sea refusing to die. Kill me, and you kill the last of it."],
        "last_words": "The tide... goes out...",
        "rumor": "They say the Leviathan is all that's left of a sea that men drained dry.",
        "epilogue": "The Leviathan sinks into the deep water, slow and calm. Far above, a dammed river begins to trickle free.",
        "accord": "The Leviathan slides back beneath the surface without another blow. The water stills, and stepping stones rise for you to cross.",
    },
    "Ground": {
        "name": "the Stone Colossus",
        "intro": "The wall in front of you stands up. It is a giant of solid rock, and almost nothing can scratch it.",
        "taunt": "A {address}? I have outlasted mountains. I will outlast you.",
        "health": 620, "attack": 42, "defense": 25,
        "stats": {},
        "phase_two": {"text": "The Colossus sheds its cracked outer shell, lighter and furious!",
                      "stats": {"defense": -10, "attack": 15}},
        "story": ["I was raised to guard a gate. Who built me, I no longer remember.",
                  "The city behind the gate crumbled to dust centuries ago. No one ever told me to stop.",
                  "If I fall to you, I will have done my duty to the very end. Strike true, then."],
        "last_words": "My watch... is ended.",
        "rumor": "They say the Colossus still guards the gate of a city that crumbled centuries ago.",
        "epilogue": "The Colossus kneels and lets its watch end at last. In time, it will make a fine mountain.",
        "accord": "The Colossus steps aside from the gate it has guarded for centuries, and turns, for the first time, to look at what lies behind it.",
    },
    "Nature": {
        "name": "the Elder Treant",
        "intro": "An ancient tree tears its roots from the soil. Every leaf it drops grows back at once.",
        "taunt": "Little {address}, you will make fine soil for my roots.",
        "health": 620, "attack": 53, "defense": 0,
        "stats": {"heal_per_turn": 18},
        "phase_two": {"text": "Poisonous thorns burst from the Treant's bark!",
                      "stats": {"poison_per_hit": 3}},
        "story": ["I was a sapling when the first diggers came, and they cut down my grove to shore up their tunnels.",
                  "I drank their blood through my roots and grew strong on it. I have been hungry ever since.",
                  "Spare an old tree a moment. No one has spoken to me kindly in an age."],
        "last_words": "Plant my seed... somewhere with sun.",
        "rumor": "They say the Elder Treant's grove was cut down to shore up these very tunnels.",
        "epilogue": "The Treant sinks its roots into a shaft of daylight you never noticed. Its leaves turn green again.",
        "accord": "The Treant draws its roots back into the soil and lets you pass. A single flower opens where you stood.",
    },
    "Poison": {
        "name": "the Venom Matriarch",
        "intro": "A spider as wide as the chamber drops from the ceiling, its fangs dripping green.",
        "taunt": "Come closer, {address}. My children are hungry.",
        "health": 580, "attack": 39, "defense": 5,
        "stats": {"poison_per_hit": 3},
        "phase_two": {"text": "The Matriarch rears back and sprays venom straight at your eyes!",
                      "stats": {"poison_per_hit": 2, "blind_chance": 15}},
        "story": ["My children were hunted for their silk. Thousands of them, spun into gowns for queens.",
                  "So I fled down here and laid my eggs where no light could ever find them.",
                  "Every adventurer who comes down smells of the queens' perfume. Can you blame me?"],
        "last_words": "Hide, my children... hide...",
        "rumor": "They say the Venom Matriarch hides her eggs down here, away from the queens who hunted her children.",
        "epilogue": "The Matriarch gathers her brood and slips into the cracks. You hear them skitter away, safe.",
        "accord": "The Matriarch pulls her brood close and lets you go. Her children watch you leave, and none of them follow.",
    },
    "Tech": {
        "name": "the Overseer",
        "intro": "A towering machine powers on, every cannon on its frame swiveling toward you.",
        "taunt": "Scanning... one {address}. Threat level: negligible. Commencing disposal.",
        "health": 400, "attack": 51, "defense": 0,
        "stats": {},
        "phase_two": {"text": "WARNING: SAFETY LIMITS DISABLED. The Overseer's cannons glow white-hot!",
                      "stats": {"attack": 10, "dodge": 15}},
        "story": ["LOG 1: Directive: protect the facility. Facility personnel: 214. Current personnel: 0.",
                  "LOG 2: Personnel departed 300 years ago. Directive was never rescinded. Continuing.",
                  "LOG 3: Query: if no one remains to protect, what is the facility for? Query unresolved."],
        "last_words": "DIRECTIVE... RESCINDED. Thank... you.",
        "rumor": "They say the Overseer still guards a facility nobody has worked in for three hundred years.",
        "epilogue": "DIRECTIVE UPDATED: PROTECT VISITORS. The Overseer powers down its cannons and holds the door open for you.",
        "accord": "OVERRIDE ACCEPTED. The Overseer opens every door in the facility and logs your name: first visitor in three hundred years.",
    },
    "Air": {
        "name": "the Storm Harpy",
        "intro": "A shriek splits the wind, and a winged shape too fast to follow circles above you.",
        "taunt": "Look at the {address}, stuck to the ground like a worm!",
        "health": 470, "attack": 49, "defense": 5,
        "stats": {"dodge": 35},
        "phase_two": {"text": "The Harpy whips the air into a howling cyclone!",
                      "stats": {"dodge": 15}},
        "story": ["I had a flock, once. We rode the storms above the mountains.",
                  "We were caught in a storm that would not end. Only I flew out of it.",
                  "I keep the wind howling down here so I never have to hear how quiet it is alone."],
        "last_words": "The wind... is finally still.",
        "rumor": "They say the Storm Harpy is the last of a flock lost in a storm that never ended.",
        "epilogue": "The Harpy climbs the shaft toward open sky, and the howling wind falls quiet behind it.",
        "accord": "The Harpy lands, folds her wings, and lets the wind die. In the quiet, she waves you on.",
    },
    "Darkness": {
        "name": "the Shade King",
        "intro": "The torches gutter out. Something wearing a crown of shadow steps out of the dark.",
        "taunt": "Kneel, {address}. In my kingdom, you will never see the light again.",
        "health": 510, "attack": 32, "defense": 5,
        "stats": {"blind_chance": 35},
        "phase_two": {"text": "The Shade King's crown swallows the last of the light!",
                      "stats": {"blind_chance": 20, "pierce": 5}},
        "story": ["I was king of a bright city. I feared the dark, so I had a lamp lit in every window.",
                  "My people starved to pay for the oil. When they rose against me, I hid in the cellar.",
                  "I have hidden down here ever since, and the dark made me its king instead."],
        "last_words": "At last... a light.",
        "rumor": "They say the Shade King was once a king of light who hid from his own people.",
        "epilogue": "The Shade King lifts off his crown and sets it down. In the dark, a single candle flickers to life.",
        "accord": "The Shade King steps back into his shadows and lets you pass. As you go, he lights a lamp in the window behind you.",
    },
    "Light": {
        "name": "the Radiant Seraph",
        "intro": "A blinding figure with six burning wings descends. Its light passes straight through your armor.",
        "taunt": "A {address}, here? You are unworthy to look upon me.",
        "health": 500, "attack": 36, "defense": 10,
        "stats": {"pierce": 10},
        "phase_two": {"text": "The Seraph's wings flare until the whole room turns white!",
                      "stats": {"pierce": 5, "heal_per_turn": 8}},
        "story": ["I was sent down to judge this place, and I found it wanting.",
                  "Then my makers stopped answering. I cannot go home until the judgment is finished.",
                  "So I judge everyone who comes, forever. I have never found one worthy. I am not sure I am allowed to."],
        "last_words": "Worthy... at last. I can go home.",
        "rumor": "They say the Radiant Seraph can't go home until it finds someone worthy.",
        "epilogue": "The Seraph looks at you a long while, then rises, wings folding, toward a home it had almost forgotten.",
        "accord": "The Seraph lowers its blade. \"Judgment is suspended,\" it says, and lets you walk free.",
    },
    "Ice": {
        "name": "the Glacier Queen",
        "intro": "A woman of blue ice rises from a frozen throne. Frost spreads from every footstep.",
        "taunt": "A {address}, come to warm my halls? Stay. Stay forever.",
        "health": 520, "attack": 42, "defense": 10,
        "stats": {"freeze_chance": 12},
        "phase_two": {"text": "The Queen's crown shatters, and a blizzard howls out of the cracks!",
                      "stats": {"attack": 8, "freeze_chance": 8}},
        "story": ["I was a healer once. I froze fevers out of children with a touch.",
                  "A plague came that ice could not cure. I froze the whole village to stop it spreading. They are still in there, waiting.",
                  "Every spring I try to thaw them, and every spring I am afraid. So it stays winter."],
        "last_words": "Spring... at last...",
        "rumor": "They say the Glacier Queen froze a whole village to save it, and never found the courage to thaw it.",
        "epilogue": "The Queen lays a hand on the frozen wall. Somewhere above, ice begins to drip, and a child coughs awake.",
        "accord": "The Queen steps aside, and the frost on the walls recedes a hand's width. It's a start.",
    },
    "Blood": {
        "name": "the Crimson Countess",
        "intro": "A noblewoman in a gown of drying blood rises from a velvet coffin, smiling with too many teeth.",
        "taunt": "How kind of you to visit, {address}. I was getting so thirsty.",
        "health": 520, "attack": 37, "defense": 6,
        "stats": {"lifesteal": 30},
        "phase_two": {"text": "The Countess bites her own wrist, and her wounds drink the blood back in!",
                      "stats": {"lifesteal": 20, "attack": 6}},
        "story": ["I was dying once, of an ordinary fever. My husband found a cure in an old book.",
                  "The cure needed blood. Just a little, at first. Then a servant's worth. Then a village's.",
                  "He died of guilt a century ago. I keep drinking so his sin won't have been for nothing."],
        "last_words": "Tell him... I'm coming home...",
        "rumor": "They say the Crimson Countess drinks only because her husband's cure demanded it.",
        "epilogue": "The Countess lies back in her coffin and lets the fever she cheated finally have her, peacefully.",
        "accord": "The Countess closes her coffin from the inside. \"I'll fast,\" she says. \"For a century. For him.\"",
    },
    "Arcane": {
        "name": "the Archmage Eternal",
        "intro": "An old man floats above a ring of turning runes. Every word he mutters bends the air.",
        "taunt": "A {address}? Fascinating. Hold still while I take notes on your death.",
        "health": 450, "attack": 36, "defense": 8,
        "stats": {"pierce": 4, "dodge": 10},
        "phase_two": {"text": "The Archmage tears a page out of the air itself, and the runes blaze white!",
                      "stats": {"attack": 10, "pierce": 4}},
        "story": ["I sealed myself down here to finish one spell. A spell to undo a single mistake.",
                  "I've cast it nine thousand times. Each time, the mistake happens a different way.",
                  "I'm beginning to suspect the mistake was sealing myself down here."],
        "last_words": "Finally... the last variable...",
        "rumor": "They say the Archmage has been casting one spell for nine thousand years, trying to undo a single mistake.",
        "epilogue": "The Archmage lets the runes go dark and laughs for the first time in centuries. \"Let it stay undone.\"",
        "accord": "The Archmage closes his book. \"Perhaps I'll study you instead,\" he says, and lets you pass.",
    },
    STELLAR: {
        "name": "the Astral Sovereign",
        "intro": "The stars themselves gather into a figure crowned with a ring of planets. Every element bends around it.",
        "taunt": "So, a {address} has read the stars. Few ever do. Fewer survive.",
        "health": 600, "attack": 42, "defense": 12,
        "stats": {"heal_per_turn": 8, "poison_per_hit": 2, "dodge": 15, "blind_chance": 15,
                  "pierce": 6, "enemy_defense_down": 3, "constellation": 2, "gravity": 1},
        "phase_two": {"text": "The Sovereign's form collapses into a blazing supernova!",
                      "stats": {"attack": 10, "pierce": 4, "heal_per_turn": 4}},
        "story": ["Before your world cooled, I counted the stars. All of them. It took an age.",
                  "Then one went out. Then another. I gathered the rest into myself to keep them safe.",
                  "Every artifact in this dungeon is a fallen star I could not catch. You have been carrying my children."],
        "last_words": "Return them... to the sky...",
        "rumor": "They say every artifact down here is a fallen star the Astral Sovereign failed to catch.",
        "epilogue": "You hold out the stars you carried. The Sovereign gathers them gently and returns to the sky, one more light among many.",
        "accord": "The Sovereign opens its hands, and the stars part to let you through. It will keep watching, but no longer as a jailer.",
    },
}

FALLBACK_DESCRIPTIONS = {
    "Fire": "Heat ripples off cracked obsidian walls. Rivers of magma light the halls a flickering orange.",
    "Water": "Your boots splash through ankle-deep water. Somewhere in the dark, a waterfall roars.",
    "Ground": "Heavy stone pillars hold up a low ceiling. Dust falls with every distant rumble.",
    "Nature": "Roots split the floor, and glowing flowers climb the walls. The air smells of rain and moss.",
    "Poison": "A green haze hangs in the air. Puddles of something bubbling line the cracked tiles.",
    "Tech": "Cold steel corridors hum with power. Red lights blink as cameras turn to follow you.",
    "Air": "Wind howls through open arches that look out on nothing but clouds. The floor sways under your feet.",
    "Darkness": "Your torch lights only a few steps ahead. Beyond that, the dark seems to breathe.",
    "Light": "White marble glows from within, so bright you have to squint. There are no shadows here at all.",
    "Ice": "Every surface is rimed with frost. Your breath hangs in the air, and somewhere a glacier groans.",
    "Blood": "The walls are a wet, dark red, and they pulse faintly, like something breathing.",
    "Arcane": "Runes crawl across the walls and rearrange themselves when you aren't looking.",
    # The Stellar floor is static, so this is always its description
    STELLAR: ("The floor falls away into an endless night sky. You walk on paths of starlight between "
              "drifting planets, and every element you have seen so far swirls together in the distance."),
}


def fallback_taunt(boss_key, race):
    return BOSSES[boss_key]["taunt"].format(address=RACES[race]["address"])


# ---------- Merging in the rest of the content ----------
# People, places and bosses live in their own modules; everything is used through this one.
from data_bosses import MORE_BOSSES  # noqa: E402
from data_people import AFFINITIES, MERCHANTS, MOVE_ROLES, NEW_COMPANIONS, NEW_RACES, RACE_MOVES  # noqa: E402,F401
from data_themes import (  # noqa: E402,F401
    ALT_ENEMIES, ATTUNEMENTS, HAZARDS, IDENTITIES, LEGENDARIES, NEW_CONSUMABLES, NEW_DESCRIPTIONS,
    NEW_ELITE_AFFIXES, NEW_ENEMIES, NEW_SYNERGIES, NEW_THEME_ITEMS, NEW_TRAP_TEXT, RIDDLES, SECOND_IDENTITY_ITEMS,
    SECRET_ITEMS, SYNERGY_MOVES,
)

RACES.update(NEW_RACES)
for _race, (_home, _bane) in AFFINITIES.items():
    RACES[_race]["affinity"], RACES[_race]["bane"] = _home, _bane
for _name, _roles in MOVE_ROLES.items():
    MOVES[_name]["roles"] = _roles
MOVES.update(RACE_MOVES)
MOVES.update(SYNERGY_MOVES)
COMPANIONS.update(NEW_COMPANIONS)
ITEMS.update(NEW_THEME_ITEMS)
ITEMS.update(SECRET_ITEMS)
for _theme, _items in SECOND_IDENTITY_ITEMS.items():
    ITEMS[_theme].update(_items)
SYNERGIES.update(NEW_SYNERGIES)
CONSUMABLES.update(NEW_CONSUMABLES)
COMMON_CONSUMABLES = [name for name, info in CONSUMABLES.items() if not info.get("secret")]  # sold and dropped
ENEMIES.update(NEW_ENEMIES)
ELITE_AFFIXES.update(NEW_ELITE_AFFIXES)
TRAP_TEXT.update(NEW_TRAP_TEXT)
FALLBACK_DESCRIPTIONS.update(NEW_DESCRIPTIONS)
BOSSES.update(MORE_BOSSES)
for _key, _boss in BOSSES.items():
    _boss.setdefault("theme", _key)
THEME_BOSSES = {}  # theme -> the keys of its bosses
for _key, _boss in BOSSES.items():
    THEME_BOSSES.setdefault(_boss["theme"], []).append(_key)

ITEM_THEME = {name: theme for theme, items in ITEMS.items() for name in items}
ITEM_THEME.update({name: item["theme"] for name, item in LEGENDARIES.items()})


def item_info(name):
    """An artifact's entry, whether it's an ordinary one or a legendary."""
    return LEGENDARIES.get(name) or ITEMS[ITEM_THEME[name]][name]
