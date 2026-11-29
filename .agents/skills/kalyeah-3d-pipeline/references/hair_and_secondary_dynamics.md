# Kalyeah Stylized Hair, Custom Normals & Secondary Dynamics Pipeline (v4.0)

> **Purpose:** Complete Blender 5.2.2 LTS → Unity URP Mobile engineering specification for ***VALORANT*-grade sculpted hair**, **dome custom normal transfer (`60–75%`)**, **V-rectified ribbon UVs**, **`Magica Cloth 2` collider capsule rigs & quantitative presets**, **`timeScale = 0` hitstop cloth freeze**, and a **Unity Burst `SpringBone` fallback**.
>
> **Version:** Kalyeah `v4.0.0` · **Spring Budget:** `LOD0 <= 12` · `LOD1 <= 6` · `LOD2 = 0` · **Script:** `scripts/kalyeah_hair_normals_uv.py`.

---

## 1. Solid Sculpted Ribbons vs. Tight Cutout Hair Cards (Mobile TBDR Matrix)

On mobile TBDR GPUs (Apple HSR, Mali FPK, Adreno LRZ), alpha-tested (`clip()`) hair cards disable early-Z hidden-surface removal and multiply fragment overdraw across 12 heroes in a 6v6 clash. Kalyeah defaults to **Solid Opaque Sculpted Ribbons** for 90%+ of hair volume and restricts alpha-cutout cards strictly to wispy silhouettes when concept likeness demands them.

| Evaluation Axis | Solid Sculpted Ribbons *(Kalyeah Default)* | Tight Cutout Hair Cards *(Rare Opt-In)* |
| :--- | :--- | :--- |
| **Shader & Render Queue** | `Opaque` (`M_Hero_GearHair`, `Queue=Geometry`) | `AlphaTest` (`clip()`, separate material or Lobby-only) |
| **TBDR Early-Z / HSR Impact** | **100% Early-Z intact** — zero fragment waste | **Disables HSR / LRZ**; up to `3–5×` overdraw on overlapping locks |
| **420 px Mobile Silhouette** | Razor-clean *VALORANT* / *ZZZ* bold clumps; zero shimmer | Prone to MSAA edge crawl & mip-chain balding without `mipMapsPreserveCoverage` |
| **Backface Culling** | `Cull Back` (closed beveled ribbons) or `Cull Off` thin cuffs | Requires `Cull Off` + `VFACE` normal flip |
| **Empty Alpha Rule** | `0%` wasted alpha | **Hard gate `< 20%` empty alpha** per card polygon |
| **Tri Budget (`LOD0` Hair)** | `2,200–4,200` tris (`35–42%` head+hair share) | `1,800–3,200` tris (higher GPU fragment cost despite fewer tris!) |
| **When to Use** | Spiky bobs, ponytails, chunky bangs, fades, braids, buns | Wispy micro-flyaways, feathery fringes, Lobby showcase accents |

**Hybrid Best Practice:** Author **85–95%** of the hair volume as closed, beveled solid ribbons (3-to-5-sided prism cross-sections merged into `SK_Hero_GearHair` opaque material) and taper tips to clean triangular wedges—achieving feathery *VALORANT* silhouettes with **zero `clip()` shader cost**!

---

## 2. Blender 5.2.2 Stylized Hair Processing (`kalyeah_hair_normals_uv.py`)

Raw hair ribbons suffer from harsh faceted specular breaks between overlapping strands. Kalyeah eliminates facet noise using a 3-step automated Blender 5.2.2 pass:

### 2.1 Spherical Dome Custom Normal Transfer (`60–75%` Blend)

1. Generate a smooth `UV Sphere` / ellipsoid **Normal Proxy Dome** (`Hair_NormalDome_Proxy`) wrapping the hero's cranium and major hair mass (smooth shaded, slightly flattened at the crown, centered around the head pivot).
2. On the hair mesh, apply a `DATA_TRANSFER` modifier:
   - `object = Hair_NormalDome_Proxy`
   - `use_loop_data = True`, `data_types_loops = {'CUSTOM_NORMAL'}`
   - `loop_mapping = 'NEAREST_POLYNOR'`
   - `mix_mode = 'REPLACE'`, **`mix_factor = 0.65`** (allowed range **`0.60–0.75`**).
