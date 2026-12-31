-- In-game test of player models: poses, first-person hands, frame strips. Run by gmodtest.py (never by hand; it copies this file into a
-- temporary addon). Reads data/gmodtest/job.json, writes pictures and result.json beside it. AI-generated (Claude).
local JOB = "gmodtest/job.json"
if not file.Exists(JOB, "DATA") then return end
if SERVER then AddCSLuaFile() end

if SERVER then
	util.AddNetworkString("gmodtest")
	local C, pod = {}, nil

	function C.model(ply, t)
		local ok = util.IsValidModel(t.path)
		util.PrecacheModel(t.path)
		ply:SetModel(t.path)
		ply:SetSkin(0)
		ply:SetupHands()                                             -- the game's own path: PlayerSetHandsModel looks the hands up by model
		local h = ply:GetHands()
		local info = player_manager.TranslatePlayerHands(player_manager.TranslateToPlayerModelName(ply:GetModel()))
		return { valid = ok, model = ply:GetModel(), name = player_manager.TranslateToPlayerModelName(ply:GetModel()), hands_want = info and info.model,
			hands = IsValid(h) and h:GetModel(), hands_valid = IsValid(h) and util.IsValidModel(h:GetModel()), ragdoll = util.IsValidRagdoll(t.path) }
	end
	function C.place(ply, t)
		if ply:InVehicle() then ply:ExitVehicle() end
		if IsValid(pod) then pod:Remove() end
		if not ply:Alive() then ply:Spawn() end
		ply:SetMoveType(MOVETYPE_WALK)
		ply:SetVelocity(-ply:GetVelocity())
		ply:SetPos(Vector(t.x, t.y, t.z))
		ply:SetEyeAngles(Angle(0, t.yaw, 0))
		ply:SetHealth(t.hp or 100)
		ply:RemoveAllDecals()
	end
	function C.weapon(ply, t)
		ply:StripWeapons()
		if not t.w then return end
		ply:Give(t.w)
		ply:SelectWeapon(t.w)
		for _, a in ipairs({ "Pistol", "SMG1", "Buckshot", "357" }) do ply:SetAmmo(200, a) end
		local w = ply:GetActiveWeapon()
		if IsValid(w) and t.clip and w:GetMaxClip1() > 0 then w:SetClip1(t.clip) end
		return { active = IsValid(w) and w:GetClass() }
	end
	function C.sit(ply, t)
		local e = list.Get("Vehicles")["Chair_Office2"]
		pod = ents.Create(e.Class)
		pod:SetModel(e.Model)
		for k, v in pairs(e.KeyValues or {}) do pod:SetKeyValue(k, v) end
		pod:SetPos(Vector(t.x, t.y, t.z + 2))
		pod:SetAngles(Angle(0, t.yaw - 90, 0))
		pod:Spawn()
		pod:Activate()
		pod:SetVehicleClass("Chair_Office2")
		pod.HandleAnimation = e.Members and e.Members.HandleAnimation
		ply:EnterVehicle(pod)
	end
	function C.kill(ply)
		local d = DamageInfo()                                       -- a push from the front, so the body falls instead of folding on the spot
		d:SetDamage(500) d:SetDamageType(DMG_BULLET) d:SetAttacker(ply) d:SetInflictor(ply)
		d:SetDamageForce(ply:GetForward() * -9000 + Vector(0, 0, 2500))
		d:SetDamagePosition(ply:GetPos() + Vector(0, 0, 50))
		ply:TakeDamageInfo(d)
		if ply:Alive() then ply:Kill() end
	end
	function C.spawn(ply) if not ply:Alive() then ply:Spawn() end end
	function C.cvar(ply, t) RunConsoleCommand(t.n, t.v) end

	net.Receive("gmodtest", function(_, ply)
		local id, t = net.ReadUInt(16), util.JSONToTable(net.ReadString())
		local ok, r = pcall(C[t.c], ply, t)
		if not ok then print("[gmodtest] SERVER ERROR " .. t.c .. ": " .. tostring(r)) end
		net.Start("gmodtest") net.WriteUInt(id, 16) net.WriteBool(ok) net.WriteString(util.TableToJSON(istable(r) and r or {})) net.Send(ply)
	end)
	hook.Add("PlayerDeathThink", "gmodtest", function() return false end) -- no respawn by itself while the ragdoll settles
	hook.Add("PlayerShouldTakeDamage", "gmodtest", function() return true end)
	return
