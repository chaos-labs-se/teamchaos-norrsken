# SO-101: kinematik och simulering

Läst 2026-12-04. Mål: kunna utveckla harness och agent mot en simulering innan vi får
tid på den riktiga armen, och sedan köra samma kod mot armen.

## Kort version

- Använd **MuJoCo** med den officiella modellen `so101_new_calib.xml`. Den finns
  nedladdad i [`sim-model/`](sim-model/) (19 MB) och laddas på Windows med en vanlig
  `pip install mujoco`. Vi har testat det.
- För IK på Windows: **mink** (MuJoCo-baserad) eller **ikpy** (ren Python, läser URDF).
  Båda testade, båda fungerar. LeRobots egen `RobotKinematics` bygger på `placo`, som
  saknar Windows-hjul på PyPI.
- "New calib" har nolläget i mitten av varje leds rörelseområde, vilket är samma
  konvention som LeRobot i gradläge (`use_degrees=True`). LeRobots egna exempel skickar
  gradvärden från armen rakt in i `so101_new_calib.urdf` efter `deg2rad`. Räkna ändå
  med några graders offset per led och verifiera tecken på riktiga armen.
- Isaac Sim / LeIsaac och ManiSkill är tunga (NVIDIA-GPU, Linux i praktiken) och
  inte värda det på 24 timmar.

## 1. Modellfilerna

Källa: TheRobotStudio/SO-ARM100, `Simulation/SO101`, commit `141aea7` (2026-11-20).
Licens Apache-2.0. Modellerna är genererade med onshape-to-robot från CAD i Onshape.

| Fil | Innehåll |
|---|---|
| `scene.xml` | MuJoCo-scen med golv och ljus, inkluderar `so101_new_calib.xml` |
| `so101_new_calib.xml` / `.urdf` | Följararmen, new calib (rekommenderad) |
| `so101_old_calib.xml` / `.urdf` | Följararmen, old calib |
| `so101_new_calib_camera.xml` / `.urdf` | New calib plus handledskamera |
| `so101_leader_new_calib.urdf` | Leader-armen, bara URDF |
| `assets/*.stl` | Meshar |

Saker att veta om filerna:

- URDF-filerna använder relativa meshsökvägar (`assets/...`), inte `package://`.
- Kollisionsmeshar för basen är borttagna (de gav problem i simulering och planering).
- Gripen är en roterande led i radianer i modellen, men i LeRobot är den linjär
  0 till 100 (0 = stängd, 100 = öppen). Det står uttryckligen i upstreams README att
  den mappningen inte finns i modellen.
- Servoparametrarna (`sts3215`-klassen) kommer från Open Duck Mini. Positionsförstärkningen
  `kp="998.22" kv="2.731"` är räknad för LeRobots P-koefficient 16, men är inte en 1:1
  avbildning av servot.
- **MuJoCo Menagerie** har en städad variant, `robotstudio_so101`, härledd från
  `so101_new_calib.xml`. Den har primitiva kollisionsgeometrier för grip och arm,
  kontaktparametrar för greppande och `scene_box.xml` med ett objekt. Bättre om vi vill
  simulera att armen faktiskt plockar upp något.

### Old calib mot new calib

| | Old calib | New calib |
|---|---|---|
| Nolläge | Armen helt utsträckt horisontellt | Mitten av varje leds rörelseområde |
| `shoulder_lift` | -190° till +10° | -100° till +100° |
| `elbow_flex` | -10° till +180° | -96.8° till +96.8° |
| `wrist_roll` | -160° till +160° | -157.2° till +162.8° |
| Övriga leder | Samma | Samma |

New calib matchar LeRobots kalibrering (se avsnitt 3). Använd den.

## 2. Leder och geometri

Ledgränser i `so101_new_calib.xml`, utlästa med MuJoCo 4.1.0:

| Led | Min (rad) | Max (rad) | Min (°) | Max (°) |
|---|---|---|---|---|
| `shoulder_pan` | -1.9199 | 1.9199 | -110.0 | 110.0 |
| `shoulder_lift` | -1.7453 | 1.7453 | -100.0 | 100.0 |
| `elbow_flex` | -1.6900 | 1.6900 | -96.8 | 96.8 |
| `wrist_flex` | -1.6581 | 1.6581 | -95.0 | 95.0 |
| `wrist_roll` | -2.7438 | 2.8412 | -157.2 | 162.8 |
| `gripper` | -0.1745 | 1.7453 | -10.0 | 100.0 |

