# Kalyeah Non-Humanoid Constructs Pipeline: Drones, Turrets, Mechs, Pets & Deployables (v4.0)

> **Purpose:** End-to-end Blender 5.2.2 LTS → Unity URP Mobile engineering pipeline for **non-humanoid gameplay entities**—covering the 3 construct budget tiers, single-axis mechanical turret/drone rigs, quadruped companion pet rigs & locomotion, deployable barrier/trap rules, team-ID combat shader compliance, and `--mode construct` QA gates.
>
> **Version:** Kalyeah `v4.0.0` · **Grill Reference:** Bank D (`grill_interview_protocol.md`) · **QA Gate:** `scripts/kalyeah_qa_gate.py --mode construct`.

---

## 1. The Three Construct Budget Tiers (6v6 Mobile Ceilings)

Constructs spawn dynamically mid-match on top of 12 active heroes. Every construct MUST respect strict triangle, draw-call, bone, and texture budgets so a 6v6 summon-heavy teamfight never breaks the `250k–550k` visible triangle or `120–300` draw-call mobile frame ceiling.

| Spec Dimension | Tier C1: Micro Deployables *(Walls, Traps, Nests, Pylons)* | Tier C2: Autonomous Units *(Turrets, Drones, Pets)* | Tier C3: Heroic Mechs *(Exosuits, Rideable Constructs)* |
| :--- | :---: | :---: | :---: |
| **LOD0 Triangle Budget** | **`1,500–4,000`** | **`4,000–10,000`** | **`18,000–26,000`** |
| **LOD1 Triangle Budget** | `800–2,000` | `2,000–5,000` | `10,000–14,000` |
| **LOD2 Triangle Budget** | `300–900` | `900–2,200` | `5,000–7,000` |
| **Opaque Materials / SMRs** | **`1`** (`512²` or hero `GearHair` atlas) | **`1`** (`1024²` `ASTC 5×5` / `4×4` N) | **`<= 2`** (`2048²` Chassis + `1024–2048²` Gear) |
| **Deform / Mech Bones (LOD0)** | `1–6` (`0` if static wall) | Turret/Drone: `4–16` (`<= 24`)<br>Quadruped Pet: `24–36` | **`40–60`** (`<= 75` w/ springs, `Generic`) |
| **Max Skin Weights / Vert** | `1` (rigid) or `<= 2` | Mechanical: **`1`** strict<br>Organic Pet: `<= 4` (`<= 2` LOD2) | Mech panels: **`1`** strict<br>Flexible cables/joints: `<= 4` (`<= 2` LOD2) |
| **Dynamic Springs (LOD0 / LOD2)** | `0 / 0` | `<= 4 / 0` *(pet ears/tail only)* | `<= 6 / 0` *(antennas/cables)* |
| **Collision & NavMesh** | `UBX_`/`UCX_` + `NavMeshObstacle(Carve)` | `CapsuleCollider` / `UCX_` + Hurtbox | `CharacterController` + 11 Hurtboxes |
| **Max Simultaneous Live Cap** | `<= 4` per hero (pooled!) | `<= 2` per hero (pooled!) | `1` per hero (replaces pilot mesh!) |

---

## 2. Single-Axis Mechanical Rig Contract (Turrets, Drones & Auto-Cannons)

Never aim mechanical turrets or combat drones using multi-axis Euler rotations on a single bone—combined Yaw+Pitch on one joint causes gimbal roll and clips barrels through gimbal housings! Kalyeah enforces a **strict single-axis hierarchical rig** where every mechanical bone rotates or translates along **one single local axis**:

### 2.1 Canonical Mechanical Turret / Drone Hierarchy

```text
root                             # (0,0,0) Ground/mount pivot (no aim rotation!)
└── base                         # Static chassis / tripod (opt leg_01..03 fold)
    └── yaw                      # Pure vertical swivel ONLY (+Z Bl / +Y Unity)
        ├── [socket_crit_core]   # Optional rear weakspot crit hurtbox (2.0x)
        └── pitch                # Pure elevation hinge ONLY (+X, -25..+65 deg)
            ├── recoil           # Pure axial kickback (-Y Bl / +Z Unity)
            │   └── socket_muzzle  # (Alias: socket_weapon_muzzle) Projectile
            ├── [socket_muzzle_R]  # Optional dual-barrel secondary muzzle
            ├── [socket_shell_eject] # Optional brass/cell port (+X right)
            └── [socket_laser_eye]   # Optional targeting beam origin
```

