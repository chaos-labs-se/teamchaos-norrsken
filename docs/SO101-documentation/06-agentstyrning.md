# Agentstyrning av SO-101 (Track 3, alternativ A)

Läst 2026-12-04.

Vad som redan finns där en LLM eller agent styr en SO-100/SO-101, hur de
översätter bild till koordinater, vilka delar vi kan låna, och en
rekommenderad arkitektur för vår harness. Bygger vidare på skissen i
`docs/track3-alt-a.md`. Alla projekt nedan är kontrollerade mot sina README
eller källkod samma dag.

## Sammanfattning

- **Ingen färdig lösning gör det vi vill.** De befintliga MCP-servrarna låter
  LLM:en flytta armen relativt ("upp 20 mm") och titta på bilder i en loop.
  Det är dyrt, långsamt och opålitligt för pick and place.
- **Det som fungerar bäst i praktiken** är Googles referensdemo: fast kamera,
  ChArUco-homografi till bordsplanet, VLM pekar ut en pixel, IK i MuJoCo, fasta
  höjder för hover och grepp. Det är i princip vår skiss.
- **LeRobot har redan det vi behöver längst ner i stacken:**
  `max_relative_target` (stegbegränsning per led), `RobotKinematics` (IK via
  placo mot SO-101-URDF), momentgräns på gripdonet och `disable_torque()`.
- **Rekommendation:** egen tunn harness med skills på kartesisk nivå
  (`locate`, `pick`, `place`), deterministisk perception först (färg/ArUco),
  VLM bara som reserv, säkerhetslager som agenten inte kan kringgå, och
  exponering via både CLI och MCP.

## 1. Befintliga projekt

### Översikt

