if isClient and isClient() then return end -- multiplayer is not yet supported
-- A narrow Bandits target-lookup adapter; no core scripts are replaced.
require "BanditUtils"
require "BanditBrain"
require "BanditPlayer"

UnscriptedAwareness = UnscriptedAwareness or {}
local A = UnscriptedAwareness
A.warnings=A.warnings or {}
function A.warn(key,message)
    if A.warnings[key] then return end
    A.warnings[key]=true
    print("[Bandits Stealth AI] "..message)
end
A.memory = A.memory or {}
A.memoryRing = A.memoryRing or {}
A.memoryIndex = A.memoryIndex or 1
A.serial = A.serial or 0
local SOUND_MS, MEMORY_MS, ACTOR_LIMIT = 12000, 12000, 256
if type(BanditUtils.GetClosestPlayerLocation) ~= "function" or type(BanditUtils.GetTarget) ~= "function" then
    A.warn("target_missing","Bandits player lookup unavailable; awareness disabled. Check for a Bandits update or conflicting mod.")
    return A
end

local function empty()
    return {dist=math.huge, x=false, y=false, z=false, d=false, id=false, player=false}
end
local function finite(n)
    return type(n)=="number" and n==n and n>-math.huge and n<math.huge
end
-- World age stops while paused. Normalize to milliseconds at normal speed,
-- preserving the configured day length and allowing time acceleration.
local function nowActive()
    local time=getGameTime()
    return time:getWorldAgeHours()*time:getMinutesPerDay()*2500
end
A.now=nowActive
local function active(t, now, ttl)
    return finite(t) and now>=t and now-t<=ttl
end
local function validPlayer(player)
    return player and instanceof(player,"IsoPlayer") and player:isAlive()
        and not player:isNpc() and not player:isGhostMode() and not player:isInvisible()
        and not BanditPlayer.IsGhost(player)
end
A.validPlayer=validPlayer
local function eligible(actor, brain)
    if not actor or not brain or not (brain.hostile or brain.hostileP) then return false end
    local p=brain.program
    local name=type(p)=="table" and p.name or p
    return name~="Companion" and name~="CompanionGuard"
end
local function unit(v) return finite(v) and math.max(0,math.min(1,v)) or 0 end
local cachedWeather
local function climate()
    local now=getTimestampMs()
    if cachedWeather and now>=cachedWeather.at and now-cachedWeather.at<500 then return cachedWeather.rain,cachedWeather.fog end
    local ok,cl=pcall(function() return getClimateManager() end)
    if not ok or not cl then return 0,0 end
    local rok,rain=pcall(function() return cl:getRainIntensity() end)
    local fok,fog=pcall(function() return cl:getFogIntensity() end)
    cachedWeather={at=now,rain=rok and unit(rain) or 0,fog=fok and unit(fog) or 0}
    return cachedWeather.rain,cachedWeather.fog
end
local function outside(square)
    if not square then return false end
    local ok,value=pcall(function() return square:isOutside() end)
    return ok and value==true
