"""Detached integration check using the installed PZ Kahlua runtime."""
import os, sys, subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
if len(sys.argv)==1:
 for version in ('42.21','42.22'):
  subprocess.run([sys.executable,str(HERE/'run.py'),version],check=True)
 raise SystemExit(0)
if len(sys.argv)!=2 or sys.argv[1] not in ('42.21','42.22'):
 raise SystemExit('Usage: python tests/run.py [42.21|42.22]')
version=sys.argv[1]
configured=os.environ.get("PZ_GAME_DIR")
if not configured: raise SystemExit("Set PZ_GAME_DIR to your Project Zomboid folder")
GAME=Path(configured)
if not (GAME/'projectzomboid.jar').is_file(): raise SystemExit('Set PZ_GAME_DIR to your Project Zomboid folder')
os.chdir(GAME)
import jpype
handles=[os.add_dll_directory(str(GAME/'jre64/bin')),os.add_dll_directory(str(GAME))]
jpype.startJVM(str(GAME/'jre64/bin/server/jvm.dll'),'-Djava.awt.headless=true','--enable-native-access=ALL-UNNAMED',classpath=[str(GAME)]+[str(p) for p in GAME.glob('*.jar')])
J=jpype.JClass;J('zombie.core.random.RandStandard').INSTANCE.init();J('zombie.core.random.RandLua').INSTANCE.init()
game_time_methods={str(method.getName()) for method in J('zombie.GameTime').class_.getMethods()}
assert {'getWorldAgeHours','getMinutesPerDay'} <= game_time_methods
import tempfile
cache=tempfile.TemporaryDirectory(prefix='bandit-awareness-test-')
fs=J('zombie.ZomboidFileSystem').instance;fs.setCacheDir(cache.name);fs.init()
manager=J('zombie.Lua.LuaManager');manager.init();compiler=J('se.krka.kahlua.luaj.compiler.LuaCompiler');args=jpype.JArray(J('java.lang.Object'))
def run(src,name):
 result=manager.thread.pcall(compiler.loadstring(src,name,manager.env),args([]))
 if not result[0]: raise AssertionError(name+': '+str(list(result)))