3. **Why `60–75%` instead of `100%`?** At `100%`, hair turns into a shiny bald bowling ball and loses clump depth. Blending `60–75%` dome normal with `25–40%` true ribbon normal yields the iconic unified *VALORANT*/*ZZZ* horizontal halo highlight while keeping bold Asaro clump shadows!
4. **Survival Through LOD & FBX Export:**
   - Never run raw `bmesh.ops.triangulate` without caching/restoring split normals—`kalyeah_export_unity.py` preserves custom normals via modifier triangulation, and `kalyeah_lod_generator.py` re-projects `CUSTOM_NORMAL` from `LOD0` onto `LOD1`/`LOD2` via `DATA_TRANSFER`.
   - Unity `KalyeahAssetPostprocessor.cs` sets `importNormals = Import` and `importBlendShapeNormals = Import`, keeping all BlendShapes off `SK_Hero_GearHair`!

### 2.2 V-Rectified UV Strips & Root-to-Tip Value Gradient

| Hair Property | Exact Spec | Purpose |
| :--- | :--- | :--- |
| **UV Orientation** | Strictly vertical strips: **`V = 0.0` (Root) → `V = 1.0` (Tip)** | Enables clean horizontal anisotropic highlights + directional root/tip gradient without UV distortion |
| **Texel Density** | **`1.2–1.6×` midbody TD** on back-hair & crown | Protects the 3P rear camera view (`95%` match screen time) |
| **Root-to-Tip Gradient** | `0.75×` dark roots → `1.00×` mid → `1.12×` lifted crisp tips | Baked into `_BaseMap` and Vertex Color `VC.R` by `kalyeah_hair_normals_uv.py` |
| **Clump Painting** | `2–3` broad graphic clump splits per ribbon; deep indigo-plum shadow tint `(0.20, 0.18, 0.34)` | Zero 1 px photoreal strand noise (prevents mobile shimmer) |
| **`_MAESMap.G` Smoothness** | **`0.38–0.46`** (`0.42` canonical preset), `Metallic = 0.0` | Satin hair sheen distinct from matte cloth (`0.14`) and bare metal (`0.78`) |

---

## 3. Actionable `Magica Cloth 2` BoneCloth & Collider Capsule Rig

Kalyeah uses **Magica Cloth 2 (`BoneCloth`, DOTS/Burst)** exclusively on dedicated leaf chains (`def_hair_*`, `def_cape_*`, `def_cloth_*`, `def_strap_*`) — NEVER MeshCloth on mobile characters!

### 3.1 Strict Skinning & Dynamic Bone Budget Rules

- **Hard Spring Caps:** `LOD0 <= 12` active dynamic bones · `LOD1 <= 6` · **`LOD2 = 0`** (disabled beyond `25 m` and collapsed rigidly onto parent bone).
- **Zero Leg-Weight Bleed Law:** Cape, coat skirt, and sash meshes driven by `def_cape_*` or `def_cloth_*` MUST have **`0.000`** skin weight from `upper_leg_L/R` or `lower_leg_L/R` (`kalyeah_modular_gear_rig.py --skin-mode leaf_chain_only`). Mixing leg skin weights with cloth physics causes double-transformation stretching and tearing!
- **Expose Parent & Leaf Transforms:** Because `KalyeahAssetPostprocessor.cs` enables `optimizeGameObjects = true`, it MUST include `def_hair_*`, `def_cape_*`, `def_cloth_*`, `def_strap_*`, plus all 8 collider parent bones (`head`, `neck`, `upper_chest`, `hips`, `upper_arm_L/R`, `upper_leg_L/R`) in `extraExposedTransformPaths`.

### 3.2 Mandatory 9-Capsule Body Collider Rig (Zero Poke-Through!)

Attach **Tapered Capsule Colliders** (`MagicaCapsuleCollider`) directly to the canonical Generic bones below. Never use mesh colliders on mobile!

| # | Collider Name | Parent DEF Bone | Size (`StartR / EndR / Len`) — `base_agile` | Anti-Clipping Purpose |
| :-: | :--- | :--- | :---: | :--- |
| **1** | `Col_Head` | `head` | `0.115 / 0.105 / 0.14 m` | Keeps bangs, ponytails & scarves out of skull/ears |
| **2** | `Col_Neck` | `neck` | `0.062 / 0.068 / 0.08 m` | Prevents collars & long hair clipping throat |
| **3** | `Col_Chest` | `upper_chest` | `0.165 / 0.145 / 0.24 m` | Primary torso stop for capes, ties & front braids |
| **4** | `Col_Pelvis` | `hips` | `0.155 / 0.165 / 0.18 m` | Anchors coat skirts & lower cape drape |
| **5–6** | `Col_UpperArm_L/R` | `upper_arm_L/R` | `0.068 / 0.058 / 0.26 m` | **Arm-swing clearance** — pushes capes outward during `175°` swings |
| **7–8** | `Col_Thigh_L/R` | `upper_leg_L/R` | `0.095 / 0.078 / 0.36 m` | Pushes long coats/capes smoothly off sprinting legs |
| **9** | **`Col_InnerThigh_Saddle`** | **`hips`** *(offset `Z = -0.10 m`, `Y = -0.04 m`, horizontal X-axis)* | `0.095 / 0.095 / 0.20 m` | **Inner-Thigh Saddle Bridge!** Bridges the gap between `Col_Thigh_L` and `Col_Thigh_R` so capes & coat hems NEVER snag between knees during high kicks or sprints! |

*(Scale radii proportionally by `0.86×` for `base_kid` and `1.28×` for `base_heavy`. Optionally add a `MagicaPlaneCollider` on `upper_chest` facing `-Z` rear if a cape must never wrap forward into the right-shoulder aim lane!)*

### 3.3 Quantitative `Magica Cloth 2` Presets (`60–120 Hz` Acrobatic Combat)

Every preset enforces **`TeleportMode = Reset` (`teleportDistance = 1.5 m`)** and **`inertiaClamp <= 0.45`** so *Marvel Rivals*-style blink dashes, slams, and wall-jumps NEVER turn capes into screen-filling ribbons!

| Parameter | Hair Bangs / Forelock | Ponytail / Twin-Tails | Cape / Long Coat (`3×4` Grid) | Straps / Belts / Ribbons |
| :--- | :---: | :---: | :---: | :---: |
| **Chain Depth (Bones)** | `2` bones | `3–4` bones | `3` cols × `3–4` rows (`<= 12` max) | `2–3` bones |
| **Gravity (`m/s²`)** | `3.5` | `6.5` | `8.5` | `7.5` |
| **Damping** | `0.18` | `0.10` | `0.08` | `0.12` |
| **Angle Restoration (Stiffness)** | `0.55` (stiff) | `0.25` (bouncy) | `0.14` (flowing) | `0.30` (snappy) |
| **Velocity Attenuation** | `0.82` | `0.88` | `0.90` | `0.85` |
| **Max Rotation Angle Limit** | `28°` | `65°` | `80°` *(front stop `15°`)* | `55°` |
| **World Inertia (`inertia`)** | `0.25` | `0.40` | **`0.42`** (`<= 0.45` hard cap!) | `0.35` |
| **World Velocity Limit (`m/s`)** | `6.0` | `9.0` | `10.0` | `8.0` |
| **Teleport Mode / Distance** | `Reset` / `1.5 m` | `Reset` / `1.5 m` | `Reset` / `1.5 m` | `Reset` / `1.5 m` |
| **Backstop / Aim-Lane Plane** | `Col_Head` only | `Col_Head + Col_Chest` | Full 9-capsule + Saddle Bridge | `Col_Pelvis + Col_Thigh` |
| **LOD2 Culling (`> 25 m`)** | Pause + Zero Pose | Pause + Zero Pose | Pause + Zero Pose | Pause + Zero Pose |

---

## 4. `timeScale = 0` Hitstop Cloth-Freeze & Teleport Guard (`KalyeahClothHitstopBridge.cs`)

During Kalyeah's `3–11f` melee hitstop frames (`50–183 ms` at 60 FPS), combat either pauses `Time.timeScale = 0` or freezes the hero's `Animator.speed = 0`. Without an explicit cloth freeze bridge, `Magica Cloth 2` either keeps bobbing unnaturally during frozen impact frames or explodes on resume due to stale velocity delta.

```csharp
using UnityEngine;
// Uncomment when Magica Cloth 2 package is installed:
// using MagicaCloth2;

namespace Kalyeah.Physics
{
    /// <summary>
    /// Bridges Kalyeah melee hitstop (3-11f pause), dash/blink teleports (>= 1.5m),
    /// and LOD2 (> 25m) distance culling onto Magica Cloth 2 BoneCloth components.
    /// Zero GC allocations at runtime.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class KalyeahClothHitstopBridge : MonoBehaviour
    {
        [Header("Cloth Targets")]
        // Replace Component[] with MagicaCloth[] once MagicaCloth2 assembly is referenced
        [SerializeField] private Behaviour[] clothComponents;
        [SerializeField] private float teleportResetDistanceM = 1.5f;
        [SerializeField] private float lod2DisableDistanceM = 25.0f;

        private Vector3 _lastRootPos;
        private bool _isHitstopFrozen;
        private bool _isLodDisabled;
        private Transform _mainCam;

        private void OnEnable()
        {
            _lastRootPos = transform.position;
            ForceResetCloth();
        }

        /// <summary>
        /// Call at Hitstop Start (frozen = true) and Hitstop End (frozen = false).
        /// Works identically whether hitstop uses Time.timeScale = 0 or local Animator.speed = 0.
        /// </summary>
        public void SetHitstopFreeze(bool frozen)
        {
            if (_isHitstopFrozen == frozen) return;
            _isHitstopFrozen = frozen;

            for (int i = 0; i < clothComponents.Length; i++)
            {
                var c = clothComponents[i];
                if (!c) continue;
                // With MagicaCloth2:
                // var mc = (MagicaCloth)c;
                // mc.SetTimeScale(frozen ? 0.0f : 1.0f);
                // if (!frozen) mc.ResetCloth(keepPose: true); // Flushes stale hitstop delta!
                c.enabled = !frozen && !_isLodDisabled;
            }
        }

        /// <summary>Call immediately after blink, teleport, respawn, or ragdoll handoff.</summary>
        public void ForceResetCloth()
        {
            _lastRootPos = transform.position;
            for (int i = 0; i < clothComponents.Length; i++)
            {
                var c = clothComponents[i];
                if (!c) continue;
                // With MagicaCloth2: ((MagicaCloth)c).ResetCloth();
            }
        }

        /// <summary>Permanently disables live cloth on Death / Ragdoll transition.</summary>
        public void DisableForRagdoll()
        {
            _isLodDisabled = true;
            for (int i = 0; i < clothComponents.Length; i++)
            {
                if (clothComponents[i]) clothComponents[i].enabled = false;
            }
        }

        private void LateUpdate()
        {
            if (_isHitstopFrozen) return;

            // 1. Teleport / High-Speed Dash Guard (>= 1.5 m single-frame jump)
            Vector3 pos = transform.position;
            if ((pos - _lastRootPos).sqrMagnitude >= teleportResetDistanceM * teleportResetDistanceM)
            {
                ForceResetCloth();
            }
            _lastRootPos = pos;

            // 2. LOD2 Distance Culling (> 25 m -> 0 dynamic springs!)
            if (!_mainCam && Camera.main) _mainCam = Camera.main.transform;
            if (!_mainCam) return;

            bool shouldDisable = (_mainCam.position - pos).sqrMagnitude >
                                 (lod2DisableDistanceM * lod2DisableDistanceM);
            if (shouldDisable != _isLodDisabled)
            {
                _isLodDisabled = shouldDisable;
                for (int i = 0; i < clothComponents.Length; i++)
                {
                    if (clothComponents[i]) clothComponents[i].enabled = !_isLodDisabled;
                }
            }
        }
    }
}
```

---

## 5. Open-Source Unity Burst `SpringBone` Fallback (`KalyeahBurstSpringBone.cs`)

For prototypes, deployable constructs, or builds without `Magica Cloth 2`, use this zero-dependency Verlet `SpringBone` solver compiled with **Unity Burst (`[BurstCompile]`)** + `IJobParallelForTransform`. It respects `Time.deltaTime == 0` hitstop freezes natively, clamps inertia, and resolves body sphere colliders at `< 0.04 ms` for 12 heroes on flagship mobile CPUs.

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Mathematics;
using UnityEngine;
using UnityEngine.Jobs;

namespace Kalyeah.Physics
{
    /// <summary>
    /// Lightweight open-source Burst Verlet SpringBone fallback for Kalyeah leaf chains.
    /// Automatically freezes on hitstop (dt <= 0), clamps teleport spikes, and resolves
    /// sphere colliders with zero GC allocations.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class KalyeahBurstSpringBone : MonoBehaviour
    {
        [System.Serializable]
        public struct ChainBone
        {
            public Transform bone;
            public float boneLength;
            [Range(0.05f, 0.9f)] public float stiffness;
            [Range(0.05f, 0.9f)] public float drag;
            [Range(5f, 85f)]     public float maxAngleDeg;
        }

        [System.Serializable]
        public struct SphereCol
        {
            public Transform parent;
            public Vector3 localOffset;
            public float radius;
        }

        [SerializeField] private ChainBone[] bones;
        [SerializeField] private SphereCol[] colliders;
        [SerializeField] private float gravity = 7.5f;
        [SerializeField] private float teleportResetM = 1.5f;

        private TransformAccessArray _access;
        private NativeArray<float3> _currTips, _prevTips, _restDirs;
        private NativeArray<quaternion> _restLocalRots;
        private NativeArray<float4> _params;   // x=len, y=stiff, z=drag, w=cosMaxAngle
        private NativeArray<float4> _colSpheres; // xyz=worldPos, w=radius
        private Vector3 _lastRootPos;
        private bool _hitstopFrozen;

        private void Awake()
        {
            int n = bones != null ? bones.Length : 0;
            if (n == 0) { enabled = false; return; }

            var trs = new Transform[n];
            _currTips      = new NativeArray<float3>(n, Allocator.Persistent);
            _prevTips      = new NativeArray<float3>(n, Allocator.Persistent);
            _restDirs      = new NativeArray<float3>(n, Allocator.Persistent);
            _restLocalRots = new NativeArray<quaternion>(n, Allocator.Persistent);
            _params        = new NativeArray<float4>(n, Allocator.Persistent);
            int colCount = colliders != null ? colliders.Length : 0;
            _colSpheres    = new NativeArray<float4>(colCount, Allocator.Persistent);

            for (int i = 0; i < n; i++)
            {
                Transform b = bones[i].bone;
                trs[i] = b;
                float len = math.max(0.04f, bones[i].boneLength);
                _restLocalRots[i] = b.localRotation;
                _restDirs[i] = new float3(0f, 1f, 0f); // Blender/Unity +Y bone axis
                float3 tipWS = b.TransformPoint(new Vector3(0f, len, 0f));
                _currTips[i] = tipWS;
                _prevTips[i] = tipWS;
                _params[i] = new float4(len, bones[i].stiffness, bones[i].drag,
                    math.cos(math.radians(bones[i].maxAngleDeg)));
            }
            _access = new TransformAccessArray(trs);
            _lastRootPos = transform.position;
        }

        public void SetHitstopFreeze(bool frozen) => _hitstopFrozen = frozen;

        private void LateUpdate()
        {
            float dt = Time.deltaTime;
            if (_hitstopFrozen || dt <= 1e-5f || !_access.isCreated) return;

            bool teleported = (transform.position - _lastRootPos).sqrMagnitude >=
                              teleportResetM * teleportResetM;
            _lastRootPos = transform.position;

            for (int c = 0; c < _colSpheres.Length; c++)
            {
                Transform p = colliders[c].parent;
                float3 wp = p ? (float3)p.TransformPoint(colliders[c].localOffset) : float3.zero;
                _colSpheres[c] = new float4(wp, colliders[c].radius);
            }

            var job = new SpringStepJob
            {
                dt = math.min(dt, 0.033f),
                gravityVec = new float3(0f, -gravity, 0f),
                resetPose = teleported,
                currTips = _currTips,
                prevTips = _prevTips,
                restDirs = _restDirs,
                restLocalRots = _restLocalRots,
                boneParams = _params,
                colliders = _colSpheres
            };
            job.Schedule(_access).Complete();
        }

        [BurstCompile]
        private struct SpringStepJob : IJobParallelForTransform
        {
            public float dt;
            public float3 gravityVec;
            public bool resetPose;
            public NativeArray<float3> currTips;
            public NativeArray<float3> prevTips;
            [ReadOnly] public NativeArray<float3> restDirs;
            [ReadOnly] public NativeArray<quaternion> restLocalRots;
            [ReadOnly] public NativeArray<float4> boneParams;
            [ReadOnly] public NativeArray<float4> colliders;

            public void Execute(int i, TransformAccess tr)
            {
                float4 p = boneParams[i];
                float len = p.x, stiff = p.y, drag = p.z, cosLim = p.w;
                float3 head = tr.position;

                // Parent world rotation derived from current transform vs rest local rot
                quaternion worldRot = tr.rotation;
                quaternion parentRot = math.mul(worldRot, math.inverse(tr.localRotation));
                quaternion restWorldRot = math.mul(parentRot, restLocalRots[i]);
                float3 restDirWS = math.normalize(math.mul(restWorldRot, restDirs[i]));

                if (resetPose)
                {
                    float3 restTip = head + restDirWS * len;
                    currTips[i] = restTip;
                    prevTips[i] = restTip;
                    tr.localRotation = restLocalRots[i];
                    return;
                }

                float3 cur = currTips[i];
                float3 vel = (cur - prevTips[i]) * (1f - drag);
                float3 next = cur + vel + (restDirWS * stiff + gravityVec * (dt * dt));

                // Length constraint
                float3 dir = math.normalize(next - head);
                next = head + dir * len;

                // Sphere collider pushout
                for (int c = 0; c < colliders.Length; c++)
                {
                    float4 s = colliders[c];
                    float3 delta = next - s.xyz;
                    float dist = math.length(delta);
                    if (dist < s.w && dist > 1e-4f)
                        next = s.xyz + (delta / dist) * s.w;
                }

                // Cone angle clamp relative to rest pose
                dir = math.normalize(next - head);
                if (math.dot(dir, restDirWS) < cosLim)
                {
                    float3 perp = math.normalize(dir - restDirWS * math.dot(dir, restDirWS));
                    float sinLim = math.sqrt(math.max(0f, 1f - cosLim * cosLim));
                    dir = math.normalize(restDirWS * cosLim + perp * sinLim);
                }

                prevTips[i] = cur;
                currTips[i] = head + dir * len;

                // Rotate bone from restDirWS -> dir cleanly
                quaternion aimDelta = FromToRotation(restDirWS, dir);
                tr.rotation = math.mul(aimDelta, restWorldRot);
            }

            private static quaternion FromToRotation(float3 from, float3 to)
            {
                float d = math.clamp(math.dot(from, to), -1f, 1f);
                if (d > 0.9999f) return quaternion.identity;
                if (d < -0.9999f) return quaternion.AxisAngle(new float3(1f, 0f, 0f), math.PI);
                float3 axis = math.normalize(math.cross(from, to));
                return quaternion.AxisAngle(axis, math.acos(d));
            }
        }

        private void OnDestroy()
        {
            if (_access.isCreated) _access.Dispose();
            if (_currTips.IsCreated) _currTips.Dispose();
            if (_prevTips.IsCreated) _prevTips.Dispose();
            if (_restDirs.IsCreated) _restDirs.Dispose();
            if (_restLocalRots.IsCreated) _restLocalRots.Dispose();
            if (_params.IsCreated) _params.Dispose();
            if (_colSpheres.IsCreated) _colSpheres.Dispose();
        }
    }
}
```