end

-- client -------------------------------------------------------------------------------------------------------------------------------
local job = util.JSONToTable(file.Read(JOB, "DATA"))
local DIR = "gmodtest/shots/"
file.CreateDir("gmodtest/shots")
local W, H = job.w or 800, job.h or 1200
local RT = GetRenderTargetEx("gmodtest_rt", W, H, RT_SIZE_LITERAL, MATERIAL_RT_DEPTH_SEPARATE, 0, 0, IMAGE_FORMAT_RGB888)
local results, third, mv, nid, acks = {}, true, { f = 0, s = 0, b = 0, p = 0, y = 0 }, 0, {}
local home, homeyaw

local function say(s) print("[gmodtest] " .. s) end
local function progress(s) file.Append("gmodtest/progress.txt", string.format("%.1f %s\n", RealTime(), s)) end
local function frames(n) for _ = 1, n do coroutine.yield() end end
local function wait(s) local t = CurTime() + s while CurTime() < t do coroutine.yield() end end
net.Receive("gmodtest", function() local id = net.ReadUInt(16) acks[id] = { net.ReadBool(), util.JSONToTable(net.ReadString()) } end)
local function sv(c, t)
	t = t or {} t.c = c nid = nid + 1
	local id, give = nid, RealTime() + 20
	net.Start("gmodtest") net.WriteUInt(id, 16) net.WriteString(util.TableToJSON(t)) net.SendToServer()
	while not acks[id] do
		if RealTime() > give then error("no answer from the server to " .. c) end
		coroutine.yield()
	end
	return acks[id][2] or {}, acks[id][1]
end

hook.Add("CreateMove", "gmodtest", function(cmd)
	if not home then return end
	cmd:SetViewAngles(Angle(mv.p, mv.y, 0))
	cmd:SetForwardMove(mv.f * 10000) cmd:SetSideMove(mv.s * 10000) cmd:SetUpMove(0)
	cmd:SetButtons(mv.b)
	cmd:SetMouseX(0) cmd:SetMouseY(0) cmd:SetMouseWheel(0)
end)
hook.Add("ShouldDrawLocalPlayer", "gmodtest", function() return third end)
hook.Add("HUDShouldDraw", "gmodtest", function() return false end)
hook.Add("HUDPaint", "gmodtest", function() return true end)
notification.AddLegacy = function() end                                 -- the sandbox's start-up hints
notification.AddProgress = notification.AddLegacy

local function ground(p)
	local t = util.TraceLine({ start = p + Vector(0, 0, 60), endpos = p - Vector(0, 0, 4000), filter = LocalPlayer(), mask = MASK_PLAYERSOLID_BRUSHONLY })
	return t.HitPos, t.Hit
end
local function still() mv.f, mv.s, mv.b, mv.p, mv.y = 0, 0, 0, 0, homeyaw end
local function place(noturn, hp)
	still()
	sv("place", { x = home.x, y = home.y, z = home.z + 2, yaw = homeyaw, hp = hp })
	if not noturn then mv.f = 1 wait(0.2) mv.f = 0 end                 -- a step, so the feet turn the way he looks
	wait(0.7)
end

local function save(name) file.Write(DIR .. name .. ".jpg", render.Capture({ format = "jpg", quality = 85, x = 0, y = 0, w = W, h = H })) end
local function snapscreen(name)                                         -- the finished frame of the window: exactly what a player sees
	local d = render.Capture({ format = "jpg", quality = 85, x = 0, y = 0, w = ScrW(), h = ScrH() })
	if d then file.Write(DIR .. name .. ".jpg", d) else say("CAPTURE FAILED " .. name) end