| Projekt | Arm | Gränssnitt | Vision | Kinematik | Säkerhet | Status |
|---|---|---|---|---|---|---|
| [IliaLarchenko/robot_MCP](https://github.com/IliaLarchenko/robot_MCP) | SO-100/101, LeKiwi (arm) | MCP (stdio, SSE, HTTP) + CLI-agent | Kamerabilder skickas till LLM efter varje rörelse | Egen 2D-IK (upp/fram i mm) + direkta leddeltan | Avvisar mål utanför kalibrerat intervall, linjär interpolation | Bryts av nyare LeRobot, använd release v0.0.1 |
| [google-gemini/robotics-pointing-sample](https://github.com/google-gemini/robotics-pointing-sample) | SO-101 | Python-skript, interaktiv loop | Gemini pekar ut objekt i pixlar | ChArUco-homografi till bordet + MuJoCo-IK | Fasta höjder (hover 10 cm, 2 cm över bordet) | Arkiverat, men det bästa referensexemplet |
| [rokbenko/roboglot](https://github.com/rokbenko/roboglot) | SO-101 (enda riktiga roboten) + 9 mockar | Egen loop + 9 MCP-verktyg | Bilder till moln-LLM, detektor-text till lokal LLM | Ledrymd i grader | Allowlist av verb, budget på steg/tid/LLM-anrop, genomförbarhetsbedömning, `--dry-run`, Ctrl-C till viloläge | Aktivt, Apache-2.0 |
| [strands-labs/robots](https://github.com/strands-labs/robots) (`strands-robots`) | SO-100/101 m.fl., MuJoCo-tvilling | Strands Agents-verktyg (`robot.tool`, `sim.tool`) | Ej beskrivet i detalj | Policys (Python, ONNX, LeRobot-checkpoints) | "Safety manifest", safety chain, e-stop per robot | Aktivt, Apache-2.0 |
| [TitanSage02/so101-mcp](https://github.com/TitanSage02/so101-mcp) | SO-101 | MCP, 9 verktyg | Ingen (på roadmap) | Ledvinklar + sparade sekvenser (JSON) | Ingen (på roadmap) | Litet projekt, har mock-läge |
| [phospho-app/phospho-mcp-server](https://github.com/phospho-app/phospho-mcp-server) | Via phosphobot | MCP, 2 verktyg | `get_camera_frame` | Ingen; "pick" = uppspelning av inspelad episod | - | Demo |
| [phospho-app/phosphobot](https://github.com/phospho-app/phosphobot) | SO-100/101 primärt | REST-API (`/move/absolute` med x, y, z i cm) | Kamerastream | Inbyggd IK | - | Aktivt, MIT |
| [aadarshram/lerobot (LeX-O)](https://github.com/aadarshram/lerobot/tree/LeX-O_TicTacToe) | SO-101 | LLM väljer ruta, ACT utför | - | ACT-policy per ruta | - | Hackathonprojekt |
| [dgaida/robot_mcp](https://github.com/dgaida/robot_mcp) | Niryo Ned2, WidowX (ej SO) | FastMCP, 15 verktyg | Separat detektionstjänst, Redis | Robotens egen | - | Bra verktygsdesign att låna |

### IliaLarchenko/robot_MCP

Mest kända SO-101-MCP:n (följer en YouTube-video).

MCP-verktyg (från `mcp_robot_server.py`):

| Verktyg | Gör |
|---|---|
| `get_initial_instructions()` | Robotbeskrivning och instruktioner. Ska anropas först. |
| `get_robot_state()` | Ledstatus som JSON + JPEG från alla kameror |
| `move_robot(move_gripper_up_mm, move_gripper_forward_mm, tilt_gripper_down_angle, rotate_gripper_counterclockwise_angle, rotate_robot_left_angle)` | Relativa rörelser. Returnerar status + nya bilder efter 1 s. |
| `control_gripper(gripper_openness_pct)` | 0 = stängd, 100 = öppen |

Lärdomar från README och kod:

- Författarens ranking: "Claude is the best and GPT is not so good, Gemini is in between".
- **Kostnad:** varje steg skickar bilder. "Claude counts MCP images in input tokens". Visuell servo-loop via LLM blir dyr och långsam.
- Kartesiska rörelser bara i armens vertikala plan (upp/fram) plus basrotation; IK löser `shoulder_lift`/`elbow_flex`, handleden kompenseras för att hålla vinkeln.
- Mål utanför kalibrerat intervall **avvisas**, de klipps inte. Bra princip.
- Ledmappningen (`MOTOR_NORMALIZED_TO_DEGREE_MAPPING`) måste uppdateras efter varje omkalibrering.
- Svagheter i koden: startposition cachas (kan vara inaktuell), delvis utförda rörelser rapporteras som lyckade.
- Bryts mot nyare LeRobot. Läs som inspiration, kör inte som beroende.

### google-gemini/robotics-pointing-sample

Närmast vår plan. Flöde i `workshop.py`:

1. Anslut arm (LeRobot), kamera och Gemini-klient, ladda MuJoCo-modell av SO-101.
2. **Kalibrering:** hitta ett ChArUco-kort på bordet, beräkna homografi bild -> bordsplan, spara i `homography_calibration.npy`. Kortets hörn (ID 0) ligger på känt avstånd från robotbasen (`--board-origin`, default 0,29 m fram, 0,0525 m vänster).
3. **Loop:** ta en stillbild, användaren skriver t.ex. "blue block", Gemini returnerar objektets centrum i pixlar, homografin ger (X, Y) i robotens ram, IK i MuJoCo, rörelse: hem -> 10 cm ovanför -> 2 cm ovanför.

```bash
python workshop.py --api-key "$GEMINI_API_KEY" --port COM5 --robot-id follower_a --camera-index 0
```

Lärdomar:

- Homografi räcker för objekt på bordet. Ingen djupkamera, ingen intrinsisk kalibrering.
- Armen får inte skymma kortet vid kalibrering. Flyttas kamera eller kort: kalibrera om.
- En punkt från en stillbild, ingen sluten återkoppling under rörelsen.
- Repot är arkiverat och använder preview-modeller; läs koden, kopiera idéerna.

### rokbenko/roboglot

Mest genomtänkt säkerhetsmodell av de vi hittade. Värd att läsa även om vi
inte använder den.

- LLM:en väljer bara **verb ur robotens manifest** ("a verb that is not in the manifest does not exist"). Arm-verb: `move_joints`, `gripper`, `place`, `pick`, `manipulate`, `report_state`, `stop`.
- Innan rörelse måste piloten ge en bedömning: `feasible`, `infeasible` eller `uncertain`; osäker frågar en människa.
- Budgetar på antal steg, tid och LLM-anrop.
- `--dry-run` läser armen utan att skicka kommandon.
- Ctrl-C eller `q` stoppar och fäller ihop armen. README varnar att en andra Ctrl-C kan lämna moment på, och säger därför: ha handen på strömbrytaren.
- Uppmätta svagheter: färgdetektorn gav falska träffar, kameran beskar den lyfta armen.

### Övriga lärdomar

- **phospho-mcp-server:** "pick" är bara uppspelning av en inspelad episod. Visar att man kan få en imponerande demo med väldigt lite generalitet; juryn ser skillnaden.
- **LeX-O:** LLM för beslut (vilken ruta), inlärd policy för rörelse. ACT med lite visuell variation memorerade banor i stället för att titta.
- **dgaida/robot_mcp:** bra verktygssnitt för en agent: `get_detected_objects`, `pick_place_object`, `get_largest_free_space_with_center`, `get_workspace_coordinate_from_point`. Agenten resonerar på objekt och bordskoordinater, inte på leder.
- **strands-robots:** samma kod mot MuJoCo-tvilling och riktig SO-101. Värt att titta på om vi vill ha simulering medan vi väntar på armtid.

## 2. Pipeline för pick and place med kamera ovanifrån

```
kamera ovanifrån ──► locate(query) ──► pixel (u, v)
                                          │ homografi H
                                          ▼
                                  bord (x, y) i mm, robotens ram
                                          │ + fasta höjder z_hover, z_grasp
                                          ▼
                          säkerhetslager (arbetsyta, zoner, steg)
                                          │
                                          ▼
                          IK (RobotKinematics / placo, SO-101-URDF)
                                          │ ledvinklar
                                          ▼
                    so101_follower.send_action (max_relative_target)
```

### 2.1 Bild till bordskoordinat: ArUco + homografi

Fyra ArUco-markörer (eller ett ChArUco-kort) i kända positioner i robotens
ram. Homografin gäller bara bordsplanet, så höjd hanteras separat.

```python
import cv2, numpy as np

dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
detector = cv2.aruco.ArucoDetector(dictionary, cv2.aruco.DetectorParameters())
corners, ids, _ = detector.detectMarkers(frame)

# Markörernas centrum i bild, och deras uppmätta position i robotens ram (mm)
img_pts = np.array([corners[i][0].mean(axis=0) for i in order], dtype=np.float32)
world_pts = np.array([[150, -120], [150, 120], [350, 120], [350, -120]], dtype=np.float32)
H, _ = cv2.findHomography(img_pts, world_pts)

def pixel_to_table(u, v):
    p = H @ np.array([u, v, 1.0])
    return p[0] / p[2], p[1] / p[2]
```

Praktiska tips:

- Mät markörernas position **relativt basens rotationsaxel** (shoulder_pan), inte relativt bordskanten.
- Lägg markörerna så nära arbetsytans hörn som möjligt; extrapolering utanför dem blir sämre.
- Verifiera: låt armen peka (z = 20 mm) på varje markör och mät felet. Under ~10 mm räcker för färgklossar.
- Höga objekt: homografin ger var objektets **topp** syns, inte basen. Med kameran rakt ovanför är felet litet nära bildcentrum och växer utåt. Kompensera eller välj låga objekt.
- Kameran får inte flyttas efter kalibrering. Tejpa, och spara `H` till fil.
- Kör om ArUco-detektionen vid start och jämför med sparad `H` som snabb sanity check.

### 2.2 `locate`: från enkel till smart

| Metod | Latens | Offline | Bra för | Svagt för |
|---|---|---|---|---|
| OpenCV HSV-tröskel + konturer | ms | Ja | Färgade klossar, tydlig bakgrund | Ljusändringar, liknande färger |
| ArUco på objekten | ms | Ja | Säker identitet ("medicinburk = ID 7") | Kräver märkning, inte "naturligt" |
| OWLv2 (`google/owlv2-base-patch16-ensemble`) | 100 ms-1 s på GPU | Ja | Fri text, "pill bottle" | Små objekt, förväxlingar |
| Grounding DINO (`IDEA-Research/grounding-dino-tiny`) | 100 ms-1 s på GPU | Ja | Fri text, referensuttryck | Behöver GPU för rimlig fart |
| Florence-2 (`microsoft/Florence-2-base` 0,23B, `-large` 0,77B) | ~1 s | Ja | `<OD>`, `<CAPTION_TO_PHRASE_GROUNDING>` | Kräver `trust_remote_code=True` |
| Gemini Robotics-ER 2 (`gemini-robotics-er-2-preview`) | sekunder | Nej | Pekning med resonemang ("den som ligger närmast kanten") | Moln, kostnad, preview |

Rekommendation: **HSV eller ArUco som primär, OWLv2/Grounding DINO som
lokal reserv för fri text, Gemini ER som valfri moln-reserv.** Då fungerar
offline-runnern alltid.

OWLv2 och Grounding DINO laddas båda med `transformers`
(`AutoModelForZeroShotObjectDetection`, eller `pipeline("zero-shot-object-detection")`).
Grounding DINO vill ha klassnamn separerade med punkt: `"pill bottle. cup."`.

**Gemini Robotics-ER pekning:**

- Modell-id: `gemini-robotics-er-2-preview` (och `gemini-robotics-er-2-streaming-preview` för Live API). `gemini-robotics-er-1.6-preview` är avvecklad sedan 2026-08-31.
- Svarsformat: JSON `[{"point": [y, x], "label": "..."}]`, normaliserat **0-1000 i ordningen [y, x]**. Konvertera: `u = x / 1000 * width`, `v = y / 1000 * height`.
- Google rekommenderar medel thinking-nivå som balans mellan latens och kvalitet.
- Pris (paid tier): input $1,00 / output $5,00 per miljon tokens till 2026-12-31, sedan dubbelt. Gratisnivå finns men data används för att förbättra Googles produkter.

### 2.3 Från (x, y) till ledvinklar

| Alternativ | Kommentar |
|---|---|
| `lerobot.model.kinematics.RobotKinematics` | `RobotKinematics(urdf_path, target_frame_name="gripper_frame_link")`, `forward_kinematics(joint_pos_deg)`, `inverse_kinematics(current_joint_pos, desired_ee_pose, position_weight=1.0, orientation_weight=0.01, max_iters=8)`. Kräver `placo` (extra `placo-dep`). Grader in och ut. |
| URDF/MJCF | `TheRobotStudio/SO-ARM100/Simulation/SO101/`: `so101_new_calib.urdf`, `so101_new_calib.xml`, `scene.xml`. "New calib" = varje leds nolla mitt i rörelseomfånget, matchar dagens LeRobot-kalibrering. |
| Egen 2D-IK | Som robot_MCP: basrotation = `atan2(y, x)`, sedan tvålänks-IK i armens vertikalplan. Enkel och deterministisk, lätt att testa. |

Notera: gripdonet är en linjär joint 0-100 i LeRobot men inte i URDF/MJCF
ännu (enligt README i `Simulation/SO101`). Styr gripdonet separat.

Greppstrategi för toppkamera: håll gripdonet vertikalt nedåt (låst
handledsvinkel), rotera `wrist_roll` efter objektets orientering från
konturen (`cv2.minAreaRect`), sänk till `z_grasp`, stäng, lyft till
`z_hover` innan förflyttning.

## 3. Säkerhetslager för SO-101

### Vad LeRobot redan ger

| Mekanism | Var | Detalj |
|---|---|---|
| `max_relative_target` | `SOFollowerConfig` | Begränsar hur långt ett mål får ligga från nuvarande position, per anrop. Skalär för alla leder eller dict per led. Default `None` (av!). Klipper och loggar varning. |
| Momentgräns gripdon | `SOFollower.configure()` | `Max_Torque_Limit=500` (50 %), `Protection_Current=250` (50 %), `Overload_Torque=25` för gripdonet. Övriga leder har ingen sänkt gräns. |
| `disable_torque_on_disconnect` | `SOFollowerConfig` | Default `True`. Armen blir slapp när vi kopplar ner: **den faller**. |
| `bus.disable_torque()` / `enable_torque()` / `torque_disabled()` | `SerialMotorsBus` | Mjukvaru-nödstopp. |
| Kalibrerat rörelseomfång | Kalibreringsfil per `robot.id` | Positioner normaliseras mot uppmätta gränser. |

Servona är Feetech STS3215. Follower-armens version (7,4 V) har
stallmoment 16,5 kg·cm vid 6 V enligt TheRobotStudio; det räcker för att
klämma fingrar.

### Vad vi lägger till i harnessen

| Regel | Implementation | Varför |
|---|---|---|
| Arbetsyta | Box i robotens ram: `x ∈ [120, 380]`, `y ∈ [-200, 200]`, `z ∈ [15, 250]` mm (justera efter bordet) | Agenten kan aldrig nå utanför bordet eller in i basen |
| Förbjudna zoner | Lista av rektanglar (t.ex. där personen sitter, kamerastativet) | "Räck över"-scenariot har en människa nära |
| Golv | `z >= z_min` alltid, och `z_grasp` bara inom markerade plockytor | Ingen kollision med bordet |
| Validera, avvisa, klipp inte | Ogiltigt mål -> fel tillbaka till agenten med orsak | Agenten lär sig gränserna; tyst klippning döljer buggar (robot_MCP-principen) |
| IK-kontroll | Kör FK på IK-svaret, kräv fel < 5 mm, och ledvinklar inom kalibrerat intervall | IK kan konvergera fel |
| Steglängd | `max_relative_target` satt (t.ex. 5-10 grader per steg) + interpolerade banor i harnessen | Ingen ryckig fullfartsrörelse |
| Fartbudget | Max grader/s per led i interpolatorn | Långsamt nära människor |
| Gripdonsström | Läs `Present_Current` eller position; stäng tills stopp, inte till 0 | Upptäck "greppade ingenting" och undvik överhettning |
| Heartbeat | Om harnessen inte fått kommando/ping på N sekunder: gå till `home()` | Agenten hänger eller tappar nätet |
| Dry-run och mock | Samma API mot mock och MuJoCo; `--dry-run` loggar utan att röra armen | Testa agentens planer utan armtid |
| Allowlist | Agenten når bara skills (`locate`, `pick`, `place`, `home`, `hand_over`), aldrig `send_action` direkt | Enligt `track3-alt-a.md` |
| Budgetar | Max antal rörelser och LLM-anrop per uppgift | Som roboglot |

### Nödstopp, i två nivåer

1. **Mjukvara:** global tangent (t.ex. mellanslag) och MCP-verktyget `stop` -> avbryt pågående bana, håll nuvarande position. Andra trycket -> `bus.disable_torque()`. Varning: med moment av faller armen, så gör det bara när armen är nära bordet eller någon håller den.
2. **Hårdvara:** strömbrytare eller att dra ut nätadaptern till servokortet. Det är det enda som fungerar om mjukvaran hängt. En person ska ha handen på den under varje körning, roboglots README säger samma sak.

Följ också arrangörens säkerhetsinstruktioner på plats; de går före detta.

## 4. Rekommenderad arkitektur för vår harness

```
            ┌─────────────── agent (Claude Code / annan LLM) ───────────────┐
            │  läser bild, väljer skill, skriver nya skills i skills/       │
            └───────────────┬───────────────────────────┬───────────────────┘
                            │ MCP (stdio)               │ CLI: harness run/plan
                            ▼                           ▼
┌──────────────────────────── harness (Python) ─────────────────────────────┐
│ skills/      locate(query) pick(obj) place(target) hand_over() home()     │
│ perception/  camera, H (homografi), hsv.py, aruco.py, owlv2.py, gemini.py │
│ safety/      workspace, zones, ik_check, budgets, heartbeat, estop        │
│ motion/      RobotKinematics (placo), interpolator, gripper               │
│ backends/    so101 (LeRobot SOFollower)  |  mock  |  mujoco               │
│ log/         per körning: bild före/efter, skill, koordinater, utfall     │
│ runner/      kör sparad plan (YAML) utan agent  = offline-bonusen         │
└───────────────────────────────────────────────────────────────────────────┘
```

### MCP-verktyg vi bör exponera (få och grova)

| Verktyg | Retur |
|---|---|
| `observe()` | En toppbild (nedskalad) + lista av detekterade objekt med id, etikett, (x, y) mm, säkerhet |
| `locate(query)` | Objekt med (x, y) mm, eller "not found" + annoterad bild |
| `pick(object_id)` | Utfall: greppat ja/nej (gripdonsposition), bild efter |
| `place(x, y)` eller `place(zone_name)` | Utfall + bild efter |
| `hand_over()` | Kör till fast överlämningspose, öppnar efter bekräftelse |
| `home()`, `stop()` | Status |
| `list_skills()`, `run_plan(yaml)` | För att agenten ska kunna bygga och spara planer |

Designval och varför:

- **Grova skills, inte relativa millimeterrörelser.** robot_MCP visar att LLM-styrd visuell servo är dyr och skakig. Låt agenten välja *vad*, harnessen räknar ut *hur*.
- **Strukturerad data först, bild som komplement.** Agenten får objektlistan med koordinater; bilden är för verifiering. Billigare tokens, och fungerar med svagare/lokala modeller.
- **Samma skills från CLI, MCP och runner.** Då blir offline-bonusen gratis: planen agenten tog fram sparas som YAML och körs av `runner` utan nät.
- **Mock och MuJoCo bakom samma backend-gränssnitt.** Utveckla agentloopen utan armtid; `so101_new_calib.xml` finns färdig.
- **Logga varje körning som ett LeRobotDataset** (kameror + `observation.state` + `action`). Ger tillförlitlighetssiffror till videon och kan laddas upp till Qualia för rollout-granskning, vilket knyter in sponsorn.

### Byggordning

| Steg | Klart när |
|---|---|
| 1. Backend + säkerhet mot mock | `move_to(x, y, z)` avvisar mål utanför boxen, testat |
| 2. IK + MuJoCo | Armen i sim pekar på (x, y) inom 5 mm |
| 3. Riktig arm, `max_relative_target` på | `home()` och peka på fyra markörer |
| 4. Kamera + homografi | Fel < 10 mm på markörerna |
| 5. `locate` med HSV/ArUco, `pick`, `place` | 8 av 10 klossar flyttade |
| 6. MCP + agentloop | Agenten löser storyn ("räck mig medicinburken") |
| 7. Runner + loggning | Samma uppgift körs från YAML utan agent |
| 8. OWLv2/Gemini som reserv | Fri text fungerar för minst ett objekt utan färgkod |

## Källor

- IliaLarchenko/robot_MCP: <https://github.com/IliaLarchenko/robot_MCP>
- robot_MCP, MCP-server: <https://github.com/IliaLarchenko/robot_MCP/blob/main/mcp_robot_server.py>
- robot_MCP, controller: <https://github.com/IliaLarchenko/robot_MCP/blob/main/robot_controller.py>
- google-gemini/robotics-pointing-sample: <https://github.com/google-gemini/robotics-pointing-sample>
- rokbenko/roboglot: <https://github.com/rokbenko/roboglot>
- strands-labs/robots: <https://github.com/strands-labs/robots>
- TitanSage02/so101-mcp: <https://github.com/TitanSage02/so101-mcp>
- phospho-app/phospho-mcp-server: <https://github.com/phospho-app/phospho-mcp-server>
- phospho-app/phosphobot: <https://github.com/phospho-app/phosphobot>
- phosphobot `/move/absolute`: <https://docs.phospho.ai/control/move-absolute-position>
- LeX-O (blogg): <https://aadarshram.github.io/2025-07-29-Le-X-O>
- dgaida/robot_mcp: <https://github.com/dgaida/robot_mcp>
- GitHub-ämnet so-101: <https://github.com/topics/so-101>
- LeRobot `SOFollowerConfig`: <https://github.com/huggingface/lerobot/blob/main/src/lerobot/robots/so_follower/config_so_follower.py>
- LeRobot `SOFollower`: <https://github.com/huggingface/lerobot/blob/main/src/lerobot/robots/so_follower/so_follower.py>
- LeRobot `ensure_safe_goal_position`: <https://github.com/huggingface/lerobot/blob/main/src/lerobot/robots/utils.py>
- LeRobot `SerialMotorsBus`: <https://github.com/huggingface/lerobot/blob/main/src/lerobot/motors/motors_bus.py>
- LeRobot `RobotKinematics`: <https://github.com/huggingface/lerobot/blob/main/src/lerobot/model/kinematics.py>
- SO-101 URDF/MJCF: <https://github.com/TheRobotStudio/SO-ARM100/tree/main/Simulation/SO101>
- SO-ARM100 (servon, moment): <https://github.com/TheRobotStudio/SO-ARM100>
- Gemini Robotics-ER: <https://aistudio.google.com/docs/robotics-overview>
- OWLv2 i transformers: <https://huggingface.co/docs/transformers/model_doc/owlv2>
- Grounding DINO i transformers: <https://huggingface.co/docs/transformers/model_doc/grounding-dino>
- Florence-2: <https://huggingface.co/microsoft/Florence-2-large>
- OpenCV ArUco-tutorial: <https://docs.opencv.org/4.x/d5/dae/tutorial_aruco_detection.html>
