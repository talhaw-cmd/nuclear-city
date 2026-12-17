# NUCLEAR CITY
Nuclear Industrial Engineering & Training Simulator. **Current build: Milestone 1 of 10.**

## Run it (Windows)
Extract the zip, then double-click **run.bat**. The first run installs what it needs (internet, a few minutes). After that it starts directly.

Or from a terminal, in this folder:
```
python -m pip install -r requirements.txt
python main.py
```
Python 3.12 is recommended.

## Controls
| Key | Action |
|---|---|
| W A S D | Move |
| Mouse | Look |
| Shift | Sprint |
| E | Interact (kiosk inside each district's reception building) |
| M | City map, click a district to travel |
| V | Camera: first person, third person, orbit, free inspection, cinematic |
| F5 | Quick save |
| Esc | Pause |

Keys can be changed in Settings.

## Folder
```
NuclearCity/
  main.py              start here
  run.bat              Windows launcher
  requirements.txt
  config/              districts and default settings (JSON)
  assets/models/       drop your own .glb / .gltf / .obj models here
  game/
    app.py             game state
    core/              paths, settings, save/load
    world/             city generation, shader, collision, layout
    player/            movement, avatar, cameras
    ui/                menus, HUD, map
  tests/               python -m unittest
  user_data/           created on first run: save, settings, logs
```

## Status
| Milestone | Status |
|---|---|
| 1. Foundation and explorable city | **Done** |
| 2. Recruitment, careers, qualification exams | Not started |
| 3. First nuclear district in detail | Not started |
| 4. Laboratories and simulation framework | Not started |
| 5. Missions and plant management (incl. F pick up, R reset, Tab missions) | Not started |
| 6. Metallurgy, mining, research, radiation protection content | Not started |
| 7. NPCs | Not started |
| 8. Drivable vehicles (parked cars are scenery for now) | Not started |
| 9. Emergency and strategic security training | Not started |
| 10. Graphics upgrade (PBR, real shadows, weather), optimisation | Not started |

## Known limitations
- Buildings are generated in code. Lighting is a custom shader with baked ground shadows, not PBR.
- Each district has one enterable building (reception). Other buildings are exteriors.
- The ground is flat for walking. Imported models have no collision.
- Visibility is managed by distance per district. There is no asynchronous streaming.