end
local function visible(actor, player)
    local ax,ay=actor:getX(),actor:getY()
    local dx,dy=player:getX()-ax,player:getY()-ay
    local distance=math.sqrt(dx*dx+dy*dy)
    -- CanSee treats ClearThroughClosedDoor as visible. Use the same engine
    -- ray with a stricter result policy, without changing Bandits' helper.
    local traceOK,result=pcall(function()
        local cell=actor:getCell()
        if not cell or not LosUtil or not LosUtil.lineClear then return nil end
        return LosUtil.lineClear(cell,math.floor(ax),math.floor(ay),math.floor(actor:getZ()),
            math.floor(player:getX()),math.floor(player:getY()),math.floor(player:getZ()),false)
    end)
    if not traceOK or result==nil then
        A.warn("los_unavailable","Detailed line of sight unavailable; affected checks fall back to Bandits behavior.")
        return nil
    end
    local classification=tostring(result)
    if classification=="Blocked" or classification=="ClearThroughClosedDoor" then return false end
    if classification~="Clear" and classification~="ClearThroughOpenDoor" and classification~="ClearThroughWindow" then
        A.warn("los_unknown","Unrecognized line-of-sight result "..classification.."; affected checks fall back to Bandits behavior.")
        return nil
    end
    -- Additional factors only restrict a generous outer range; they never
    -- grant sight through a blocked ray.
    if distance<=2 then return true end
    local limit=28
    local sok,square=pcall(function() return player:getSquare() end)
    if sok and square then
        local pok,index=pcall(function() return player:getPlayerNum() end)
        local lok,light=pcall(function() return square:getLightLevel(pok and index or 0) end)
        if lok and finite(light) then limit=limit*(.8+.2*unit(light)) end
    end
    local aok,actorSquare=pcall(function() return actor:getSquare() end)
    if (sok and outside(square)) or (aok and outside(actorSquare)) then
        local rain,fog=climate();limit=limit*(1-.1*rain-.2*fog)
    end
    local fok,forward=pcall(function() return actor:getForwardDirection() end)
    if fok and forward then
        local vok,fx,fy=pcall(function() return forward:getX(),forward:getY() end)
        if vok and finite(fx) and finite(fy) and (fx*dx+fy*dy)/distance<-.35 then limit=limit*.8 end
    end
    local mok,sneaking=pcall(function() return player:isSneaking() end)
    if mok and sneaking then limit=limit*.9 end
    local sok2,sprinting=pcall(function() return player:isSprinting() end)
    local rok,running=pcall(function() return player:isRunning() end)
    if sok2 and sprinting then limit=limit*1.1 elseif rok and running then limit=limit*1.05 end
    local tok,inconspicuous=pcall(function()
        return CharacterTrait and CharacterTrait.INCONSPICUOUS and player:hasTrait(CharacterTrait.INCONSPICUOUS)
    end)
    if tok and inconspicuous then limit=limit*.9 end
    return distance<=limit
end
A.visible=visible
A.eligible=eligible
local function onSound(x,y,z,radius,volume,source)
    local sourceOK,usable=pcall(validPlayer,source)
    if not sourceOK or not usable or not finite(x) or not finite(y) or not finite(z)
        or not finite(radius) or radius<=0 then return end
    local rain=climate()
    local ok,square=pcall(function() local c=getCell();return c and c:getGridSquare(math.floor(x),math.floor(y),math.floor(z)) end)
    A.serial=A.serial+1
    local at=nowActive()
    local sourceOutside=ok and outside(square)
    -- Snapshot tracked actors at the instant of the sound, even if their
    -- current Bandits task will not query targets until several seconds later.
    for _,actor in pairs(A.memoryRing) do
        local state=A.memory[actor]
        local success,ax,ay,az,actorOutside=pcall(function()
            if not state or BanditBrain.Get(actor)~=state.brain or not eligible(actor,state.brain) then return end
            return actor:getX(),actor:getY(),actor:getZ(),outside(actor:getSquare())
        end)
        if success and finite(ax) and finite(ay) and finite(az) then
            local masked=(sourceOutside or actorOutside) and (1-.25*math.max(0,(rain-.5)*2)) or 1
            local dx,dy=ax-x,ay-y
            if dx*dx+dy*dy<=(radius*masked)^2 then
                state.sound={x=x,y=y,z=z,at=at,serial=A.serial,observerZ=az}
            end
        end
    end
end
local function heard(actor, state, config, now)
    local ax,ay,az=actor:getX(),actor:getY(),actor:getZ()
    local sound=state.sound
    if not sound or sound.serial<=(state.consumed or 0) then return nil end
    if not active(sound.at,now,SOUND_MS) then state.sound=nil; return nil end
    if config.levelDiff and (math.abs(sound.z-az)>config.levelDiff
        or math.abs(sound.z-sound.observerZ)>config.levelDiff) then return nil end
    local dx,dy=ax-sound.x,ay-sound.y
    if dx*dx+dy*dy<=4 then
        if not state.seen or sound.at>=state.seen.at then
            state.seen=nil
            if not state.search or sound.at>state.search.at then
                state.search={x=sound.x,y=sound.y,z=sound.z,at=sound.at,step=0}
            end
        end
        state.consumed=sound.serial;state.sound=nil;return nil
    end
    return sound
end
local function staticResult(point, actor)
    local dx,dy=actor:getX()-point.x,actor:getY()-point.y
    return {x=point.x,y=point.y,z=point.z,dist=math.sqrt(dx*dx+dy*dy),
        d=false,id=false,player=false}
end
local function actorState(actor,brain)
    local state=A.memory[actor]
    if not state or state.brain~=brain then
        local slot=state and state.slot or A.memoryIndex
        if not state then
            local old=A.memoryRing[slot]
            if old then A.memory[old]=nil end
            A.memoryRing[slot]=actor
            A.memoryIndex=slot%ACTOR_LIMIT+1
        end
        state={brain=brain,consumed=0,slot=slot};A.memory[actor]=state
    end
    return state