run((HERE/'awareness.lua').read_text(encoding='utf8'),'fixtures')
mod=(ROOT/'mod/42/media/lua/client/UnscriptedAwareness.lua').read_text(encoding='utf8')
workshop=Path(os.environ.get('PZ_WORKSHOP_DIR',str(GAME.parent.parent/'workshop/content/108600')))
source=(workshop/'3268487204/mods/Bandits'/version/'media/lua/shared/BanditUtils.lua').read_text(encoding='utf8')
a=source.index('function BanditUtils.GetTarget(');b=source.index('function BanditUtils.GetMoveTask(',a)
run(source[a:b],'installed Bandits target selection')
run(mod,'awareness');run(mod,'idempotent reload')
run("""
local A=SM_AWARE;local actor=A.actor;local player=A.player;local U=UnscriptedAwareness
assert(#A.listeners==1)
assert(#A.zombieListeners==1)
assert(#A.startListeners==1)
local before=A.losCalls();assert(U.visible(actor,player)==true and A.losCalls()==before+1)
-- Engine CanSee alone reports a closed door as visible; reject that result.
for _,kind in ipairs({'Blocked','ClearThroughClosedDoor'}) do A.los(kind);assert(U.visible(actor,player)==false) end
for _,kind in ipairs({'Clear','ClearThroughOpenDoor','ClearThroughWindow'}) do A.los(kind);assert(U.visible(actor,player)==true) end
for _,kind in ipairs({'error','unexpected'}) do A.los(kind);assert(U.visible(actor,player)==nil) end
assert(U.warnings.los_unavailable and U.warnings.los_unknown)
A.los('Clear')
-- The original direct lookup remains untouched, including escape-style calls.
local old=BanditUtils.GetClosestPlayerLocation
assert(old(actor,{mustSee=false}).x==123)
-- Install the target-selection collaborators before testing direct intent.
BanditUtils.GetClosestZombieLocation=function() return {dist=math.huge,id=false,x=false} end
BanditUtils.GetClosestEnemyBanditLocation=function() return {dist=math.huge,id=false,x=false} end
assert(BanditUtils.GetTarget(actor,{mustSee=false}).x==123)
BanditUtils.GetClosestZombieLocation=function() return {dist=math.huge,id=false,x=false} end
BanditUtils.GetClosestEnemyBanditLocation=function() return {dist=math.huge,id=false,x=false} end
local t,e=BanditUtils.GetTarget(actor,{mustSee=true});assert(e==player and t.id==7 and t.x==10)
assert(BanditUtils.GetClosestPlayerLocation==old)
-- Pausing advances wall time but not the simulation clock.
A.wall(100000);actor.visible=false;player.x=30
t,e=BanditUtils.GetTarget(actor,{mustSee=true});assert(t.x==10 and not e)
actor.visible=false;player.x=30
t,e=BanditUtils.GetTarget(actor,{mustSee=true});assert(t.x==10 and not e and not t.id and not t.player)
A.clock(13001);t=BanditUtils.GetTarget(actor,{mustSee=true});assert(not t.x)
A.listeners[1](8,0,0,20,100,player)
t=BanditUtils.GetTarget(actor,{mustSee=true});assert(t.x==8 and not t.id and not t.player)
player.x=50;t=BanditUtils.GetTarget(actor,{mustSee=true});assert(t.x==8)
actor.x=8;t=BanditUtils.GetTarget(actor,{mustSee=true});assert(not t.x)
actor.x=0;A.clock(16000);t=BanditUtils.GetTarget(actor,{mustSee=true});assert(not t.x)
-- A newly encountered actor cannot hear an event for which it has no prior position.
A.listeners[1](8,0,0,20,100,player)
local fresh={brain={hostile=true,program={name='Bandit'}},x=0,y=0,z=0,visible=false}
fresh.getX=actor.getX;fresh.getY=actor.getY;fresh.getZ=actor.getZ;fresh.getCell=actor.getCell;fresh.CanSee=actor.CanSee
assert(not BanditUtils.GetTarget(fresh,{mustSee=true}).x)
-- Entering the radius after a sound is not enough to hear it retroactively.
A.clock(25000);fresh.x=30;BanditUtils.GetTarget(fresh,{mustSee=true})
A.listeners[1](0,0,0,20,100,player);fresh.x=10
assert(not BanditUtils.GetTarget(fresh,{mustSee=true}).x)
A.clock(28000)
actor.visible=true;player.x=10;BanditUtils.GetTarget(actor,{mustSee=true})
actor.visible=false;actor.brain={hostile=true,program={name='Bandit'}}
A.clock(32000);assert(not BanditUtils.GetTarget(actor,{mustSee=true}).x)
-- Native sight alone cannot bypass our distance or facing limits.
player.x=40;player.y=0;actor.visible=true
actor.brain.lastPost={x=40,y=0,z=0,id=player.id};A.zombieListeners[1](actor)
assert(not UnscriptedAwareness.memory[actor].seen)
player.x=24;actor.getForwardDirection=function() return {getX=function() return -1 end,getY=function() return 0 end} end
actor.brain.lastPost={x=24,y=0,z=0,id=player.id};A.zombieListeners[1](actor)
assert(not UnscriptedAwareness.memory[actor].seen)
actor.getForwardDirection=function() return {getX=function() return 1 end,getY=function() return 0 end} end
-- Observe combat at the time it happens, without a live player identity later.
player.x=12;player.y=2;actor.visible=true
actor.brain.lastPost={x=12,y=2,z=0,id=player.id};A.zombieListeners[1](actor)
actor.visible=false;player.x=30;player.y=0
local imported,enemy=BanditUtils.GetTarget(actor,{mustSee=true})
assert(imported.x==12 and imported.y==2 and not imported.id and not enemy)
A.wall(90000);assert(BanditUtils.GetTarget(actor,{mustSee=true}).x==12)
A.clock(44001);assert(not BanditUtils.GetTarget(actor,{mustSee=true}).x)
actor.brain.lastPost=nil
-- A newer sound wins over the older combat sighting when both await lookup.
A.clock(45000);player.x=12;player.y=2;actor.visible=true
actor.brain.lastPost={x=12,y=2,z=0,id=player.id};A.zombieListeners[1](actor)
actor.visible=false;player.x=30;player.y=0
A.clock(46000);A.listeners[1](18,0,0,25,100,player)
A.clock(47000);assert(BanditUtils.GetTarget(actor,{mustSee=true}).x==18)
-- An old upstream post does not become fresh again after actual ring eviction.
for i=1,256 do
 local other={brain={hostile=true,program={name='Bandit'}},x=0,y=0,z=0,visible=false}
 other.getX=actor.getX;other.getY=actor.getY;other.getZ=actor.getZ;other.getCell=actor.getCell;other.CanSee=actor.CanSee
 BanditUtils.GetTarget(other,{mustSee=true})
end
assert(not UnscriptedAwareness.memory[actor])
A.clock(48000);assert(not BanditUtils.GetTarget(actor,{mustSee=true}).x)
actor.brain.lastPost=nil
-- A newer sound supersedes sight even after the investigation point is reached.
local observer={brain={hostile=true,program={name='Bandit'}},x=0,y=0,z=0,visible=true}
observer.getX=actor.getX;observer.getY=actor.getY;observer.getZ=actor.getZ
observer.getSquare=actor.getSquare;observer.getCell=actor.getCell;observer.CanSee=actor.CanSee
player.x=10;player.y=0;A.clock(49000);BanditUtils.GetTarget(observer,{mustSee=true})
observer.visible=false;player.x=20;A.clock(50000);A.listeners[1](20,0,0,30,100,player)
assert(BanditUtils.GetTarget(observer,{mustSee=true}).x==20)
observer.x=18;A.clock(51000);assert(not BanditUtils.GetTarget(observer,{mustSee=true}).x)
assert(UnscriptedAwareness.memory[observer].search.x==20)
-- A newer sighting likewise prevents a return to an earlier sound.
observer.x=0;A.clock(52000);A.listeners[1](20,0,0,30,100,player)
observer.visible=true;player.x=10;A.clock(53000);BanditUtils.GetTarget(observer,{mustSee=true})
observer.visible=false;observer.x=9;A.clock(54000)
assert(not BanditUtils.GetTarget(observer,{mustSee=true}).x)
-- The first lookup can occur after the listener has already reached the sound.
observer.x=0;observer.visible=true;player.x=10;A.clock(55000)
BanditUtils.GetTarget(observer,{mustSee=true});observer.visible=false
A.clock(56000);A.listeners[1](18,0,0,30,100,player);observer.x=17
assert(not BanditUtils.GetTarget(observer,{mustSee=true}).x)
assert(UnscriptedAwareness.memory[observer].search.x==18)
-- A sound early in a full native idle is retained until the next target query.
local idle={brain={hostile=true,program={name='Bandit'}},x=0,y=0,z=0,visible=false}
idle.getX=actor.getX;idle.getY=actor.getY;idle.getZ=actor.getZ;idle.getSquare=actor.getSquare;idle.getCell=actor.getCell;idle.CanSee=actor.CanSee
BanditUtils.GetTarget(idle,{mustSee=true})
A.clock(32100);A.listeners[1](8,0,0,20,100,player)
A.clock(35400);assert(BanditUtils.GetTarget(idle,{mustSee=true}).x==8)
-- Position at the sound, not at the later lookup, determines hearing.
idle.x=30;A.clock(36000);A.listeners[1](0,0,0,20,100,player)
idle.x=8;A.clock(36100);assert(not BanditUtils.GetTarget(idle,{mustSee=true}).x)
-- Neutral and companion calls delegate to their original lookup.
local prior=A.count();actor.brain={hostile=false,program={name='Bandit'}}
BanditUtils.GetTarget(actor,{mustSee=true});assert(A.count()==prior+1)
actor.brain={hostile=true,program={name='Companion'}}
BanditUtils.GetTarget(actor,{mustSee=true});assert(A.count()==prior+2)
actor.brain={hostile=true,program={name='Bandit'}}
A.listeners[1](6,0,0,20,100,{kind='IsoZombie'});assert(not BanditUtils.GetTarget(actor,{mustSee=true}).x)
local serial=U.serial;A.listeners[1](6,0,0,20,100,{kind='IsoPlayer'});assert(U.serial==serial)
actor.visible=true;BanditUtils.GetTarget(actor,{mustSee=true});actor.visible=false;player.dead=true
assert(not BanditUtils.GetTarget(actor,{mustSee=true}).x);player.dead=false
-- Never leave the temporary lookup installed after an upstream error.
local zombie=BanditUtils.GetClosestZombieLocation
BanditUtils.GetClosestZombieLocation=function() error('injected upstream error') end
local ok=pcall(BanditUtils.GetTarget,actor,{mustSee=true})
assert(not ok and BanditUtils.GetClosestPlayerLocation==old)
BanditUtils.GetClosestZombieLocation=zombie
-- Kahlua retains weak keys; verify the explicit memory bound.
for i=1,300 do
 local npc={brain={hostile=true,program={name='Bandit'}},x=0,y=0,z=0,visible=false}
 npc.getX=actor.getX;npc.getY=actor.getY;npc.getZ=actor.getZ;npc.getCell=actor.getCell;npc.CanSee=actor.CanSee
 BanditUtils.GetTarget(npc,{mustSee=true})
end
local count=0;for _ in pairs(U.memory) do count=count+1 end
assert(count<=256 and #U.memoryRing==256)
-- Native false sight is never promoted; environmental checks only reduce sight.
actor.visible=false;assert(U.visible(actor,player)==false)
actor.visible=true;player.x=24;assert(U.visible(actor,player)==true)
actor.getForwardDirection=function() return {getX=function() return -1 end,getY=function() return 0 end} end
assert(U.visible(actor,player)==false)
actor.getForwardDirection=function() return {getX=function() return 1 end,getY=function() return 0 end} end
getClimateManager=function() return {getRainIntensity=function() return 1 end,getFogIntensity=function() return 1 end} end
A.clock(33000);assert(U.visible(actor,player)==false)
player.x=10;assert(U.visible(actor,player)==true)
""",'scoped targeting, sounds, weather and bounded state')
# Exercise the actual installed Week One programs, with engine/task stubs.
weekone=workshop/'3403180543/mods/BanditsWeekOne/42.20/media/lua/shared/ZombiePrograms/WeekOne'
run("""
ZombiePrograms={}
Bandit.SayLocation=function() end
Bandit.GetCombatWalktype=function() return 'Walk' end
Bandit.SetHostileP=function(a,value) a.brain.hostileP=value end
Bandit.SetProgramStage=function(a,value) a.brain.stage=value end
BanditPrograms={FallbackAction=function() return {{action='Fallback'}} end}
BanditUtils.GetMoveTask=function(_,x,y,z,walk,dist) return {action='Move',x=x,y=y,z=z,walkType=walk} end
""",'Week One program dependencies')
for program in ('ZPSurvivor.lua','ZPInhabitant.lua'):
 run((weekone/program).read_text(encoding='utf8'),'installed Week One '+program)
