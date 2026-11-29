# Kalyeah Facial Rigging, Asymmetric BlendShapes, Visemes & Real-Time Eye Pipeline (v4.0)

> **Purpose:** Complete Blender 5.2.2 LTS → Unity URP Mobile specification for **expressive *VALORANT* / *ZZZ*-grade hero faces**—covering L/R asymmetric BlendShapes, 6-to-12 lip-sync visemes, zero-clipping spherical blink engineering, single-mesh opaque gameplay eyes vs. Lobby glossy corneas, watertight mouth interiors, wrap exclusion masks, and the drop-in `KalyeahFacialController.cs`.
>
> **Version:** Kalyeah `v4.0.0` · **Target SMR:** `SK_Hero_Body` exclusively (`Blend Shape Normals = Import`) · **Materials:** `<= 2` opaque in Gameplay (`2K ASTC 4×4` dedicated upgrade in Lobby).

---

## 1. Facial Architecture & Topology Laws (Strategy A+)

Under Strategy A+, **one single `LOD0` head mesh** serves both 6v6 combat and full-screen Hero Select / MVP close-ups—driven by LOD culling and material/controller switches rather than modeling two heads.

| Requirement | Gameplay Match (6v6 Mobile) | Hero Select / Lobby / MVP | Enforcement Gate |
| :--- | :--- | :--- | :--- |
| **Target Mesh** | `SK_Hero_Body_LOD0` (`<= 15 m`) | Same `SK_Hero_Body_LOD0` | BlendShapes ONLY on `SK_Hero_Body` |
| **BlendShape Normals** | `ModelImporterNormals.Import` | `ModelImporterNormals.Import` | Preserves custom normals on GearHair |
| **Eye Architecture** | Single-mesh opaque (in `M_Hero_Body`) | Optional Lobby Cornea Dome (`+1` mat) | Keeps 6v6 heroes at `<= 2` materials |
| **Eye Texture Budget** | `2K` Body Atlas (`ASTC 5×5` Base/MAES) | `2K` Lobby Atlas (`ASTC 4×4`) | Face/Eye TD = `1.5–1.85×` midbody |
| **Active Facial Eval** | Blink + Combat Shout + Eye Aim (`< 15 m`) | Full Gaze + Micro-Saccades + Visemes | Auto-disabled at `LOD1/LOD2` (`> 15 m`) |
| **Face Topology Rules** | Tindall concentric loops (`16`-radial lids) | Identical quad flow | `0` n-gons, `0` Val>=6 star poles |

**Facial Loop & Weight Rules:**
1. **Concentric Loops (Brian Tindall Topology):** Author a clean **`16`-edge concentric orbicularis oculi mask** around each eye (3 nested rings minimum for crisp eyelid crease folding), concentric **orbicularis oris rings** around the lips, and a continuous **nasolabial fold loop** linking nostril wing to chin—preventing shading pinch during wide shouts.
2. **Lip Separation in Neutral Rest Pose:** Keep upper and lower lip centerlines separated by a hairline **`0.8–1.2 mm` micro-gap** (invisible at `1 m`, cleanly sealed when closed) so `kalyeah_wrap_template.py` and automatic weight transfer NEVER weld the upper lip to the lower lip!
3. **Rigid Single-Bone Eyes:** Weight left and right eyeball shells **`1.0`** exclusively to `eye_L` and `eye_R` (`0.0` influence from `head` or `jaw`) so eyeballs rotate as perfect spheres without stretching into ellipsoids.

---

## 2. Complete L/R Asymmetric BlendShape & Lip-Sync Viseme Contract

Kalyeah `v4.0` upgrades v3.1's 8 symmetric morphs into a **16-shape Core Asymmetric Expression Set** (split automatically from symmetric master sculpts via `scripts/kalyeah_facial_blendshapes.py`) plus a modular **6-to-12 Viseme Set** for voice lines and MVP cinematics.

### 2.1 Core 16 L/R Expression & Core Viseme BlendShapes (`SK_Hero_Body`)

