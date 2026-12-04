# Kom igång: SO-101 och LeRobot

Testat 2026-12-04 på Ubuntu 24.04 (Python 3.12) med LeRobot 0.7.0 och
PyTorch 2.15 för CPU. Allt nedan är kört eller kontrollerat mot den
installerade koden, utom där det står "inte testat".

## Hårdvaran

- **Två SO-101.** Troligen ett par med en leader och en follower, men det är
  inte bekräftat. Så skiljer man dem åt: en **klo** med två käftar betyder
  follower (armen som rör sig), ett **handtag med avtryckare** betyder
  leader (armen man för med handen).
- Followern har 6 Feetech STS3215-servon (utväxling 1/345). Leadern har
  blandade utväxlingar så att den går lätt att föra.
- Varje arm har ett styrkort (motor bus-adapter) med USB till datorn och
  egen strömförsörjning. **Använd nätdelen som hörde till armen**, servona
  finns i flera spänningsvarianter.

Innan strömmen slås på: spänn fast basen i bordet och fäst lösa kablar längs
armen, annars fastnar de när lederna rör sig.

## 1. Installera

LeRobot kräver Python 3.12 eller senare. Ubuntu blockerar `pip install` i
systemets Python (`externally-managed-environment`), så vi kör en venv i
repot. `.venv/` är gitignorerad.

```bash
cd teamchaos-norrsken
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
```

### Linux utan NVIDIA-GPU (CPU)

Ta PyTorch från CPU-indexet först. Standardhjulen på PyPI är CUDA-byggen
och flera GB större.

```bash
pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
pip install 'lerobot[feetech,core_scripts]'
pip install --force-reinstall --no-deps --index-url https://download.pytorch.org/whl/cpu 'torchcodec>=0.3,<0.18'
```

Det sista steget behövs eftersom LeRobot drar in torchcodec från PyPI, som
är ett CUDA-bygge. Utan NVIDIA går det inte att ladda:
`OSError: Could not load this library: .../libtorchcodec_image.so`.

### Linux med NVIDIA-GPU eller Mac

```bash
pip install 'lerobot[feetech,core_scripts]'
```

