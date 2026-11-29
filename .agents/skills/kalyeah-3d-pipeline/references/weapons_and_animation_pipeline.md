# Kalyeah Weapons, Gadgets, 3P Camera Parallax & Acrobatic Animation Pipeline (v4.0)

> **Purpose:** Complete AI-executable specification for **3P Hero Weapons & `weapon_skeleton_contract`**, **Left-Hand Two-Bone IK**, **3P Camera-to-Muzzle Parallax & Proximity Dither**, **Throwable/Deployable Gadgets**, **Mobile-Safe Melee Smear Arcs**, **Expanded *Marvel Rivals* Acrobatic Moveset (30+ Clips)**, **Cascadeur/Mixamo Retargeting with Child Twist Bones**, and the **`AE_*` Animation Event JSON Sidecar**.
>
> **Version:** Kalyeah `v4.0.0` · **Scripts:** `scripts/kalyeah_hardsurface_weapon_prep.py`, `scripts/kalyeah_anim_retarget.py`, `scripts/kalyeah_anim_qa.py`.

---

## 1. 3rd-Person Hero Weapons & `weapon_skeleton_contract`

Because Kalyeah is **3rd-person over-the-shoulder** (`2.45 m` behind right shoulder, `FOV 65°`), weapons prioritize unmistakable mid-range silhouettes (`1.15–1.25×` chunky stylized proportion scale), crisp Asaro bevel planes (`1`-segment bevel + Face-Weighted Normals via `kalyeah_hardsurface_weapon_prep.py`), and ultra-lean mobile draw calls:

| Weapon / Prop Tier | LOD0 Tris | LOD1 Tris | LOD2 Tris | Materials & Texture Budget | Deform Bones |
| :--- | :---: | :---: | :---: | :--- | :---: |
| **3P Hero Primary Weapon** | **`3,500–8,000`** | `2,000–4,000` | `800–1,600` | `1` Mat (`1024²` `ASTC 5×5` Base/MAES, `4×4` N) — or packed in `M_Hero_GearHair` | `1–6` (`wpn_*`) |
| **1P Scoped / Mythic Inspect** *(opt)* | `10,000–16,000` | `4,000–6,000` | `1,500–2,500` | `1` Mat (`2048²` rear-weighted receiver/optics) | `4–8` (`wpn_*`) |
| **Throwable / Deployable Gadget** *(grenades `800–1.8k`, deployables `1.2k–2.5k`)* | **`800–2,500`** | `400–1,000` | `200–450` | `1` Mat (**`512²` shared gadget atlas** `ASTC 5×5` or packed in `M_Hero_GearHair`) | `0–4` |
| **Melee Smear Arc VFX Mesh** | **`40–80`** | N/A | N/A | `1` Unlit Additive Mat (`256²` noise strip) | `0` (socket child) |

### 1.1 Locked `weapon_skeleton_contract` (`socket_muzzle` Lives on the Weapon!)

> **v4.0 Architectural Lock:** In v3.1, `socket_weapon_muzzle` was placed on the Hero skeleton, causing muzzle flashes to misalign whenever a hero swapped skins or equipped a longer rifle/staff. In **Kalyeah v4.0**, **`socket_muzzle` (alias `socket_weapon_muzzle`) belongs strictly to the Weapon skeleton (`wpn_root`)!** *(Unarmed spell/brawler heroes without a weapon prefab retain a fallback cast socket on `hand_R`.)*

```text
wpn_root                   # Origin (0,0,0) = Right-hand grip center!
│                          # Aligns 1:1 with socket_hand_R (-Y Blender / +Z Unity)
├── wpn_slide              # Reciprocating slide / bolt / charging handle
├── wpn_mag                # Detachable magazine / energy cell (clean reload)
├── wpn_trigger            # Trigger hinge (+X pull rotation)
├── wpn_core               # Rotating barrel / glowing ult core / folding wings
├── socket_muzzle          # (Alias: socket_weapon_muzzle) Barrel VFX & spawn
├── socket_grip_L          # Exact left-hand palm target for TwoBoneIKConstraint
├── socket_shell_eject     # Ejection port (+X right) — pooled shell spawn
├── socket_holster         # Back/hip stow anchor (mates with socket_back)
└── socket_ads_eye         # Iron-sight / optic center line (ADS/scope zoom)
```

