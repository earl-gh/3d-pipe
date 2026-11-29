# Kalyeah Unity Generic Runtime Animation Architecture (v4.0)

> **Purpose:** Complete Unity 2022 LTS / Unity 6 runtime engineering specification for Kalyeah's **Generic Rig animation stack**—solving Generic IK (`Animation Rigging` / `IAnimationJob`), Mesh-Space Aim Offsets, Turn-In-Place, Root-Motion + Motion-Warping, 3P flip camera stabilization, **Interrupt-Safe `StateMachineBehaviour.OnStateExit` combat teardown**, Generic `AvatarMask` contracts, mobile `175°`/`125°` LBS correctives, `Optimal` vs. `acl-unity` roster RAM scaling, and Ragdoll death physics.
>
> **Version:** Kalyeah `v4.0.0` · **Rig Type:** Unity `Generic` strictly mandatory (`35°` A-pose bind, 62 canonical bones).

---

## 1. Overcoming Unity Generic's Disabled `OnAnimatorIK`

Switching from `Humanoid` to `Generic` buys `30–50%` faster mobile CPU evaluation and working child twist bones, **but Unity disables `Animator.OnAnimatorIK()` and built-in Foot IK completely on Generic rigs.** Kalyeah solves runtime Foot IK and Left-Hand Weapon Grip IK using **`com.unity.animation.rigging` (`RigBuilder` + `TwoBoneIKConstraint`)** running directly inside the Unity Playables C++ job graph (Burst-accelerated, zero managed GC per frame!).

### 1.1 Required Exposed Transforms Under `Optimize Game Objects = ON`

`RigBuilder` and `TwoBoneIKConstraint` require live `Transform` handles for constrained limbs. `KalyeahAssetPostprocessor.cs` MUST expose these canonical paths inside `extraExposedTransformPaths` (still hiding all 30 finger bones, twists, and secondary helpers so transform overhead stays minimal!):

- **Core Spine / Aim Chain:** `hips`, `spine`, `chest`, `upper_chest`, `head`
- **Foot IK Chains:** `upper_leg_L`, `lower_leg_L`, `foot_L`, `upper_leg_R`, `lower_leg_R`, `foot_R`
- **Off-Hand Weapon IK Chain:** `upper_arm_L`, `lower_arm_L`, `hand_L` (plus `hand_R` / `socket_hand_R`)
- **Sockets & Cloth Anchors:** All `socket_*`, `def_hair_*`, `def_cape_*`, `def_cloth_*`, `def_strap_*`, `jaw`, `eye_L`, `eye_R`

*(Alternative for ultra-low-end 4 GB devices with `> 12` animated entities: replace `RigBuilder` with a single custom `IAnimationJob` (`PlayableGraph`) reading `TransformStreamHandle`s directly so `optimizeGameObjects = true` strips limb `Transform` GameObjects too!)*

### 1.2 Drop-In Foot & Off-Hand Weapon IK (`KalyeahGenericFootAndHandIK.cs`)

