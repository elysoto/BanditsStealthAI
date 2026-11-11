if isClient and isClient() then return end -- single-player only
require "UnscriptedAwareness"
local A=UnscriptedAwareness
if not A or type(A.eligible)~="function" or A.getInitialLead then return end

local WINDOW, MAX_AGE, LEAD_TTL = 30000, 20000, 600000
local windows={}
local function finite(n) return type(n)=="number" and n==n and n>-math.huge and n<math.huge end
local function point(player)
    if not A.validPlayer(player) then return nil end
    local x,y,z=player:getX(),player:getY(),player:getZ()
    if not finite(x) or not finite(y) or not finite(z) then return nil end
    return {x=x,y=y,z=z}
end
local function home(gmd, fallback)
    local found
    if type(gmd.EventBuildings)~="table" then return fallback end
    for _,building in pairs(gmd.EventBuildings) do
        if type(building)=="table" and building.event=="home" and finite(building.x) and finite(building.y) then
            if found then return fallback end -- ambiguous: do not guess which house
            found={x=building.x,y=building.y,z=0}
        end
    end
    return found or fallback
end
local function trackScenario(params)
    if type(params)~="table" or params.program~="Bandit" or not params.cid then return end
    if type(GetBWOModData)~="function" or type(BWOVariants)~="table" then return end
    local gmd=GetBWOModData()
    local variant=gmd and BWOVariants[gmd.Variant]
    local name=variant and variant.name
    if not ((name=="The Cash-Out" and params.name=="Criminals")
        or (name=="The Drunkard" and params.name=="Debt Collectors")) then return end
    local player=getSpecificPlayer(0)
    local location=point(player)
    if not location then return end
    local now=A.now()
    local lead=home(gmd,location)
    windows[#windows+1]={at=now,cid=params.cid,x=lead.x,y=lead.y,z=lead.z,
        px=location.x,py=location.y,pz=location.z,d=params.d}
    print("[Bandits Stealth AI] Scenario search event: "..name.." / "..params.name)
    if #windows>8 then table.remove(windows,1) end
end
local function installWeekOne()
    if A.leadSpawnWrapper then return end
    if not BWOEvents or type(BWOEvents.SpawnGroup)~="function" then return end
    local original=BWOEvents.SpawnGroup
    A.leadSpawnWrapper=function(params,...)
        local ok,err=pcall(trackScenario,params)
        if not ok then A.warn("lead_event_error","Scenario lead unavailable: "..tostring(err)) end
        return original(params,...)
    end
    BWOEvents.SpawnGroup=A.leadSpawnWrapper
end
if isModActivated and isModActivated("BanditsWeekOne") then
    local ok=pcall(require,"BWOEvents")
    if ok then installWeekOne() end
end
if Events and Events.OnGameStart and Events.OnGameStart.Add then Events.OnGameStart.Add(installWeekOne) end

function A.finishInitialLead(actor,state,reason)
    state.initialLead=nil
    local data=actor:getModData()
    if data then data.BSASpawnObjective=nil end
    print("[Bandits Stealth AI] Search objective "..reason..".")
end
local function usablePoint(point)
    local ok,result=pcall(function()
        local cell=getCell()
        local x,y,z=math.floor(point.x),math.floor(point.y),math.floor(point.z)
        local square=cell and cell:getGridSquare(x,y,z)
        if not square or square:isFree(false) then return point end
        for radius=1,4 do
            for dy=-radius,radius do for dx=-radius,radius do
                if math.max(math.abs(dx),math.abs(dy))==radius then
                    local nearby=cell:getGridSquare(x+dx,y+dy,z)
                    if nearby and nearby:isFree(false) then return {x=x+dx+.5,y=y+dy+.5,z=z} end
                end
            end end
        end
        return point -- leave unloaded/blocked cases to the native pathfinder
    end)
    return ok and result or point
end
function A.getInitialLead(actor,brain,state,now)
    local data=actor:getModData()
    local lead=state.initialLead or (data and data.BSASpawnObjective)
    if lead then
        if finite(lead.at) and finite(lead.x) and finite(lead.y) and finite(lead.z)
            and now>=lead.at and now-lead.at<=LEAD_TTL then
            state.initialLead=lead
            if finite(lead.readyAt) and now<lead.readyAt then return nil end
            return lead
        end
        A.finishInitialLead(actor,state,"expired")
        return nil
    end
    local mod=data
    if not mod or mod.BSASpawnLeadChecked then return nil end
    mod.BSASpawnLeadChecked=true
    -- Week One may set hostileP=false even for a globally hostile criminal
    -- clan. Bandits itself uses hostile OR hostileP for target selection.
    if not A.eligible(actor,brain) then return nil end
    local program=brain.program
    if (type(program)=="table" and program.name or program)~="Bandit" then return nil end
    local time=getGameTime()
    if not finite(brain.born) then return nil end
    local age=now-brain.born*time:getMinutesPerDay()*2500
    if age<0 or age>MAX_AGE then return nil end
    local current=point(getSpecificPlayer(0))
    if not current then return nil end
    local selected
    for i=#windows,1,-1 do
        local w=windows[i]
        if now>=w.at and now-w.at<=WINDOW and brain.cid==w.cid then
            local dx,dy=actor:getX()-w.px,actor:getY()-w.py
            local maxDist=(finite(w.d) and w.d or 60)+20
            if dx*dx+dy*dy<=maxDist*maxDist and math.abs(actor:getZ()-w.pz)<=1 then selected=w;break end
        end
    end
    local scenario=selected~=nil
    if not selected then
        -- Week One assigns an occupation; leave its other NPCs to their own events.
        if brain.occupation~=nil or not BanditCustom or type(BanditCustom.ClanGet)~="function" then return nil end
        local clan=BanditCustom.ClanGet(brain.cid)
        if not clan or not clan.spawn or not clan.spawn.assault then return nil end
        local dx,dy=actor:getX()-current.x,actor:getY()-current.y
        if dx*dx+dy*dy>10000 or math.abs(actor:getZ()-current.z)>1 then return nil end
        if ZombRand(2)~=0 then return nil end
        selected=current
    end
    local target=selected
    local readyAt=now
    if scenario then
        -- Keep the house as the destination; nearby random points can finish
        -- the objective before the group has actually searched the house.
        readyAt=now+(3+ZombRand(8))*1000
    end
    target=usablePoint(target)
    state.initialLead={x=target.x,y=target.y,z=target.z,at=now,readyAt=readyAt}
    mod.BSASpawnObjective=state.initialLead
    print("[Bandits Stealth AI] Search objective assigned.")
    if now>=readyAt then return state.initialLead end
    return nil
end