`elbow_flex` har en kommentar i filen: "5-degree calibration offset applied to joint range".

Aktuatorer: en `position`-aktuator per led, samma namn som leden, `ctrlrange` lika med
ledgränserna, `forcerange` ±3.35. `ctrl` är alltså målvinkel i radianer.

Viktiga ramar:

- `baseframe` (site): robotens bas i origo.
- `gripperframe` (site i MJCF) / `gripper_frame_link` (URDF): verktygspunkten mellan
  gripfingrarna. Det är den ramen LeRobot använder för IK.

Geometri ur kinematikkedjan (mätt i MuJoCo vid q = 0, new calib). Ingen officiell
DH-tabell finns; dessa avstånd är vad modellen ger:

| Segment | Längd (ungefär) |
|---|---|
| Bas till `shoulder_pan`-axeln | x 0.039 m, z 0.062 m |
| `shoulder_pan` till `shoulder_lift` | cirka 0.054 m upp, 0.03 m fram |
| Överarm (`shoulder_lift` till `elbow_flex`) | 0.116 m (0.1126 och 0.028 i sidled) |
| Underarm (`elbow_flex` till `wrist_flex`) | 0.135 m (0.1349 och 0.0052) |
| `wrist_flex` till `wrist_roll` | 0.061 m |
| `wrist_roll` till `gripperframe` | cirka 0.098 m |

Vid q = 0 ligger `gripperframe` på (0.391, 0.000, 0.227) m i basramen: överarmen
pekar nästan rakt upp, underarmen rakt fram. Bekräftat lika i MJCF (MuJoCo) och URDF
(ikpy). Basens x-axel pekar framåt, z uppåt.

Tecken vi observerat i simuleringen: ett mål med positivt y (till vänster sett
bakifrån armen) gav **negativ** `shoulder_pan` i både mink och ikpy.

## 3. Simuleringens nolläge mot LeRobots kalibrering

Så räknar LeRobot (`lerobot/motors/motors_bus.py`, gradläge):

```
grader = (rå - mitt) * 360 / 4095,   mitt = (min + max) / 2
```

där `min` och `max` är de rå encodervärden som spelades in när man vred varje led
fram och tillbaka under `lerobot-calibrate`. Noll grader är alltså mitten av det
inspelade rörelseområdet, samma idé som new calib.

Fakta för SO-101-följaren i LeRobot (`so_follower`):

- `use_degrees: bool = True` är standard (för bakåtkompatibilitet). Annars används
  `RANGE_M100_100` (-100 till 100).
- `gripper` är alltid `RANGE_0_100`.
- `wrist_roll` kalibreras som full-turn-motor (hela encoderområdet).

LeRobots exempel `examples/so100_to_so100_EE` skickar armens gradvärden rakt in i
`RobotKinematics(urdf_path="./SO101/so101_new_calib.urdf", target_frame_name="gripper_frame_link")`,
som bara gör `np.deg2rad`. LeRobot behandlar alltså LeRobot-grader som URDF-vinklar,
utan teckenbyte och utan offset.

LeIsaac (Isaac Sim) gör en linjär mappning från `RANGE_M100_100` till ledgränserna,
också utan teckenbyte. Gripen mappas där 0..100 till -10°..100°.

Startmappning för vår harness:

```python
import numpy as np
JOINTS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll"]

def lerobot_to_sim(obs: dict) -> np.ndarray:
    q = [np.deg2rad(obs[f"{j}.pos"]) for j in JOINTS]
    g = obs["gripper.pos"]                      # 0..100
    q.append(np.deg2rad(-10 + g * 110 / 100))   # till -10°..100°, som LeIsaac
    return np.array(q)
```

Varför verifiera ändå:

- Mitten av det inspelade området beror på hur långt personen vred leden under
  kalibreringen. Några graders offset per led är normalt, och den som kalibrerar
  armen på plats är inte vi.
- Vi hittade ingen officiell källa som garanterar att tecknen stämmer för varje led.

Verifieringsrutin på riktiga armen (10 minuter):

1. Läs `get_observation()` i viloläget och i "L-läget" (överarm upp, underarm fram).
   L-läget ska ge ungefär 0 på `shoulder_lift`, `elbow_flex`, `wrist_flex`.
2. Rör en led i taget några tiotal grader och jämför riktning med samma värde i
   MuJoCo-viewern.
