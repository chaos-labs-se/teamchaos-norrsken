# LeRobot: installation och CLI för SO-101

> **Obs:** när followern sitter på Atech-kortet (se `08-atech-moderkort.md`) pratar LeRobot inte med armen. Det här gäller när servokabeln sitter i Waveshare-kortet, och för leader-armen.

Läst 2026-12-04.

Verifierat mot källkoden i `huggingface/lerobot`:

- Senaste release: **v0.7.0** (PyPI, 2026-11-05).
- `main` vid commit `56d1c5b` (2026-12-03), `pyproject.toml` säger `0.7.1` (ej släppt).
- Allt som rör SO-101 (robotklass, motorbuss, kameror, kalibrering, `lerobot-calibrate`, `lerobot-setup-motors`) är identiskt mellan v0.7.0 och `main`. Enda skillnaden i `lerobot-teleoperate` gäller LeKiwi/composite-teleop.

## Viktigt att veta först

- **Python 3.12 eller nyare** krävs (`requires-python = ">=3.12"`, sedan v0.5.0).
- SO-100 och SO-101 delar nu kod: `lerobot.robots.so_follower` och `lerobot.teleoperators.so_leader`. Typnamnen `so101_follower` och `so101_leader` finns kvar på CLI:n.
- Sedan v0.7.0 pratar LeRobot med Feetech-servona via **rustypot** (Rust-bibliotek från Pollen Robotics), inte via Feetechs `scservo_sdk`. Extran `feetech` installerar `rustypot` och `pyserial`.
- Alla CLI-verktyg heter `lerobot-*` (entry points i `pyproject.toml`). De gamla `python lerobot/scripts/...`-kommandona i äldre guider gäller inte längre.

## Installation

### Rekommendation för oss (Windows-laptops)

Conda (miniforge) är enklast på Windows eftersom `ffmpeg` då kommer med i miljön.

```powershell
# 1. Installera miniforge: https://conda-forge.org/download/ (Windows-installer)
conda create -y -n lerobot python=3.12
conda activate lerobot

# 2. ffmpeg behövs bara för dataset/video (lerobot-record, replay av dataset)
conda install ffmpeg -c conda-forge

# 3. LeRobot med Feetech-stöd och hårdvaruverktyg
pip install "lerobot[feetech,hardware]==0.7.0"

# Valfritt:
pip install "lerobot[core_scripts]==0.7.0"     # record/replay/visualisering (dataset + hardware + viz)
pip install "lerobot[intelrealsense]==0.7.0"   # RealSense-kameror
```

Notera:

- I PowerShell: använd dubbla citattecken runt `"lerobot[...]"`. Docs visar `'lerobot[feetech]'` som är bash-syntax.
- Lås versionen (`==0.7.0`) så att alla i laget kör samma API. LeRobot bryter API mellan minor-versioner.
- `pip install lerobot` utan extras ger bara kärnan (torch, opencv, draccus m.m.). Utan `feetech` saknas `rustypot`, utan `hardware` saknas `pynput`/`deepdiff`. `lerobot-calibrate` och `lerobot-teleoperate` anger själva i sin docstring att de kräver `lerobot[hardware]`.
- På Windows ger PyPI en CPU-build av torch. Det räcker för vår harness (ingen träning).

### Med uv i stället

```powershell
uv python install 3.12
uv venv --python 3.12
.venv\Scripts\activate
uv pip install "lerobot[feetech,hardware]==0.7.0"
```

Docs markerar uv-vägen som "PyTorch >= 2.10 only" eftersom TorchCodec då kan länka mot ett systeminstallerat `ffmpeg`. På Windows måste ni i så fall själva lägga `ffmpeg` i PATH (t.ex. `winget install ffmpeg`, ej verifierat mot LeRobot). Behövs bara om ni spelar in dataset.

### Från källkod (om vi behöver patcha)

```powershell
git clone https://github.com/huggingface/lerobot.git
cd lerobot
git checkout v0.7.0
pip install -e ".[feetech,hardware]"
```

### Windows-specifikt

