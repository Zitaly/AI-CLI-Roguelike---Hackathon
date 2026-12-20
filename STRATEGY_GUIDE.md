# Mystery Dungeon Strategy Guide

How to survive the dungeon, build a character that works, and reach every ending. Every number in
this guide comes straight from the game's files.

Start a game with `python main.py`. Add `--difficulty hard` for hard mode, or `--offline` to play
without Gemini. Type `?` at any prompt for help, and `hint` in a fight to ask the advisor.

---

## 1. The ten rules

1. **Block wind-ups.** When an enemy "gathers its strength", it's about to hit for 3x. Blocking cuts
   that to a quarter and leaves you *focused*, so your next hit does double damage.
2. **But don't block every time.** Enemies learn your habits. A boss that sees you always block will
   start **feinting**: a fake wind-up that hits for 1.5x straight through your block. If a boss says
   it "has noticed you always brace", mix in an attack.
3. **Focus against armor.** Focus doubles your attack *before* armor is subtracted. Against heavily
   armored enemies, one focused hit beats two normal ones.
4. **Search, but not too much.** Each floor gives you 6 quiet searches. After that, every search has
   a growing chance (12% per extra search) of bringing an ambush.
5. **Collect three of a theme.** Two different themes unlock a synergy and a new move; three
   artifacts of one theme attune you to it.
6. **Talk to the boss.** Every boss has a three-chapter story. Each chapter you draw out costs it a
   turn, and the full story lowers its defense and reveals its feints.
7. **Know your home floor.** Every race hits 15% harder and ignores hazards on one theme, and hits
   10% softer on another (see section 7).
8. **Spend your gold.** Two potions first, then permanent upgrades, then tempering your best
   artifact. Gold sitting in your pocket at the boss is wasted.
9. **Recruit a companion.** Companions fight every round, use their ability when it helps, and get
   stronger every floor.
10. **Use `hint`.** The advisor knows every rule. When you're unsure, ask, then decide.

---

## 2. Commands

**While exploring:**

| Command | Short | Does |
|---|---|---|
| `inspect` | `i` | Search the room (3 searches per room; each makes noise) |
| `go <dir>` | `n s e w` | Move to another room |
| `map` | `m` | Show the map and its key |
| `descend` | `d` | Take the stairs (in the exit room) |
| `pray` | `p` | Rest at a shrine: +50 HP, cures poison and blindness, once |
| `look` | `l` | Return to an event you walked away from |
| `shop` / `buy <item>` | | Trade with a merchant |
| `temper <artifact>` | | Pay a merchant to upgrade an artifact (two levels at most) |
| `chat` | | Hear the next chapter of your companion's story (one per floor) |
| `use <item>` | `u` | Use a consumable. Names can be shortened (`use pot`). |
| `stats` | `c` | Your stats, artifacts, moves, items and companion |

**While fighting:**

| Command | Short | Does |
|---|---|---|
| `attack` | `a` | Hit your target |
| `block` | `b` | Take a quarter of the damage; blocking a real charge focuses you |
| `focus` | `f` | Skip your attack; your next hit does double damage |
| `<move name>` | | Use a special move (type part of the name) |
| `talk` | `t` | Talk a monster down, or draw out a boss's story |
| `bribe` | | Pay a minor monster to leave |
| `target <n>` | `tg` | Choose which enemy to hit when there are several |
| `flee` | `r` | Run back to the last room (the enemy gets one free swing) |
| `hint` | `h` | Ask the advisor what to do and why |
| `auto` | | Let the advisor fight until you're under 30% health |

**Map key:** `@` you, `E` exit, `B` boss, `X` enemy, `+` shrine, `$` merchant, `!` event,
`?` unexplored, and a number for searches left.

---

## 3. How fights work

Each round, you act first. Then your companion acts, then every enemy, then poison, bleeding and
healing tick.

### What enemies do