Matches `resources/kalyeah_spec.json` (`facial_rig_contract.shapes_16_lr_and_visemes`) identically:

| # | Canonical Shape Key Name | L/R Split | Primary Purpose & Combat / Lobby Trigger | Driver Coupling |
| :-: | :--- | :---: | :--- | :--- |
| **1–2** | `Blink_Half_L`, `Blink_Half_R` | Asymmetric | Mid-arc blink waypoint (`t = 0.5`) tangent over cornea dome | Auto-blink stage 1 (clears cornea!) |
| **3–4** | `Blink_Full_L`, `Blink_Full_R` | Asymmetric | Complete lid seal (`t = 1.0`, `0.2 mm` lash contact) | Auto-blink stage 2 / wink / KO |
| **5–6** | `Brow_Angry_L`, `Brow_Angry_R` | Asymmetric | Furrowed inner brow + glabella compression (combat focus) | Primary fire / ult / fierce glare |
| **7–8** | `Brow_Up_L`, `Brow_Up_R` | Asymmetric | Raised outer/inner brow (confidence, curiosity, emote) | Lobby idle / quizzical smirk |
| **9–10** | `Mouth_Smile_L`, `Mouth_Smile_R` | Asymmetric | Zygomaticus corner lift + subtle lower-lid cheek squint | Asymmetric *VALORANT* smirk (`L=0.7, R=0.15`) |
| **11–12** | `Mouth_Frown_L`, `Mouth_Frown_R` | Asymmetric | Depressor anguli corner pull (hit-flinch, pain, focus) | Damage reaction / heavy exertion |
| **13** | `Viseme_AA` | Midline | Open vowel ("ah") + wide battle-cry lip retraction | Paired with `jaw` bone (`18°–28°`) |
| **14** | `Viseme_EE` | Midline | Wide horizontal vowel stretch ("ee") | Paired with `jaw` bone (`5°–8°`) |
| **15** | `Viseme_OO` | Midline | Forward rounded pucker ("oo") | Paired with `jaw` bone (`10°–14°`) |
| **16** | `Viseme_FV` | Midline | Lower lip tucked smoothly under upper incisor edge ("f/v") | Paired with `jaw` bone (`2°–4°`) |

*(Optional combat/expressive extras: `Mouth_Shout`, `Jaw_Drop_Corrective`, `Eye_Wide_L/R`, and legacy v3.1 symmetric names `Blink_Half/Full`, `Brow_Angry/Up`, `Mouth_Smirk/Open/Shout`, `Jaw_Drop` can be auto-split via `kalyeah_facial_blendshapes.py --split-lr`.)*

### 2.2 Full Lip-Sync Viseme Contract (4 Core + 6 Extended Lobby/VO Visemes)

Never drive wide open mouths with BlendShapes alone—linear morphs collapse chin volume and detach lower teeth! Always pair **`jaw` bone rotation** with lightweight lip-shaping viseme BlendShapes (`kalyeah_spec.json` `shapes_16_lr_and_visemes` + `extended_lobby_visemes`):