3. Lägg in en offset och ett tecken per led i harnessens config om något avviker.

## 4. Kinematik (FK och IK)

| Alternativ | Läser | Windows | Kommentar |
|---|---|---|---|
| **mink** | MJCF via MuJoCo | Ja, testat | Differentiell IK med QP. Respekterar ledgränser. Samma modell som simuleringen. |
| **ikpy** | URDF | Ja, testat (ren Python) | Enkel, numerisk. Bra för "punkt till ledvinklar". |
| LeRobot `RobotKinematics` | URDF via `placo` | Nej på PyPI | `placo` och `pin` har bara Linux- och macOS-hjul. Kör i WSL om vi vill använda det. Installeras med `pip install "lerobot[kinematics]"`. |
| Pinocchio | URDF | Inte via PyPI-hjul | Kraftfullt men tungt. Ej testat här. |
| MuJoCo för hand | MJCF | Ja | `mj_jacSite` plus egen dämpad minstakvadrat-loop. Fungerar men mink gör det åt oss. |

Armen har 5 leder före gripen. Full 6-DoF-pose går inte att nå generellt, så be IK om
position plus ungefärlig orientering (till exempel gripen pekar nedåt) med låg vikt
på orienteringen.

### mink (testat, fel 0.0 mm)

```python
import numpy as np, mujoco, mink

m = mujoco.MjModel.from_xml_path("docs/SO101-documentation/sim-model/so101_new_calib.xml")
cfg = mink.Configuration(m)
task = mink.FrameTask("gripperframe", "site", position_cost=1.0, orientation_cost=0.0)
task.set_target(mink.SE3.from_translation(np.array([0.25, 0.10, 0.05])))
limits = [mink.ConfigurationLimit(m)]
for _ in range(300):
    v = mink.solve_ik(cfg, [task], 0.01, "daqp", limits=limits)
    cfg.integrate_inplace(v, 0.01)
print(np.degrees(cfg.q))  # cirka [-25.4 -13.9 34.2 38.9 0.5 0.0]
```

QP-lösaren `daqp` följer med mink. `quadprog` gör det inte.

### ikpy (testat)

```python
import numpy as np, ikpy.chain

chain = ikpy.chain.Chain.from_urdf_file(
    "docs/SO101-documentation/sim-model/so101_new_calib.urdf",
    base_elements=["base_link"],
    active_links_mask=[False, True, True, True, True, True, False],
)
q = chain.inverse_kinematics([0.25, 0.10, 0.05])
print(np.degrees(q[1:6]))  # cirka [-25.6 -11.7 30.6 42.4 7.5]
```

Kedjan blir `shoulder_pan ... wrist_roll, gripper_frame_joint`. Gripen ingår inte.
ikpy varnar för en `axis` på en fast led i URDF:en; varningen är ofarlig.

### LeRobot RobotKinematics (Linux/WSL)

```python
from lerobot.model.kinematics import RobotKinematics
kin = RobotKinematics(
    urdf_path="sim-model/so101_new_calib.urdf",
    target_frame_name="gripper_frame_link",
    joint_names=["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll"],
)
T = kin.forward_kinematics(joint_pos_deg)       # 4x4, indata i grader
q = kin.inverse_kinematics(current_deg, T_target)
```

## 5. Simuleringsalternativ

### MuJoCo (rekommenderas)

Installation och visning, PowerShell, venv utanför repot:

```powershell
uv venv $env:TEMP\so101-venv -p 3.12
uv pip install -p $env:TEMP\so101-venv mujoco mink ikpy
& $env:TEMP\so101-venv\Scripts\python -m mujoco.viewer --mjcf docs\SO101-documentation\sim-model\scene.xml
```

Testat 2026-12-04: `mujoco` 4.1.0 installerades på några sekunder, venv 287 MB.
I viewern finns reglage för varje aktuator under "Control".

Styra från kod, med fönster:

```python
import time, numpy as np, mujoco, mujoco.viewer

m = mujoco.MjModel.from_xml_path("docs/SO101-documentation/sim-model/scene.xml")
d = mujoco.MjData(m)
with mujoco.viewer.launch_passive(m, d) as v:
    d.ctrl[:] = np.deg2rad([0, -30, 30, 60, 0, 20])   # pan, lift, elbow, wrist_flex, roll, gripper
    while v.is_running():
        mujoco.mj_step(m, d)
        v.sync()
        time.sleep(m.opt.timestep)
```