run("""
local A=SM_AWARE;local a=A.actor;local p=A.player
A.clock(100000);A.los('Clear');a.x=0;a.y=0;a.z=0;a.visible=true;p.x=10;p.y=0;p.dead=false
a.brain={hostile=true,hostileP=true,program={name='Survivor'}}
local result=ZombiePrograms.Survivor.Main(a)
assert(result.next=='Main' and result.tasks[1].action=='Move' and result.tasks[1].x==10)
-- A closed door retains only the static last sighting until its expiry.
A.los('ClearThroughClosedDoor');p.x=20;A.clock(101000)
result=ZombiePrograms.Survivor.Main(a)
assert(result.tasks[1].action=='Move' and result.tasks[1].x==10)
A.clock(113001);result=ZombiePrograms.Survivor.Main(a)
assert(result.tasks[1].action=='Fallback')
-- Inhabitants retain their Defend stage for a remembered sighting, then
-- use Week One's own de-escalation once the evidence expires.
A.clock(120000);A.los('Clear');p.x=10
a.brain={hostile=true,hostileP=true,program={name='Inhabitant'}}
result=ZombiePrograms.Inhabitant.Defend(a)
assert(result.next=='Defend' and result.tasks[1].action=='Move' and a.brain.hostileP)
A.los('Blocked');p.x=20;A.clock(121000)
result=ZombiePrograms.Inhabitant.Defend(a)
assert(result.next=='Defend' and result.tasks[1].x==10 and a.brain.hostileP)
A.clock(132001);result=ZombiePrograms.Inhabitant.Defend(a)
assert(result.next=='Main' and #result.tasks==0 and not a.brain.hostileP and a.brain.stage=='Main')
A.los('Clear')
""",'installed Week One Survivor and Inhabitant transitions')
run("""
ZombiePrograms={Bandit={Main=function() if SM_TEST_LEAD then return {status=true,next='Main',tasks={SM_TEST_LEAD}} end if SM_TEST_BUSY then return {status=true,next='Main',tasks={{action='Attack'}}} end return {status=true,next='Main',tasks={{action='Time',anim='Shrug',time=200}}} end}}
BanditUtils.GetMoveTask=function(_,x,y,z,_,dist) return {action='Move',x=x,y=y,z=z,time=200} end
""",'search fixtures')
run((ROOT/'mod/42/media/lua/client/UnscriptedSearch.lua').read_text(encoding='utf8'),'search adapter')
run("""
local actor=SM_AWARE.actor;local player=SM_AWARE.player
actor.brain={hostile=true,program={name='Bandit'}};actor.x=0;actor.visible=true;player.x=10;SM_AWARE.clock(30000)
BanditUtils.GetTarget(actor,{mustSee=true})
actor.visible=false;SM_AWARE.clock(44000)
SM_AWARE.wall(144000) -- a long pause must not expire the 45-second search
SM_TEST_BUSY=true;assert(ZombiePrograms.Bandit.Main(actor).tasks[1].action=='Attack');SM_TEST_BUSY=false
local first=ZombiePrograms.Bandit.Main(actor)
assert(first.tasks[1].action=='Move' and first.tasks[1].time==90 and first.tasks[1].x==10.5)
local second=ZombiePrograms.Bandit.Main(actor);assert(second.tasks[1].action=='Move' and second.tasks[1].x==14.5)
local third=ZombiePrograms.Bandit.Main(actor);assert(third.tasks[1].y==4.5)
local fourth=ZombiePrograms.Bandit.Main(actor);assert(fourth.tasks[1].x==6.5)
local fifth=ZombiePrograms.Bandit.Main(actor);assert(fifth.tasks[1].y==-3.5)
assert(ZombiePrograms.Bandit.Main(actor).tasks[1].anim=='Shrug')
player.dead=true;assert(ZombiePrograms.Bandit.Main(actor).tasks[1].anim=='Shrug');player.dead=false
local alive=player.isAlive;player.isAlive=function() error('unavailable player') end
assert(ZombiePrograms.Bandit.Main(actor).tasks[1].anim=='Shrug');player.isAlive=alive
SM_AWARE.clock(76000);assert(ZombiePrograms.Bandit.Main(actor).tasks[1].anim=='Shrug')
""",'bounded interruptible search')
run("""
local a=SM_AWARE.actor;local U=UnscriptedAwareness
a.brain={hostile=true,program={name='Bandit'}}
U.memory[a]={brain=a.brain,initialLead={x=40,y=50,z=0}}
SM_TEST_LEAD={action='Move',time=20,x=40,y=50,z=0,tid=false,isPlayer=false}
assert(ZombiePrograms.Bandit.Main(a).tasks[1].time==115)
SM_TEST_LEAD={action='Move',time=20,x=40,y=50,z=0,tid=7,isPlayer=true}
assert(ZombiePrograms.Bandit.Main(a).tasks[1].time==20)
SM_TEST_LEAD={action='Move',time=20,x=41,y=50,z=0,tid=false,isPlayer=false}
assert(ZombiePrograms.Bandit.Main(a).tasks[1].time==20)
SM_TEST_LEAD={action='Move',time=200,x=40,y=50,z=0,tid=false,isPlayer=false}
assert(ZombiePrograms.Bandit.Main(a).tasks[1].time==200)
SM_TEST_LEAD=nil
""",'fixed lead movement gets a longer path without changing live targets')
run("""
SHOT_CALLS=0;SHOT_HITS=0
BanditUtils.ManageLineOfFire=function() SHOT_HITS=SHOT_HITS+1 end
ZombieActions={Shoot={onWorking=function(actor,task)
 SHOT_CALLS=SHOT_CALLS+1
 if task.raise then error('injected shot failure') end
 if task.tick==task.tickAtTarget then BanditUtils.ManageLineOfFire() end
 return false
end}}
""",'shot fixtures')
run((ROOT/'mod/42/media/lua/client/UnscriptedShotGuard.lua').read_text(encoding='utf8'),'shot guard')
run("""
local U=UnscriptedAwareness;local a=SM_AWARE.actor
local target,search,shot=BanditUtils.GetTarget,ZombiePrograms.Bandit.Main,ZombieActions.Shoot.onWorking
U.checkHooks();assert(not U.warnings.target_hook_changed and not U.warnings.search_hook_changed and not U.warnings.shot_hook_changed)
local oldPrint=print;local printed=0;print=function() printed=printed+1 end
BanditUtils.GetTarget=function(...) return target(...) end
ZombiePrograms.Bandit.Main=function(...) return search(...) end
ZombieActions.Shoot.onWorking=function(...) return shot(...) end
SM_AWARE.startListeners[1]();U.checkHooks()
assert(U.warnings.target_hook_changed and U.warnings.search_hook_changed and U.warnings.shot_hook_changed and printed==3)
BanditUtils.GetTarget=target;ZombiePrograms.Bandit.Main=search;ZombieActions.Shoot.onWorking=shot
a.brain={hostile=true,program={name='Bandit'}}
local before=SHOT_CALLS
shot(a,{eid=7});shot(a,{eid=7})
assert(U.warnings.shot_timing_missing and SHOT_CALLS==before+2 and printed==4)
shot(a,{eid=7,tick=8,tickFire=9});assert(U.warnings.shot_impact_changed and printed==5)
print=oldPrint;SHOT_CALLS=0;SHOT_HITS=0
""",'compatibility diagnostics are one-time and preserve native fallback')
run("""
local a=SM_AWARE.actor;local p=SM_AWARE.player
SM_AWARE.clock(80000);a.brain={hostile=true,program={name='Bandit'}};a.visible=false;p.x=10
local task={eid=7,tick=9,tickFire=9,tickAtTarget=7}
assert(ZombieActions.Shoot.onWorking(a,task)==true and SHOT_CALLS==0)
a.visible=true;SM_AWARE.los('ClearThroughClosedDoor')
assert(ZombieActions.Shoot.onWorking(a,task)==true and SHOT_CALLS==0)
SM_AWARE.los('Clear')
a.visible=true;assert(ZombieActions.Shoot.onWorking(a,task)==false and SHOT_CALLS==1)
a.visible=false;task.tick=7;local real=BanditUtils.ManageLineOfFire
assert(ZombieActions.Shoot.onWorking(a,task)==false and SHOT_CALLS==2 and SHOT_HITS==0 and BanditUtils.ManageLineOfFire==real)
task.raise=true;assert(not pcall(ZombieActions.Shoot.onWorking,a,task));assert(BanditUtils.ManageLineOfFire==real)
task.raise=false;BanditZombie.Cache[7]={};task.tick=9
assert(ZombieActions.Shoot.onWorking(a,task)==false and SHOT_CALLS==4)
BanditZombie.Cache[7]=nil;a.brain.hostile=false
assert(ZombieActions.Shoot.onWorking(a,task)==false and SHOT_CALLS==5)
""",'shot timing, collision and cleanup')
# A third-party completion callback must not fire a canceled shot.
run("""
UnscriptedAwareness.originalShotWorking=nil
COMPLETE_CALLS=0;WORKING_CALLS=0
ZombieActions={Shoot={onWorking=function() WORKING_CALLS=WORKING_CALLS+1;return false end,
 onComplete=function() COMPLETE_CALLS=COMPLETE_CALLS+1;return true end}}
""",'third-party shot completion fixture')
run((ROOT/'mod/42/media/lua/client/UnscriptedShotGuard.lua').read_text(encoding='utf8'),'guard existing completion')
run("""
local a=SM_AWARE.actor;a.brain={hostile=true,program={name='Bandit'}};a.visible=false
local t={eid=7,tick=9,tickFire=9,tickAtTarget=7}
assert(ZombieActions.Shoot.onWorking(a,t)==true and t._unscriptedCancelShot)
assert(ZombieActions.Shoot.onComplete(a,t)==true and COMPLETE_CALLS==0 and not t._unscriptedCancelShot)
assert(ZombieActions.Shoot.onComplete(a,{})==true and COMPLETE_CALLS==1)
-- If another mod later replaces our completion guard, fail open safely.
ZombieActions.Shoot.onComplete=function() return true end
assert(ZombieActions.Shoot.onWorking(a,t)==false and WORKING_CALLS==1)
assert(UnscriptedAwareness.warnings.shot_completion_changed)
""",'completion cancellation and later replacement')
# Verify the guards against the actual installed shooting action, not only stubs.
shootSource=(workshop/'3268487204/mods/Bandits'/version/'media/lua/shared/ZombieActions/ZAShoot.lua').read_text(encoding='utf8')
run(shootSource,'installed Bandits shoot action')
run("""
UnscriptedAwareness.originalShotWorking=nil
local a=SM_AWARE.actor
function a:getBumpType() return 'aim' end
function a:faceLocationF() end
BanditCompatibility={InstanceItem=function() return {} end}
BanditUtils.ModifyWeapon=function(w) return w end
BanditUtils.LineClear=function() return true end
REAL_HITS=0;BanditUtils.ManageLineOfFire=function() REAL_HITS=REAL_HITS+1 end
""",'installed shooting action dependencies')
run((ROOT/'mod/42/media/lua/client/UnscriptedShotGuard.lua').read_text(encoding='utf8'),'guard actual shooting callback')
run("""
local a=SM_AWARE.actor;local p=SM_AWARE.player;SM_AWARE.clock(90000)
a.brain={hostile=true,program={name='Bandit'},weapons={primary={name='Base.Gun'}}}
a.visible=false;p.x=10
local t={eid=7,tick=9,tickFire=9,tickAtTarget=7,anim='aim',anim2='aim',recoilDelay=10,time=100,cosO=1,sinO=0,slot='primary'}
assert(ZombieActions.Shoot.onWorking(a,t)==true and t.tick==9)
a.visible=true;t.tick=8;assert(ZombieActions.Shoot.onWorking(a,t)==false and t.tick==7)
a.visible=false;local prior=BanditUtils.ManageLineOfFire
assert(ZombieActions.Shoot.onWorking(a,t)==false and t.tick==6 and REAL_HITS==0 and BanditUtils.ManageLineOfFire==prior)
""",'actual Bandits shoot timing and post-fire protection')
run("""
UnscriptedAwareness.originalShotWorking=nil;ZombieActions={}
UnscriptedAwareness.originalMain=nil;ZombiePrograms={}
""",'missing upstream hooks fixture')
run((ROOT/'mod/42/media/lua/client/UnscriptedSearch.lua').read_text(encoding='utf8'),'missing search hook')
run((ROOT/'mod/42/media/lua/client/UnscriptedShotGuard.lua').read_text(encoding='utf8'),'missing shooting hook')
run("assert(UnscriptedAwareness.warnings.search_missing and UnscriptedAwareness.warnings.shot_missing)",'missing hook diagnostics')
# Check the bundled optional HEF overlay against the installed upstream files.
run("Events.OnTick={Add=function(f) SM_HEF_TICK=f end}", 'HEF event fixture')
run((ROOT/'hef/42/media/lua/shared/BanditsStealthHEF.lua').read_text(encoding='utf8'),'HEF compatibility')
run("""
local function actor(brain,flag)
 return {kind='IsoZombie',brain=brain,flag=flag,getVariableBoolean=function(self) return self.flag end}
end
local zombie=actor(nil,false);local bandit=actor({},false);local flagged=actor(nil,true)
local list={items={zombie,bandit,flagged},size=function(self) return #self.items end,get=function(self,i) return self.items[i+1] end}
local view=BanditsStealthHEF.FilterZombies(list)
assert(view:size()==1 and view:get(0)==zombie and not view:isEmpty())
zombie.flag=true;assert(view:get(0)==nil)
SM_HEF_TICK();assert(BanditsStealthHEF.FilterZombies(list):isEmpty())
""",'HEF zombie filtering and late conversion')
hef=workshop/'3672792485/mods/Helicopter Event Expansion Framework/42.13.0/media/lua'
overlay=ROOT/'hef/42/media/lua'
for wrapper in sorted(overlay.rglob('HTT_*.lua')):
 relative=wrapper.relative_to(overlay).as_posix()
 original=(hef/relative).read_text(encoding='utf8')
 if ']====]' in original: raise AssertionError('HEF source contains reserved delimiter')
 run('local source=[====['+original+']====]; local transformed=BanditsStealthHEF.Transform("'+relative+'",source); local chunk,err=loadstring(transformed); assert(chunk,err)', 'HEF transform '+relative)