*(For flying reconnaissance or combat **Drones**, parent `rotor_01..04` or `thruster_L/R` under `base` with pure single-axis continuous spin, and position `root` at the drone's geometric hover center with `socket_core_vfx` at the belly thruster!)*

### 2.2 Five Mechanical Authoring Laws

1. **Strict `1.000` Single-Bone Weighting (Anti-Rubber Steel):** Every armored turret plate, gun barrel, servo arm, drone shell, and piston MUST be weighted **`1.000`** to a single mechanical bone (`0` soft blended skinning across hard surfaces). Flexible rubber power hoses connecting `base → yaw` may use `<= 2` smooth weights.
2. **1-Segment Bevel + Face-Weighted Normals (`kalyeah_hardsurface_weapon_prep.py`):** Author all mechanical constructs using clean *VALORANT* chamfer planes (`4–6 px` edge highlights) with `Weighted Normal (FWN)` rather than subdividing heavy high-poly curves.
3. **Exploded Cycles Baking:** Explode `base`, `yaw`, `pitch`, and `recoil` cleanly (`+0.30 m` offsets) during AO/Normal baking so spinning the turret `180°` NEVER reveals dark baked AO shadows stuck to the chassis!
4. **Watertight Undersides & Fold-Out Deploy:** Every turret and drone needs clean underside geometry (visible when players look up at aerial drones or jump over turrets!) and a crisp **`0.25–0.40 s` fold-out deploy animation** authored via bone rotations (NEVER non-uniform root scale squash on colliders!).
5. **Preserve Generic Mechanical Rigs on Unity Import:** Export constructs under `Assets/Art/Constructs/<Name>/` (or `/Props/`) so `KalyeahAssetPostprocessor.cs` detects bones, sets `animationType = Generic`, and exposes `yaw`, `pitch`, `recoil`, `socket_muzzle`, and `socket_crit_core`!

### 2.3 Drop-In Single-Axis Turret Aim & Recoil Driver (`KalyeahMechanicalTurretAim.cs`)

```csharp
using UnityEngine;

namespace Kalyeah.Constructs
{
    /// <summary>
    /// Zero-gimbal single-axis mechanical aim & axial recoil solver for Kalyeah turrets/drones.
    /// Separates Yaw (+Y), Pitch (+X), and Recoil (-Z) strictly across dedicated rig bones.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class KalyeahMechanicalTurretAim : MonoBehaviour
    {
        [Header("Canonical Single-Axis Bones")]
        [SerializeField] private Transform baseBone;
        [SerializeField] private Transform yawBone;
        [SerializeField] private Transform pitchBone;
        [SerializeField] private Transform recoilBone;

        [Header("Mechanical Limits")]
        [SerializeField] private float yawSpeedDegPerSec = 240f;
        [SerializeField] private float pitchSpeedDegPerSec = 180f;
        [SerializeField] private float minPitchDeg = -25f;
        [SerializeField] private float maxPitchDeg = 65f;

        [Header("Axial Recoil Spring")]
        [SerializeField] private float recoilKickDistanceM = 0.09f;
        [SerializeField] private float recoilReturnSpeed = 16f;

        private float _curYaw, _curPitch, _recoilOffset;
        private Vector3 _recoilRestLocalPos;

        private void Awake()
        {
            if (recoilBone) _recoilRestLocalPos = recoilBone.localPosition;
        }

        public void TriggerFireRecoil() => _recoilOffset = recoilKickDistanceM;

        public void AimAtWorldPoint(Vector3 targetWorldPos, float dt)
        {
            if (!baseBone || !yawBone || !pitchBone) return;

            // 1. Solve pure Yaw in baseBone local horizontal plane
            Vector3 localDir = baseBone.InverseTransformPoint(targetWorldPos) - yawBone.localPosition;
            float wantYaw = Mathf.Atan2(localDir.x, localDir.z) * Mathf.Rad2Deg;
            _curYaw = Mathf.MoveTowardsAngle(_curYaw, wantYaw, yawSpeedDegPerSec * dt);
            yawBone.localRotation = Quaternion.Euler(0f, _curYaw, 0f);

            // 2. Solve pure Pitch in yawBone local sagittal plane
            Vector3 yawDir = yawBone.InverseTransformPoint(targetWorldPos) - pitchBone.localPosition;
            float horiz = Mathf.Max(0.001f, new Vector2(yawDir.x, yawDir.z).magnitude);
            float wantPitch = -Mathf.Atan2(yawDir.y, horiz) * Mathf.Rad2Deg;
            wantPitch = Mathf.Clamp(wantPitch, minPitchDeg, maxPitchDeg);
            _curPitch = Mathf.MoveTowards(_curPitch, wantPitch, pitchSpeedDegPerSec * dt);
            pitchBone.localRotation = Quaternion.Euler(_curPitch, 0f, 0f);

            // 3. Damp axial recoil back to rest position
            if (recoilBone && _recoilOffset > 1e-4f)
            {
                _recoilOffset = Mathf.MoveTowards(_recoilOffset, 0f, recoilReturnSpeed * dt);
                recoilBone.localPosition = _recoilRestLocalPos - new Vector3(0f, 0f, _recoilOffset);
            }
        }
    }
}
```

---

## 3. Quadruped Companion / Pet Rig & Locomotion Rules

Summoned combat hounds, robotic panthers, and creature companions use a standardized **32-bone Generic Quadruped Skeleton** (`<= 36` max with ears/tail springs) built in Blender facing `-Y`, grounded at `Z = 0.000 m`.

### 3.1 Canonical 32-Bone Quadruped Hierarchy

```text
root                                  # (0,0,0) Ground motion root
└── hips                              # Rear pelvis COG
    ├── spine_01 -> spine_02 -> chest # Flexible gallop flexion spine
    │   ├── neck -> head -> jaw       # Bite / bark / target look-at
    │   │   └── [def_ear_L / def_ear_R]      # Optional Burst/Magica springs (+2)
    │   ├── scapula_FL -> upper_leg_FL -> lower_leg_FL -> paw_FL  # Front Left (4)
    │   └── scapula_FR -> upper_leg_FR -> lower_leg_FR -> paw_FR  # Front Right (4)
    ├── tail_01 -> tail_02 -> tail_03 # Optional Magica/Burst spring chain (3)
    ├── thigh_BL -> shin_BL -> hock_BL -> paw_BL                  # Back Left digitigrade (4)
    └── thigh_BR -> shin_BR -> hock_BR -> paw_BR                  # Back Right digitigrade (4)
```

*(Total: `30` core deform bones + `<= 4` optional dynamic ear/tail bones = `34 <= 36` LOD0; collapse ears/tail & `paw_*` at LOD2 to `<= 22` deform bones with `<= 2` weights/vert!)*

### 3.2 Quadruped Mobile Locomotion & Terrain Rules

1. **Skip Expensive 4-Leg Runtime IK on Mobile:** Running 4 separate `TwoBoneIKConstraint` chains per summoned pet burns excessive mobile CPU in 6v6. Instead, cast **2 downward rays** (front-chest point + rear-pelvis point) and smoothly pitch/roll the pet's visual root (`SmoothDamp`, `0.08 s`, clamped `±30°`) to match arena ramps and stair `UCX_` wedges!
2. **Minimum Viable Quadruped Animation Kit (10 Clips @ 60 FPS, Generic In-Place + Warp):**
   - `Idle`, `Trot_F`, `Gallop_F`, `Turn_L_90`, `Turn_R_90`, `Jump_Leap`, `Pounce_Attack` *(RM + Motion-Warp + `KalyeahCombatStateGuard`)*, `Bark_Ability`, `Hit_Flinch`, `Death` *(baked clip or 6-capsule ragdoll frozen in `1.5 s`)*.
3. **Digitigrade Hock Alignment:** Always model rear legs with the true three-segment `thigh → shin → hock (metatarsal) → paw` Z-zig-zag profile so gallops push off convincingly instead of looking like bent human knees!

---

## 4. Deployable Barriers, Walls, Traps & Team-Readability Rules

Deployable hero walls (e.g., *VALORANT* Sage Barrier / *Marvel Rivals* Groot Walls), healing beacons, and spider-nests have three special Unity runtime contracts:

1. **Dynamic `NavMeshObstacle` Carving:** Attach `NavMeshObstacle` with **`carving = true`**, `carveOnlyStationary = true`, and `moveThreshold = 0.25 m` to every blocking barrier/wall so AI bots and summoned pets immediately route around player-built cover! Never mark deployables `Occluder Static` (breaks Umbra culling!).
2. **Team-ID, CVD Accessibility & HP Crack Feedback:**
   - Every construct MUST render with **`Kalyeah_StylizedHero_URP`** (opaque constructs) or **`Kalyeah_VFX_Uber_URP`** (energy barriers), carrying **Team Blue / Enemy Red (or CVD-mapped) Fresnel rims** so players distinguish friendly vs. enemy turrets/traps in `< 50 ms`!
   - Drive destructible damage cracks / low-HP warning pulses through **`_MAESMap.A` Emissive** (zero extra material!) and swap to `Kalyeah_Hero_Dissolve_URP` (or pre-fractured `_Breakable` pooled debris chunks) ONLY on destruction/expiry!
3. **Object Pooling (Zero Mid-Fight `Instantiate` Stutter):** Pre-allocate each hero's construct pool (`<= 4` micro deployables, `<= 2` turrets/pets) at match load inside `Hero_<ID>_Gameplay` Addressables group; reset transform, animator, and material state cleanly on recycle.

---

## 5. Automated `--mode construct` QA Gates (`kalyeah_qa_gate.py`)

Every construct MUST pass **Phase 0 Grill Bank D** (`grill_interview_protocol.md`) and green-light `scripts/kalyeah_qa_gate.py --mode construct` before Unity export:

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" `
  -b construct.blend --factory-startup --python-exit-code 1 `
  -P ".agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_qa_gate.py" -- `
  --mode construct --construct-tier turret_or_pet --out-json qa_construct.json
```

| QA Gate Check | Tier C1 (`micro`) | Tier C2 (`turret` / `pet`) | Tier C3 (`mech`) | Fail Action |
| :--- | :---: | :---: | :---: | :--- |
| **LOD0 Tri Ceiling** | `<= 4,000` | `<= 10,000` | `<= 26,000` | Decimate / strip hidden interiors |
| **Material / SMR Cap** | `<= 1` | `<= 1` | `<= 2` | Pack atlas into 1–2 materials |
| **Deform Bone Ceiling** | `<= 6` | `<= 24` (mech) / `<= 36` (pet) | `<= 60` (`<= 75` max) | Remove helper/leaf bloat |
| **Max Skin Weights (LOD0/LOD2)** | `1` (rigid) | `1` (mech) / `4→2` (pet) | `4→2` (`1` rigid panels) | Re-run `kalyeah_modular_gear_rig.py` |
| **Mandatory Root & Sockets** | `root` at `Z=0` | `root` + `socket_muzzle` (turret) or `socket_head` (pet) | `root` + hero combat sockets | Add missing sockets/ground pivot |
| **N-Gons / Non-Manifold / Scale** | `0` / `0` / `(1,1,1)` | `0` / `0` / `(1,1,1)` | `0` / `0` / `(1,1,1)` | Clean geometry & `Ctrl+A` apply |
| **Hard-Edge ↔ UV-Seam Sync** | `100%` | `100%` | `100%` | Run `kalyeah_uv_td_pack.py` |
| **UV Coverage / Padding** | `>= 72%` / `>= 8 px` @ 1K | `>= 72%` / `>= 8 px` @ 1K | `>= 72%` / `>= 16 px` @ 2K | Repack UVs with exact gutters |
| **Collision Hull** | `UBX_` or `UCX_` convex | `UCX_` convex + Hurtbox | `CC` + Hurtbox capsules | Generate convex hull (never raw mesh!) |