end
-- Only accept a combat post while the original observation is corroborated by
-- current native sight and the player's position. A stale post is never made
-- fresh just because the actor was encountered again or evicted from memory.
local function observeCombat(actor)
    if not actor or not actor:getVariableBoolean("Bandit") then return end
    local ok=pcall(function()
        local brain=BanditBrain.Get(actor)
        if not eligible(actor,brain) then return end
        local post=brain.lastPost
        if type(post)~="table" or not finite(post.x) or not finite(post.y) or not finite(post.z) or not post.id then return end
        local state=A.memory[actor]
        if state and state.brain==brain and state.nativePost==post then return end
        local subject=BanditPlayer.GetPlayerById(post.id)
        if not validPlayer(subject) or visible(actor,subject)~=true then return end
        local dx,dy=subject:getX()-post.x,subject:getY()-post.y
        if dx*dx+dy*dy>.25 or math.abs(subject:getZ()-post.z)>.1 then return end
        state=actorState(actor,brain)
        state.nativePost=post
        local now=nowActive()
        state.seen={x=post.x,y=post.y,z=post.z,at=now,subject=subject}
        state.search={x=post.x,y=post.y,z=post.z,at=now,step=0,subject=subject}
        if state.sound and state.sound.at<=now then state.sound=nil end
    end)
    return ok
end
function A.lookup(actor, config, fallback)
    if not actor then return empty() end
    local brain=BanditBrain.Get(actor)
    if not eligible(actor,brain) then return fallback(actor,config) end
    if type(config)~="table" then config={} end
    local now=nowActive()
    local state=actorState(actor,brain)
    local x,y,z=actor:getX(),actor:getY(),actor:getZ()
    local initialLead
    if type(A.getInitialLead)=="function" then initialLead=A.getInitialLead(actor,brain,state,now) end
    local players=BanditPlayer.GetPlayers()
    local closest,distSq
    for i=0,players:size()-1 do
        local player=players:get(i)
        if validPlayer(player) and (not config.levelDiff or math.abs(player:getZ()-z)<=config.levelDiff) then
            local detected=visible(actor,player)
            if detected==nil then return fallback(actor,config) end
            if detected then
                local dx,dy=x-player:getX(),y-player:getY();local d=dx*dx+dy*dy
                if not distSq or d<distSq then closest,distSq=player,d end
            end
        end
    end
    if closest then
        local px,py,pz=closest:getX(),closest:getY(),closest:getZ()
        state.seen={x=px,y=py,z=pz,at=now,subject=closest}
        state.search={x=px,y=py,z=pz,at=now,step=0,subject=closest}
        if state.sound and state.sound.at<=now then state.sound=nil end
        return {x=px,y=py,z=pz,dist=math.sqrt(distSq),d=closest:getDirectionAngle(),
            id=BanditUtils.GetCharacterID(closest),player=true}
    end
    local sound=heard(actor,state,config,now)
    if sound and (not state.seen or sound.at>=state.seen.at) then
        state.seen=nil
        if not state.search or sound.at>state.search.at then state.search={x=sound.x,y=sound.y,z=sound.z,at=sound.at,step=0} end
        return staticResult(sound,actor)
    end
    local seen=state.seen
    if seen and validPlayer(seen.subject) and active(seen.at,now,MEMORY_MS)
        and (not config.levelDiff or math.abs(seen.z-z)<=config.levelDiff) then
        local result=staticResult(seen,actor)
        if result.dist>2 then return result end
    end
    state.seen=nil
    if sound then return staticResult(sound,actor) end
    if initialLead then
        if not config.levelDiff or math.abs(initialLead.z-z)<=config.levelDiff then
            local result=staticResult(initialLead,actor)
            if result.dist>2 then return result end
            if A.finishInitialLead then A.finishInitialLead(actor,state,"arrived") else state.initialLead=nil end
            state.search={x=initialLead.x,y=initialLead.y,z=initialLead.z,at=now,step=0}
        end
    end
    return empty()