### 1.2 Hard-Surface Authoring, UVs & Unity Generic Weapon Import

1. **Exploded Bake & Watertight Interiors (`kalyeah_hardsurface_weapon_prep.py`):** Author moving sub-parts (`wpn_slide`, `wpn_mag`, `wpn_trigger`, `wpn_core`) cleanly exploded (`+0.35 m` offset during Cycles baking) so AO never bakes black halos into magazine wells or open breeches during reload animations.
2. **Horizontal Camo UV Alignment:** Orient all primary receiver, barrel, and blade UV islands strictly **horizontally along `U` (`0 → 1` buttstock to muzzle)** so procedural chroma skins, racing stripes, and scrolling emissive energy waves tile cleanly without diagonal seams.
3. **Preserve Generic Weapon Rigs on Import:** `KalyeahAssetPostprocessor.cs` (v4.0) checks whether an FBX inside `/Weapons/` or `/Props/` contains an Armature (`wpn_root` + children):
   - **Rigged Weapon (`wpn_*` bones present):** Import as **`ModelImporterAnimationType.Generic`** (NOT `None`!) with `socket_muzzle`, `socket_grip_L`, `socket_shell_eject`, `socket_holster`, and `socket_ads_eye` exposed!
   - **Static Melee / Gadget (`0` bones):** Import as `animationType = None` with optional convex `UCX_` floor-drop collider.

---

## 2. Left-Hand Two-Bone IK Grip Under `Optimize Game Objects`

Every two-handed rifle, heavy cannon, or staff uses **Unity `Animation Rigging` (`TwoBoneIKConstraint`)** to lock the hero's off-hand (`hand_L`) precisely onto the equipped weapon's **`socket_grip_L`** — guaranteeing rock-solid grips across `base_kid`, `base_agile`, and `base_heavy` proportions and weapon skin swaps without re-keying animations!

1. **Parent Weapon Rigidly to Right Hand:** Instantiate the weapon prefab under the hero's exposed **`socket_hand_R`** (`wpn_root` local position `(0,0,0)`, rotation identity).
2. **Required Exposed Transforms (`Optimize Game Objects = ON`):**
   - **On Hero FBX:** `socket_hand_R`, `upper_arm_L`, `lower_arm_L`, `hand_L` MUST stay listed in `extraExposedTransformPaths`.
   - **On Weapon FBX:** `socket_grip_L` MUST stay exposed.
3. **Runtime Binding & Automatic Reload Release:**
   - On `Equip()`, pass `weapon.socketGripL` into `KalyeahGenericFootAndHandIK.BindWeaponGrip(socketGripL)` (see `unity_generic_animation_runtime.md`).
   - During `Reload`, `Melee_Quick`, `Wall_Climb`, `Ability_Cast`, or `Emote`, Animation Event **`AE_IK_Offhand_Off`** smoothly drops `leftHandWeaponIK.weight` to `0.0` (restoring via **`AE_IK_Offhand_On`** or unconditionally on `KalyeahCombatStateGuard.OnStateExit()` if interrupted!).

---

## 3. 3P Over-the-Shoulder Camera-to-Muzzle Parallax & Wall-Clip Spec

In a right-shoulder 3P camera (`offset [+0.42, +2.45, +0.22] m`, `FOV 65°`), the crosshair ray originates at the **camera**, while projectiles spawn at **`socket_muzzle`**. Without explicit convergence guards, bullets smash into cover next to the player or bend wrists backward at point-blank range.

### 3.1 Parallax Convergence & Blocked-Shot Indicator Pipeline