| Enemy move | What it means | Your answer |
|---|---|---|
| **attack** | A normal hit | Attack back |
| **wind-up** ("gathers its strength") | Next turn: a **charge** (3x damage) or a **feint** (1.5x, ignores blocks) | Usually block. Against a boss that expects you to block, consider attacking. |
| **guard** ("raises its guard") | Your next hit does a quarter of its damage. It can't guard two turns in a row. | Focus now, then hit after its guard drops |

Minor monsters plan 2 turns ahead; bosses plan 3 turns ahead, and **only bosses feint**.

### Enemies learn

Every enemy tracks how often you block, separately for wind-ups and normal turns. Bosses also
start the fight knowing what their servants saw: the boss tells you its estimate at the start
("expects you to block 80% of its wind-ups"). The `stats` command in a fight shows its current
estimate.

* If it thinks you always block wind-ups, it feints.
* If it thinks you never block, it charges.
* The best defense is to stay unpredictable, especially in **hard mode**, where the boss simulates
  hundreds of possible futures and punishes habits hard.

Once you tell a boss's whole story (section 5), its wind-ups show whether they're real or a feint.

### Statuses

| Status | Effect | Cure |
|---|---|---|
| **Poison** | Damage each turn equal to its stacks, fading by 1 per turn (max 30) | Antidote, Rally, Shed Skin, Lucky Break, Tidal Surge, a shrine |
| **Bleed** | Full damage each turn, with no fading, until 3 turns after the last cut. **Halves all healing.** | Bandage, Rally, Shed Skin, Lucky Break, Tidal Surge |
| **Blind** | 50% chance to miss your next 2 attacks | Eye Drops, Focus Tonic, a shrine, cleansing moves |
| **Frozen, stunned or dazed** | Lose your next turn | Wait it out |
| **Sapped** | Lower attack (up to 8) | Returns after the fight |

Bleed is the one to watch: it stops your potions and regeneration from doing their full job. Cure
it before you heal.

### Phase two

Every boss gets stronger at half health. Have a potion or a heal ready around then.

---

## 4. Exploring

### Searching and noise

* Each room has **3 searches**. The first artifact in a room is likely (60%), and each one found
  makes the next less likely.
* Each floor allows **6 quiet searches** (more with Quiet from the Halfling race, the Silent
  Shroud, or Darkness attunement). After that, each extra search adds 12% ambush chance.
* An ambush resets 3 points of noise.
* **Rule of thumb:** search the first room or two fully, then search only until the noise bar fills.

### Floor hazards

Each theme has a hazard that triggers on searching or on entering a new room. Your race's home
theme never triggers its hazard; your bane theme triggers it twice as often.

| Theme | Hazard | | Theme | Hazard |
|---|---|---|---|---|
| Fire | Search: 5 damage | | Light | Search: blinded |
| Water | Search: *heal* 6 (a good one) | | Ice | Enter: 4 damage |
| Ground | Enter: 6 damage | | Blood | Search: bleed 3 |
| Nature | Search: bleed 3 | | Arcane | Search: random (heal, damage, or a free item) |
| Poison | Search: poison 3 | | Storm | Enter: 6 damage |
| Tech | Search: +1 noise | | Crystal | Search: bleed 2 |
| Air | Enter: lose 5 gold | | Bone | Search: 4 damage |
| Darkness | Enter: bleed 2, and the map hides unexplored rooms | | Sand | Enter: blinded |
| | | | Metal | Search: lose 5 gold |
| | | | Sound | Search: +1 noise |

### Rooms

* **Traps:** 15 damage the first time you enter. Dodge or Trap Sense can avoid them; Poison and
  Darkness traps also poison or blind you.
* **Shrines:** +50 HP and cure poison and blindness, once. Save one for the way out.
* **Merchants:** see section 6.
* **Monsters:** from the second floor down, a room can hold **two** monsters. Use area attacks
  and `target` the weaker one first.