| Tier | Viseme Key | Phonemes (IPA / English) | `jaw` Bone Pitch | Lip & Tongue Silhouette Target |
| :---: | :--- | :--- | :---: | :--- |
| **Core** | `Viseme_AA` | `ɑ`, `æ` ("**ah**", "f**a**ther") | `18°–24°` | Open oval mouth, relaxed corners, visible upper teeth |
| **Core** | `Viseme_EE` | `i`, `ɪ`, `e` ("**ee**", "s**ee**") | `5°–8°` | Wide horizontal corner stretch, narrow vertical aperture |
| **Core** | `Viseme_OO` | `u`, `oʊ` ("**oo**", "g**o**") | `10°–14°` | Tight forward lip pucker/funnel (`+4–6 mm` forward `-Y`) |
| **Core** | `Viseme_FV` | `f`, `v` ("**f**ire", "**v**ault") | `2°–4°` | Lower lip tucked smoothly under upper incisor edge |
| **Lobby +6** | `Viseme_Sil` | Silence / neutral rest | `0°` | Relaxed closed lips (`0.8 mm` internal seam) |
| **Lobby +6** | `Viseme_MBP` | `m`, `b`, `p` ("**m**ove", "**b**ang") | `0°` | Firm pressed lip seal with subtle inward roll |
| **Lobby +6** | `Viseme_CH` | `tʃ`, `dʒ`, `ʃ` ("**ch**arge", "**sh**") | `6°–8°` | Flared square trumpet lips showing clenched teeth edges |
| **Lobby +6** | `Viseme_TH` | `θ`, `ð` ("**th**ere", "**th**row") | `4°–6°` | Tongue tip peeks cleanly between parted front teeth |
| **Lobby +6** | `Viseme_SS` | `s`, `z` ("**s**pike", "**z**one") | `2°–3°` | Narrow horizontal grin with teeth nearly touching |
| **Lobby +6** | `Viseme_U` | `ʊ`, `ʌ`, `ə` ("b**oo**k", "c**u**t") | `8°–12°` | Relaxed mid-rounded lip opening (bridges `AA` ↔ `OO`) |

---

## 3. Solving Linear Blink Cornea-Clipping (Two Approved Solutions)

A single linear BlendShape from `Basis` (open) to `Blink_Full` (closed) moves upper-eyelid vertices along a **straight chord** that slices straight through the spherical cornea at `t = 0.50` (`1.5–2.8 mm` poke-through!). Kalyeah bans single-key linear blinks and enforces one of two zero-clip architectures:

```text
   Open Lid (t=0.0)                      Spherical Cornea Surface
       o  -----------------\                  .-''''-.
       |  \  LINEAR CHORD   \  <-- CLIPS!   .'        '.
       |   \  (FORBIDDEN)    \             /   EYEBALL  \
       |    \                 *  Half     |    CENTER    |
       |     \               /  (t=0.5)    \   (pivot)  /
       v      \             /               '.        .'
   Closed Lid  +-----------*  Full (t=1.0)    '-....-'
```

### 3.1 Decision Matrix: Progressive Morph vs. Eyeball-Pivot Eyelid Bones

| Criterion | Solution A: Progressive `Blink_Half → Blink_Full` *(Default)* | Solution B: Eyeball-Pivot Eyelid Bones *(Showcase Opt-In)* |
| :--- | :--- | :--- |
| **Deform Bone Cost** | **`0` extra bones** (`62`-bone base; leaves full `12` spring slots!) | **`+4` bones** (`eyelid_upper/lower_L/R` → `66` base; leaves `<= 9` springs) |
| **BlendShape Cost** | Uses `4` shapes (`Blink_Half_L/R`, `Blink_Full_L/R`) | `0` blink shapes (optional crease corrective only) |
| **Arc Precision** | Piecewise 2-segment tangent arc (`>= 0.5 mm` cornea clearance) | Exact mathematical spherical rotation around eye center |
| **Gaze-Follow Coupling** | Approximate (blend `0.0–0.35` `Blink_Half` on look-down) | **Exact** (`upper_lid` rotates `+55%` of eye pitch, `lower_lid` `+20%`) |
| **LOD1 / LOD2 Cost** | Automatically zeroed when LOD1 strips BlendShapes | Collapsed cleanly onto `head` at LOD1/LOD2 |
| **Recommended For** | All standard 6v6 heroes & compact kid rigs (`base_kid`) | Narrative/heroic Showcase leads with heavy close-up cinematics |

### 3.2 Solution A Math: Piecewise Triangle Weight Curve (Zero Cornea Clip)