```csharp
using UnityEngine;
using UnityEngine.Animations.Rigging;

namespace Kalyeah.Animation
{
    /// <summary>
    /// Unity Generic Foot Terrain IK + Off-Hand Weapon TwoBoneIK driver using Animation Rigging.
    /// Automatically disables Foot IK in mid-air/far LOD and releases Left-Hand IK during reloads.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class KalyeahGenericFootAndHandIK : MonoBehaviour
    {
        [Header("Animation Rigging Constraints")]
        [SerializeField] private TwoBoneIKConstraint leftFootIK;
        [SerializeField] private TwoBoneIKConstraint rightFootIK;
        [SerializeField] private TwoBoneIKConstraint leftHandWeaponIK;
        [SerializeField] private Transform leftFootTarget;
        [SerializeField] private Transform rightFootTarget;
        [SerializeField] private Transform leftHandTarget;
        [SerializeField] private Transform hipsBone;

        [Header("Foot Raycast Settings")]
        [SerializeField] private LayerMask groundMask = ~0;
        [SerializeField] private float rayStartHeight = 0.55f;
        [SerializeField] private float rayLength = 0.95f;
        [SerializeField] private float footSoleOffset = 0.055f;
        [SerializeField] private float maxPelvisDrop = 0.32f;
        [SerializeField] private float ikFadeSpeed = 14f;
        [SerializeField] private float footIkDisableDistM = 18f;

        private Transform _weaponGripL;
        private float _footIkWeight, _handIkWeight, _pelvisOffsetY;
        private bool _isGrounded = true, _offhandSuppressed;
        private Transform _mainCam;

        public void BindWeaponGrip(Transform socketGripL) => _weaponGripL = socketGripL;
        public void SetGrounded(bool grounded) => _isGrounded = grounded;
        public void SetOffhandIkSuppressed(bool suppressed) => _offhandSuppressed = suppressed;

        private void LateUpdate()
        {
            float dt = Time.deltaTime;
            UpdateOffhandWeaponIK(dt);
            UpdateTerrainFootIK(dt);
        }

        private void UpdateOffhandWeaponIK(float dt)
        {
            if (!leftHandWeaponIK || !leftHandTarget) return;
            float want = (_weaponGripL != null && !_offhandSuppressed) ? 1f : 0f;
            _handIkWeight = Mathf.MoveTowards(_handIkWeight, want, dt * ikFadeSpeed);
            leftHandWeaponIK.weight = _handIkWeight;
            if (_weaponGripL && _handIkWeight > 0.001f)
            {
                leftHandTarget.SetPositionAndRotation(_weaponGripL.position, _weaponGripL.rotation);
            }
        }

        private void UpdateTerrainFootIK(float dt)
        {
            if (!leftFootIK || !rightFootIK) return;
            if (!_mainCam && Camera.main) _mainCam = Camera.main.transform;
            float maxDistSq = footIkDisableDistM * footIkDisableDistM;
            bool inRange = !_mainCam ||
                (_mainCam.position - transform.position).sqrMagnitude <= maxDistSq;

            float want = (_isGrounded && inRange) ? 1f : 0f;
            _footIkWeight = Mathf.MoveTowards(_footIkWeight, want, dt * ikFadeSpeed);
            leftFootIK.weight = _footIkWeight;
            rightFootIK.weight = _footIkWeight;
            if (_footIkWeight <= 0.001f) return;

            float dropL = SampleFoot(leftFootIK.data.tip, leftFootTarget);
            float dropR = SampleFoot(rightFootIK.data.tip, rightFootTarget);
            float targetDrop = Mathf.Clamp(Mathf.Min(dropL, dropR), -maxPelvisDrop, 0f);

            float lerpT = 1f - Mathf.Exp(-ikFadeSpeed * dt);
            _pelvisOffsetY = Mathf.Lerp(_pelvisOffsetY, targetDrop * _footIkWeight, lerpT);
            if (hipsBone)
            {
                Vector3 p = hipsBone.position;
                p.y += _pelvisOffsetY;
                hipsBone.position = p;
            }
        }

        private float SampleFoot(Transform footBone, Transform ikTarget)
        {
            if (!footBone || !ikTarget) return 0f;
            float rayY = transform.position.y + rayStartHeight;
            Vector3 origin = new Vector3(footBone.position.x, rayY, footBone.position.z);
            bool hitOk = Physics.Raycast(
                origin, Vector3.down, out RaycastHit hit,
                rayLength, groundMask, QueryTriggerInteraction.Ignore);
            if (!hitOk) return 0f;

            Vector3 pos = hit.point + Vector3.up * footSoleOffset;
            Quaternion slopeRot = Quaternion.FromToRotation(Vector3.up, hit.normal) * footBone.rotation;
            ikTarget.SetPositionAndRotation(pos, slopeRot);
            return hit.point.y - transform.position.y;
        }
    }
}
```

---

## 2. Solving Unity's Local-Space Additive `Aim_Offset_9Pt` Skew (Mesh-Space Fix)

**The Unity Generic Trap:** Unreal Engine supports **Mesh-Space Additive Aim Offsets** that stay aligned to the world horizon regardless of lower-body rotation. Unity's Animator `Additive` layer computes deltas strictly in **Local Bone Space**. When a Kalyeah hero sprints forward (`20°` torso lean) or banks `15°` into a diagonal strafe, a pure Local-Space `Aim_Offset_9Pt` twists around the tilted spine axis—aiming bullets into the floor or sky!