Kamerabild till agenten: `mujoco.Renderer(m, 480, 640)`, sedan
`renderer.update_scene(d, camera=...)` och `renderer.render()`. Lägg in en egen
`<camera>` ovanför bordet i en egen scenfil som inkluderar `so101_new_calib.xml`, så
får vi samma vy som den riktiga överkameran.

För plocka-upp-scener: använd Menageries `robotstudio_so101/scene_box.xml`
(`git clone https://github.com/google-deepmind/mujoco_menagerie`), som har bättre
kollisioner för gripen.

Upplägg för harnessen: ett gemensamt interface (`get_observation()`,
`send_action()` med samma nycklar som LeRobot, `shoulder_pan.pos` osv. i grader) med
två implementationer, `MujocoArm` och `LeRobotArm`. Mappningen i avsnitt 3 ligger i
`MujocoArm`.

### Isaac Sim / Isaac Lab

- **LeIsaac** (LightwheelAI): teleoperation av SO-101 i Isaac Lab, datainsamling,
  konvertering till LeRobot-dataset. Kräver NVIDIA-GPU, CUDA 12.8, Python 3.11,
  Isaac Sim 5.x. Installation enligt deras docs:

  ```bash
  conda create -n leisaac python=3.11 && conda activate leisaac
  conda install -c "nvidia/label/cuda-12.8.1" cuda-toolkit
  pip install -U torch==2.7.0 torchvision==0.22.0 --index-url https://download.pytorch.org/whl/cu128
  pip install 'leisaac[isaaclab] @ git+https://github.com/LightwheelAI/leisaac.git#subdirectory=source/leisaac' --extra-index-url https://pypi.nvidia.com
  python scripts/environments/teleoperation/teleop_se3_agent.py --task=LeIsaac-SO101-PickOrange-v0 --teleop_device=keyboard
  ```

  Scenen (kök med apelsiner) och `so101_follower.usd` laddas ner separat från deras
  release v0.1.0. Källinstallationen använder `apt`, alltså Linux.
- **NVIDIA "Train an SO-101 Robot From Sim-to-Real With NVIDIA Isaac"**: kurs med
  Isaac Lab, GR00T och Cosmos, kod i `isaac-sim/Sim-to-Real-SO-101-Workshop`. Docker
  med GPU och X11, alltså Linux.
- **Isaac for Healthcare SO-ARM Starter**: gym-miljö `Isaac-SOARM101-v0`.

Bedömning: bra för syntetisk data och snygga renderingar, för tungt för oss.

### ManiSkill

ManiSkill 3 har en inbyggd robot `so100` (6 DoF, kontrollers `pd_joint_pos`,
`pd_joint_delta_pos`, `pd_joint_target_delta_pos`). Vi hittade ingen inbyggd `so101`.
`StoneT2000/lerobot-sim2real` tränar visuella policyer för SO100 i ManiSkill och
hänvisar till `aalmuzairee/squint` för SO-101. Byggt för GPU-parallell RL-träning,
inte vårt problem. Windows-stöd ej verifierat.

### LeRobot-simmiljöer och gym-hil

LeRobots sim-extras (`aloha`, `pusht`, `libero`, `metaworld`, `hilserl`) innehåller
ingen SO-101-miljö. `gym-hil` (används av `lerobot[hilserl]`) är MuJoCo-miljöer med
Franka Panda. LeRobot EnvHub kan ladda LeIsaac-uppgifter, men då krävs Isaac ändå.

### Genesis

Vi hittade inget officiellt SO-101-exempel för Genesis. Genesis kan i princip ladda
URDF/MJCF, men ingen testad väg.

### Community-repon med SO-101 i MuJoCo

Det finns flera små repon (till exempel `isaka1022/so101-sim2real`,
`vinay-venkatraman/SO101-Robotics-Lab`), men inga med större spridning. Behandla dem
som inspiration, inte som beroenden. Den officiella modellen plus 100 rader egen
kod räcker för oss.

## 6. Rekommendation för 24 timmar på Windows

1. MuJoCo, `scene.xml` från `sim-model/`, venv med `mujoco mink ikpy`. Igång på
   under 10 minuter.
2. Bygg harnessens gemensamma interface och `MujocoArm` först. Agenten pratar bara
   med interfacet.