For normalized blink closure `b` in `[0.0, 1.0]`:
- **`w_half(b)`** = `clamp(1.0 - abs(2.0 * b - 1.0), 0.0, 1.0)` → peaks at **`1.0`** when `b = 0.5`, returns to **`0.0`** at `b = 0.0` and `b = 1.0`.
- **`w_full(b)`** = `clamp(2.0 * b - 1.0, 0.0, 1.0)` → stays `0.0` for `b <= 0.5`, ramps linearly `0.0 → 1.0` across `b = 0.5..1.0`.
- **QA Gate (`kalyeah_facial_blendshapes.py`):** Samples `b` at `[0.25, 0.50, 0.75, 1.00]` and asserts every upper/lower eyelid rim vertex maintains radial distance `>= eyeball_radius + 0.0005 m` (`0.5 mm` minimum positive clearance).

### 3.3 Solution B Rigging Spec: Exact Eyeball-Pivot Eyelid Bones

1. Snap Blender's 3D Cursor to the exact geometric center of the `eye_L` eyeball sphere (`Shift+S → Cursor to Selected`).
2. Create `eyelid_upper_L` and `eyelid_lower_L` (children of `head`) with their **heads at the exact eyeball center** and tails pointing straight forward (`-Y`) to the upper/lower lid margins (roll = `0°`, local `+X` horizontal pitch axis). Mirror identically for `_R`.
3. Paint smooth concentric falloff weights across the `16`-radial eyelid rings (`1.0` at lash line → `0.5` at crease → `0.0` at orbital brow/cheekbone) with `0.0` weight bleeding onto the eyeball itself.

---

## 4. Gameplay Single-Mesh Opaque Eyes vs. Lobby Glossy Dual-Shell Eyes

`kalyeah_spec.json` locks every 6v6 hero to **`<= 2` opaque gameplay materials** (`M_Hero_Body` + `M_Hero_GearHair`) so 12 heroes stay at `24` draw calls on mobile TBDR GPUs. Adding a transparent cornea material in combat would burn `+12` alpha-blended draw calls and break early-Z occlusion. Kalyeah reconciles both worlds cleanly:

### 4.1 Gameplay Mode (Default — `0` Extra Materials, `0` Alpha Overdraw)

1. **Single-Mesh Opaque Eyeball:** Author the eyeball as a clean `16×10` UV sphere (`~280` tris/eye) merged into `SK_Hero_Body` and textured directly inside `M_Hero_Body` (`2048²` atlas, dedicated `384×192` or `512×256` eye island at `1.85×` TD).
2. **Painted Stylized Depth + Crisp Cornea Highlight (`_MAESMap`):**
   - **Sclera (`_BaseMap`):** Keep luminance **`200–225` sRGB** (NEVER flat `#FFFFFF`!) and paint a soft cool slate-violet (`(0.42, 0.44, 0.62)`) upper-eyelid cast-shadow gradient across the top `25%` of the eyeball.
   - **Iris (`_BaseMap`):** Crisp dark limbal outer ring → deep shadowed upper iris → **bright luminous lower-iris bounce crescent** (fakes internal corneal refraction at zero shader cost!) + subtle painted key specular catchlight.
   - **Wet Gloss Mask (`_MAESMap.G`):** Paint the iris + exposed sclera island at **`Smoothness = 0.94`** (`Roughness = 0.06`, `Metallic = 0.0`) while keeping adjacent eyelid skin matte (`0.36`). Unity URP's stylized GGX specular (`specPow = exp2(10 * 0.94 + 1)`) automatically renders a razor-sharp real-time moving specular highlight across the eyeball as the hero turns!

### 4.2 Lobby / Hero Select Mode (Showcase Dual-Shell Upgrade)

On the **Hero Select / MVP Lobby Stage** (where only 1–6 heroes render under the `URP_Lobby` tier with dedicated `2048² ASTC 4×4` textures):
- Enable an optional child mesh **`SK_Hero_EyeCornea_Lobby`** (disabled/stripped from combat prefabs!) containing:
  1. **Convex Outer Cornea Shell (`+0.6 mm` offset, `~120` tris/eye):** Rendered with a lightweight single-pass `Premultiply` specular-only URP shader (pure cubemap/main-light specular reflection + grazing Fresnel, `ZWrite Off`, `0` albedo diffuse).
  2. **Subtle Tearline Meniscus Strip (`~24` tris/eye):** Along the lower lash rim (`Smoothness = 0.96`) catching crisp rim light in `32–40°` portrait lenses.