**The Kalyeah v4.0 Solution — Component-Space `MultiAimConstraint` Spine Chain:**
1. Place a single world-space **`AimTarget`** transform on the hero updated every frame from the 3P camera convergence raycast (clamped to **`>= 3.0 m`** forward distance; see `weapons_and_animation_pipeline.md`).
2. Inside the hero's `RigBuilder` (evaluated **after** the Animator's locomotion + upper-body fire layers), wire **4 `MultiAimConstraint` components** in hierarchical order with progressive weights that sum to `1.00`:

| Constraint Order | Constrained Bone | Aim Axis / Up Axis | Weight | Yaw / Pitch Clamp |
| :-: | :--- | :---: | :---: | :---: |
| **1** | `spine` | `+Z` / `+Y` *(World Up)* | **`0.15`** | `±20°` / `±15°` |
| **2** | `chest` | `+Z` / `+Y` *(World Up)* | **`0.25`** | `±25°` / `±25°` |
| **3** | `upper_chest` | `+Z` / `+Y` *(World Up)* | **`0.35`** | `±35°` / `±35°` |
| **4** | `head` | `+Z` / `+Y` *(World Up)* | **`0.25`** | `±45°` / `±35°` |

3. **Result:** Because `MultiAimConstraint` solves directly in **World/Component Space** with a locked `World Up (+Y)` reference, aiming `30°` up during a leaning sprint, slide, or mid-air dash stays **100% laser-true**! Keep lightweight `Aim_Offset_9Pt` additive poses only for subtle elbow/shoulder flair at idle (`speed < 0.2 m/s`) or disable aim constraints cleanly during `Emote`, `Death`, and `Stun_CC`.

---

## 3. 3rd-Person Turn-In-Place (`KalyeahTurnInPlace.cs`)

In a 3P over-the-shoulder hero shooter, spinning a hero's capsule instantaneously while standing idle makes feet slide artificially on the ground. `KalyeahTurnInPlace.cs` decouples upper-body camera aim (`±45°` deadzone driven by `MultiAimConstraint`) from lower-body root yaw, triggering crisp `Turn_L_90` / `Turn_R_90` foot-step clips whenever the aim yaw crosses threshold—and canceling instantly when the player moves.

```csharp
using UnityEngine;

namespace Kalyeah.Animation
{
    /// <summary>
    /// Decoupled 3P Turn-In-Place controller for Kalyeah Generic rigs.
    /// Allows +/-45 deg upper-body aim freedom before stepping the feet with Turn_L_90 / Turn_R_90.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class KalyeahTurnInPlace : MonoBehaviour
    {
        private static readonly int HashTurnTriggerL = Animator.StringToHash("Turn_L_90");
        private static readonly int HashTurnTriggerR = Animator.StringToHash("Turn_R_90");
        private static readonly int HashAimYawDelta  = Animator.StringToHash("AimYawDelta");

        [SerializeField] private Animator animator;
        [SerializeField] private float turnThresholdDeg = 50f;
        [SerializeField] private float turnDurationSec = 0.28f;
        [SerializeField] private float moveAlignSpeedDeg = 540f;

        private float _bodyYaw;
        private float _turnStartYaw, _turnTargetYaw, _turnTimer;
        private bool _isTurning;

        private void Awake() => _bodyYaw = transform.eulerAngles.y;

        public void TickTurn(float cameraYawDeg, float horizontalSpeed, float dt)
        {
            // Moving cancels Turn-In-Place immediately and smoothly aligns body to aim yaw
            if (horizontalSpeed > 0.15f)
            {
                _isTurning = false;
                _bodyYaw = Mathf.MoveTowardsAngle(_bodyYaw, cameraYawDeg, moveAlignSpeedDeg * dt);
                ApplyYaw(_bodyYaw, Mathf.DeltaAngle(_bodyYaw, cameraYawDeg));
                return;
            }

            float delta = Mathf.DeltaAngle(_bodyYaw, cameraYawDeg);
            if (!_isTurning && Mathf.Abs(delta) >= turnThresholdDeg)
            {
                _isTurning = true;
                _turnTimer = 0f;
                _turnStartYaw = _bodyYaw;
                _turnTargetYaw = cameraYawDeg;
                if (animator)
                    animator.SetTrigger(delta > 0f ? HashTurnTriggerR : HashTurnTriggerL);
            }

            if (_isTurning)
            {
                _turnTimer += dt;
                float u = Mathf.Clamp01(_turnTimer / turnDurationSec);
                float eased = u * u * (3f - 2f * u); // SmoothStep foot-plant curve
                _bodyYaw = Mathf.LerpAngle(_turnStartYaw, _turnTargetYaw, eased);
                if (u >= 1f) _isTurning = false;
            }

            ApplyYaw(_bodyYaw, Mathf.DeltaAngle(_bodyYaw, cameraYawDeg));
        }

        private void ApplyYaw(float yaw, float aimDelta)
        {
            transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            if (animator) animator.SetFloat(HashAimYawDelta, Mathf.Clamp(aimDelta, -90f, 90f));
        }
    }
}
```

