# Unity Scene: Occlusion, Physics Layers, NavMesh, Batching, LODGroups & URO

Part of the Unity URP reference set; index: [`unity_urp_integration.md`](./unity_urp_integration.md). Values: [`resources/kalyeah_spec.json`](../resources/kalyeah_spec.json).

## 4. Umbra Occlusion Culling, Physics Layer Matrix & NavMesh Carving

### 4.1 Umbra Occlusion Culling Contract
Mobile arenas rely on Unity's **Umbra** software occlusion baking to drop Ring-1 draw calls by 35–55% across flanking lanes:

| Asset Category | `Occluder Static` | `Occludee Static` | Rule & Reason |
| :--- | :---: | :---: | :--- |
| **Ring-1 Solid Walls, Floors, Buildings** | **ON** | **ON** | Primary watertight visibility blockers (`>= 0.25 m` thick). |
| **Ring-1 Door/Arch Frames & Pillars** | **OFF** | **ON** | Thin sightlines cause popping if marked Occluder. |
| **Breakable / Destructible Cover** | **OFF (STRICT)** | **OFF** | Marking a breakable wall Occluder makes enemies vanish behind the hole after destruction! |
| **Foliage, Water, Glass, Thin Rails, Decals** | **OFF (STRICT)** | **ON** (Static) | Transparent/cutout geometry must NEVER occlude solid objects. |
| **Ring-2 & Ring-3 Distant Vistas** | **OFF** | **OFF** | Drawn cheaply in `<= 16` calls from any aerial vantage (`Z = 0..20 m`). |

**Locked Umbra Bake Settings:** `Smallest Occluder = 3.0 m` (`4 m` modular kit walls), `Smallest Hole = 0.25 m` (prevents doorway/arch popping), `Backface Threshold = 100` (watertight exterior), and author `Occlusion Area` volumes strictly covering `Z = 0..22 m` (including aerial hero flight space!).

### 4.2 Unity Physics Layer Matrix (Locked `kalyeah_spec.json` Layers)
`10_CameraCollision` MUST ignore `12_ThinRailsFoliage`, `7_PlayerCapsule`, `8_Hurtbox`, and `13_VFX_NoCollide` so the 3P over-the-shoulder spring-arm camera (`2.45 m` arm) glides smoothly without micro-snapping:

| Layer # | Layer Name | Collides With | Umbra Occluder / Purpose |
| :---: | :--- | :--- | :--- |
| `0` | `Default` | `PlayerCapsule`, `WorldSolid`, `Projectile` | `OFF` — General fallback. |
| `6` | `WorldSolid` | `PlayerCapsule`, `Projectile`, `CameraCollision`, `BreakableCover` | **`ON`** — Flush `UBX_`/`UCX_` walls, floors, roofs (`0` baseboard snags). |
| `7` | `PlayerCapsule` | `WorldSolid`, `BreakableCover`, `TriggerZone` | `OFF` — CharacterController capsules (ignores `Hurtbox` & VFX). |
| `8` | `Hurtbox` | `Projectile` | `OFF` — Bone-parented Crit/Body hurtbox capsules (zero physics push). |
| `9` | `Projectile` | `WorldSolid`, `Hurtbox`, `BreakableCover` | `OFF` — Hitscan raycasts, bullets, grenades, ability projectiles. |
| `10` | `CameraCollision` | `WorldSolid`, `BreakableCover` | `OFF` — 3P spring-arm (`r = 0.22 m`); **ignores `ThinRailsFoliage`, `PlayerCapsule`, `Hurtbox`, `VFX_NoCollide`**. |
| `11` | `BreakableCover` | `PlayerCapsule`, `Projectile`, `CameraCollision` | **`OFF` (STRICT)** — `NavMeshObstacle(Carve = true)`; swaps to pooled debris on shatter. |
| `12` | `ThinRailsFoliage` | `PlayerCapsule` | **`OFF` (STRICT)** — Thin handrails, poles, foliage — ignored by `10_CameraCollision`. |
| `13` | `VFX_NoCollide` | *(None)* | **`OFF` (STRICT)** — Pooled debris, shells, non-blocking ability VFX. |
| `14` | `TriggerZone` | `PlayerCapsule` | `OFF` — Objective capture zones, jump pads, Kill-Z (`-12.0 m`) & `12–20 m` aerial blockers. |

### 4.3 `NavMeshSurface` & Dynamic `NavMeshObstacle` Carving
- Bake arena navigation with Unity AI Navigation **`NavMeshSurface`** (`Collect Objects = Volume`, `Include Layers = WorldSolid | BreakableCover`, `Use Geometry = Physics Colliders`).
- **Locked Agent Metrics:** `Agent Radius = 0.44 m` (accommodates `base_heavy`), `Agent Height = 2.02 m`, **`Step Height = 0.35 m`**, **`Max Slope = 35°`**, `Tile Size = 128` (fast runtime carving).
- **Destructibles & Deployable Walls (`11_BreakableCover`):** Attach **`NavMeshObstacle`** with **`Carve = true`**, **`Carve Only Stationary = true`**, `Move Threshold = 0.2 m`, `Time To Stationary = 0.25 s`, and disable immediately upon cover destruction so bots/pets path through freshly blasted breaches within `1–2` frames!

---

## 5. Batching Decision Matrix, Multi-LOD `LODGroup` & Distance-Throttled Animator (URO)

### 5.1 Unity Mobile Batching Decision Matrix
**Rule:** SRP Batcher and GPU Instancing are **mutually exclusive per draw** (in standard URP without BatchRendererGroup); SRP Batcher wins automatically whenever a shader is SRP-Batcher compatible!