- **Hard Strip Rule:** `KalyeahCIValidator.cs` rejects any combat gameplay prefab (`PF_Hero_*_Gameplay`) that leaves `SK_Hero_EyeCornea_Lobby` active or exceeds `2` opaque materials.

---

## 5. Mouth-Bag, Teeth, Tongue & Wrap Exclusion-Mask Contract

### 5.1 Interior Mouth Topology & Anti-Glow Shading

1. **Watertight Mouth Bag:** Extrude the inner lip ring backward into a closed low-poly cavity (`~160–220` tris) so camera angles during `Mouth_Shout` never see through the neck.
2. **Anti-Neon-Mouth Law (`_MAESMap.R` AO Masking):**
   - Paint the entire mouth bag interior with **`_MAESMap.R` (AO) = `0.10–0.15`**, **`_MAESMap.G` (Smoothness) = `0.25`**, and warm dark maroon-plum albedo (`48–68` sRGB).
   - Because `Kalyeah_StylizedHero_URP` masks View-Space Fresnel Rim by `ao` (`rim *= ao`), low AO inside the mouth guarantees **enemy red / ally blue team rims NEVER glow inside an open shouting mouth!**
3. **Teeth & Tongue Rigging:**
   - **Upper Teeth Arch (`~110` tris):** Curved graphic ribbon (minimal subtle incisor notches—never hyper-detailed 32 individual gums!); weighted **`1.0`** to `head`.
   - **Lower Teeth Arch (`~90` tris) + Stylized Tongue (`~80` tris):** Weighted **`1.0`** to `jaw` (optional `20%` tip falloff if tongue pokes for `Vis_TH`). Never let lip vertices pull teeth out of the gums.

### 5.2 Mandatory Vertex-Group Exclusion Masks (`kalyeah_wrap_template.py`)

When `kalyeah_wrap_template.py` projects a canonical template onto a bare-body high-poly sculpt (which has closed lips/eyelids and no interior mouth cavity), unrestricted BVH `find_nearest` projection would collapse interior vertices straight onto the exterior face! All canonical templates (`kalyeah_base_{kid,agile,heavy}.blend`) lock these **5 exact exclusion vertex groups** declared in `kalyeah_spec.json` (`no_wrap_*` is also recognized as a compatible prefix alias):

| Exclusion Vertex Group | Protected Vertices | Behavior During `kalyeah_wrap_template.py` |
| :--- | :--- | :--- |
| `excl_eyeballs` | Left & right eyeball spheres (`eye_L/R`) | RBF affine transform ONLY (`0%` BVH shrinkwrap; stays spherical!) |
| `excl_mouth_bag` | Inner oral cavity behind inner lip seam | RBF warp ONLY (`0%` BVH shrinkwrap; stays recessed inside head) |
| `excl_teeth` | Upper & lower teeth arches | RBF warp ONLY (`0%` BVH shrinkwrap; preserves arch width) |
| `excl_tongue` | Entire tongue mesh | RBF warp ONLY (`0%` BVH shrinkwrap) |
| `excl_tight_fingers` | Inner inter-digital finger webbing & tight gaps | RBF warp + `25%` damped BVH blend (prevents finger fusion) |

---

## 6. Drop-In Unity Runtime Controller (`KalyeahFacialController.cs`)

Zero-allocation mobile runtime component driving progressive zero-clip blinks (or optional pivot eyelid bones), natural micro-saccade gaze, combat-vs-lobby LOD throttling, and viseme/combat-shout blending. Attach to the hero root prefab (`PF_Hero_<Name>`).