---

## 4. `OnAnimatorMove()` Root-Motion Handoff, Motion-Warping & 3P Flip Camera Stability

### 4.1 Hybrid Root-Motion vs. In-Place Contract

| State Category | Root Mode | Movement Driver | Netcode & Gameplay Rationale |
| :--- | :---: | :--- | :--- |
| **Idle, Run, Strafe, Sprint, Crouch, Air-Move** | **In-Place** | `CharacterController.Move()` | Zero input latency, instant strafe direction swaps, crisp rollback prediction |
| **Ability_Dash, Ability_Slam, Melee Lunge** | **Root-Motion + Warp** | `OnAnimatorMove()` → `CC.Move()` | Weighty acceleration curves + exact target-distance arrival |
| **Mantle_Low (`1.2 m`), Mantle_High (`2.2 m`)** | **Root-Motion + Warp** | `OnAnimatorMove()` + Ledge Snap | Hands lock cleanly onto variable ledge heights (`0.9–2.4 m`) |
| **Slide, Vault, Knockback_Air** | **Physics / Velocity** | Impulse curve + `CC.Move()` | Server-authoritative displacement with clean wall deflection |

### 4.2 Motion-Warping in `OnAnimatorMove()` (`KalyeahRootMotionWarp.cs`)

During warp-enabled animation frames (flagged by `AE_Warp_Start` / `AE_Warp_End`), scale the extracted `animator.deltaPosition` toward the locked target coordinate (ledge apex or enemy strike point) so dashes and mantles **never fall short or overshoot** regardless of start distance!

```csharp
using UnityEngine;

namespace Kalyeah.Animation
{
    /// <summary>
    /// Handles OnAnimatorMove() handoff between In-Place CharacterController locomotion
    /// and Motion-Warped Root-Motion dashes, slams, and ledge mantles.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class KalyeahRootMotionWarp : MonoBehaviour
    {
        [SerializeField] private Animator animator;
        [SerializeField] private CharacterController controller;

        private bool _useRootMotion;
        private bool _warpActive;
        private Vector3 _warpTargetWS;
        private float _warpRemainingSec;
        private float _maxWarpMultiplier = 2.2f;

        public void BeginRootMotionState(bool active) => _useRootMotion = active;

        public void BeginMotionWarp(Vector3 targetWorldPos, float windowDurationSec)
        {
            _warpActive = true;
            _warpTargetWS = targetWorldPos;
            _warpRemainingSec = Mathf.Max(0.05f, windowDurationSec);
        }

        public void EndMotionWarp() => _warpActive = false;

        private void OnAnimatorMove()
        {
            if (!_useRootMotion || !animator || !controller) return;

            Vector3 delta = animator.deltaPosition;
            if (_warpActive && _warpRemainingSec > 1e-4f)
            {
                float dt = Time.deltaTime;
                Vector3 toTarget = _warpTargetWS - transform.position;
                float frac = Mathf.Clamp01(dt / _warpRemainingSec);
                Vector3 idealStep = toTarget * frac;

                // Blend authored velocity feel with exact target convergence (clamped safely)
                float rawLen = delta.magnitude;
                float idealLen = idealStep.magnitude;
                if (rawLen > 1e-4f && idealLen <= rawLen * _maxWarpMultiplier)
                    delta = idealStep;
                else
                {
                    float maxStep = Mathf.Max(rawLen * _maxWarpMultiplier, 0.35f);
                    delta = Vector3.ClampMagnitude(idealStep, maxStep);
                }

                _warpRemainingSec = Mathf.Max(0f, _warpRemainingSec - dt);
            }

            controller.Move(delta);
            transform.rotation *= animator.deltaRotation;
        }
    }
}
```