| Step | Raycast / Math Rule | Exact Parameter | Gameplay Protection |
| :---: | :--- | :---: | :--- |
| **1. Camera Aim Ray** | Cast ray from `Camera.main` screen center against `6_WorldSolid \| 8_Hurtbox` | Max range `120.0 m` | Finds true player crosshair world point `P_cam` |
| **2. Min Convergence Clamp** | If `distance(Camera, P_cam) < 3.0 m` (or point is behind hero chest plane), project `P_aim` forward along camera ray | **`>= 3.0 m` hard minimum** | Prevents wrists/spine twisting `90°` backward when peeking a doorframe! |
| **3. Muzzle Obstruction Check** | Secondary spherecast (`R = 0.04 m`) from `socket_muzzle` → `P_aim` | Threshold `abs(d_muzzle - d_aim) > 0.45 m` | Detects when low cover/railing blocks the gun barrel even though the camera sees over it |
| **4. Blocked-Shot HUD Tell** | Display small **red/amber secondary reticle X** at the barrel obstruction point on HUD | Instant visual feedback | Player immediately knows barrel is blocked by cover (zero "invisible wall" frustration!) |
| **5. Visual Tracer Lerp** | Spawn muzzle flash at `socket_muzzle` and lerp cosmetic bullet tracer onto the true hit-ray over `0.08–0.15 s` | Purely visual (hit-reg stays server-true) | Eliminates jarring diagonal tracer offset in close quarters |

### 3.2 Spring-Arm Wall-Clip & Bayer `4×4` Proximity Hero Dither

When the player backs up against a `4 m` corridor wall, the 3P camera spring-arm pulls closer to the hero:
1. **Camera Spring-Arm SphereCast:** Use `Physics.SphereCast` (`radius = 0.22 m`) against **`10_CameraCollision` (`WorldSolid \| BreakableCover`) ONLY** (ignores `12_ThinRailsFoliage`, `7_PlayerCapsule`, `8_Hurtbox`, `13_VFX_NoCollide`, and ragdolls!). Pull inward fast (`0.02 s` snap so camera NEVER clips inside walls), recover outward smoothly (`0.25 s` damp).
2. **Proximity Hero Dither (`0.85 m → 0.35 m`):** Never switch the hero material to `Transparent` queue when the camera gets close (breaks depth sorting and doubles overdraw). Instead, drive `_CameraFadeFactor = smoothstep(0.35, 0.85, camDist)` via a dedicated **`4×4` Bayer screen-door proximity dither** swap material whenever `camDist < 0.85 m` (full fade at `0.35 m`), keeping living distant heroes `100%` free of `clip()` to protect mobile TBDR Early-Z / HSR!

---

## 4. Mobile-Safe *Marvel Rivals* Combat Smear Arcs (Zero Motion-Blur Cost!)

Real-time per-object motion blur tanks mobile TBDR GPUs and smears hero readability. Instead, author **lightweight 3D Smear Arc Meshes** via `scripts/kalyeah_hardsurface_weapon_prep.py --build-vfx`:
- **Geometry:** Curved ribbon arc (**`40–80` tris**, `1` clean quad strip spanning `90°–150°` swing path), UV-rectified `0 → 1` along sweep length (`U`) and blade width (`V`), with Vertex Color `VC.A` tapering cleanly to `0.0` at both ends.
- **Attachment & Interrupt-Safe Trigger:** Parented to `socket_hand_R` / `wpn_root` (or `hips` for full-body spin kicks), toggled active for **`2–4` active attack frames** via `AE_Smear_On` / `AE_Smear_Off` and **guaranteed disabled** by `KalyeahCombatStateGuard.OnStateExit()` on any stun/cancel!
- **Shader:** `Kalyeah_SmearArc_Unlit_URP` (`half` precision, scrolling `U` erosion noise, `256²` noise strip, tinted with Hero Ability Accent Color — `< 0.05 ms` GPU cost on mobile!).

---

## 5. Non-Robotic Retarget-First Animation Pipeline (Never Hand-Key in Raw Python!)

An LLM typing raw Euler keyframes in Python produces stiff robotic puppet motion. Follow Kalyeah's **4-Step Retarget-First Pipeline**:

1. **Source Motion Outside Raw Python:**
   - **Locomotion, Pivots & Traversal:** Mixamo / Unreal GASP / clean optical mocap clips.
   - **Acrobatic *Marvel Rivals* Combat (Slams, Air Dashes, Wall-Kicks, Flips, Ultimates):** **Cascadeur** (AI physics-assisted center-of-mass, ballistic trajectories, and secondary angular momentum → clean FBX!).