end
-- one view of the world into the render target: yaw relative to the body, tall = units of height the picture covers at the target
local function view(name, at, yaw, pitch, tall)
	local a, fovy = Angle(pitch, yaw, 0), 24
	local dist = tall / 2 / math.tan(math.rad(fovy / 2))
	local fovx = math.deg(2 * math.atan(math.tan(math.rad(fovy / 2)) * W / H))     -- RenderView wants the width of this picture, measured
	local org = at - a:Forward() * dist
	local tr = util.TraceLine({ start = at, endpos = org, mask = MASK_SOLID_BRUSHONLY })
	if tr.Hit then org = tr.HitPos + tr.HitNormal * 2 end
	render.PushRenderTarget(RT, 0, 0, W, H)
	render.Clear(0, 0, 0, 255, true, true)
	render.RenderView({ origin = org, angles = a, x = 0, y = 0, w = W, h = H, aspect = W / H, fov = fovx, drawhud = false,
		drawviewmodel = false, dopostprocess = false, drawmonitors = false, znear = 4 })
	save(name)
	render.PopRenderTarget()
end
local VIEWS = { { "front", 180 }, { "side", 90 }, { "back", 0 }, { "quarter", 215 } }
local function four(slug, pose, tall, up, pitch, at, yaw)
	local p = LocalPlayer()
	at = at or (p:GetPos() + Vector(0, 0, up or 41))
	yaw = yaw or homeyaw
	for _, v in ipairs(VIEWS) do view(slug .. "__" .. pose .. "__" .. v[1], at, yaw + v[2], pitch or 6, tall or 102) end
end