### 4.3 3P Camera Stabilization During Acrobatic Flips

*Marvel Rivals* heroes execute backflips, wall-kicks, and corkscrew slams constantly. Follow two non-negotiable camera anchor rules:
1. **NEVER Parent Camera to `head` or `hips`:** Rotating a 3P camera with skeletal bone roll induces instant nausea and breaks player aim tracking.
2. **World-Up Damped Anchor:** Attach the 3P spring-arm pivot to a sibling Transform tracking **`hips.position` (translation only)** with `SmoothDamp` on vertical `Y` (`smoothTime = 0.08 s`) and **strictly `0°` pitch/roll inheritance** from the skeleton (`rotation = Quaternion.Euler(camPitch, camYaw, 0f)`). The hero flips acrobatically beneath a rock-steady horizon!

---

## 5. Interrupt-Safe Combat Events (`StateMachineBehaviour.OnStateExit`)

> **Ship-Critical Bug Prevention:** Raw Unity `Animation Events` (`AE_HitWindow_End`, `AE_Smear_Off`, `AE_Ult_Glow_Off`) **DO NOT FIRE** when a state is interrupted mid-clip by `Stun_CC`, `Knockback_Air`, `Death`, or an ability cancel! Relying solely on `Animation Events` for teardown causes **stuck melee hitboxes (permanent damage aura)**, **frozen smear arcs**, and **permanently glowing Ult materials**.

**The Kalyeah Interrupt-Safe Event Law:**
- **`Animation Events` (`AE_*`):** Used strictly to **trigger ON-frame timing** (`AE_HitWindow_Start`, `AE_Smear_On`, `AE_CancelWindow`, `AE_Footstep_L/R`, `AE_Ult_Glow`) and normal mid-clip OFF frames.
- **`StateMachineBehaviour.OnStateExit()`:** Attached to **every** combat attack, melee, dash, reload, and ultimate state in the Animator Controller. Unconditionally executes `ForceTeardownCombatState()` on exit—whether the clip ended naturally, cross-faded early, or was interrupted by a stun/death!

### 5.1 Drop-In Contract (`KalyeahAnimEventContract.cs` + `KalyeahCombatStateGuard`)

