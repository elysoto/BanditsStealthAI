# Bandits - Stealth AI

An experimental single-player Bandits awareness add-on for Builds 42.21–42.22.
Requires Bandits (`Bandits2`). Disable YANMC Bandits Core and its dependent
modules when using it. Multiplayer is not supported and the client adapters do
not activate there.

The package includes an optional **Bandits - Stealth AI - HEF Compatibility**
entry. Enable it with HEF to exclude Bandits NPCs from HEF's direct zombie-only
effects. It cannot be combined with HEF - Bandits and YANMC Compatibility,
which overlays the same HEF files. Neither entry changes HEF's schedule when
YANMC is absent. Environmental fire and explosions can still harm NPCs.

## What changes

- Ordinary hostile target selection receives a live player identity only when
  the detailed engine line-of-sight check permits it (closed doors
  block sight; open doors and windows do not) and the player passes a conservative distance
  check. Darkness, outdoor rain/fog, facing, sneaking, running/sprinting and
  Inconspicuous adjust that outer distance; native visibility remains required.
  Missing optional environment APIs leave that factor unchanged.
- The last seen location is a fixed coordinate for up to 12 seconds. Bandits'
  combat observations are captured as fixed coordinates when they can be
  corroborated by current sight and position. Existing untimestamped records
  are not revived after sight is lost. Awareness timers
  stop while paused and advance with the simulation. Player
  world sounds within their reported radius can produce a fixed investigation
  point for up to 12 seconds. Outdoor heavy rain modestly masks hearing. The
  positions of up to 256 already tracked Bandits are checked when the sound
  occurs, so they can react after finishing a task without hearing sounds they
  entered range of afterward. Bandits not yet tracked cannot hear these sounds.
- Once ordinary Bandit.Main would otherwise choose its standard idle, a hostile
  Bandit can search its last observation and up to four loaded free points nearby,
  within 45 seconds. Search legs use Bandits' own movement tasks and remain
  interruptible; no suitable square leaves the original idle unchanged.
- An unfired shot at a player is canceled if sight is lost at the firing tick.
  If sight is lost after the shot has fired, native sound, ammo and animation
  continue; the live-position line-of-fire resolution is suppressed, including any collateral it would have applied. Zombie and NPC
  targets keep native behavior. Unknown APIs or an unguarded replacement shot
  completion handler fall back to the existing Bandits behavior.

The target hook wraps `BanditUtils.GetTarget` only for calls explicitly asking
for sight. Direct location queries such as escape, as well as neutral actors and
companions, retain the original lookup. No Bandits or Week One files, task
queues, spawners, event scripts, or weapon-resupply branches are replaced. Other
mods that independently replace these same functions can still affect the result.
Direct combat and scripted Week One paths outside these hooks can still find or
engage a player, so this is not a guarantee against all unseen NPC awareness.

Observation state is bounded to 256 actors and one sound per actor. Missing optional
world-sound APIs disable hearing; missing mandatory target APIs disable the
adapter. Unexpected lookup errors log once and fall back to Bandits' lookup.
At game start, one-time warnings identify hooks changed by another mod; a
changed hook may be a compatible wrapper or a replacement. Unexpected player
shot timing and unavailable sight APIs also log once and retain native fallback.
These checks do not prove compatibility with future Bandits versions.

## Testing

The detached tests use Python, JPype1, the installed Windows PZ game and Bandits
Workshop source. Set `PZ_GAME_DIR` to the game folder and, if Workshop content
is in a different Steam library, set `PZ_WORKSHOP_DIR` to its 108600 folder.
Then run `python tests/run.py` to test both supported Bandits branches; use
`python tests/run.py 42.21` or `python tests/run.py 42.22` to test one. The tests include Bandits target and
shoot callbacks and the installed Week One Survivor and Inhabitant programs,
neutral and companion fallback, sound observations, search,
shot timing, other-mod completion handlers, weather and bounded state. A passing
suite does not replace live testing. No live testing has been performed yet.
