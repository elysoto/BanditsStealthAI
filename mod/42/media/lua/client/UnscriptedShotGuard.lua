if isClient and isClient() then return end -- multiplayer is not yet supported
-- Guard the current Bandits player shot without replacing its task machinery.
require "ZombieActions/ZAShoot"
require "UnscriptedAwareness"
local A=UnscriptedAwareness
if not A or type(A.eligible)~="function" then return end
local shoot=ZombieActions and ZombieActions.Shoot
if not shoot or type(shoot.onWorking)~="function" then
    A.warn("shot_missing","Bandits shooting action unavailable; player shot guard disabled.")
    return
end
if A.originalShotWorking then return end
A.originalShotWorking=shoot.onWorking
local original=A.originalShotWorking
local completionWrapper
if type(shoot.onComplete)=="function" then
    local complete=shoot.onComplete
    completionWrapper=function(actor,task)
        if type(task)=="table" and task._unscriptedCancelShot then
            task._unscriptedCancelShot=nil
            return true
        end
        return complete(actor,task)
    end
    shoot.onComplete=completionWrapper
end
local function target(task)
    if type(task)~="table" or task.eid==nil then return nil end
    -- Bandits resolves zombie/NPC IDs before player IDs; preserve that order.
    if BanditZombie and BanditZombie.Cache and BanditZombie.Cache[task.eid] then return nil end
    local p=BanditPlayer.GetPlayerById(task.eid)
    if p and instanceof(p,"IsoPlayer") and not p:isNpc() then return p end
end
A.shotWrapper=function(actor,task)
    if not A.eligible(actor,BanditBrain.Get(actor)) then return original(actor,task) end
    local targetOK,player=pcall(target,task)
    if not targetOK or not player then return original(actor,task) end
    if type(task.tick)~="number" or type(task.tickFire)~="number" then
        A.warn("shot_timing_missing","Bandits player shot timing fields unavailable; that shot uses Bandits behavior.")
        return original(actor,task)
    end
    if type(task.tickAtTarget)~="number" or task.tickAtTarget>=task.tickFire then
        A.warn("shot_impact_changed","Bandits player shot impact timing is unavailable or changed; post-fire protection may not apply.")
    end
    if task.tick==task.tickFire then
        local ok,seen=pcall(A.visible,actor,player)
        if ok and seen==false then
            -- If another mod has introduced an unguarded completion handler,
            -- preserve upstream behavior instead of creating a deferred shot.
            if type(shoot.onComplete)=="function" then
                if shoot.onComplete~=completionWrapper then
                    A.warn("shot_completion_changed","Bandits shot completion handler changed; affected shots use Bandits behavior.")
                    return original(actor,task)
                end
                task._unscriptedCancelShot=true
            end
            return true -- no shot has been fired
        end
    elseif type(task.tickAtTarget)=="number" and task.tickAtTarget<task.tickFire and task.tick==task.tickAtTarget then
        local sightOK,seen=pcall(A.visible,actor,player)
        if sightOK and seen==false then
            -- The projectile already fired. Preserve its native animation,
            -- sound and ammo; suppress only live-position hit resolution.
            local previous=BanditUtils.ManageLineOfFire
            if type(previous)=="function" then
                local suppress=function() end
                BanditUtils.ManageLineOfFire=suppress
                local ok,result=pcall(original,actor,task)
                if BanditUtils.ManageLineOfFire==suppress then BanditUtils.ManageLineOfFire=previous end
                if not ok then error(result,0) end
                return result
            end
        end
    end
    return original(actor,task)
end
shoot.onWorking=A.shotWrapper
