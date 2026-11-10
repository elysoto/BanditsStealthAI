-- Apply narrow changes to the installed HEF files without redistributing them.
BanditsStealthHEF = BanditsStealthHEF or {}
local C = BanditsStealthHEF
local MOD = "HelicopterEventExpansionFramework"
local cache = {}

function C.IsZombie(actor)
    if not actor or not instanceof(actor, "IsoZombie") then return false end
    if actor:getVariableBoolean("Bandit") then return false end
    return not (BanditBrain and BanditBrain.Get and BanditBrain.Get(actor))
end

function C.FilterZombies(list)
    if not list then return nil end
    local entry = cache[list]
    if entry and entry.count == list:size() then return entry.view end
    local actors = {}
    for i = 0, list:size() - 1 do
        local actor = list:get(i)
        if C.IsZombie(actor) then actors[#actors + 1] = actor end
    end
    local view = {}
    function view:size() return #actors end
    function view:isEmpty() return #actors == 0 end
    function view:get(i)
        local actor = actors[i + 1]
        if C.IsZombie(actor) then return actor end
    end
    cache[list] = {count = list:size(), view = view}
    return view
end
Events.OnTick.Add(function() cache = {} end)

local function insert(source, anchor, extra)
    local first, last = string.find(source, anchor, 1, true)
    assert(first and not string.find(source, anchor, last + 1, true),
        "[Bandits Stealth HEF] HEF hook changed: " .. anchor)
    return string.sub(source, 1, last) .. extra .. string.sub(source, last + 1)
end

function C.Transform(path, source)
    source = string.gsub(source, "\r\n", "\n")
    if path == "server/HTT_ServerEventManager.lua" then
        source = insert(source, "function Server.killEventZombie(zombie, killer)",
            "\n    if not BanditsStealthHEF.IsZombie(zombie) then return false end")
        source = insert(source, "function Server.syncZombieHealth(zombie)",
            "\n    if not BanditsStealthHEF.IsZombie(zombie) then return end")
    else
        local n, m
        source, n = string.gsub(source, "cell:getZombieList%(%)", "BanditsStealthHEF.FilterZombies(cell:getZombieList())")
        source, m = string.gsub(source, "getCell%(%):getZombieList%(%)", "BanditsStealthHEF.FilterZombies(getCell():getZombieList())")
        assert(n + m > 0, "[Bandits Stealth HEF] Zombie-list hook changed: " .. path)
    end
    return source
end

function C.Load(path)
    local reader = getModFileReader(MOD, "media/lua/" .. path, false)
    assert(reader, "[Bandits Stealth HEF] Cannot read required HEF file: " .. path)
    local lines = {}
    local line = reader:readLine()
    while line do lines[#lines + 1] = line; line = reader:readLine() end
    reader:close()
    local chunk, reason = loadstring(C.Transform(path, table.concat(lines, "\n")), "@Bandits-Stealth-HEF/" .. path)
    assert(chunk, "[Bandits Stealth HEF] Patched HEF cannot compile: " .. tostring(reason))
    return chunk()
end