| Rendering Technique | Use On | Do NOT Use On | Mobile Engineering Rationale |
| :--- | :--- | :--- | :--- |
| **SRP Batcher (`ON`)** | Heroes, Weapons, Ring-1 Trim Walls, Ground Tiles, Custom Shaders | N/A (Global ON) | Cuts CPU `SetPass` setup by 60–80% across different meshes sharing identical `UnityPerMaterial` CBUFFER. **NEVER call `SetPropertyBlock`!** |
| **GPU Instancing (`DrawMeshInstanced` / Instanced Shader)** | `Foliage_WindCard` clusters, `Decal_Mesh` stamps, pooled bullet shells/tracers, repeated Ring-2 vista blocks | Skinned heroes, unique single-instance props | Collapses 50–500 identical meshes into 1 draw call. Use `Graphics.DrawMeshInstanced` for pooled shells/foliage so SRP Batcher does not override it. |
| **Static Batching (`Selective`)** | Small non-instanced Ring-1 static props sharing 1 material within a single Umbra cell | Repeated modular walls, breakables, Ring-2 vistas | Static Batching duplicates combined vertex buffers into RAM! Keep combined static batches `<= 16k` verts per cell to preserve Umbra culling & RAM. |
| **Dynamic Batching (`OFF`)** | **NEVER** | Everything | Burns mobile CPU every frame transforming vertices; permanently disabled in all Kalyeah URP Assets. |

### 5.2 Multi-LOD `LODGroup` & `SkinQuality` Policy

| Hero LOD | Screen Height % | Tri Budget | Deform Bones | `SkinQuality` | Facial Morphs | `Magica Cloth 2` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`LOD0`** | `100% – 35%` | `18k–24k` (`14k–18k` Kid) | `55–75` (`62` canon) | `Bone4` | Active (`SK_Hero_Body`) | Full (`<= 12` springs) |
| **`LOD1`** | `35% – 14%` | `10k–13k` | `<= 55` | `Bone4` | Stripped | Reduced (`<= 6` springs) |
| **`LOD2`** | `14% – 2%` | `5k–6.5k` | **`<= 32`** | **`Bone2`** | Stripped | **Disabled** (`0` springs, `> 25 m`) |
| **Culled** | `< 2%` (`> 85 m`) | `0` (Props/Ambient only) | `0` | — | — | **Never cull combat heroes!** (Hold `LOD2` at `0%` threshold) |

Set `SkinnedMeshRenderer.updateWhenOffscreen = false` and author padded `localBounds` (`±0.6 m` margin for acrobatic leaps/capes) on every hero prefab so off-screen heroes never burn skinning time OR pop out during aerial flips.

### 5.3 C# Distance-Throttled Animator (`KalyeahDistanceThrottledAnimator.cs` — URO)
In 6v6 mobile combat, evaluating 12 full `55–75`-bone Generic rigs at `60–120 Hz` steals `3–5 ms` of CPU time. This drop-in URO controller throttles distant non-local heroes (`30 / 20 / 15 Hz`) while passing accumulated `deltaTime` to `Animator.Update(dt)` so **Animation Events and StateMachineBehaviour transitions NEVER drop!**

```csharp
using UnityEngine;

[RequireComponent(typeof(Animator))]
public class KalyeahDistanceThrottledAnimator : MonoBehaviour
{
    [Header("Hero Priority")]
    public bool isLocalPlayer;
    public bool forceFullRateCombat; // Set true during active melee, dash, or Ultimate windows

    [Header("Distance Tiers (meters)")]
    public float fullRateDist = 18f;   // 60+ Hz (every frame)
    public float midRateDist  = 35f;   // 30 Hz
    public float farRateDist  = 55f;   // 20 Hz (> 55m = 15 Hz)

    private Animator _animator;
    private Transform _camTransform;
    private float _accumulatedDt;
    private int _frameStagger;
    private Renderer _primaryRenderer;

    void Awake()
    {
        _animator = GetComponent<Animator>();
        _primaryRenderer = GetComponentInChildren<SkinnedMeshRenderer>();
        _frameStagger = Mathf.Abs(GetInstanceID()) & 3; // Spreads CPU spikes across frames
        _animator.cullingMode = isLocalPlayer
            ? AnimatorCullingMode.AlwaysAnimate
            : AnimatorCullingMode.CullUpdateTransforms;
    }

    void OnEnable()
    {
        if (!isLocalPlayer)
            _animator.enabled = false; // Manual step preserves all Animation Events across skipped frames
    }

    void OnDisable()
    {
        if (_animator != null)
            _animator.enabled = true;
    }

    void Update()
    {
        if (isLocalPlayer)
            return;

        if (_camTransform == null && Camera.main != null)
            _camTransform = Camera.main.transform;

        _accumulatedDt += Time.deltaTime;
        float interval = ComputeTargetInterval();

        if (interval <= 0f || _accumulatedDt >= interval)
        {
            _animator.Update(_accumulatedDt);
            _accumulatedDt = 0f;
        }
    }

    private float ComputeTargetInterval()
    {
        if (forceFullRateCombat || _camTransform == null)
            return 0f;

        if (_primaryRenderer != null && !_primaryRenderer.isVisible)
            return 1f / 10f; // Off-screen state machine tick (10 Hz keeps timers/events accurate)

        float sqrDist = (transform.position - _camTransform.position).sqrMagnitude;
        if (sqrDist <= fullRateDist * fullRateDist) return 0f;
        if (sqrDist <= midRateDist  * midRateDist)  return 1f / 30f;
        if (sqrDist <= farRateDist  * farRateDist)  return 1f / 20f;
        return 1f / 15f;
    }
}
```
