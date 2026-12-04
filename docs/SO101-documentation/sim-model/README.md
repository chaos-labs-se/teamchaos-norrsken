# SO-101 simuleringsmodell (kopia)

Hämtad 2026-12-04 från TheRobotStudio/SO-ARM100, mappen `Simulation/SO101`.

- Källa: https://github.com/TheRobotStudio/SO-ARM100/tree/141aea7bcac2744d92998e30268c413202a56f96/Simulation/SO101
- Commit: `141aea7bcac2744d92998e30268c413202a56f96` (main, 2026-11-20)
- Licens: Apache-2.0, se `LICENSE` (kopierad från repots rot). Filerna är oförändrade.
- Upstreams README ligger som `README-upstream.md`.

## Filer

| Fil | Vad |
|---|---|
| `scene.xml` | MuJoCo-scen (golv, ljus) som inkluderar `so101_new_calib.xml`. Börja här. |
| `so101_new_calib.xml` / `.urdf` | Följararmen, "new calib": nolläget är mitten av varje leds rörelseområde. Matchar LeRobot. |
| `so101_old_calib.xml` / `.urdf` | Äldre konvention: nolläget är armen helt utsträckt horisontellt. |
| `so101_new_calib_camera.xml` / `.urdf` | Som new calib plus handledskamera och fäste. |
| `so101_leader_new_calib.urdf` | Leader-armen (teleoperation). Ingen MJCF. |
| `joints_properties.xml` | Servoparametrar (STS3215), inbakade i MJCF-filerna. |
| `assets/` | STL-meshar (och Onshape `.part`-metadata). |

Totalt cirka 19 MB. Sökvägarna är relativa (`meshdir="assets"` resp. `assets/*.stl`),
så filerna laddas direkt från den här mappen.

Verifierat 2026-12-04 med `mujoco` 4.1.0 i en venv utanför repot: `scene.xml`,
`so101_old_calib.xml`, `so101_new_calib_camera.xml` och `so101_new_calib.urdf` laddas
med `mujoco.MjModel.from_xml_path`. Se `../04-kinematik-och-simulering.md`.