```csharp
using UnityEngine;

namespace Kalyeah.Animation
{
    /// <summary>
    /// Receives canonical AE_* Animation Events exported via kalyeah_anim_retarget.py
    /// and provides an unconditional ForceTeardownCombatState() hook invoked by
    /// KalyeahCombatStateGuard.OnStateExit on every transition or interrupt.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class KalyeahAnimEventContract : MonoBehaviour
    {
        [SerializeField] private Collider[] meleeHitboxes;
        [SerializeField] private GameObject[] smearArcMeshes;
        [SerializeField] private KalyeahGenericFootAndHandIK ikDriver;
        [SerializeField] private KalyeahRootMotionWarp rmWarp;
        [SerializeField] private Kalyeah.Physics.KalyeahClothHitstopBridge clothBridge;

        public bool CancelWindowOpen { get; private set; }
        public float CurrentUltGlow { get; private set; }

        // --- Canonical AE_* Animation Event Callbacks ---
        public void AE_HitWindow_Start()  => SetHitboxes(true);
        public void AE_HitWindow_End()    => SetHitboxes(false);
        public void AE_Smear_On()         => SetSmears(true);
        public void AE_Smear_Off()        => SetSmears(false);
        public void AE_CancelWindow()     => CancelWindowOpen = true;
        public void AE_Ult_Glow(float v)  => CurrentUltGlow = Mathf.Clamp(v, 0f, 4f);
        public void AE_IK_Offhand_Off()   => ikDriver?.SetOffhandIkSuppressed(true);
        public void AE_IK_Offhand_On()    => ikDriver?.SetOffhandIkSuppressed(false);
        public void AE_Warp_End()         => rmWarp?.EndMotionWarp();
        public void AE_Footstep_L()       => TriggerFootstep(isLeft: true);
        public void AE_Footstep_R()       => TriggerFootstep(isLeft: false);

        /// <summary>
        /// Guaranteed cleanup called by StateMachineBehaviour.OnStateExit().
        /// Prevents stuck hitboxes, smears, suppressed IK, or frozen cloth on Stun_CC / Death!
        /// </summary>
        public void ForceTeardownCombatState(bool resetUltGlow)
        {
            SetHitboxes(false);
            SetSmears(false);
            CancelWindowOpen = false;
            ikDriver?.SetOffhandIkSuppressed(false);
            rmWarp?.EndMotionWarp();
            rmWarp?.BeginRootMotionState(false);
            clothBridge?.SetHitstopFreeze(false);
            if (resetUltGlow) CurrentUltGlow = 0f;
        }

        private void SetHitboxes(bool active)
        {
            if (meleeHitboxes == null) return;
            for (int i = 0; i < meleeHitboxes.Length; i++)
                if (meleeHitboxes[i]) meleeHitboxes[i].enabled = active;
        }

        private void SetSmears(bool active)
        {
            if (smearArcMeshes == null) return;
            for (int i = 0; i < smearArcMeshes.Length; i++)
                if (smearArcMeshes[i]) smearArcMeshes[i].SetActive(active);
        }

        private void TriggerFootstep(bool isLeft)
        {
            // Forward to Audio Surface PhysicsMaterial registry (Surf_Concrete/Puddle/Grass/etc.)
        }
    }

    /// <summary>
    /// Attach to EVERY attack, dash, reload, and ultimate state in the Animator Controller.
    /// </summary>
    public sealed class KalyeahCombatStateGuard : StateMachineBehaviour
    {
        [SerializeField] private bool resetUltGlowOnExit = true;

        public override void OnStateExit(Animator animator, AnimatorStateInfo stateInfo, int layerIndex)
        {
            if (animator.TryGetComponent(out KalyeahAnimEventContract contract))
            {
                contract.ForceTeardownCombatState(resetUltGlowOnExit);
            }
        }
    }
}
```

---

## 6. Generic `AvatarMask` Transform-Path Contract

Unity Generic `AvatarMask` assets do **not** use the green Humanoid diagram—they store explicit hierarchical **Transform Path** booleans. Because all 3 Kalyeah archetypes (`base_kid`, `base_agile`, `base_heavy`) share the exact same 62-bone path hierarchy, **3 shared `AvatarMask` assets serve the entire roster**:

| Shared `AvatarMask` Asset | Enabled Transform Subtrees (Relative to `Armature`) | Disabled Subtrees | Animator Layer Usage |
| :--- | :--- | :--- | :--- |
| **`Mask_UpperBody_SpineUp`** | `root/hips/spine/...` (`spine`, `chest`, `upper_chest`, `neck`, `head`, `jaw`, `eye_*`, `shoulder_*`, arms, hands, fingers, `def_cape_*`, `def_hair_*`) | `root`, `hips`, all `upper_leg_*`, `lower_leg_*`, `foot_*`, `toe_*` | Layer 1 (`Override`): `Primary_Fire`, `Reload`, `Melee_Quick`, `Equip/Unequip` |
| **`Mask_Additive_Flinch`** | `root/hips/spine/...` (`spine`, `chest`, `upper_chest`, `neck`, `head`, `shoulder_*`, `upper_arm_*`) | Lower body, fingers, weapon root | Layer 2 (`Additive`): `Hit_Flinch`, recoil kicks |
| **`Mask_Face_JawEyes`** | `root/hips/spine/chest/upper_chest/neck/head/jaw`, `.../eye_L`, `.../eye_R` | Entire body & limbs | Layer 3 (`Override`): Lobby/VO jaw & lip-sync animations |