- **Portar** heter `COM3`, `COM4` osv. `lerobot-find-port` listar dem via `pyserial` (`list_ports.comports()`). Alternativt: Enhetshanteraren, "Portar (COM och LPT)".
- **USB-drivrutin:** styrkortet (Waveshare/Feetech bus servo adapter) har ett USB-serie-chip (ofta CH340/CH343). Syns ingen COM-port, installera chipets drivrutin. Inte verifierat i LeRobot-docs, erfarenhetsmässigt vanligt.
- **Waveshare-kort:** båda jumprarna ska stå på kanal `B` (USB), enligt SO-101-docs.
- **Radbrytning i kommandon:** docs använder bash `\`. I PowerShell: skriv på en rad eller använd backtick `` ` `` i slutet av raden.
- **JSON/dict-argument** (`--robot.cameras=...`): lägg hela värdet i enkla citattecken i PowerShell, se exempel nedan.
- **OpenCV på Windows:** LeRobot sätter `OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS=0` automatiskt före import av cv2. `lerobot-find-cameras` provar index 0 till 59 (på Linux skannas `/dev/video*`).
- **Timing:** `precise_sleep` i LeRobot sover grovt och spinner sista millisekunderna på Windows/macOS, så loopar på 30 till 60 Hz fungerar.
- **WSL:** fungerar men USB måste kopplas in via `usbipd`, och docs kräver då `evdev`. Kör hellre native Windows för armen.
- **Kinematik (`placo`)** har inga Windows-wheels på PyPI (kontrollerat för placo 0.9.15, som LeRobot kräver `<0.9.16`). `lerobot[kinematics]` går alltså troligen inte att installera på Windows. Se `03-python-api.md`.

## Arbetsflöde för en ny arm

Ordningen är: hitta port, sätt motor-ID (en gång per arm, oftast redan gjort på plats), kalibrera, teleoperera eller styr från kod.

### 1. `lerobot-find-port`

```powershell
lerobot-find-port
```

Skriptet listar portarna, ber dig dra ur USB-kabeln till armen och trycka Enter, och skriver sedan ut den port som försvann (t.ex. `COM5`). Koppla in igen efteråt. Gör en gång per arm (leader och follower får olika portar).

### 2. `lerobot-setup-motors` (sätt ID och baudrate)

Behövs bara för nya motorer eller motorer från en annan robot. Armarna på hackathonet är troligen redan klara, **kör inte detta i onödan**.

```powershell
lerobot-setup-motors --robot.type=so101_follower --robot.port=COM5
lerobot-setup-motors --teleop.type=so101_leader --teleop.port=COM6
```

Vad som händer (från `SerialMotorsBus.setup_motors`):

- Går från sista motorn till första: `gripper` (ID 6), `wrist_roll` (5), `wrist_flex` (4), `elbow_flex` (3), `shoulder_lift` (2), `shoulder_pan` (1).
- För varje motor: "Connect the controller board to the '<motor>' motor only and press enter." Motorn ska vara **ensam** på bussen.
- Motorn söks över alla baudrates, får sitt ID och baudrate 1 000 000 skrivet till EEPROM, och verifieras med en ping.

### 3. `lerobot-calibrate`

```powershell
lerobot-calibrate --robot.type=so101_follower --robot.port=COM5 --robot.id=chaos_follower
lerobot-calibrate --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=chaos_leader
```

`--robot.id` / `--teleop.id` är namnet på kalibreringsfilen. Samma id måste användas i alla senare kommandon och i koden.

Proceduren (från `SOFollower.calibrate` och `SerialMotorsBus.record_calibration`):

1. Finns redan en fil för detta id frågar skriptet: "Press ENTER to use provided calibration file associated with the id ..., or type 'c' and press ENTER to run calibration". Enter skriver filens värden till motorerna (torque av) och avslutar.
2. Annars: torque slås av, alla motorer sätts i `position`-läge.
3. "Move the joints to the middle of their range of motion and press ENTER". Håll armen i mittläget (se ASCII-bilden som skrivs ut, och kalibreringsvideon i SO-101-docs). Varje motors `Homing_Offset` sätts så att nuvarande läge blir halvvarv (2047 av 4096 steg).
4. "Move [...] sequentially through their entire ranges of motion". Rör varje led (utom `wrist_roll`) genom hela sitt rörelseomfång. En live-tabell visar MIN/POS/MAX. Tryck Enter när du är klar.
5. `wrist_roll` registreras inte, den får hela encodern (0 till 4095).
6. `Homing_Offset`, `Min_Position_Limit` och `Max_Position_Limit` skrivs till motorernas EEPROM, och en JSON-fil sparas.

En motor som inte rörts ger felet "Some motors have the same min and max values".

**Var filerna hamnar:**

```
%USERPROFILE%\.cache\huggingface\lerobot\calibration\robots\so_follower\<id>.json
%USERPROFILE%\.cache\huggingface\lerobot\calibration\teleoperators\so_leader\<id>.json
```

