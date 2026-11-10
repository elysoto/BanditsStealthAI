if isClient and isClient() then return end -- multiplayer is not yet supported
-- Extend only the ordinary Bandit program's original idle fallback.
require "ZombiePrograms/ZPBandit"
require "UnscriptedAwareness"
local A=UnscriptedAwareness
if not A or type(A.eligible)~="function" then return end
local program=ZombiePrograms and ZombiePrograms.Bandit
if not program or type(program.Main)~="function" then
    A.warn("search_missing","Bandits ordinary program unavailable; local search disabled.")
    return
end
if A.originalMain then return end
A.originalMain=program.Main
local original=A.originalMain
local offsets={{0,0},{4,0},{0,4},{-4,0},{0,-4}}
A.searchWrapper=function(actor,...)
    local result=original(actor,...)
    if type(result)~="table" or result.status~=true or result.next~="Main" or type(result.tasks)~="table" or #result.tasks~=1 then return result end
    local idle=result.tasks[1]
    if not idle or idle.action~="Time" or idle.anim~="Shrug" then return result end
    local brain=BanditBrain.Get(actor);local state=A.memory and A.memory[actor]
    local point=state and state.brain==brain and state.search
    local now=A.now()
    local subjectOK,subjectValid=true,true
    if point and point.subject then subjectOK,subjectValid=pcall(A.validPlayer,point.subject) end
    local activeProgram=brain and brain.program
    local name=type(activeProgram)=="table" and activeProgram.name or activeProgram
    if not A.eligible(actor,brain) or name~="Bandit" or not point
        or not subjectOK or not subjectValid or now<point.at or now-point.at>45000
        or math.abs(actor:getZ()-point.z)>.1 then return result end
    local cellOK,cell=pcall(function() return getCell() end)
    if not cellOK or not cell then return result end
    while point.step<#offsets do
        point.step=point.step+1
        local o=offsets[point.step];local x,y=math.floor(point.x+o[1]),math.floor(point.y+o[2])
        local squareOK,square=pcall(function() return cell:getGridSquare(x,y,point.z) end)
        local freeOK,free=pcall(function() return square and square:isFree(false) end)
        if squareOK and freeOK and free then
            local tx,ty=x+.5,y+.5;local dx,dy=actor:getX()-tx,actor:getY()-ty
            local dist=math.sqrt(dx*dx+dy*dy)
            if dist>1.25 then
                local taskOK,task=pcall(BanditUtils.GetMoveTask,0,tx,ty,point.z,"Walk",dist,false)
                if taskOK and type(task)=="table" then
                    task.time=math.min(task.time or 90,90)
                    return {status=true,next="Main",tasks={task}}
                end
            end
        end
    end
    return result
end
program.Main=A.searchWrapper