```csharp
using UnityEngine;

namespace Kalyeah.Character
{
    /// <summary>
    /// Mobile-optimized facial controller for Kalyeah v4.0 Generic rigs.
    /// Supports progressive Blink_Half -> Blink_Full (zero cornea clip) OR
    /// eyeball-pivot eyelid bones, natural micro-saccades, gaze tracking,
    /// combat-shout/viseme blending, and automatic LOD/distance throttling.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class KalyeahFacialController : MonoBehaviour
    {
        public enum FacialTier { LobbyShowcase, CombatNear, DisabledFar }

        [Header("References")]
        [SerializeField] private SkinnedMeshRenderer bodySmr;
        [SerializeField] private Transform headBone;
        [SerializeField] private Transform eyeLeftBone;
        [SerializeField] private Transform eyeRightBone;
        [SerializeField] private Transform jawBone;

        [Header("Optional Eyeball-Pivot Eyelid Bones (Solution B)")]
        [SerializeField] private bool useEyelidPivotBones = false;
        [SerializeField] private Transform upperLidL;
        [SerializeField] private Transform upperLidR;
        [SerializeField] private Transform lowerLidL;
        [SerializeField] private Transform lowerLidR;
        [SerializeField] private float upperLidClosedPitchDeg = 38f;
        [SerializeField] private float lowerLidClosedPitchDeg = -10f;

        [Header("LOD & Combat/Lobby Throttling")]
        [SerializeField] private bool isLobbyMode = false;
        [SerializeField] private float combatDisableDistanceM = 15.0f;
        [SerializeField] private GameObject lobbyCorneaShell;

        [Header("Auto-Blink Timing")]
        [SerializeField] private float minBlinkInterval = 2.8f;
        [SerializeField] private float maxBlinkInterval = 6.0f;
        [SerializeField] private float blinkCloseSec = 0.07f;
        [SerializeField] private float blinkOpenSec = 0.11f;

        [Header("Gaze & Micro-Saccades")]
        [SerializeField] private Transform lookTarget;
        [SerializeField] private float maxEyeYawDeg = 24f;
        [SerializeField] private float maxEyePitchDeg = 14f;
        [SerializeField] private float gazeSmoothSpeed = 14f;
        [SerializeField] private float saccadeMaxDeg = 1.8f;

        // Cached BlendShape indices (-1 if absent)
        private int _idxBlinkHalfL = -1, _idxBlinkHalfR = -1;
        private int _idxBlinkFullL = -1, _idxBlinkFullR = -1;
        private int _idxMouthShout = -1, _idxBrowAngryL = -1, _idxBrowAngryR = -1;
        private int _idxJawCorrective = -1;

        private Quaternion _eyeLRest, _eyeRRest;
        private Quaternion _uLidLRest, _uLidRRest, _lLidLRest, _lLidRRest;
        private Vector2 _currentEyeAngles;
        private Vector2 _saccadeOffset;
        private float _nextBlinkTime, _blinkTimer = -1f, _nextSaccadeTime;
        private float _combatShoutWeight, _angryWeight;
        private Transform _mainCam;

        private void Awake()
        {
            CacheBlendShapes();
            if (eyeLeftBone)  _eyeLRest = eyeLeftBone.localRotation;
            if (eyeRightBone) _eyeRRest = eyeRightBone.localRotation;
            if (upperLidL)    _uLidLRest = upperLidL.localRotation;
            if (upperLidR)    _uLidRRest = upperLidR.localRotation;
            if (lowerLidL)    _lLidLRest = lowerLidL.localRotation;
            if (lowerLidR)    _lLidRRest = lowerLidR.localRotation;

            _nextBlinkTime = Time.time + Random.Range(minBlinkInterval, maxBlinkInterval);
            _nextSaccadeTime = Time.time + Random.Range(0.4f, 1.4f);
            if (lobbyCorneaShell) lobbyCorneaShell.SetActive(isLobbyMode);
        }

        private void CacheBlendShapes()
        {
            if (!bodySmr || !bodySmr.sharedMesh) return;
            Mesh m = bodySmr.sharedMesh;
            _idxBlinkHalfL    = FindShape(m, "Blink_Half_L", "Blink_Half");
            _idxBlinkHalfR    = FindShape(m, "Blink_Half_R", "Blink_Half");
            _idxBlinkFullL    = FindShape(m, "Blink_Full_L", "Blink_Full");
            _idxBlinkFullR    = FindShape(m, "Blink_Full_R", "Blink_Full");
            _idxMouthShout    = m.GetBlendShapeIndex("Mouth_Shout");
            _idxBrowAngryL    = FindShape(m, "Brow_Angry_L", "Brow_Angry");
            _idxBrowAngryR    = FindShape(m, "Brow_Angry_R", "Brow_Angry");
            _idxJawCorrective = FindShape(m, "Jaw_Drop_Corrective", "Jaw_Drop");
        }

        private static int FindShape(Mesh m, string primary, string fallback)
        {
            int idx = m.GetBlendShapeIndex(primary);
            return idx >= 0 ? idx : m.GetBlendShapeIndex(fallback);
        }

        public void SetCombatEmotion(float shout01, float angry01)
        {
            _combatShoutWeight = Mathf.Clamp01(shout01);
            _angryWeight = Mathf.Clamp01(angry01);
        }

        public void SetLobbyMode(bool lobby)
        {
            isLobbyMode = lobby;
            if (lobbyCorneaShell) lobbyCorneaShell.SetActive(lobby);
        }

        private void LateUpdate()
        {
            if (!bodySmr || !bodySmr.isVisible) return;

            FacialTier tier = EvaluateTier();
            if (tier == FacialTier.DisabledFar) return;

            float dt = Time.deltaTime;
            float blink01 = StepAutoBlink(dt);
            ApplyBlink(blink01);

            if (tier == FacialTier.LobbyShowcase)
            {
                StepMicroSaccades();
                ApplyEyeGaze(dt, includeSaccades: true);
            }
            else
            {
                ApplyEyeGaze(dt, includeSaccades: false);
            }

            ApplyCombatExpressions();
        }

        private FacialTier EvaluateTier()
        {
            if (isLobbyMode) return FacialTier.LobbyShowcase;
            if (!_mainCam && Camera.main) _mainCam = Camera.main.transform;
            if (!_mainCam) return FacialTier.CombatNear;

            float distSq = (_mainCam.position - transform.position).sqrMagnitude;
            return distSq > (combatDisableDistanceM * combatDisableDistanceM)
                ? FacialTier.DisabledFar
                : FacialTier.CombatNear;
        }

        private float StepAutoBlink(float dt)
        {
            if (_blinkTimer < 0f)
            {
                if (Time.time >= _nextBlinkTime) _blinkTimer = 0f;
                else return 0f;
            }
            _blinkTimer += dt;
            float total = blinkCloseSec + blinkOpenSec;
            if (_blinkTimer >= total)
            {
                _blinkTimer = -1f;
                _nextBlinkTime = Time.time + Random.Range(minBlinkInterval, maxBlinkInterval);
                return 0f;
            }
            return _blinkTimer <= blinkCloseSec
                ? Mathf.SmoothStep(0f, 1f, _blinkTimer / blinkCloseSec)
                : Mathf.SmoothStep(1f, 0f, (_blinkTimer - blinkCloseSec) / blinkOpenSec);
        }

        private void ApplyBlink(float b)
        {
            if (useEyelidPivotBones && upperLidL && upperLidR)
            {
                // Solution B: True spherical rotation + subtle eye-pitch gaze follow
                float gazeFollow = Mathf.Clamp(_currentEyeAngles.y * 0.55f, -6f, 12f);
                float uPitch = Mathf.Lerp(gazeFollow, upperLidClosedPitchDeg, b);
                float lPitch = Mathf.Lerp(_currentEyeAngles.y * 0.20f, lowerLidClosedPitchDeg, b);
                upperLidL.localRotation = _uLidLRest * Quaternion.Euler(uPitch, 0f, 0f);
                upperLidR.localRotation = _uLidRRest * Quaternion.Euler(uPitch, 0f, 0f);
                if (lowerLidL) lowerLidL.localRotation = _lLidLRest * Quaternion.Euler(lPitch, 0f, 0f);
                if (lowerLidR) lowerLidR.localRotation = _lLidRRest * Quaternion.Euler(lPitch, 0f, 0f);
                return;
            }

            // Solution A: Progressive Blink_Half -> Blink_Full triangle wave (ZERO cornea clip!)
            float wHalf = Mathf.Clamp01(1f - Mathf.Abs(2f * b - 1f)) * 100f;
            float wFull = Mathf.Clamp01(2f * b - 1f) * 100f;
            SetShape(_idxBlinkHalfL, wHalf);
            if (_idxBlinkHalfR != _idxBlinkHalfL) SetShape(_idxBlinkHalfR, wHalf);
            SetShape(_idxBlinkFullL, wFull);
            if (_idxBlinkFullR != _idxBlinkFullL) SetShape(_idxBlinkFullR, wFull);
        }

        private void StepMicroSaccades()
        {
            if (Time.time < _nextSaccadeTime) return;
            _nextSaccadeTime = Time.time + Random.Range(0.45f, 1.85f);
            _saccadeOffset = new Vector2(
                Random.Range(-saccadeMaxDeg, saccadeMaxDeg),
                Random.Range(-saccadeMaxDeg * 0.6f, saccadeMaxDeg * 0.6f));
        }

        private void ApplyEyeGaze(float dt, bool includeSaccades)
        {
            if (!headBone || !eyeLeftBone || !eyeRightBone) return;
            Vector2 targetAngles = Vector2.zero;
            if (lookTarget)
            {
                Vector3 localDir = headBone.InverseTransformPoint(lookTarget.position);
                if (localDir.z > 0.05f)
                {
                    float yaw   = Mathf.Atan2(localDir.x, localDir.z) * Mathf.Rad2Deg;
                    float pitch = -Mathf.Atan2(localDir.y, localDir.z) * Mathf.Rad2Deg;
                    targetAngles.x = Mathf.Clamp(yaw, -maxEyeYawDeg, maxEyeYawDeg);
                    targetAngles.y = Mathf.Clamp(pitch, -maxEyePitchDeg, maxEyePitchDeg);
                }
            }
            if (includeSaccades) targetAngles += _saccadeOffset;
            float smoothT = 1f - Mathf.Exp(-gazeSmoothSpeed * dt);
            _currentEyeAngles = Vector2.Lerp(_currentEyeAngles, targetAngles, smoothT);

            Quaternion eyeRot = Quaternion.Euler(_currentEyeAngles.y, _currentEyeAngles.x, 0f);
            eyeLeftBone.localRotation  = _eyeLRest * eyeRot;
            eyeRightBone.localRotation = _eyeRRest * eyeRot;
        }

        private void ApplyCombatExpressions()
        {
            SetShape(_idxMouthShout, _combatShoutWeight * 100f);
            SetShape(_idxBrowAngryL, _angryWeight * 100f);
            if (_idxBrowAngryR != _idxBrowAngryL) SetShape(_idxBrowAngryR, _angryWeight * 100f);

            // Auto-drive cheek/nasolabial corrective when jaw opens > 15 deg
            if (_idxJawCorrective >= 0 && jawBone)
            {
                float jawPitch = Mathf.DeltaAngle(0f, jawBone.localEulerAngles.x);
                float corr01 = Mathf.InverseLerp(12f, 30f, Mathf.Abs(jawPitch));
                SetShape(_idxJawCorrective, corr01 * 100f);
            }
        }

        private void SetShape(int idx, float weight0to100)
        {
            if (idx >= 0) bodySmr.SetBlendShapeWeight(idx, weight0to100);
        }
    }
}
```