Sökvägen byggs som `HF_LEROBOT_CALIBRATION / "robots" / robot.name / f"{id}.json"`. Notera att mappnamnet är klassens `name`, som nu är `so_follower` respektive `so_leader`, **inte** `so101_follower`. Äldre guider och äldre versioner använde `so101_follower`-mappar, så filer från en äldre installation måste flyttas.

Styr platsen med:

- miljövariabeln `HF_LEROBOT_CALIBRATION` (eller `HF_LEROBOT_HOME`, eller `HF_HOME`),
- eller per enhet: `--robot.calibration_dir=<mapp>` / `calibration_dir=` i config.

**Filformat** (en post per motor, värden i råa encodersteg):

```json
{
    "shoulder_pan": {"id": 1, "drive_mode": 0, "homing_offset": -12, "range_min": 760, "range_max": 3320},
    "...": "..."
}
```

**Återanvända kalibrering:**

- Kalibreringen finns på två ställen: i motorernas EEPROM och i JSON-filen. Värdena måste stämma överens, annars blir normaliserade positioner fel.
- Arrangören har troligen redan kalibrerat armarna. Be om deras JSON-fil och lägg den under `...\robots\so_follower\<id>.json` på varje laptop. Lägg den gärna i vårt repo och peka ut den med `calibration_dir`.
- Delas armen med andra lag kan någon ha kalibrerat om den. Vid `connect()` jämförs fil och motorer. Skiljer de sig får du Enter-frågan ovan, Enter skriver vår fil till motorerna. Kör `lerobot-calibrate` med vårt id och tryck Enter för att återställa "vår" kalibrering innan vi kör.

### 4. `lerobot-teleoperate`

```powershell
lerobot-teleoperate --robot.type=so101_follower --robot.port=COM5 --robot.id=chaos_follower --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=chaos_leader
```

Med kamera och visualisering (Rerun):

```powershell
lerobot-teleoperate `
  --robot.type=so101_follower --robot.port=COM5 --robot.id=chaos_follower `
  --robot.cameras='{ top: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30} }' `
  --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=chaos_leader `
  --display_data=true
```

Nyckelflaggor (`TeleoperateConfig`):

