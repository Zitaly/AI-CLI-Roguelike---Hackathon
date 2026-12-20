# Mystery Dungeon

[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/tests-pytest-green.svg)](https://pytest.org/)

A text-based roguelike dungeon crawler built in Python. The player can explore procedurally generated floors,
collect themed artifacts, recruit companions, build race and artifact synergies, and defeat bosses
with several different combat and dialogue outcomes.

## Purpose
The purpose of this project was to see how agentic coding can work for creating simple games and to test out the use of AI APIs.


## Features

- Procedurally generated dungeon layouts and room connections
- Three to five regular floors plus a final boss floor
- Multiple playable races with distinct stats and special moves
- Artifact themes, synergies, attunements, legendary items, and equipment upgrades
- Minor enemies, elite enemies, packs, traps, shrines, merchants, events, and companions
- Adaptive enemy AI with expectimax planning and block-habit learning
- Hard mode boss AI using Monte Carlo tree search
- Combat options for attacking, blocking, focusing, using moves and consumables, and targeting
- Multiple boss outcomes
- Persistent cross-run ending progress for unlocking special content
- Optional Gemini-generated dungeon descriptions and boss dialogue
- Offline fallback text for every Gemini-assisted description

## Requirements

- Python 3.10 or newer
- `pip`
- Optional: a Google Gemini API key

## Installation

Clone the repository and enter the project directory:

```powershell
git clone https://github.com/Zitaly/AI-CLI-Roguelike---Hackathon
cd https://github.com/Zitaly/AI-CLI-Roguelike---Hackathon
```

Create and activate a virtual environment on Windows:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

For development and testing:

```powershell
python -m pip install -r requirements-dev.txt
```

## Running the Game

Start an interactive run:

```powershell
python main.py
```

Useful command-line options:

```powershell
python main.py --offline             # Use built-in text instead of Gemini
python main.py --difficulty normal   # Use expectimax bosses
python main.py --difficulty hard     # Add elites and use MCTS for the final boss
python main.py --seed 42 --offline   # Replay a deterministic dungeon
python main.py --no-color            # Disable ANSI-colored terminal output
```

Set `NO_COLOR` or use `--no-color` to use plain text output.

### Gemini Configuration

Gemini integration is optional. Set `GEMINI_API_KEY` in your environment:

```powershell
$env:GEMINI_API_KEY = "your-api-key"
python main.py
```

If no key is configured, or Gemini fails or times out, the game uses its built-in fallback text.
Use `--offline` to skip Gemini requests entirely.

## Controls

Explore with commands such as:

```text
inspect / i       Search the current room
go north / n      Move north
map / m           Show the dungeon map
descend / d       Take the stairs
pray / p          Rest at a shrine
shop              View a merchant's inventory
buy <item>        Buy an item
temper <item>     Upgrade an artifact
stats / c         View the player and inventory
help / ?          Show available commands
```

Fight with:

```text
attack / a        Attack the current target
block / b         Reduce incoming damage
focus / f         Charge the next attack
talk / t          Talk down an enemy or progress a boss's story
bribe             Pay a minor enemy to leave
use <item>        Use a consumable
target <n>        Choose another enemy
flee / r          Leave the fight
hint / h          Ask the in-game combat advisor
auto              Let the advisor play until the fight ends or health is low
```

See [STRATEGY_GUIDE.md](STRATEGY_GUIDE.md) for detailed mechanics and combat advice.

## Testing

Run the complete test suite:

```powershell
python -m pytest
```

Skip the slower balance simulations:

```powershell
python -m pytest -m "not slow"
```

Run the balance simulator:

```powershell
python simulate.py [runs-per-row] [seed]
```

Run the expectimax-versus-MCTS boss comparison:

```powershell
python mcts.py [fights-per-boss] [seed]
```

The comparison methodology and results are documented in [MCTS_REPORT.md](MCTS_REPORT.md).

## Project Structure

```text
main.py             Interactive command-line entry point
combat.py           Player, enemies, combat rules, and combat AI
dungeon.py          Dungeon, floor, room, event, and loot generation
data.py             Races, items, bosses, enemies, moves, and synergies
dialogue.py         Built-in narrative and combat dialogue
gemini.py           Optional Gemini API integration
settings.py         Game balance values and shared random-number generator
progress.py         Cross-run persistent ending progress
simulate.py         Automated balance and win-rate simulator
mcts.py             Monte Carlo tree search boss planner and experiment
tests/              Pytest suite
STRATEGY_GUIDE.md   Player strategy and command reference
MCTS_REPORT.md      Boss-AI experiment report
```

## Configuration

Most balance values, probabilities, damage multipliers, and AI search parameters are defined in
`settings.py`. The shared `settings.rng` object controls game randomness and can be seeded for
reproducible dungeon runs.

Cross-run progress is saved to `~/.mystery_dungeon_progress.json`.