> **Pitfall Guard:** When importing a new Hero FBX, verify the root armature hierarchy path starts identically (`root/hips/...`). If an artist accidentally nests an extra wrapper empty (`Rig_Wrapper/root/hips/...`), every Generic `AvatarMask` silently mismatches and turns the upper body stiff! `KalyeahCIValidator.cs` asserts exact root path parity.

---

## 7. Mobile `175°` / `125°` LBS Deformation Corrective Policy

Flagship mobile URP uses **4-bone Linear Blend Skinning (LBS)** (`SkinWeights = 4` on LOD0/LOD1, `2` on LOD2). Dual-Quaternion Skinning (DQS) is **avoided** in mobile URP due to shader variant cost and uniform-scale artifacts. Instead, Kalyeah defeats candy-wrapper collapse and joint pinching at `175°` overhead swings and `125°` deep squats using a strict 2-tier policy:

| Joint Extreme | Tier 1: Mandatory Default (`0` Extra Bones) | Tier 2: Opt-In Helper Bone *(Rare — Exposed Bare/Armored Only)* |
| :--- | :--- | :--- |
| **Shoulder `175°` Overhead Swing** | `35°` relaxed A-pose bind + `shoulder_L/R` automatic `30%` elevation + child `upper_arm_twist_L/R` (`-0.50`) + `3`-loop deltoid cap | Optional `def_corr_deltoid_L/R` (driven `0..1` by arm elevation) ONLY for heavy bare-shoulder tanks (`base_heavy`) |
| **Elbow `135°` Flex + `180°` Twist** | **Kite-Loop Topology** (3 outer loops, 1 collapsed inner diamond) + child `lower_arm_twist_L/R` (`+0.50`) | Never needed when kite loops + child twist are authored cleanly |
| **Hip / Knee `125°` Deep Squat** | Child `upper_leg_twist_L/R` (`-0.50`) + knee kite-loop topology (3 patella loops, 1 inner popliteal loop) | Optional `def_corr_knee_L/R` rigid kneecap pad weighted `50/50` or `0.5` knee-angle driver for rigid armored shin guards |
| **Body Corrective BlendShapes** | **BANNED on Gameplay Body** (keeps `SK_Hero_Body` BlendShapes strictly facial for minimal mobile VRAM/CPU!) | Allowed ONLY in pre-rendered cinematics (never shipped in 6v6!) |

---

## 8. Animation Compression Tiers (`Optimal` vs. `acl-unity`) & Roster RAM Budget

Always export armature-only clips from Blender with **`bake_anim_simplify_factor = 0.0`** (`kalyeah_anim_retarget.py`) so Unity runs **one** clean mathematical compression pass instead of double-lossy decimation.

### 8.1 Compression Tier & Roster Scale Trigger

| Roster Scale | Compression Backend | Error Tolerance Overrides | Est. RAM per Hero (30 Clips @ 60 FPS) | 12-Hero Match Active Clip RAM |
| :--- | :--- | :--- | :---: | :---: |
| **`1–10` Heroes** *(Launch)* | Unity Built-in **`Optimal`** | Locomotion/Combat: `pos=0.15, rot=0.20, scale=0.50`<br>Emote/Lobby: `pos=0.30, rot=0.35, scale=1.0` | `2.8–4.2 MiB` | `~34–50 MiB` *(acceptable on 6 GB, tight on 4 GB)* |
| **`> 10` Heroes** *(Scale Trigger!)* | **`acl-unity`** *(Animation Compression Library via Playables / Custom Importer)* | Precision `0.001 m` pos, `0.05°` rot (`Default` ACL profile, SIMD-decoded) | **`0.9–1.5 MiB`** (`~65%` reduction!) | **`~11–18 MiB`** *(safe on 4 GB Low/Mid!)* |

