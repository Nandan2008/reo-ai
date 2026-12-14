# Reo AI Core & HUD Design Specification

> **Aesthetic Reference:** Holographic AI Sphere Core (REO / Cinematic Golden Hologram)
> **Target:** Reo Desktop Autonomous Operating HUD (`reo/hud/index.html`)  
> **Color Standard:** Incandescent Golden Amber (`#ffa726` / `#ffc77a` / `#ffeb99` / `#d97706` / HSL hue 38°)  
> **Author:** Antigravity Engineering  

---

## 1. Vision & Holographic Core Architecture

The central visual identity of Reo is modelled directly on the volumetric **3D Holographic AI Sphere**:
1. **Volumetric 3D Spherical Coordinate Projection:**
   - Real-time perspective 3D projection (`x, y, z` &rarr; `yaw, pitch, roll` &rarr; screen space `px, py` with depth attenuation `(z + 1) / 2`).
   - True depth sorting: foreground rings, nodes, and motes are bright, sharp, and thick; background elements fade into softer atmospheric amber glow.
2. **Spherical Holographic Elements:**
   - **Latitude Cross-Sections:** 9 concentric horizontal slice rings spanning from polar caps to the equator, rotating with subtle gyroscopic wobble.
   - **Equatorial Stator Fins:** 36 radial tick bars protruding from the equator ring in 3D projection, simulating mechanical armature guidance rings.
   - **Meridian Longitude Arcs:** Great circle sweeps passing through the poles across varying azimuthal angles.
   - **Gyroscopic Orbital Bands:** 5 tilted great circle data bands with segmented dashed tracks counter-rotating at varying inclinations.
   - **Constellation Synapse Nodes:** 140+ glowing golden vertices distributed across the sphere surface with independent micro-pulse frequencies.
   - **Swirling Gravitational Motes:** 260 volumetric golden dust particles orbiting around and within the spherical shell.
   - **Luminous Vortex Singularity:** Central incandescent golden eye with rotating spiral ribbons, four diagonal anamorphic lens flare filaments, and radial volumetric bloom.
   - **Sonic Waveform Halo:** Outer 52-bar audio frequency halo expanding and contracting dynamically with speech and microphone activity.

---

## 2. Color Palette (Strictly Preserved from Reference Photo)

| Token Name | Hex / CSS Value | Role |
| :--- | :--- | :--- |
| `--holo-gold-core` | `#ffeb99` | Incandescent central singularity & peak flare highlights |
| `--holo-gold-bright` | `#ffc77a` | Primary foreground node sparks & active wireframe rings |
| `--holo-gold-accent` | `#ffa726` | Primary Reo brand accent, status badges, and button fills |
| `--holo-gold-deep` | `#d97706` | Deep volumetric hologram bloom and stator windings |
| `--holo-edge` | `rgba(255, 167, 38, 0.22)` | Glass card borders, dividers, and chrome frame |
| `--holo-edge-bright` | `rgba(255, 167, 38, 0.55)` | Active focus rim, hover border highlights |
| `--holo-gold-dim` | `rgba(255, 167, 38, 0.12)` | Chip backgrounds, subtle halos |
| `--holo-gold-glow` | `rgba(255, 167, 38, 0.42)` | Core text glow and ambient box shadows |
| `--bg` | `#04070a` | Deep obsidian canvas base |
| `--bg-mesh` | `radial-gradient(ellipse at 50% 50%, #1c1105 0%, #04070a 85%)` | Warm holographic backdrop horizon |

> **Color Invariance Rule:** The color hue remains **strictly locked** to `38°` (Golden Amber) across all states (`IDLE`, `LISTENING`, `THINKING`, `SPEAKING`). System state is conveyed through rotation rate, core pulsation frequency, and waveform dynamics rather than changing the hue.

---

## 3. Keyboard Shortcuts & Frictionless Controls

| Shortcut | Action |
| :--- | :--- |
| <kbd>Ctrl</kbd> + <kbd>K</kbd> | Focus command input capsule |
| <kbd>Esc</kbd> | Toggle Fullscreen / Windowed mode |
| <kbd>Ctrl</kbd> + <kbd>Q</kbd> | Gracefully quit application |
| <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>R</kbd> | Push-to-talk voice activation |
| **📋 Copy Button** | On each message bubble, click to copy full text with visual `✓` confirmation |
| **CLEAR Button** | In transmission log header, purges log history instantly |