* **Elites** (marked *elite*) have 40% more health and a trait, such as Raging, Armored, Venomous,
  Swift, Vampiric, Frostbound, Spiked or Serrated. They pay double gold, always drop an item, and
  have a 30% chance of an artifact and 8% of a legendary.

### Events (marked `!`)

| Event | Choice | What happens |
|---|---|---|
| **Cursed altar** | Offer | Lose 12 max HP, gain a random artifact. Two offerings unlock the Hungering Deep. |
| **Fountain** | Toss 10 gold | 50%: +5 max HP and +20 HP. 30%: a free item. 20%: nothing. |
| | Drink | +25 HP, but a 30% chance of poison 4 |
| **Wounded traveler** | Help (a potion, or 20 gold) | +3 speech, two items, and a rumor about the final boss (+15% boss talk chance) |
| | Talk | Speech check: the floor's exit marked on your map, and 15 gold |
| **Locked chest** | Pick | Success chance 40% + half your trap sense + half your dodge. Failure: 10 damage and the lock jams. |
| | Smash | Always opens, but half the gold and +3 noise |
| | Either | **15% chance it's a Mimic** |
| **Ancient forge** | Temper | Upgrade one artifact for free |
| **Campfire** | Recruit or hire | A companion joins you (section 8) |

You can walk away from an event and come back later with `look`.

### The star code (Stellar)

Three words of a star code are hidden in rooms on three different floors, found by searching.
Before the final floor, a star-shaped lock asks for the code (`ORION VEGA LYRA`, for example).
Speak all three words in order to open the **Stellar** floor instead of the normal one.

---

## 5. Talking and endings

Speech starts at 10. Races change it (Fae +20, Human +15, Western Kobold +10, Half-Troll −8), as
do a speech artifact in every theme and the Phrasebook upgrade.

### Minor monsters

* Talk chance: **20% + half your speech**, minus 15% for each failed try on that monster.
* Talking one down ends the fight without a kill, and you get no loot. The first monster you
  talk down tells you a **rumor** about the final boss (+15% boss talk chance); later ones mark the
  exit on your map.
* **Bribe:** 15 gold plus a third of the monster's max HP. Speech lowers the price.

### Bosses: three endings

| Ending | How |
|---|---|
| **Kill it** | The usual way |
| **Mercy** | Hear its whole story, beat it below 30% health, then `talk` |
| **Talk it down** | Hear its whole story, then win 3 more persuasion checks, at any health |

* **Story chance:** 10% + half your speech, minus 10% per chapter already told. Each success makes
  the boss **lose its next turn**. Finishing the story cuts its defense by 40% and shows you which
  wind-ups are feints.
* **Persuasion chance:** 10% + half your speech − 20%. Each success cuts its attack by 15%.
* **The rumor adds 15%** to both.
* **Speech build:** with 60+ speech and the rumor, the story chapters land about half the time,
  and each one is a free turn. Even a fighter benefits from trying to talk when the odds are
  above 35%.

All three endings count toward unlocking the Dungeon Heart.

---

## 6. Gold and merchants

**Spending order:** two Health Potions (plus an Antidote if you're an Elf, or a Bandage against
bleeding enemies), then a permanent upgrade, then tempering your best artifact.

| Upgrade | Effect | Base price |
|---|---|---|
| Whetstone | +3 attack | 40 |
| Armor Patch | +2 defense | 40 |
| Hearty Stew | +10 max HP | 35 |
| Phrasebook | +6 speech | 35 |

* Each upgrade costs 50% more every time you buy it, so spread your purchases.
* **Tempering** costs 45 gold per level, up to 2 levels. Each level adds half of the artifact's
  benefits and none of its drawbacks.
* Each merchant also sells **one artifact** from the floor's theme for 90 gold.

### Discounts stack

* **Speech:** a third of your speech, up to 30% off.
* **Specialty:** every merchant is one of the playable races and sells one kind of thing 20%
  cheaper.