**Mandatory Clip RAM Hygiene:**
- **Strip Constant Scale Curves:** `kalyeah_anim_qa.py` rejects any clip carrying constant `(1,1,1)` scale F-curves on non-scaled bones (`~25%` instant clip size savings!).
- **Strip Unused Leaf Bones:** Never export `def_cape_*` or `def_hair_*` keyframes on locomotion clips driven live by `Magica Cloth 2`!
- **Resample Rate:** Author & export fast combat clips (`Primary_Fire`, `Melee_Quick`, `Ability_Dash`) at **60 FPS**; long ambient `Lobby_Idle` and `Emote` loops may sample at **30 FPS** to halve keyframe footprint.

---

## 9. Ragdoll Death Physics & Knockback Transition Contract

When a hero's HP hits `0`, immediately transition from skeletal animation to a lightweight, deterministic mobile ragdoll—never spawn a heavy 30-bone ragdoll or let bodies fly infinitely out of the arena!

### 9.1 Standard 10-Capsule Ragdoll Prefab Spec (`8–11` Rigidbodies Strict Cap)

| # | Bone | Collider Shape | Mass (`base_agile` `70 kg`) | `CharacterJoint` Swing / Twist Limits |
| :-: | :--- | :---: | :---: | :--- |
| **1** | `hips` *(Root RB)* | Box/Capsule | `18 kg` | Free world root |
| **2** | `chest` | Capsule | `18 kg` | Twist `±25°`, Swing1 `±30°`, Swing2 `±20°` |
| **3** | `head` | Sphere (`R=0.12 m`) | `5 kg` | Twist `±40°`, Swing1 `±35°`, Swing2 `±25°` |
| **4–5** | `upper_arm_L/R` | Capsule | `3.5 kg` ea | Twist `±45°`, Swing1 `±70°`, Swing2 `±45°` |
| **6–7** | `lower_arm_L/R` | Capsule | `2.5 kg` ea | Twist `±15°`, Swing1 `0°..115°`, Swing2 `±10°` |
| **8–9** | `upper_leg_L/R` | Capsule | `6.0 kg` ea | Twist `±30°`, Swing1 `±75°`, Swing2 `±35°` |
| **10–11** | `lower_leg_L/R` | Capsule | `2.5 kg` ea | Twist `±10°`, Swing1 `0°..120°`, Swing2 `±5°` |

*(Count = `11` capsules total — or `9` by fusing `lower_arm` into `upper_arm` on Low/Mid 4 GB tiers. NEVER add rigidbodies to hands, fingers, toes, jaw, twist bones, or dynamic springs!)*

### 9.2 Five Unbreakable Mobile Ragdoll Execution Laws

1. **Immediate System Shutoff on Death Frame:** On the exact frame Ragdoll activates:
   - `animator.enabled = false`
   - `rigBuilder.enabled = false`
   - `facialController.enabled = false`
   - `clothBridge.DisableForRagdoll()` (disables `Magica Cloth 2` immediately so cloth simulation never fights ragdoll impulses!)
   - `characterController.enabled = false` and disable all `8_Hurtbox` triggers.
2. **Velocity & Angular Clamp (Anti-Wall-Tunneling):** Clamp lethal knockback impulse strictly to **`<= 14.0 m/s` linear velocity** and **`<= 12.0 rad/s` angular velocity** (`CollisionDetectionMode.Discrete` on limbs, `ContinuousSpeculative` on `hips` ONLY).
3. **Physics Layer Isolation (`HeroRagdoll`):** Configure Unity's Physics Layer Matrix so `HeroRagdoll` collides **ONLY** with `6_WorldSolid` — **NEVER** with alive heroes (`7_PlayerCapsule`), `9_Projectile`, or other ragdolls!
4. **Hard `2.0 s` Settle & Kinematic Freeze:** Start a `2.0 s` coroutine on death; after `2.0 s` (or earlier if `hips.velocity.sqrMagnitude < 0.04f` for `0.35 s`), set every ragdoll `Rigidbody.isKinematic = true` and disable all ragdoll `Collider`s (`0.00 ms` mobile physics cost while corpse remains visible until dissolve/respawn!).
5. **Equipped Weapon Detach:** Either keep the weapon locked to `socket_hand_R` (zero extra physics body) OR drop **1** single convex `UCX_` weapon rigidbody (`<= 1.5 s` settle freeze).