2. **Retarget Once Onto Kalyeah's 62-Bone Generic Master Skeleton (`kalyeah_anim_retarget.py`):**
   - Maps source rotations with exact T-pose → `35°` A-pose rest-pose delta and world-transform normalization, preserves vertical `Z` hip bob on `in_place` clips, enforces quaternion hemisphere sign continuity (`q.dot(prev_q) >= 0`), and automatically bakes all **6 child twist bones**:
     - `upper_arm_twist_L/R` (`-0.50` counter-twist child of `upper_arm_L/R`)
     - `lower_arm_twist_L/R` (`+0.50` wrist pronation child of `lower_arm_L/R`)
     - `upper_leg_twist_L/R` (`-0.50` hip counter-twist child of `upper_leg_L/R`)
3. **Use Blender 5.2 Python (`Action Channelbags`) ONLY for Combat Frame-Timing & Loop Hygiene:**
   - **Combat Startup Compression (60 FPS):** Trim sluggish film anticipation so light attacks hit active frames in **`3–5` frames (`50–83 ms`)**, heavy slams in **`8–12` frames (`133–200 ms`)**, with explicit **Cancel Windows** and **Hitstop Hold Frames (`3–6f` light, `7–11f` heavy)**!
   - **Loop Seam Hygiene:** Enforce exact `frame 0 == frame N` pose equality + matching cyclic tangent slopes (verified by `kalyeah_anim_qa.py`: zero `> 150°` gimbal jumps, zero velocity seam pops, zero non-unit scale keys!).
4. **Batch Export Armature-Only Clips (`SK_Hero@ClipName.fbx`):**
   - Run single-command manifest batching:
     ```powershell
     & "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" `
       -b hero_rig.blend --factory-startup --python-exit-code 1 `
       -P ".agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_anim_retarget.py" -- `
       --target-arm Armature --manifest examples/anim_manifest_example.json `
       --events-out export/anim_events.json
     ```
   - Export strictly armature-only (`object_types={'ARMATURE'}`, `bake_anim_simplify_factor=0.0`) so Unity's **`Optimal`** (or **`acl-unity`** at `> 10` heroes) runs one lossless-grade compression pass cleanly!

---

## 6. Expanded *Marvel Rivals* Acrobatic Hero Moveset (32-Clip Production Kit @ 60 FPS)

| Category | Canonical Clip Names (`SK_Hero@<Clip>.fbx`) | Root Mode | Key Technical & Gameplay Notes |
| :--- | :--- | :---: | :--- |
| **Core Locomotion (10)** | `Idle`, `Run_F`, `Run_B`, `Run_L`, `Run_R`, `Sprint_F`, `Crouch_Idle`, `Crouch_Walk_F`, `Start_F/B/L/R` *(4)*, `Stop_F/B/L/R` *(4)* | In-Place | Phase-sync footfalls (`L` plant `0%`, `R` plant `50%`); crisp `Start`/`Stop` plant transitions prevent sliding! |
| **Pivots & Turns (3)** | `Pivot_180`, `Turn_L_90`, `Turn_R_90` | In-Place / Hybrid | `Pivot_180` triggers on sudden velocity reversal; `Turn_L/R_90` driven by `KalyeahTurnInPlace.cs`. |
| **Vertical & Acrobatic Traversal (10)** | `Jump_Start`, `Fall_Loop`, `Land_Light`, `Land_Heavy`, `Wall_Climb_Loop`, `Wall_Jump_L`, `Wall_Jump_R`, `Mantle_Low`, `Mantle_High`, `Slide` | In-Place / RM+Warp | `Mantle_Low` (`1.2 m`) & `Mantle_High` (`2.2 m`) use Motion-Warping (`AE_Warp_Start/End`); `Land_Heavy` compresses knees cleanly (`125°` squat). |
| **Aerial / Flight Kit (3)** *(flying heroes)* | `Flight_Idle`, `Flight_Fwd`, `Flight_Boost` | In-Place | Keep rear silhouette streamlined; bank roll `±22°` cleanly without occluding right-shoulder aim lane. |
| **Upper-Body Aim, Fire & Equip (6)** | `Aim_Offset_9Pt` *(posture)*, `Primary_Fire`, `Reload`, `Melee_Quick` (`4f` startup), `Equip`, `Unequip` | Mask / Additive | Masked via `Mask_UpperBody_SpineUp`; world-space aiming driven by `MultiAimConstraint`; `Reload` fires `AE_IK_Offhand_Off/On`. |
| **Combat Abilities, CC & Showcase (8)** | `Ability_Dash` (RM+Warp), `Ability_Slam` (RM+Warp), `Ultimate_Cast`, `Hit_Flinch` *(Add)*, `Stun_CC`, `Knockback_Air`, `Death`, `Emote_01`, `MVP_Showcase` | Hybrid / RM / Ragdoll | Every combat clip attaches `KalyeahCombatStateGuard`; `Death` transitions to 10-capsule ragdoll (`2.0 s` freeze); `MVP_Showcase` runs at 30–60 FPS in Lobby. |