* **Kin:** 10% more off if you share the merchant's race.

| Specialty | Merchants |
|---|---|
| Supplies | Tomas (Human), Biscuit (Eastern Kobold), Posy (Halfling), Barnaby (Dogfolk), Hesk (Lizardfolk) |
| Upgrades | Gharza (Orc), Grub (Half-Troll), Pearl (Merfolk), Old Mott (Revenant) |
| Artifacts | Skritch (Western Kobold), Aelindra (Elf), Thistle (Fae), Saffron (Catfolk), Vashka (Dragonborn) |
| Tempering | Durgin (Dwarf), Tinkerwick (Gnome), Ledger-7 (Construct) |

### Consumables

| Item | Price | Use it for |
|---|---|---|
| Health Potion | 30 | +40 HP. Always carry two. |
| Antidote | 20 | Heavy poison (8 or more per turn) |
| Bandage | 15 | Bleeding, before you heal |
| Eye Drops | 15 | Blindness |
| Flash Bomb | 25 | Blinding a boss that is winding up |
| Fire Bomb | 25 | 20 damage to every enemy, through armor; great against pairs |
| Smoke Bomb | 20 | Escaping any fight except the boss, even an ambush |
| Ward Scroll | 25 | Absorbs 30 damage; read it before a wind-up lands |
| Focus Tonic | 20 | Focus without spending your attack, and cure blindness |
| Compass | 15 | Marks the exit |

Gnomes, the Alchemist's Bandolier and the Brine Flask make potions, bombs and wards stronger.

---

## 7. Races

Everyone starts with 100 HP, 10 attack, 5 defense and 10 speech. Each race changes those stats,
has a move from the start and a second move from **floor 3**, and has a **home** theme (+15%
damage, no hazards) and a **bane** theme (−10% damage, hazards twice as often).

