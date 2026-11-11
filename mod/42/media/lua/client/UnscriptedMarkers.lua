if isClient and isClient() then return end -- single-player only
require "UnscriptedAwareness"
local A=UnscriptedAwareness
if not A then return end

local function hidden()
    local vars=SandboxVars and SandboxVars.BanditsStealthAI
    return not vars or vars.HideMarkers~=false
end

local function install()
    local handler=BanditEventMarkerHandler
    if handler and type(handler.set)=="function" and not A.markerSetWrapper then
        local original=handler.set
        A.markerSetWrapper=function(id,icon,duration,...)
            -- Permit removal even while hidden, so existing markers can expire.
            if hidden() and tonumber(duration)~=0 then return end
            return original(id,icon,duration,...)
        end
        handler.set=A.markerSetWrapper
    end
    local marker=BanditEventMarker
    if marker and type(marker.render)=="function" and not A.markerRenderWrapper then
        local original=marker.render
        A.markerRenderWrapper=function(self,...)
            if hidden() then return end
            return original(self,...)
        end
        marker.render=A.markerRenderWrapper
    end
end

install()
if not A.markerInstallEvent and Events and Events.OnGameStart and Events.OnGameStart.Add then
    A.markerInstallEvent=install
    Events.OnGameStart.Add(install)
end