---

## 7. Canonical Animation Event JSON Sidecar Contract (`AE_*`)

`kalyeah_anim_retarget.py --events-out` exports a deterministic JSON sidecar paired with every clip batch, validated by `kalyeah_anim_qa.py`, and auto-injected onto Unity `AnimationClip`s inside `KalyeahAssetPostprocessor.OnPostprocessAnimation()`:

| Event Name | Optional Float / String Arg | Runtime Consumer | Interrupt-Safe Rule |
| :--- | :--- | :--- | :--- |
| **`AE_Footstep_L`** / **`AE_Footstep_R`** | `float volume` (`0.6–1.0`) | Audio Surface Registry (`Surf_Concrete/Puddle/Grass`) | Fire-and-forget |
| **`AE_Smear_On`** / **`AE_Smear_Off`** | `string smearId` (e.g., `"Slash_01"`) | `KalyeahAnimEventContract` (`2–4f` active arc) | **Auto-cleared on `OnStateExit`** |
| **`AE_HitWindow_Start`** / **`AE_HitWindow_End`** | `string hitboxId` | `KalyeahAnimEventContract` (melee hit window) | **Auto-cleared on `OnStateExit`** |
| **`AE_CancelWindow`** | `float priority` | Combat input buffer (allows dash/jump cancel) | **Auto-cleared on `OnStateExit`** |
| **`AE_Ult_Glow`** | `float intensity` (`0.0–4.0`) | `_AbilityGlowIntensity` / Unity 6 RSUV bit-pack | **Reset to `0.0` on `OnStateExit`** |
| **`AE_IK_Offhand_Off`** / **`AE_IK_Offhand_On`** | *(none)* | `KalyeahGenericFootAndHandIK` (reload/throw release) | **Restored ON on `OnStateExit`** |
| **`AE_Warp_Start`** / **`AE_Warp_End`** | `float windowSec` | `KalyeahRootMotionWarp` (dash/mantle target lock) | **Auto-cleared on `OnStateExit`** |

### 7.1 Example Animation Event Sidecar (`SK_Hero_Events.json`)

```json
{
  "schema_version": "4.0.0",
  "fps": 60,
  "clips": {
    "Run_F": [
      { "frame": 0,  "event": "AE_Footstep_L", "floatParam": 0.85 },
      { "frame": 18, "event": "AE_Footstep_R", "floatParam": 0.85 }
    ],
    "Melee_Quick": [
      { "frame": 3,  "event": "AE_IK_Offhand_Off" },
      { "frame": 4,  "event": "AE_HitWindow_Start", "stringParam": "Blade_Main" },
      { "frame": 4,  "event": "AE_Smear_On",        "stringParam": "Arc_Slash_R" },
      { "frame": 7,  "event": "AE_Smear_Off",       "stringParam": "Arc_Slash_R" },
      { "frame": 9,  "event": "AE_HitWindow_End",   "stringParam": "Blade_Main" },
      { "frame": 11, "event": "AE_CancelWindow",    "floatParam": 1.0 },
      { "frame": 18, "event": "AE_IK_Offhand_On" }
    ],
    "Ability_Dash": [
      { "frame": 2,  "event": "AE_Ult_Glow",   "floatParam": 2.4 },
      { "frame": 3,  "event": "AE_Warp_Start", "floatParam": 0.20 },
      { "frame": 15, "event": "AE_Warp_End" },
      { "frame": 18, "event": "AE_Ult_Glow",   "floatParam": 0.0 }
    ]
  }
}
```