| Flagga | Default | Betydelse |
|---|---|---|
| `--fps` | `60` | Loopfrekvens |
| `--teleop_time_s` | `None` (oändligt) | Avsluta efter N sekunder |
| `--display_data` | `false` | Visa data live |
| `--display_mode` | `rerun` | `rerun` eller `foxglove` (ws://127.0.0.1:8765) |
| `--robot.max_relative_target` | `None` | Säkerhetstak för hur långt ett steg får gå, se 03-python-api.md |
| `--robot.use_degrees` | `true` | Leder i grader i stället för -100..100 |
| `--robot.disable_torque_on_disconnect` | `true` | Torque av vid avslut, armen faller |

Loopen: läs observation från follower, läs leaderns position, skicka den som action till follower. Leadern har torque av hela tiden.

### 5. `lerobot-find-cameras`

```powershell
lerobot-find-cameras            # alla
lerobot-find-cameras opencv     # bara OpenCV/webbkameror
lerobot-find-cameras realsense  # bara RealSense
```

Flaggor: `--output-dir` (default `outputs/captured_images`), `--record-time-s` (default 2.0), `--warmup-s` (default 1). Skriptet listar kamerorna med id och standardprofil och sparar testbilder, så att ni kan se vilket index som är vilken kamera.

### 6. Kamerakonfiguration

Kameror är en dict `namn -> config` på robot-configen. På CLI skrivs den som YAML/JSON-liknande sträng. `width`, `height` och `fps` är **obligatoriska** när kameran sitter på en robot (`RobotConfig.__post_init__` kastar annars).

**OpenCV** (`type: opencv`, `OpenCVCameraConfig`):

| Fält | Default | Kommentar |
|---|---|---|
| `index_or_path` | krävs | Index (0, 1, ...) eller sökväg/videofil |
| `fps`, `width`, `height` | `None` | Krävs på robot |
| `color_mode` | `rgb` | `rgb` eller `bgr` |
| `rotation` | `0` | `0`, `90`, `180`, `-90` |
| `warmup_s` | `1` | Läser bilder i N s vid connect |
| `fourcc` | `None` | T.ex. `"MJPG"` för högre fps |
| `backend` | `0` (ANY) | Windows: `1400` (MSMF) eller `700` (DSHOW) |

**RealSense** (`type: intelrealsense`, `RealSenseCameraConfig`, kräver `lerobot[intelrealsense]`):

| Fält | Default | Kommentar |
|---|---|---|
| `serial_number_or_name` | krävs | Serienummer (se `lerobot-find-cameras realsense`) |
| `fps`, `width`, `height` | `None` | Alla tre eller ingen |
| `use_rgb` / `use_depth` | `True` / `False` | Minst en måste vara på |
| `color_mode`, `rotation`, `warmup_s` | som OpenCV | |
| `exposure`, `gain`, `white_balance` | `None` | Fasta värden stänger av auto |

Exempel med två kameror (PowerShell):

```powershell
--robot.cameras='{ top: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30, fourcc: MJPG}, depth: {type: intelrealsense, serial_number_or_name: "233522074606", width: 640, height: 480, fps: 30, use_depth: true} }'
```

Med `use_depth: true` får observationen en extra nyckel `<namn>_depth`.

### 7. `lerobot-record` och `lerobot-replay` (översikt)

Träning och dataset beskrivs i en annan fil. Kort:

```powershell
lerobot-record `
  --robot.type=so101_follower --robot.port=COM5 --robot.id=chaos_follower `
  --robot.cameras='{ top: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30} }' `
  --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=chaos_leader `
  --dataset.repo_id=<hf_user>/<dataset> --dataset.single_task="Pick the red cube" `
  --dataset.num_episodes=10 --dataset.episode_time_s=30 --dataset.reset_time_s=10 `
  --dataset.push_to_hub=false --display_data=true
```

- Kräver `lerobot[core_scripts]` och `ffmpeg`.
- Viktiga `--dataset.*`-fält: `repo_id`, `single_task`, `fps` (30), `episode_time_s` (60), `reset_time_s` (60), `num_episodes` (50), `video` (true), `push_to_hub` (true), `root`, `streaming_encoding`.
- `--resume=true` fortsätter ett befintligt dataset.
- Tangenter under inspelning: piltangenter och Escape, eller `n` / `r` / `q`.
- `lerobot-record` gör bara datainsamling. Att köra en tränad policy görs nu med `lerobot-rollout`.

```powershell
lerobot-replay --robot.type=so101_follower --robot.port=COM5 --robot.id=chaos_follower --dataset.repo_id=<hf_user>/<dataset> --dataset.episode=0
```

`lerobot-replay` spelar upp actions från en episod (`--dataset.fps` default 30). Bra för att testa att armen gör samma sak som vid inspelningen.

### Andra användbara verktyg

- `lerobot-find-joint-limits`: teleoperera och logga ledgränser och end-effector-gränser. Kräver URDF och placo (fungerar alltså troligen inte native på Windows).
- `lerobot-info`: skriver ut versioner, bra vid felsökning.

## Där docs och kod inte stämmer

| Docs säger | Koden säger |
|---|---|
| SO-101-sidan: "install the Feetech SDK" | Extran `feetech` installerar `rustypot` + `pyserial`, inget Feetech-SDK |
| Docs-exemplen använder `'lerobot[feetech]'` | Fungerar i bash, i PowerShell behövs `"..."` |
| SO-101-sidan nämner bara `feetech`-extran | `lerobot-calibrate`/`-teleoperate` kräver även `hardware` enligt sin docstring |
| CLI-docstrings visar ofta `so100_follower` | Samma klass som `so101_follower` (`SOFollower`) |
| `use_degrees`-kommentaren: "Set to True for backward compatibility" | Default är redan `True` |
| Äldre guider: kalibrering i `.../robots/so101_follower/` | Nu `.../robots/so_follower/` |

## Källor

- https://github.com/huggingface/lerobot (commit `56d1c5b`, 2026-12-03, och tagg `v0.7.0`)
- https://github.com/huggingface/lerobot/releases
- https://pypi.org/project/lerobot/
- https://github.com/huggingface/lerobot/blob/main/pyproject.toml
- https://github.com/huggingface/lerobot/blob/main/docs/source/installation.mdx
- https://github.com/huggingface/lerobot/blob/main/docs/source/so101.mdx
- https://github.com/huggingface/lerobot/blob/main/docs/source/cameras.mdx
- https://github.com/huggingface/lerobot/tree/main/src/lerobot/scripts
- https://github.com/huggingface/lerobot/blob/main/src/lerobot/robots/robot.py
- https://github.com/huggingface/lerobot/blob/main/src/lerobot/motors/motors_bus.py
- https://github.com/huggingface/lerobot/tree/main/src/lerobot/cameras
- https://huggingface.co/docs/lerobot/so101
- https://pypi.org/project/placo/ (inga Windows-wheels)
- https://pypi.org/project/rustypot/ (Windows-wheels för cp312/cp313)
