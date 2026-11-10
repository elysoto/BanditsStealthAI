local listeners={}
local zombieListeners={}
local startListeners={}
local clearSquare={isFree=function() return true end,isOutside=function() return true end,getLightLevel=function() return 1 end}
getCell=function() return {getGridSquare=function() return clearSquare end} end
getClimateManager=function() return {getRainIntensity=function() return 0 end,getFogIntensity=function() return 0 end} end
CharacterTrait={INCONSPICUOUS='inconspicuous'}
Events={OnWorldSound={Add=function(f) listeners[#listeners+1]=f end},OnZombieUpdate={Add=function(f) zombieListeners[#zombieListeners+1]=f end},OnGameStart={Add=function(f) startListeners[#startListeners+1]=f end}}
require=function() return true end
instanceof=function(value,kind) return value and value.kind==kind end
local now=1000
local wall=1000
local los='Clear'
local losCalls=0
LosUtil={lineClear=function(cell) losCalls=losCalls+1;if los=='error' then error('LOS unavailable') end if cell.observer and not cell.observer.visible then return 'Blocked' end return los end}
getTimestampMs=function() return wall end
getGameTime=function() return {getWorldAgeHours=function() return now/3600000 end,getMinutesPerDay=function() return 1440 end} end
local upstreamCalls=0
BanditUtils={GetClosestPlayerLocation=function() upstreamCalls=upstreamCalls+1;return {x=123,y=0,z=0,dist=123,id=false,player=false} end,
    GetCharacterID=function(p) return p.id end}
BanditBrain={Get=function(actor) return actor.brain end}
Bandit={IsHostile=function(actor) return actor.brain.hostile end}
local player={kind='IsoPlayer',id=7,x=10,y=0,z=0}
function player:isAlive() return not self.dead end
function player:isNpc() return false end
function player:isGhostMode() return false end
function player:isInvisible() return false end
function player:getX() return self.x end
function player:getY() return self.y end
function player:getZ() return self.z end
function player:getDirectionAngle() return 90 end
function player:getSquare() return clearSquare end
function player:getPlayerNum() return 0 end
function player:isSneaking() return false end
function player:isRunning() return false end
function player:isSprinting() return false end
function player:hasTrait() return false end
BanditPlayer={IsGhost=function() return false end,
    GetPlayers=function() return {size=function() return 1 end,get=function() return player end} end,
    GetPlayerById=function(id) if id==player.id then return player end end}
BanditZombie={Cache={}}
local actor={brain={hostile=true,program={name='Bandit'}},x=0,y=0,z=0,visible=true}
function actor:getX() return self.x end
function actor:getY() return self.y end
function actor:getZ() return self.z end
function actor:getSquare() return clearSquare end
function actor:getCell() local cell=getCell();cell.observer=self;return cell end
function actor:getForwardDirection() return {getX=function() return 1 end,getY=function() return 0 end} end
function actor:CanSee(target) assert(target==player);return self.visible end
function actor:getVariableBoolean(name) return name=='Bandit' end
SM_AWARE={actor=actor,player=player,listeners=listeners,zombieListeners=zombieListeners,startListeners=startListeners,clock=function(n) now=n;wall=n end,wall=function(n) wall=n end,los=function(n) los=n end,losCalls=function() return losCalls end,
    count=function() return upstreamCalls end}