run("assert(not pcall(BanditsStealthHEF.Transform,'server/HTT_ServerSupport.lua','upstream changed'))",'HEF changed hook detection')
run("""
local a=SM_AWARE.actor
function a:getModData() self.moddata=self.moddata or {};return self.moddata end
getSpecificPlayer=function() return SM_AWARE.player end
isModActivated=function(name) return name=='BanditsWeekOne' end
ZombRand=function() return 0 end
BanditCustom={ClanGet=function(cid) return {spawn={assault=cid=='assault'}} end}
BWOVariants={{name='The Cash-Out'},{name='The Drunkard'},{name='Other'}}
TEST_GMD={Variant=1,EventBuildings={}}
GetBWOModData=function() return TEST_GMD end
BWOEvents={SpawnGroup=function(params) TEST_ORIGINAL=(TEST_ORIGINAL or 0)+1;return 'spawned' end}
""",'lead fixtures')
run((ROOT/'mod/42/media/lua/client/UnscriptedLeads.lua').read_text(encoding='utf8'),'initial lead adapter')
run("""
local a=SM_AWARE.actor;local p=SM_AWARE.player;local U=UnscriptedAwareness
SM_AWARE.clock(100000);a.x=0;a.y=0;a.z=0;p.x=20;p.y=0;p.z=0
local function brain(cid,occupation)
 return {hostile=true,hostileP=true,program={name='Bandit'},cid=cid,occupation=occupation,born=100000/3600000}
end
local function fresh(b) a.brain=b;a.moddata={};return {brain=b} end
local b=brain('assault');local s=fresh(b)
local lead=U.getInitialLead(a,b,s,100000);assert(lead and lead.x==20)
p.x=30;assert(U.getInitialLead(a,b,s,101000).x==20)
local restored=U.getInitialLead(a,b,{},101000);assert(restored and restored.x==20) -- bounded cache eviction
assert(U.getInitialLead(a,b,s,701000)==nil)
assert(U.getInitialLead(a,b,{},701000)==nil) -- never grants twice after expiration
b=brain('assault');b.born=0;s=fresh(b);assert(not U.getInitialLead(a,b,s,100000))
b=brain('other');s=fresh(b);assert(not U.getInitialLead(a,b,s,100000))
b=brain('assault','None');s=fresh(b);assert(not U.getInitialLead(a,b,s,100000))
b=brain('assault');b.hostile=false;b.hostileP=false;s=fresh(b);assert(not U.getInitialLead(a,b,s,100000))
ZombRand=function() return 1 end
b=brain('assault');s=fresh(b);assert(not U.getInitialLead(a,b,s,100000))
TEST_GMD.EventBuildings[1]={event='home',x=12,y=13}
assert(BWOEvents.SpawnGroup({name='Criminals',cid='criminal',program='Bandit',d=35})=='spawned')
assert(TEST_ORIGINAL==1)
ZombRand=function(n) if n==8 then return 0 else return 1 end end
b=brain('criminal','None');b.hostileP=false;s=fresh(b);lead=U.getInitialLead(a,b,s,100000)
assert(not lead and s.initialLead.x==12 and s.initialLead.y==13 and s.initialLead.readyAt==103000)
assert(not U.getInitialLead(a,b,s,102999))
assert(U.getInitialLead(a,b,s,103000)==s.initialLead)
-- Exercise Bandits' installed target selection with Week One's actual flags.
b=brain('criminal','None');b.hostileP=false;fresh(b);U.memory[a]=nil;a.visible=false
local target,enemy=BanditUtils.GetTarget(a,{mustSee=true})
assert(not target.x and not enemy)
SM_AWARE.clock(103000)
target,enemy=BanditUtils.GetTarget(a,{mustSee=true})
assert(target.x==12 and target.y==13 and not target.id and not enemy)
SM_AWARE.clock(100000)
TEST_GMD.Variant=2
assert(BWOEvents.SpawnGroup({name='Debt Collectors',cid='debt',program='Bandit',d=48})=='spawned')
b=brain('debt','None');b.hostileP=false;s=fresh(b);assert(not U.getInitialLead(a,b,s,100000))
assert(s.initialLead.x==12 and U.getInitialLead(a,b,s,103000)==s.initialLead)
ZombRand=function(n) if n==8 then return 7 else return 1 end end
b=brain('debt','None');b.hostileP=false;s=fresh(b);assert(not U.getInitialLead(a,b,s,100000))
assert(s.initialLead.x==12 and s.initialLead.y==13 and s.initialLead.readyAt==110000)
assert(not U.getInitialLead(a,b,s,109999) and U.getInitialLead(a,b,s,110000)==s.initialLead)
b=brain('debt','None');s=fresh(b);assert(not U.getInitialLead(a,b,s,131000))
TEST_GMD.Variant=3
BWOEvents.SpawnGroup({name='Criminals',cid='unrelated',program='Bandit',d=35})
b=brain('unrelated','None');s=fresh(b);assert(not U.getInitialLead(a,b,s,100000))
-- Actual target lookups use the fixed lead, and seeing the player replaces it.
ZombRand=function() return 0 end
SM_AWARE.clock(140000);a.visible=false;p.x=20
b=brain('assault');b.born=140000/3600000;fresh(b);U.memory[a]=nil
local target=U.lookup(a,{mustSee=true},function() return {x=999} end)
assert(target.x==20 and target.id==false and target.player==false)
p.x=25;target=U.lookup(a,{mustSee=true},function() return {x=999} end);assert(target.x==20)
U.memory[a].sound={x=7,y=0,z=0,at=140000,serial=100,observerZ=0}
target=U.lookup(a,{mustSee=true},function() return {x=999} end)
assert(target.x==7 and U.memory[a].initialLead) -- hearing interrupts, not deletes, the objective
a.visible=true;p.x=10;target=U.lookup(a,{mustSee=true},function() return {x=999} end)
assert(target.x==10 and target.player==true and U.memory[a].initialLead)
a.visible=false;p.x=40;SM_AWARE.clock(153000)
target=U.lookup(a,{mustSee=true},function() return {x=999} end)
assert(target.x==20 and not target.id) -- the fixed objective resumes after sight expires
a.x=20;target=U.lookup(a,{mustSee=true},function() return {x=999} end)
assert(not target.x and not U.memory[a].initialLead and a.moddata.BSASpawnObjective==nil)
""",'one-time assault and scenario leads')
run("""
local A=SM_AWARE;local U=UnscriptedAwareness;local actor=A.actor;local player=A.player
A.clock(170000);A.los('Blocked');actor.x=0;actor.y=0;actor.z=0;actor.visible=true;player.x=100
local brain={hostile=true,program={name='Bandit'}};actor.brain=brain;actor.moddata={BSASpawnLeadChecked=true}
local lead={x=35,y=0,z=0,at=170000};U.memory[actor]={brain=brain,initialLead=lead,consumed=0}
local npc={kind='IsoZombie',brain={hostile=false},x=15,y=0,z=0,getX=function(self) return self.x end,
 getY=function(self) return self.y end,getZ=function(self) return self.z end}
actor.getAttackedBy=function(self) return self.attacker end
BanditZombie.Cache[99]=npc
local old=BanditUtils.GetClosestEnemyBanditLocation
BanditUtils.GetClosestEnemyBanditLocation=function() return {id=99,x=npc.x,y=0,z=0,dist=npc.x} end
local target,enemy=BanditUtils.GetTarget(actor,{mustSee=true})
assert(target.x==35 and not enemy) -- distant NPC through a wall
A.los('ClearThroughClosedDoor');target,enemy=BanditUtils.GetTarget(actor,{mustSee=true});assert(target.x==35 and not enemy)
A.los('Blocked');npc.brain=nil;target,enemy=BanditUtils.GetTarget(actor,{mustSee=true});assert(enemy==npc) -- ordinary zombies unchanged
npc.brain={hostile=false}
npc.x=10;target,enemy=BanditUtils.GetTarget(actor,{mustSee=true});assert(enemy==npc) -- close threat
npc.x=15;A.los('Clear');target,enemy=BanditUtils.GetTarget(actor,{mustSee=true});assert(enemy==npc) -- visible NPC
A.los('Blocked');actor.attacker=npc;target,enemy=BanditUtils.GetTarget(actor,{mustSee=true});assert(enemy==npc) -- attacker
actor.attacker=nil;actor.getAttackedBy=nil;target,enemy=BanditUtils.GetTarget(actor,{mustSee=true});assert(enemy==npc) -- missing API fails open
actor.getAttackedBy=function(self) return self.attacker end;U.memory[actor].initialLead=nil
target,enemy=BanditUtils.GetTarget(actor,{mustSee=true});assert(enemy==npc) -- no active objective
BanditUtils.GetClosestEnemyBanditLocation=old;BanditZombie.Cache[99]=nil;A.los('Clear')
""",'objective pursuit ignores only distant hidden NPCs')
run("""
local a=SM_AWARE.actor;local U=UnscriptedAwareness
local oldCell=getCell
getCell=function() return {getGridSquare=function(_,x,y,z)
    return {isFree=function() return not (x==12 and y==13) end}
end} end
ZombRand=function() return 0 end
SM_AWARE.clock(180000);SM_AWARE.player.x=30;a.x=0;a.visible=false
TEST_GMD.Variant=2
BWOEvents.SpawnGroup({name='Debt Collectors',cid='blocked',program='Bandit',d=48})
local b={hostile=true,hostileP=false,program={name='Bandit'},cid='blocked',occupation='None',born=180000/3600000}
a.brain=b;a.moddata={};local state={brain=b}
assert(not U.getInitialLead(a,b,state,180000))
local lead=state.initialLead
assert(lead and (math.floor(lead.x)~=12 or math.floor(lead.y)~=13))
assert(U.getInitialLead(a,b,state,183000)==lead)
getCell=oldCell
-- Repeated movement attempts with no progress eventually abandon the objective.
U.originalMain=nil;U.searchWrapper=nil
ZombiePrograms={Bandit={Main=function() return {status=true,next='Main',tasks={
    {action='Move',time=20,x=lead.x,y=lead.y,z=lead.z,tid=false,isPlayer=false}}} end}}
U.memory[a]=state
""",'blocked destination and stalled movement fixture')
run((ROOT/'mod/42/media/lua/client/UnscriptedSearch.lua').read_text(encoding='utf8'),'stalled objective adapter')
run("""
local a=SM_AWARE.actor
for i=1,12 do assert(ZombiePrograms.Bandit.Main(a).tasks[1].action=='Move') end
local stopped=ZombiePrograms.Bandit.Main(a)
assert(stopped.tasks[1].action=='Time' and a.moddata.BSASpawnObjective==nil)
""",'stalled objective eventually stops retrying')
run("""
Events.EveryTenMinutes={Add=function() end}
SandboxVars={BanditsStealthAI={HideMarkers=true}}
MARKER_RENDERED=0;MARKER_CREATED=0
BanditEventMarker={maxRange=1500,iconSize=96,render=function() MARKER_RENDERED=MARKER_RENDERED+1 end}
function BanditEventMarker:new(...)
 MARKER_CREATED=MARKER_CREATED+1
 return {setDuration=function(self,n) self.duration=n end,update=function() end}
end
BanditUtils.DistTo=function() return 1 end
getCore=function() return {getScreenWidth=function() return 1024 end} end
getTexture=function(icon) return icon end
function SM_AWARE.player:getModData() return {} end
""",'marker fixtures')
markerSource=(workshop/'3268487204/mods/Bandits'/version/'media/lua/client/BanditEventMarkerHandler.lua').read_text(encoding='utf8')
run(markerSource,'installed Bandits marker handler')
run((ROOT/'mod/42/media/lua/client/UnscriptedMarkers.lua').read_text(encoding='utf8'),'marker adapter')
run("""
local set=BanditEventMarkerHandler.set
set('hidden','icon',100,1,1,{},'Home');assert(MARKER_CREATED==0)
BanditEventMarker.render({});assert(MARKER_RENDERED==0)
SandboxVars.BanditsStealthAI.HideMarkers=false
set('shown','icon',100,1,1,{},'Home');assert(MARKER_CREATED==1)
BanditEventMarker.render({});assert(MARKER_RENDERED==1)
SandboxVars.BanditsStealthAI.HideMarkers=true
BanditEventMarker.render({});assert(MARKER_RENDERED==1)
set('shown','icon',0,1,1,{},'Home');assert(BanditEventMarkerHandler.markers.shown.duration==0)
SandboxVars.BanditsStealthAI=nil
set('default','icon',100,1,1,{},'Home');assert(MARKER_CREATED==1)
""",'marker hiding, delegation and existing marker suppression')
run("TEST_HEF_OLD_REQUIRE=require; require=function() end; HTT={}",'HEF warning fixture')
run((ROOT/'hef/42/media/lua/shared/BanditsStealthHEFWarning.lua').read_text(encoding='utf8'),'HEF warning guard')
hef_warning=workshop/'3672792485/mods/Helicopter Event Expansion Framework/42.13.0/media/lua/client/HTT_ClientPhotosensitivityWarning.lua'
run(hef_warning.read_text(encoding='utf8'),'installed HEF warning')
run("assert(HTT._photosensitivityWarningLoaded); require=TEST_HEF_OLD_REQUIRE",'HEF warning stays suppressed')
print('PASS Bandits '+version+': scoped target selection, visibility, sound, search, shot guards and HEF warning guard')
jpype.shutdownJVM();cache.cleanup()