3. Lägg en överkamera i scenen och låt agenten få renderade bilder, så att
   perceptionskedjan också kan testas utan arm.
4. IK med mink i sim. På armen: samma IK mot samma modell, mata ut grader till
   LeRobot.
5. Första armtiden: verifieringsrutinen i avsnitt 3, sedan kamerakalibrering.

## 7. Kamera till robot (överkamera och bord)

Bordet är ett plan, så en **homografi** räcker för att gå från pixel till bordets
(x, y) i robotens basram. Höjden z väljer vi själva (bordshöjd plus halva objektets höjd).

ArUco-homografi:

1. Fäst fyra ArUco-markörer (`cv2.aruco.DICT_4X4_50`) på bordet på kända positioner i
   robotens basram. Mät dem med linjal från basens mitt, eller kör gripen till varje
   markör och läs FK.
2. Detektera med `cv2.aruco.ArucoDetector(dictionary).detectMarkers(img)`.
3. `H, _ = cv2.findHomography(pixel_pts, table_xy_pts)`.
4. Pixel till bord: `cv2.perspectiveTransform(np.array([[[u, v]]], np.float32), H)`.

Om kameran har mycket linsdistorsion: kalibrera intrinsics först med schackbräde
(`cv2.calibrateCamera`) och kör `cv2.undistortPoints` före homografin.

Om vi behöver 3D (objekt på olika höjder): **hand-eye-kalibrering**, varianten
eye-to-hand eftersom kameran sitter fast. Sätt en markör på gripen, flytta armen till
10 till 20 poser, läs gripens pose med FK och markörens pose med `cv2.solvePnP`, och
lös med `cv2.calibrateRobotWorldHandEye` (eller `cv2.calibrateHandEye` med
inverterade poser). Mer jobb och känsligt för FK-fel, så välj homografi om möjligt.

Samma kalibrering kan testas i MuJoCo: lägg markörtexturer på bordet i scenen och
kör pipelinen på renderade bilder.

## Källor

- SO-ARM100, Simulation/SO101: https://github.com/TheRobotStudio/SO-ARM100/tree/main/Simulation/SO101
- Nedladdad commit: https://github.com/TheRobotStudio/SO-ARM100/tree/141aea7bcac2744d92998e30268c413202a56f96/Simulation/SO101
- MuJoCo Menagerie, robotstudio_so101: https://github.com/google-deepmind/mujoco_menagerie/tree/main/robotstudio_so101
- LeRobot `motors_bus.py` (gradläge): https://github.com/huggingface/lerobot/blob/main/src/lerobot/motors/motors_bus.py
- LeRobot SO-följare: https://github.com/huggingface/lerobot/tree/main/src/lerobot/robots/so_follower
- LeRobot `RobotKinematics`: https://github.com/huggingface/lerobot/blob/main/src/lerobot/model/kinematics.py
- LeRobot EE-exempel: https://github.com/huggingface/lerobot/blob/main/examples/so100_to_so100_EE/teleoperate.py
- LeRobot SO-101-docs: https://huggingface.co/docs/lerobot/so101
- LeIsaac: https://github.com/LightwheelAI/leisaac och https://lightwheelai.github.io/leisaac/
- LeIsaac, mappning sim och LeRobot: https://github.com/LightwheelAI/leisaac/blob/main/source/leisaac/leisaac/utils/robot_utils.py
- NVIDIA SO-101 sim-to-real-kurs: https://docs.nvidia.com/learning/physical-ai/sim-to-real-so-101/latest/07-calibrating-so101.html
- NVIDIA workshop-repo: https://github.com/isaac-sim/Sim-to-Real-SO-101-Workshop
- Isaac for Healthcare SO-ARM Starter: https://isaac-for-healthcare.github.io/workflows/so_arm_starter
- ManiSkill SO100: https://maniskill.readthedocs.io/en/latest/robots/so100/index.html
- lerobot-sim2real: https://github.com/StoneT2000/lerobot-sim2real
- gym-hil: https://github.com/huggingface/gym-hil
- mink: https://github.com/kevinzakka/mink
- ikpy: https://github.com/Phylliade/ikpy
- placo på PyPI (hjul): https://pypi.org/project/placo/
- MuJoCo Python-docs: https://mujoco.readthedocs.io/en/stable/python.html
- OpenCV ArUco: https://docs.opencv.org/4.x/d5/dae/tutorial_aruco_detection.html
- OpenCV hand-eye: https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html