end
-- Bandits' NPC lookup does not apply mustSee. During one of our active search
-- objectives, don't pursue a distant NPC through a closed door or wall when
-- another valid awareness target is available. Unknown APIs fail open.
local function deferHiddenNPC(actor,target,enemy,playerTarget)
    local state=A.memory[actor]
    local brain=BanditBrain.Get(actor)
    local program=brain and brain.program
    local name=type(program)=="table" and program.name or program
    if not state or state.brain~=brain or not state.initialLead or name~="Bandit"
        or (finite(state.initialLead.readyAt) and nowActive()<state.initialLead.readyAt)
        or not eligible(actor,brain) or type(target)~="table" or not finite(target.dist)
        or target.dist<=12 or not enemy or not instanceof(enemy,"IsoZombie")
        or type(playerTarget)~="table" or not playerTarget.x or not playerTarget.y or not playerTarget.z then return false end
    if not BanditBrain.Get(enemy) then return false end -- never filter ordinary zombies
    local attacker=actor:getAttackedBy()
    if attacker==enemy then return false end -- preserve native response to the attacker
    local result=LosUtil.lineClear(actor:getCell(),math.floor(actor:getX()),math.floor(actor:getY()),math.floor(actor:getZ()),
        math.floor(enemy:getX()),math.floor(enemy:getY()),math.floor(enemy:getZ()),false)
    local classification=tostring(result)
    return classification=="Blocked" or classification=="ClearThroughClosedDoor"
end
-- Only intercept lookups made by current Bandits target selection. Direct
-- location queries (escape, companion and scripted flows) keep their original semantics.
if not A.originalTarget then
    A.originalTarget=BanditUtils.GetTarget
    local originalTarget=A.originalTarget
    A.targetWrapper=function(actor,config)
        if type(config)~="table" or config.mustSee~=true then return originalTarget(actor,config) end
        if A.insideTarget then return originalTarget(actor,config) end
        local previous=BanditUtils.GetClosestPlayerLocation
        if type(previous)~="function" then return originalTarget(actor,config) end
        local playerTarget
        local scoped=function(character,options)
            local ok,result=pcall(A.lookup,character,options,previous)
            if ok then playerTarget=result;return result end
            if not A.lookupWarning then
                print("[Bandits Stealth AI] awareness lookup failed; using Bandits lookup: "..tostring(result))
                A.lookupWarning=true
            end
            return previous(character,options)
        end
        BanditUtils.GetClosestPlayerLocation=scoped;A.insideTarget=true
        local ok,target,enemy=pcall(originalTarget,actor,config)
        A.insideTarget=false
        if BanditUtils.GetClosestPlayerLocation==scoped then BanditUtils.GetClosestPlayerLocation=previous end
        if not ok then error(target,0) end
        local checked,defer=pcall(deferHiddenNPC,actor,target,enemy,playerTarget)
        if checked and defer then
            local playerEnemy=playerTarget.id and BanditPlayer.GetPlayerById(playerTarget.id) or nil
            return playerTarget,playerEnemy
        end
        return target,enemy
    end
    BanditUtils.GetTarget=A.targetWrapper
end
if not A.onSound then
    if Events and Events.OnWorldSound and Events.OnWorldSound.Add then
        A.onSound=onSound;Events.OnWorldSound.Add(onSound)
    else
        A.warn("sound_event_missing","World sound event unavailable; hearing disabled.")
    end
end
if not A.onCombatUpdate and Events and Events.OnZombieUpdate and Events.OnZombieUpdate.Add then
    A.onCombatUpdate=observeCombat
    Events.OnZombieUpdate.Add(observeCombat)
end
if not A.onCombatUpdate then A.warn("combat_event_missing","Zombie update event unavailable; combat observations are not captured.") end
function A.checkHooks()
    if A.targetWrapper and BanditUtils.GetTarget~=A.targetWrapper then
        A.warn("target_hook_changed","Bandits target hook changed after installation; another mod may wrap or replace it. Compatibility is unverified.")
    end
    if A.searchWrapper and (not ZombiePrograms or not ZombiePrograms.Bandit or ZombiePrograms.Bandit.Main~=A.searchWrapper) then
        A.warn("search_hook_changed","Bandits search hook changed after installation; another mod may wrap or replace it. Compatibility is unverified.")
    end
    if A.shotWrapper and (not ZombieActions or not ZombieActions.Shoot or ZombieActions.Shoot.onWorking~=A.shotWrapper) then
        A.warn("shot_hook_changed","Bandits shooting hook changed after installation; another mod may wrap or replace it. Compatibility is unverified.")
    end
end
if not A.onGameStart and Events and Events.OnGameStart and Events.OnGameStart.Add then
    A.onGameStart=A.checkHooks;Events.OnGameStart.Add(A.onGameStart)
end
return A