PyPI:s Linux-hjul kräver NVIDIA-drivrutin 580.65 eller nyare. Med äldre
drivrutin: se avsnittet om CUDA-varianter i
[LeRobots installationsguide](https://huggingface.co/docs/lerobot/installation).
På Mac behövs Python 3.12 (till exempel via Homebrew). Mac inte testat av oss.

### IK (koordinatstyrning)

För att göra om x, y, z till ledvinklar behövs extran `placo-dep`.
Inte testat än.

```bash
pip install 'lerobot[placo-dep]'
```

### Kontroll

```bash
lerobot-info
```

Ska visa LeRobot 0.7.0, PyTorch och torchcodec utan fel.

## 2. Hitta porten

`lerobot-find-port` frågar efter Enter medan du drar ur USB-kabeln, så kör
den i en vanlig terminal med venv:en aktiverad. Ett skal som inte är
interaktivt, eller utan aktiverad venv, ger `command not found`.

```bash
source .venv/bin/activate
lerobot-find-port
```

- Linux: porten heter oftast `/dev/ttyACM0` (nästa arm `/dev/ttyACM1`).
- Mac: `/dev/tty.usbmodem...`.
- Linux-behörighet: kolla att du är med i gruppen `dialout` med `groups`.
  Annars `sudo usermod -aG dialout "$USER"` och logga ut och in igen.
- Syns ingen port alls: styrkortet saknar ström, kabeln är en ren
  laddkabel, eller kortet sitter inte i. Kolla med `lsusb`.

## 3. Kalibrera

Kalibreringen sparas i en fil som heter som armens id. **Använd samma id
överallt** och spara kalibreringen i repot, så slipper alla datorer
kalibrera om samma fysiska arm.

```bash
export HF_LEROBOT_CALIBRATION="$PWD/calibration"
FOLLOWER_PORT=/dev/ttyACM0
LEADER_PORT=/dev/ttyACM1
FOLLOWER_ID=chaos_follower
LEADER_ID=chaos_leader
```

```bash
lerobot-calibrate --robot.type=so101_follower --robot.port="$FOLLOWER_PORT" --robot.id="$FOLLOWER_ID"
```

```bash
lerobot-calibrate --teleop.type=so101_leader --teleop.port="$LEADER_PORT" --teleop.id="$LEADER_ID"
```

Så går det till: ställ armen med alla leder mitt i sina rörelseomfång, tryck
Enter, och för sedan varje led genom hela sitt omfång. Utan
`HF_LEROBOT_CALIBRATION` hamnar filerna i
`~/.cache/huggingface/lerobot/calibration/`. Committa `calibration/` när
armarna är kalibrerade.

## 4. Testa med teleoperation

Kräver både leader och follower. Flaggorna är kontrollerade mot
`lerobot-teleoperate --help`.

```bash
lerobot-teleoperate \
  --robot.type=so101_follower --robot.port="$FOLLOWER_PORT" --robot.id="$FOLLOWER_ID" \
  --teleop.type=so101_leader --teleop.port="$LEADER_PORT" --teleop.id="$LEADER_ID"
```

## 5. Styra followern från Python

Grunden för harnessen. Importen och konfigurationen är testade utan arm;
`connect` och rörelserna är inte testade än.

```python
from lerobot.robots.so_follower import SO101Follower, SOFollowerRobotConfig

config = SOFollowerRobotConfig(
    port="/dev/ttyACM0",
    id="chaos_follower",
    max_relative_target=5.0,  # max steg per anrop, i grader
)
robot = SO101Follower(config)
robot.connect()

obs = robot.get_observation()
# {"shoulder_pan.pos": ..., "shoulder_lift.pos": ..., "elbow_flex.pos": ...,
#  "wrist_flex.pos": ..., "wrist_roll.pos": ..., "gripper.pos": ...}

robot.send_action({"gripper.pos": 50.0})  # det räcker att skicka de leder man vill flytta
robot.disconnect()  # stänger av momentet, armen blir slapp
```

- Lederna anges i grader (`use_degrees=True` är standard), gripdonet 0-100.
- `max_relative_target` är en inbyggd säkerhetsgräns: varje `send_action`
  flyttar högst så många grader från nuvarande läge. För att nå ett mål
  längre bort skickar man samma mål i en loop tills armen är framme.
  Returvärdet är det som faktiskt skickades.
- `disconnect()` stänger av momentet. Håll i armen, annars faller den.

## Felsökning

| Symptom | Orsak och åtgärd |
|---|---|
| `externally-managed-environment` | Systemets Python, använd venv:en ovan |
| `lerobot-...: command not found` | Venv:en är inte aktiverad: `source .venv/bin/activate` |
| `Could not load this library: ...libtorchcodec...` | CUDA-bygget av torchcodec, byt till CPU-bygget (se steg 1) |
| Ingen `/dev/ttyACM*` | Styrkortet saknar ström, fel kabel, eller kortet sitter inte i |
| `Permission denied` på porten | Inte med i `dialout`, se steg 2 |
| `lerobot-find-port` hittar inte armen | Kommandot startades innan styrkortet kopplades in: listan "före" saknar porten. Avbryt och kör om, eller läs `/dev/serial/by-id/` direkt |
| Armen syns inte alls i `lsusb` | Ingen datakabel mellan styrkortet och laptopen (strömmen till servona räcker inte) |
| `atech build`: "PlatformIO CLI not found on PATH" | Venv:en är inte aktiverad: `source .venv/bin/activate` |
| Atech-kortet: inget servo svarar | Se [atech-hardvarutest.md](atech-hardvarutest.md): armmodulen måste sitta i port 4 |