local function matinfo(ent, out)
	out.materials = {}
	for _, m in ipairs(ent:GetMaterials()) do
		local mat = Material(m)
		local tex = mat:GetTexture("$basetexture")
		out.materials[#out.materials + 1] = { m, mat:IsError() and "MISSING MATERIAL" or (not tex and "no base texture") or (tex:IsErrorTexture() and "MISSING TEXTURE") or (tex:Width() .. "x" .. tex:Height()), mat:GetShader() }
	end
end
local function bodyinfo(p)
	local o = { bones = p:GetBoneCount(), sequences = p:GetSequenceCount(), hitboxes = p:GetHitBoxCount(0), attachments = {}, procedural = 0, bodygroups = p:GetNumBodyGroups() }
	for _, a in ipairs(p:GetAttachments() or {}) do o.attachments[#o.attachments + 1] = a.name end
	for i = 0, p:GetBoneCount() - 1 do if p:BoneHasFlag(i, BONE_ALWAYS_PROCEDURAL) then o.procedural = o.procedural + 1 end end
	o.height = {}
	for _, n in ipairs({ "Pelvis", "Spine2", "Spine4", "Neck1", "Head1", "R_UpperArm", "R_Hand", "L_Hand", "R_Foot", "L_Foot", "R_Toe0" }) do
		local b = p:LookupBone("ValveBiped.Bip01_" .. n)
		local m = b and p:GetBoneMatrix(b)
		if m then local v = WorldToLocal(m:GetTranslation(), Angle(), p:GetPos(), Angle(0, homeyaw, 0)) o.height[n] = { math.Round(v.x, 1), math.Round(v.y, 1), math.Round(v.z, 1) } end
	end
	matinfo(p, o)
	return o
end

local FP = { -- class, name, attack button, seconds after the shot, can reload
	{ "weapon_crowbar", "crowbar", IN_ATTACK, 0.05 }, { "weapon_pistol", "pistol", IN_ATTACK, 0.05, true }, { "weapon_smg1", "smg", IN_ATTACK, 0.05, true },
	{ "weapon_shotgun", "shotgun", IN_ATTACK, 0.10, true }, { "weapon_357", "357", IN_ATTACK, 0.12, true }, { "weapon_physgun", "physgun", IN_ATTACK, 0.5 },
	{ "weapon_medkit", "medkit", IN_ATTACK2, 0.45 }, { "weapon_fists", "fists", IN_ATTACK, 0.14 } }

local function vmname() local v = LocalPlayer():GetViewModel() return IsValid(v) and (v:GetSequenceName(v:GetSequence()) .. string.format("@%.2f", v:GetCycle())) or "none" end
local function firstperson(slug, r)
	r.fp = {}
	place(false, 40)
	for _, w in ipairs(FP) do
		still()
		local a = sv("weapon", { w = w[1], clip = w[5] and 3 })
		third = false
		wait(1.7)
		local h, o = LocalPlayer():GetHands(), {}
		o.active, o.idle = a.active, vmname()
		if IsValid(h) then
			o.hands, o.parent = h:GetModel(), IsValid(h:GetParent()) and h:GetParent():GetModel()
			if not r.hands_info then
				r.hands_info = { bones = h:GetBoneCount(), model = h:GetModel() }
				matinfo(h, r.hands_info)
			end
		else o.hands = "NO HANDS ENTITY" end
		snapscreen(slug .. "__fp_" .. w[2] .. "__idle")
		if w[2] == "fists" then                                      -- the same picture without the hands: gmodtest.py compares the two, so hands that load but do not draw are caught
			hook.Add("PreDrawPlayerHands", "gmodtest", function() return true end)
			frames(1)
			snapscreen(slug .. "__nohands")
			hook.Remove("PreDrawPlayerHands", "gmodtest")
			frames(1)
		end
		mv.b = w[3]
		wait(w[4])
		o.attack = vmname()
		snapscreen(slug .. "__fp_" .. w[2] .. "__attack")
		mv.b = 0
		if w[5] then
			wait(0.9)
			mv.b = IN_RELOAD wait(0.1) mv.b = 0
			local v, t = LocalPlayer():GetViewModel(), CurTime() + 2.5
			while CurTime() < t and not (string.find(string.lower(v:GetSequenceName(v:GetSequence())), "reload") and v:GetCycle() > (w[2] == "shotgun" and 0.3 or 0.42)) do coroutine.yield() end
			o.reload = vmname()
			snapscreen(slug .. "__fp_" .. w[2] .. "__reload")
		end
		r.fp[w[2]] = o
	end
	third = true
end

local function strip(slug, name, from)                                  -- sprint, let go, turn round: what hangs should swing and settle
	place()
	local yaw = homeyaw + from
	mv.f, mv.b = 1, IN_SPEED
	wait(1.2)
	local n = 0
	local function snap(tag) n = n + 1 view(string.format("%s__%s__%d_%s", slug, name, n, tag), LocalPlayer():GetPos() + Vector(0, 0, 41), yaw, 4, 102) end
	snap("run") wait(0.15) snap("run")
	mv.f, mv.b = 0, 0
	wait(0.12) snap("stop12") wait(0.13) snap("stop25") wait(0.25) snap("stop50")
	wait(0.6)
	for i = 1, 10 do mv.y = homeyaw + i * 18 frames(1) end
	mv.f = 0.3 snap("turn00") wait(0.15) snap("turn15") mv.f = 0 wait(0.35) snap("turn50")
end

local function one(m)
	local slug, r, t0 = m.slug, { slug = m.slug, path = m.mdl }, SysTime()
	results[slug] = r
	sv("weapon", {}) place(true)
	r.server = sv("model", { path = m.mdl })
	third = true
	place()
	local p = LocalPlayer()
	r.shown = p:GetModel()
	r.body = bodyinfo(p)
	local want = {} for _, s in ipairs(job.parts or { "body", "fp", "strip", "ragdoll" }) do want[s] = true end
	if want.body then
		four(slug, "idle")
		mv.f = 1 wait(0.9) r.run_seq = p:GetSequenceName(p:GetSequence()) four(slug, "run") mv.f = 0
		place() mv.b = IN_DUCK wait(0.4) mv.f = 1 wait(0.8) r.crouch_seq = p:GetSequenceName(p:GetSequence()) four(slug, "crouchwalk", 92, 33)
		place() sv("weapon", { w = "weapon_pistol" }) wait(1.2) r.pistol_seq = p:GetSequenceName(p:GetSequence()) four(slug, "pistol")
		sv("weapon", { w = "weapon_smg1" }) wait(1.2) r.smg_seq = p:GetSequenceName(p:GetSequence()) four(slug, "smg")
		local function close(tag, bone, side, yaw, pitch, tall)              -- from near: face, chest, the hand on the gun
			local b = p:LookupBone("ValveBiped.Bip01_" .. bone)
			local m = b and p:GetBoneMatrix(b)
			if m then view(slug .. "__close__" .. tag, m:GetTranslation() + Angle(0, homeyaw, 0):Right() * side, homeyaw + yaw, pitch, tall) end
		end
		close("face", "Head1", 0, 180, 4, 30) close("faceside", "Head1", 0, 150, 4, 30) close("chest", "Spine2", 0, 200, 4, 44) close("grip", "R_Hand", 0, 90, 10, 26)
		sv("weapon", {})
		place() mv.f = 1 wait(0.3) mv.b = IN_JUMP wait(0.25) mv.b = 0 r.jump_seq = p:GetSequenceName(p:GetSequence()) four(slug, "jump", 108)
		wait(0.6)
		place() sv("sit", { x = home.x, y = home.y, z = home.z, yaw = homeyaw })
		mv.y = 90 wait(1.5) r.sit_seq = p:GetSequenceName(p:GetSequence())  -- inside a seat the view angles are relative to it
		four(slug, "sit", 96, 0, 6, home + Vector(0, 0, 38))
	end
	progress(slug .. " body")
	if want.fp then firstperson(slug, r) progress(slug .. " first person") end
	if want.strip then sv("weapon", {}) strip(slug, "stripside", 90) strip(slug, "stripback", 20) progress(slug .. " strips") end
	if want.ragdoll then
		sv("weapon", {}) place() sv("kill") wait(0.35)
		local rag = p:GetRagdollEntity()
		if IsValid(rag) then
			four(slug, "fall", 120, 0, 12, rag:GetPos() + Vector(0, 0, 4))
			wait(3.5)
			local c, n, lo = Vector(), rag:GetPhysicsObjectCount(), 1e9
			for i = 0, n - 1 do local q = rag:GetPhysicsObjectNum(i):GetPos() c = c + q / n lo = math.min(lo, q.z) end
			r.ragdoll = { solids = n, bones = rag:GetBoneCount(), low = math.Round(lo - home.z, 1) }
			four(slug, "ragdoll", 112, 0, 48, c)
		else r.ragdoll = "NO RAGDOLL" end
		sv("spawn") wait(0.3)
	end
	r.seconds = math.Round(SysTime() - t0, 1)
end

local function main()
	while not IsValid(LocalPlayer()) or not LocalPlayer():Alive() do coroutine.yield() end
	wait(1.5)
	gui.HideGameUI()
	for _, c in ipairs(job.cvars or {}) do sv("cvar", { n = c[1], v = c[2] }) RunConsoleCommand(c[1], c[2]) end
	local sun = util.GetSunInfo()
	homeyaw = sun and math.Round(sun.direction:Angle().y + 30) or 0       -- sun over one shoulder of the camera in front
	homeyaw = homeyaw % 360
	home = job.home and Vector(job.home[1], job.home[2], job.home[3]) or LocalPlayer():GetPos()
	home = ground(home)
	mv.y = homeyaw
	wait(0.3)
	say(string.format("READY map=%s home=%s yaw=%d screen=%dx%d hdr=%s fps_host=%s", game.GetMap(), tostring(home), homeyaw, ScrW(), ScrH(), tostring(render.GetHDREnabled()), GetConVarString("host_framerate")))
	for i, m in ipairs(job.models) do
		say("BEGIN " .. m.slug)
		progress("BEGIN " .. m.slug .. " " .. i .. "/" .. #job.models)
		local co = coroutine.create(one)
		while coroutine.status(co) ~= "dead" do
			local ok, e = coroutine.resume(co, m)
			if not ok then say("CLIENT ERROR " .. m.slug .. ": " .. tostring(e)) results[m.slug].error = tostring(e) third = true break end
			if coroutine.status(co) ~= "dead" then coroutine.yield() end
		end
		say("END " .. m.slug)
		file.Write("gmodtest/result.json", util.TableToJSON(results, true))
	end
	say("ALL DONE")
	progress("ALL DONE")
	file.Write("gmodtest/done.txt", "done")
end

local co = coroutine.create(main)
hook.Add("PostRender", "gmodtest", function()
	if coroutine.status(co) == "dead" then return end
	local ok, e = coroutine.resume(co)
	if not ok then say("HARNESS ERROR " .. tostring(e)) progress("HARNESS ERROR " .. tostring(e)) file.Write("gmodtest/done.txt", "error " .. tostring(e)) end
end)
progress("lua loaded")