| Race | Strengths and weaknesses | Moves | Home / Bane |
|---|---|---|---|
| **Human** | +15 HP, +15 speech | Rally (heal 25% and cure everything, once per fight), Steady Aim (ward 10 + focus) | Light / Darkness |
| **Kobold (Western)** | +5 attack, +10 speech, more loot; −3 defense | Pilfer (75% hit + steal gold), Coin Shower (pay 15 gold, enemy loses a turn) | Metal / Water |
| **Kobold (Eastern)** | +5 attack, +10 dodge; −15 HP | Scamper (dodge the next attack, even a feint), Nip (60% hit + bleed 4) | Air / Ice |
| **Orc** | +8 attack, +6 defense; −15 dodge, −5 speech | Rampage (2x hit, but you take 50% more that round), War Cry (all enemies −2 attack, you focus; once per fight) | Blood / Arcane |
| **Elf** | +20 dodge, +5 speech; poison hurts 50% more | Aimed Shot (can't miss, ignores armor), Volley (70% hit on every enemy) | Nature / Tech |
| **Dwarf** | +10 HP, +4 defense, half damage from poison; −10 dodge | Shield Bash (block; a blocked charge stuns), Stoneskin (+4 defense for the fight) | Ground / Air |
| **Halfling** | Quieter searches (+2), 50% trap sense, +10 dodge; −5 HP | Slip Away (escape any minor fight), Lucky Break (cure all + ward 15) | Darkness / Light |
| **Half-Troll** | +5 HP, regenerates 1 per turn, hits harder when hurt; −6 defense, −8 speech | Frenzy (1.25x hit, heal a third of it), Regenerate (heal 25%) | Bone / Fire |
| **Gnome** | Consumables 50% stronger, starts with 2 potions; −2 attack, −10 HP | Brew (make a random item, once per fight), Gadget (80% hit on every enemy, through armor) | Arcane / Storm |
| **Fae** | +20 speech, +15 dodge | Beguile (stun; chance grows with speech, halved on bosses), Glamour Veil (dodge + blind) | Crystal / Metal |
| **Catfolk** | +6% crit, +10 dodge; −5 HP | Pounce (1.5x hit, can't miss), Land on Your Feet (dodge + heal 20%) | Sand / Water |
| **Dogfolk** | +5 HP, +5 speech, 25% trap sense, companions deal 50% more | Howl (focus + your companion's ability is ready again at once), Pack Tactics (hit, and your companion strikes too) | Sound / Storm |
| **Lizardfolk** | Regenerates 1, +2 defense, half damage from poison; −5 speech | Shed Skin (cure all + heal 15%), Tail Whip (break guard + bleed 4) | Poison / Ice |
| **Merfolk** | Regenerates 1, +5 dodge, +5 speech | Tidal Surge (80% hit on every enemy + cure yourself), Siren Song (60% stun) | Water / Sand |
| **Construct** | +3 defense; immune to poison, bleed and blindness; potions only half work | Self-Repair (heal 30%; full strength), Overcharge (2x hit, but you take 50% more that round) | Storm / Water |
| **Dragonborn** | +4 attack, +5 HP; −3 speech | Dragon Breath (90% hit on every enemy + bleed 3), Scale Ward (ward 25) | Fire / Ice |
| **Revenant** | **Comes back from death once per run** at 30% HP; −25 HP, −4 speech | Soul Rend (hit through armor + heal a quarter of it), Grave Chill (enemy loses a turn) | Bone / Light |

**Good first races:** Human (forgiving and good at talking), Dwarf (tough, and Shield Bash turns
wind-ups into free turns) and Orc (raw power). **For talkers:** Fae, then Human or Western Kobold.
**For companion builds:** Dogfolk.

---

## 8. Companions

You'll meet them at campfires: one for each race. Recruiting is a speech check (25% + half your
speech); if that fails, they'll join for about 60 gold.

* They fight every round and use their ability when it helps.
* They gain +2 attack and +8 HP each floor.
* Monsters swing at them a quarter of the time. A knocked-out companion is back on the next floor.
* `chat` once per floor to hear their story. After three chapters you **bond**: +3 attack, +15 HP,
  +2 defense, and their ability comes back sooner.
* Meeting a companion of your own race gets a warmer welcome.

| Companion | Race | Ability |
|---|---|---|
| Sera | Human | Ward on you (15) |
| Nix | Western Kobold | Hit + steal gold |
| Pip | Eastern Kobold | Blind the enemy |
| Grukka | Orc | Hit every enemy |
| Lirien | Elf | Can't-miss shot through armor |
| Brannoc | Dwarf | Heavy hit, 50% stun. Bonding with him unlocks the Hungering Deep. |
| Tamsin | Halfling | Heal you 15 when you're hurt |
| Mosk | Half-Troll | All enemies −2 attack |
| Fizzwick | Gnome | Cure your poison and blindness + heal 8 |
| Briar | Fae | Charm the enemy out of a turn. Bonding with her helps unlock the Fae Court. |
| Mirri | Catfolk | Guaranteed critical hit |
| Rook | Dogfolk | Hit + bleed |
| Ssessa | Lizardfolk | Blind + poison |
| Coral | Merfolk | Heal you 12 |
| Cog | Construct | Big ward (20) when you're hurt |
| Ember | Dragonborn | Fire on every enemy + bleed |
| Wren | Revenant | Freeze the enemy, 50% |

**Good pairings:** a frail race wants a healer (Tamsin, Coral) or a shield (Cog, Sera). A
heavy hitter wants a disabler (Pip, Briar, Wren). Grukka and Ember shine in pack fights.

---

## 9. Building your character

Each theme's artifacts follow one of two identities. Every theme also has a speech artifact, and
one rare **legendary** (2% per search, 8% from elites).

| Theme | Identity 1 | Identity 2 | Legendary |
|---|---|---|---|
| Fire | Big damage, burns you | Rage (berserk) | Heart of the Inferno |
| Water | Healing per turn | Stronger consumables | Tidecaller's Trident |
| Ground | Armor | Thorns | Mountain's Spine |
| Nature | Big healing, less armor | Bleed on hit | Worldroot Seed |
| Poison | Poison on hit | Sap enemy attack | Queen's Fang |
| Tech | Raw attack, less armor | Turrets, faster moves | Omega Core |
| Air | Dodge | Riposte (counter when you dodge) | Wings of the Zephyr |
| Darkness | Blind on hit | Stealth and crits | Crown of Night |
| Light | Pierce (ignores armor) | Wards at fight start | Dawnbringer |
| Ice | Freeze (skip enemy turns) | Ice armor | Heart of Winter |
| Blood | Lifesteal | Bleed on hit | Chalice of Ages |
| Arcane | Faster cooldowns, stronger focus | Speech and wards | Codex Infinitum |
| Storm | Chain damage to other enemies | Crits | Thunder King's Gauntlet |
| Crystal | Reflect damage | Cheaper tempering | Prism Heart |
| Bone | Cheat death | Bone armor | Lich's Phylactery |
| Sand | Blind everyone, including you | Treasure | Pharaoh's Mask |
| Metal | Armor adds to attack (ironclad) | More gold and loot | Adamant Plate |
| Sound | Stun on hit (resonance) | Speech | Horn of the Last Hunt |

### Synergies: own one artifact from each theme to unlock the bonus and a move

| Synergy | Themes | Bonus | Move |
|---|---|---|---|
| Wildfire | Fire + Air | +8 attack, less self-burn | Firestorm |
| Nightshade | Darkness + Poison | Double poison on blinded foes | Toxic Eclipse |
| Steam | Fire + Water | +15% blind | Scald |
| Overgrowth | Water + Nature | +5 heal/turn | Regrowth |
| Siege Engine | Ground + Tech | +8 defense | Bulwark |
| Laser | Tech + Light | +6 pierce | Lance |
| Twilight | Light + Darkness | Pierce + blind | Dusk Step |
| Deep Roots | Ground + Nature | +25 max HP | Entrench |
| Blizzard | Ice + Water | +8% freeze | Whiteout (hits all) |
| Frostwind | Ice + Air | Dodge + freeze | Frost Step |
| Vampirism | Blood + Darkness | +10% lifesteal | Drain |
| Toxic Blood | Blood + Poison | Thorns + poison | Hemotoxin |
| Radiance | Arcane + Light | +10% crit | Prism Burst (hits all) |
| Runic Circuit | Arcane + Tech | +1 haste | Overload |
| Rot | Poison + Nature | Heal half the poison on enemies | Blight |
| Jet Thrusters | Air + Tech | Attack + dodge | Dive Bomb |
| Mirage | Air + Light | Dodge + blind | Mirror Image |
| Thunderstorm | Storm + Water | +15% chain | Lightning Rod (hits all) |
| Tempest | Storm + Air | Dodge + crit | Gale Strike |
| Prismatic | Crystal + Light | +10% reflect | Refraction |
| Shatter | Crystal + Sound | +8% stun on hit | Shatterpoint |
| Necromancy | Bone + Darkness | +8% lifesteal | Bone Spear |
| Marrow | Bone + Blood | +20 max HP | Marrow Feast |
| Glass | Sand + Fire | +10% crit | Glassblast (hits all) |
| Sandstorm | Sand + Air | +15% blind | Dust Devil |
| Clockwork | Metal + Tech | +25% ironclad | Piston Punch |
| Iron Mountain | Metal + Ground | +6 defense | Anvil Stance |
| Incantation | Sound + Arcane | +10 speech | Word of Power |
| Birdsong | Sound + Nature | +3 heal/turn | Lullaby (hits all) |

**Attunement:** three artifacts from one theme give a bonus that sharpens its identity. For
example, Fire attunement gives +4 attack and less self-burn; Light gives +3 pierce and a 10 ward
every fight.

### Builds that work

* **Bruiser** (Orc, Dragonborn): Tech and Fire for attack, Clockwork or Siege Engine for defense,
  and Whetstones. Kill things fast, and block wind-ups.
* **Tank** (Dwarf, Construct): Ground, Metal and Ice. Iron Mountain plus Clockwork turns your
  armor into damage, and Spiked Pauldrons hurt anything that hits you.
* **Sustain** (Half-Troll, Lizardfolk, Merfolk): Water and Nature for Overgrowth, plus Blood for
  lifesteal. Watch out for bleeding enemies, which halve your healing.
* **Dodger** (Elf, Eastern Kobold, Catfolk): Air for dodge (capped at 60%), the Riposte Feather
  to punish misses, and Frostwind or Mirage.
* **Controller** (Fae, Merfolk): Ice and Sound to freeze and stun. A frozen boss can't charge.
* **Talker** (Fae, Human): the speech artifacts, the Phrasebook, Incantation, and the traveler's
  rumor. Aim to talk the boss down.

---

## 10. Bosses

Each theme has two possible bosses, and a run picks one at random. Every boss gets stronger at
half health, and all of them plan with the wind-up, feint and guard moves from section 3.

| Boss | Theme | Watch out for | Counter |
|---|---|---|---|
| Inferno Wyrm | Fire | Ignores 5 of your armor | Health over armor |
| Ashen Phoenix | Fire | Bleeds you; heals hard in phase two | Bandages; burst it down after phase two |
| Tidal Leviathan | Water | Heals 12 per turn | Poison, bleed and sap; focus to get through |
| Drowned Admiral | Water | Heals, hits hard | Keep up the pressure |
| Stone Colossus | Ground | 25 defense | Pierce, focus, armor-ignoring moves |
| Earthshaker Titan | Ground | 18 defense; phase two drops armor and adds attack | Same, then defend in phase two |
| Elder Treant | Nature | Heals 18 per turn, hits hard | Bleed (halves its healing!), poison, Rot |
| Hive Mother | Nature | Poison + healing, hits very hard | Antidotes, bleed, blocks |
| Venom Matriarch | Poison | Stacking poison, plus blinds in phase two | Antidotes; Dwarves and Lizardfolk shrug it off |
| Plague Doctor | Poison | Poison + saps your attack | Antidotes; Constructs are immune to the poison |
| Overseer | Tech | No armor, hits very hard | Block wind-ups; feints are likely |
| War Machine | Tech | Crits | Wards, high HP |
| Storm Harpy | Air | 35% dodge, rising further in phase two | Can't-miss moves, Gravity, Aimed Shot |
| Sky Serpent | Air | 30% dodge | Same |
| Shade King | Darkness | 35% blind on hit | Eye Drops, a Construct, cleansing moves |
| Nightmare | Darkness | Blinds and crits | Same |
| Radiant Seraph | Light | Its hits ignore armor; heals in phase two | Health and dodge, not armor |
| Gilded Inquisitor | Light | Pierce + healing | Same |
| Glacier Queen | Ice | Freezes you out of turns | Burst damage, high HP |
| Frost Giant | Ice | Big health, freezes | Same |
| Crimson Countess | Blood | Heals 30% of what she deals | Dodge and wards (no damage dealt means no healing) |
| Butcher | Blood | Heavy bleed | Bandages, Constructs |
| Archmage Eternal | Arcane | Pierce + dodge | Can't-miss moves |
| Runebound Golem | Arcane | Reflects 15% of your damage | Many small hits, lifesteal |
| Thunder Wyrm | Storm | Crits | Wards, blocks |
| Tempest Knight | Storm | Dodge + crits | Can't-miss moves |
| Crystal Matriarch | Crystal | Reflects 20%, 14 defense | Pierce; don't overkill with huge hits when low |
| Gem Hoarder | Crystal | Reflect + crits | Same |
| Bone Colossus | Bone | Bleeds you, tough | Bandages |
| Lich Queen | Bone | Lifesteal + freeze | Burst damage, dodge |
| Sand Pharaoh | Sand | Blinds and dodges | Eye Drops, can't-miss moves |
| Dune Leviathan | Sand | Dodge, big health | Can't-miss moves |
| Iron Tyrant | Metal | 16 defense, and its armor adds to its attack | Pierce, focus |
| Clockwork King | Metal | Crits; speeds up in phase two | Wards |
| Siren Choir | Sound | Stuns and blinds | High HP, Eye Drops |
| Echo Beast | Sound | Stuns and dodges | Same |
| **Astral Sovereign** | Stellar | Everything at once | A balanced build; read its story |

**Tips for every boss:**

* Watch the boss's remarks ("has noticed you always brace"). That's your cue to change your habit.
* Use Flash Bombs and Ward Scrolls on wind-ups, and potions just before phase two.
* If talking is above 35%, a story chapter is worth more than an attack: it costs the boss a turn.

---

## 11. Secret endgame floors

Before the last stairs, the game offers a secret door for each one you've earned. Each replaces
the final floor and its boss.

| Floor | How to unlock it | The boss | How to win |
|---|---|---|---|
| **Hungering Deep** | Bond with Brannoc, or offer at 2 cursed altars | The Hunger Below swallows one of your artifacts every 3 rounds (you lose its stats until the fight ends) and grows stronger | Win fast. Front-load damage, and don't count on any single artifact. |
| **The Mirror** | Find all 3 mirror shards (hidden in rooms, found by searching) | Your Reflection copies **all** your stats, with 10% more health, and knows your habits completely | The hardest fight in the game. Bring potions and wards; your consumables and companion are your edge, since it has neither. Be unpredictable. |
| **Chronos** | Finish 3 floors without getting loud (keep the noise bar from filling) | The Timekeeper acts twice every third round, and once turns back its own wounds | Save burst damage for after its rewind (below 40% health). Use the **Hourglass** found on this floor to undo your own wounds. |
| **Fae Court** | Be Fae, or bond with Briar, **and** talk down 3 monsters | The Queen of Thorns takes half damage from weapons and is hard to persuade | Answer the four riddles on the floor first: each correct answer lowers her persuasion checks and improves your talk chance. Talk her down. |
| **Dungeon Heart** | Across runs: see all three boss endings (kill, mercy, talk down) | The Heart becomes a different theme's boss every 3 rounds | Adapt every few rounds; a balanced build does best. |

Your endings are saved in `~/.mystery_dungeon_progress.json`. The game tells you when the Heart
starts to beat.

**The Fae Court riddles** are multiple choice; the answers are classic riddles. Think, and don't
guess. A wrong answer loses that courtier's favor.

---

## 12. Hard mode

Hard mode (`--difficulty hard`, or choose Hard at the start) adds 10% more elites, and the boss
plans with **Monte Carlo tree search**. It plays out hundreds of possible futures with the real
rules each turn.

* It is ruthless against habits. Against a player who never blocks, it won about two thirds of
  test fights; against one who always blocks, it feints constantly.
* Vary your play: block some wind-ups, attack through others (especially once you can read its
  feints), and use stuns and wards to break up its plans.
* The extra elites mean more legendaries and artifacts, so hard runs are also richer.

The full analysis is in [MCTS_REPORT.md](MCTS_REPORT.md).

---

## 13. Using the advisor well

* `hint` explains its reasoning; the explanation is often more useful than the move itself.
* `auto` is great for routine fights but stops when you drop below 30% health. Take over for
  boss phase two, decisions about talking, and when to spend items.
* The advisor plays safe: it always blocks wind-ups unless it can read a feint. Against a boss
  that has learned you always block, you'll do better than the advisor by attacking at the right
  moment.
