# Imitationsinlärning på SO-101 (Track 3, alternativ B)

Läst 2026-12-04.

Spelar in demonstrationer, rensa i Qualia, träna ACT eller π0.5, utvärdera på
armen. Kommandon verifierade mot LeRobot-dokumentationen (`main`, motsvarar
v0.7.0) och Qualias dokumentation samma dag. Se `02-lerobot-installation.md`
för installation och kalibrering.

## Snabbsammanfattning

| Steg | Verktyg | Tid (grovt) |
|---|---|---|
| Teleoperera och spela in ~50 episoder | `lerobot-record` (leader + follower) | 1,5-3 h armtid |
| Granska och rensa | Qualia (`app.qualia.dev`) eller `lerobot-edit-dataset` | 30-60 min |
| Träna ACT | `lerobot-train` eller Qualia | 30 min-2 h på 24 GB GPU |
| Träna π0.5 | `lerobot-train` eller Qualia | 4-8 h på A100 40 GB |
| Utvärdera, spela in med policyn | `lerobot-rollout` (v0.6+) eller `lerobot-record --policy.path` | 30 min armtid |

**Rekommendation om vi byter till B:** börja med ACT. Den tränar på en timme,
behöver ingen basmodell och är det Qualia själva föreslår för snabb
prototyp. π0.5 bara om vi har en A100 tidigt och data som redan fungerar
med ACT.

## Versionsfälla: Qualia kör LeRobot 0.4.4

| | LeRobot 0.4.4 (Qualia) | LeRobot 0.7.0 (senaste) |
|---|---|---|
| Python | >= 3.10 (3.12 rekommenderas) | >= 3.12 |
| Köra policy på armen | `lerobot-record --policy.path=...` | `lerobot-rollout --policy.path=...` (infördes i v0.6.0) |
| Datasetformat | LeRobotDataset v3 | LeRobotDataset v3 |

Qualias inferensguide säger uttryckligen att deras modeller är tränade mot
`lerobot==0.4.4` och ska köras med den versionen. Ha därför **två miljöer**:
en för inspelning (0.7.0 fungerar, Qualia tar emot v3) och en `lerobot==0.4.4`
för att köra Qualia-tränade modeller. Själva datasetet (v3) går att flytta
mellan dem.

## 1. Spela in: `lerobot-record`

Logga in mot Hub först (token med write-rättighet):

```bash
hf auth login --token ${HUGGINGFACE_TOKEN} --add-to-git-credential
HF_USER=$(NO_COLOR=1 hf auth whoami | awk -F': *' 'NR==1 {print $2}')
```

Inspelning med två kameror (topp och handled):

```bash
lerobot-record \
  --robot.type=so101_follower \
  --robot.port=COM5 \
  --robot.id=follower_a \
  --robot.cameras="{ top: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}, wrist: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}" \
  --teleop.type=so101_leader \
  --teleop.port=COM6 \
  --teleop.id=leader_a \
  --display_data=true \
  --dataset.repo_id=${HF_USER}/fixathon-pick \
  --dataset.num_episodes=50 \
  --dataset.episode_time_s=30 \
  --dataset.reset_time_s=15 \
  --dataset.single_task="Pick the pill bottle and place it in the tray" \
  --dataset.streaming_encoding=true \
  --dataset.encoder_threads=2
```

### Viktiga flaggor

| Flagga | Default | Kommentar |
|---|---|---|
| `--robot.id`, `--teleop.id` | - | Pekar ut kalibreringsfilen. Samma id vid inspelning, träning och utvärdering. |
| `--robot.cameras` | `{}` | Namnen (`top`, `wrist`) blir `observation.images.top` osv. Policyn kräver samma namn och upplösning vid körning. |
| `--dataset.repo_id` | - | Tidsstämpel läggs till automatiskt: `fixathon-pick_YYYYMMDD_HHMMSS`. |
| `--dataset.no_stamp=true` | false | Behåll exakt namn (radera gammal mapp först). |
| `--dataset.num_episodes` | 50 | Vid `--resume=true`: antal **ytterligare** episoder, inte totalen. |
| `--dataset.episode_time_s` | 60 | Längd per episod. 20-30 s räcker för pick and place. |
| `--dataset.reset_time_s` | 60 | Tid att återställa scenen mellan episoder. |
| `--dataset.single_task` | - | Uppgiftstext. Krävs för VLA (SmolVLA, π0.5), måste matcha vid körning. |
| `--dataset.push_to_hub` | true | `false` för att bara spara lokalt. |
| `--dataset.tags` | - | t.ex. `'["fixathon","so101"]'` |
| `--resume=true` | false | Fortsätt en inspelning. Kräver fullt namn med tidsstämpel och `--dataset.root`. |
| `--display_data=true` | false | Visar kameror och leder i rerun. |

### Tangenter under inspelning

| Tangent | Effekt |
|---|---|
| `→` eller `n` | Avsluta episoden (eller resettiden) och gå vidare |
| `←` eller `r` | Släng episoden och spela in den igen |
| `Esc` eller `q` | Stoppa, koda video, ladda upp |

Fungerar även via terminalen (håll den i fokus) om global tangentbordslyssning
saknas.

### Var data hamnar

- Lokalt: `~/.cache/huggingface/lerobot/{repo_id}`
- Hub: `https://huggingface.co/datasets/${HF_USER}/fixathon-pick_YYYYMMDD_HHMMSS`
- Visualisera i webbläsaren: `https://huggingface.co/spaces/lerobot/visualize_dataset?path=/<repo_id>/episode_0`
- Manuell uppladdning: `hf upload <repo_id> <lokal_mapp> --repo-type dataset`

### Kadensrapporten

`lerobot-record` skriver efter varje episod hur många Hz loopen faktiskt höll.
Läs den. En session som gick i 25 Hz sparas ändå som 30 Hz, och då blir den
inspelade rörelsen för snabb. Om `observe` dominerar: sänk kameraupplösning
eller antal kameror.

## 2. LeRobotDataset v3

Ingår i `lerobot >= 0.4.0`. Skillnaden mot v2.1: många episoder per fil, och
episodgränser ligger i metadata i stället för i filnamn.

```
<dataset>/
  meta/info.json        schema, fps, kodbasversion, sökvägsmallar
  meta/stats.json       mean/std/min/max (och q01/q99) för normalisering
  meta/tasks.parquet    uppgiftstexter -> heltals-id
  meta/episodes/        per-episod: längd, uppgift, offset i filerna (chunkad parquet)
  data/                 parquet-shards, många episoder per fil
  videos/               mp4-shards per kamera, många episoder per fil
```

- Konvertera gammalt v2.1-dataset: `python -m lerobot.scripts.convert_dataset_v21_to_v30 --repo-id=<HF_USER/DATASET_ID>`
- Skriver du egen inspelningskod: anropa alltid `dataset.finalize()` före `push_to_hub()`, annars blir parquet-filerna korrupta.

### Rensa utan Qualia: `lerobot-edit-dataset`

| Operation | Exempel |
|---|---|
| Ta bort dåliga episoder | `--operation.type delete_episodes --operation.episode_indices "[0, 2, 5]"` |
| Slå ihop dataset | `--operation.type merge --operation.repo_ids "['a/x', 'a/y']"` |
| Dela upp | `--operation.type split --operation.splits '{"train": 0.8, "val": 0.2}'` |
| Byta uppgiftstext | `--operation.type modify_tasks --operation.new_task "..."` |
| Räkna om statistik (krävs för π0.5) | `--operation.type recompute_stats --operation.overwrite true` |
| Info | `--operation.type info` |

Använd `--new_repo_id` för att behålla originalet, och `--push_to_hub true`
för att ladda upp resultatet. **Bonus-poängen i uppdraget ("visa hur mycket
bättre det blev med renare data")** blir enkel: träna en gång på allt, en gång
på det rensade, utvärdera båda med samma antal försök.

## 3. Hur många episoder och hur man gör bra demos

| Källa | Rekommendation |
|---|---|
| LeRobot IL-guiden | Minst 50 episoder, 10 per objektposition |
| SmolVLA-guiden | ~50 episoder. 50 episoder över 5 kubpositioner fungerade, 25 räckte inte |
| LeX-O (hackathonprojekt, ACT) | 10 demos per position, 9 positioner. ACT memorerade banor när datan hade lite visuell variation |

Tips (LeRobot-guiden och HF-bloggen om dataset):

- **Fasta kameror.** Flytta dem inte mellan inspelning och utvärdering.
- **Två vyer om möjligt** (topp + handled). Minst 640x480, 30 fps.
- **Jämnt ljus**, statisk bakgrund. Inga händer eller leader-arm i bild.
- **Samma greppstrategi varje gång.** Variera position systematiskt, inte stil.
- Tumregel: du ska kunna utföra uppgiften själv bara genom att titta på kamerabilderna.
- Kort, tydlig uppgiftstext (25-50 tecken), inte `task1`.
- Kamerornas namn som `top`, `wrist`, inte `laptop`, `phone`.
- Lägg till variation först när grundfallet fungerar.
- Släng (`←`) misslyckade försök direkt under inspelning, det sparar rensning.

## 4. Träna

Tumregel från LeRobots hårdvaruguide: imitationsinlärning konvergerar på
**5-10 epoker**, inte 100 000 steg (defaulten).

```
total_frames    = episoder x fps x sekunder   # 50 x 30 x 30 = 45 000
steps_per_epoch = ceil(total_frames / batch_size)
total_steps     = epoker x steps_per_epoch    # 8 epoker, batch 8 -> ~45 000
```

Kortar du `--steps`, korta också `--policy.scheduler_decay_steps` och `--save_freq`.

### VRAM och tid (LeRobots egna siffror, 50 episoder, 5 epoker)

| Policy | VRAM (batch 8) | GPU | Väggtid |
|---|---|---|---|
| `act` | ~2-6 GB | RTX 4090/3090 | ~30-60 min |
| `act` | ~2-6 GB | L4 / A10G | ~1-2 h |
| `smolvla` | ~10-16 GB | L4 / A10G (batch 4) | ~3-6 h |
| `smolvla` | ~10-16 GB | A100 40 GB (batch 16) | ~1-2 h |
| `pi0` / `pi05` | ~24-40 GB | A100 40 GB (batch 4) | ~4-8 h |
| `act` | | Apple M-serie (MPS) | ~6-14 h |

### ACT

```bash
lerobot-train \
  --dataset.repo_id=${HF_USER}/fixathon-pick_YYYYMMDD_HHMMSS \
  --policy.type=act \
  --output_dir=outputs/train/act_pick \
  --job_name=act_pick \
  --policy.device=cuda \
  --steps=40000 \
  --policy.repo_id=${HF_USER}/act_pick
```

Fortsätt från checkpoint:
`lerobot-train --config_path=outputs/train/act_pick/checkpoints/last/pretrained_model/train_config.json --resume=true`

### SmolVLA (450M, finetune från `lerobot/smolvla_base`)

```bash
pip install -e ".[smolvla]"
lerobot-train \
  --policy.path=lerobot/smolvla_base \
  --dataset.repo_id=${HF_USER}/fixathon-pick_YYYYMMDD_HHMMSS \
  --policy.repo_id=${HF_USER}/smolvla_pick \
  --rename_map='{"observation.images.top": "observation.images.camera1", "observation.images.wrist": "observation.images.camera2"}' \
  --batch_size=64 --steps=20000 \
  --output_dir=outputs/train/smolvla_pick --job_name=smolvla_pick \
  --policy.device=cuda
```

`--rename_map` krävs: `smolvla_base` förväntar sig kameror som heter
`camera1..3`. 20k steg tar ~4 h på en A100 enligt guiden. Notera att Qualia
har pensionerat SmolVLA-träning.

### π0.5 (`pi05`)

```bash
pip install -e ".[pi]"      # eller: pip install 'lerobot[pi]'
lerobot-train \
  --dataset.repo_id=${HF_USER}/fixathon-pick_YYYYMMDD_HHMMSS \
  --policy.type=pi05 \
  --policy.pretrained_path=lerobot/pi05_base \
  --policy.normalization_mapping='{"ACTION": "MEAN_STD", "STATE": "MEAN_STD", "VISUAL": "IDENTITY"}' \
  --policy.train_expert_only=true \
  --policy.freeze_vision_encoder=true \
  --policy.gradient_checkpointing=true \
  --policy.dtype=bfloat16 \
  --policy.device=cuda \
  --batch_size=8 --steps=10000 \
  --output_dir=outputs/train/pi05_pick --job_name=pi05_pick
```

Fallgropar:

- Tokenizern `google/paligemma-3b-pt-224` är **gated**. Acceptera licensen på Hub och logga in innan träning.
- π0.5 normaliserar default med kvantiler och kräver `q01`/`q99` i `meta/stats.json`. Antingen `lerobot-edit-dataset --operation.type recompute_stats`, eller `MEAN_STD` som ovan.
- `--policy.pretrained_path` laddar bara vikter, inte config. `--policy.path` laddar båda och då ska `--policy.type` utelämnas.
- `train_expert_only=true` fryser VLM:en (3B) och tränar bara action-experten: mycket mindre minne, något sämre resultat.
- Community-erfarenhet (Project-IRA, SO-101): senare checkpoints överanpassade sig, checkpoint runt 8k-10k steg var bäst på riktig robot. Spara ofta (`--save_freq`) och testa flera.

### openpi (Physical Intelligence)

- openpi tränar på LeRobot-dataset ("Convert your data to a LeRobot dataset").
- Exempelkonfigar finns för LIBERO, DROID, ALOHA och UR5. **Ingen officiell SO-100/SO-101-konfig** i README; du skriver egen datakonfig.
- Minne: inferens > 8 GB, LoRA-finetune > 22,5 GB, full finetune > 70 GB (A100 80 GB / H100).
- **För oss:** använd LeRobots `pi05`-port i stället. Den är anpassad från openpi, når samma LIBERO-resultat (97,5 % mot 96,85 %) och använder samma CLI som resten.

### Träna i molnet

| Alternativ | Hur |
|---|---|
| Nebius (krediter på plats) | Hyr en GPU-VM, installera LeRobot, kör `lerobot-train` som ovan. Datasetet hämtas från Hub. |
| Hugging Face Jobs | Lägg till `--job.target=a10g-small` (eller `l4x1`, `a100-large`). `hf jobs hardware` listar priser. |
| Qualia | Se avsnitt 7. ACT eller π0.5 på deras GPU:er, startas från dashboarden. |

## 5. Utvärdera: kör policyn och spela in

LeRobot 0.6+:

```bash
lerobot-rollout \
  --strategy.type=episodic \
  --policy.path=${HF_USER}/act_pick \
  --robot.type=so101_follower --robot.port=COM5 --robot.id=follower_a \
  --robot.cameras="{ top: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}, wrist: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}" \
  --dataset.repo_id=${HF_USER}/rollout_act_pick \
  --dataset.single_task="Pick the pill bottle and place it in the tray"
```

| `--strategy.type` | Användning |
|---|---|
| `base` | Kör utan att spela in. Snabbtest. Lägg till `--task` och `--duration=60`. |
| `episodic` | Episoder med reset emellan, spelas in. **Det här vi vill ha för "X av 10".** |
| `sentry` | Kontinuerlig inspelning med uppladdning |
| `highlight` | Ringbuffert, spara intressanta ögonblick med tangent |
| `dagger` | Människa tar över vid fel, ger nya demos |

- Datasetnamn från `lerobot-rollout` måste börja med `rollout_`.
- För långsamma VLA (SmolVLA, π0, π0.5): lägg till `--inference.type=rtc` för mjukare rörelse.
- LeRobot 0.4.4 (Qualia-modeller): `lerobot-record ... --dataset.repo_id=${HF_USER}/eval_xxx --dataset.num_episodes=10 --policy.path=./my-policy`.

Räkna lyckade försök manuellt per episod och logga i en tabell. Dataset med
rollouts går också att ladda upp till Qualia, som har en egen funktion för att
granska rollouts och hitta fel.

## 6. Async inference: policy på fjärr-GPU, robot lokalt

Policyn körs på en server med GPU (t.ex. Nebius), roboten och kamerorna på
laptopen. Klienten skickar observationer, servern skickar tillbaka
action-chunks, och roboten fortsätter röra sig medan nästa chunk beräknas.

```bash
pip install -e ".[async]"

# På GPU-servern (Nebius):
python -m lerobot.async_inference.policy_server --host=127.0.0.1 --port=8080

# På laptopen, via SSH-tunnel (håller porten stängd mot internet):
ssh -N -L 8080:127.0.0.1:8080 user@<nebius-ip>

python -m lerobot.async_inference.robot_client \
  --server_address=127.0.0.1:8080 \
  --robot.type=so101_follower --robot.port=COM5 --robot.id=follower_a \
  --robot.cameras="{ top: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}, wrist: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}" \
  --task="Pick the pill bottle and place it in the tray" \
  --policy_type=act \
  --pretrained_name_or_path=${HF_USER}/act_pick \
  --policy_device=cuda \
  --actions_per_chunk=50 \
  --chunk_size_threshold=0.5 \
  --aggregate_fn_name=weighted_average \
  --debug_visualize_queue_size=True
```

| Parameter | Default | Effekt |
|---|---|---|
| `actions_per_chunk` | 50 | Fler = mindre risk för tom kö, men mer drift. Typiskt 10-50. |
| `chunk_size_threshold` | 0.7 | Skicka ny observation när kön är under denna andel. 0,5-0,6 fungerade bra för HF. Nära 0 = synkront. |
| `aggregate_fn_name` | - | Hur överlappande chunks slås ihop (`weighted_average`). |
| `policy_device` | - | `cuda` på servern. |

- Servern är tom tills klienten ansluter; klienten väljer policy i handskakningen.
- Minne vid inferens: π0 ~14 GB, SmolVLA ~2 GB. ACT kräver knappt GPU alls och kan lika gärna köras lokalt.
- Tar kön slut: sänk fps eller öka `actions_per_chunk`.
- Kamera-nycklarna måste matcha policyns (`config.json` på Hub).

## 7. Qualia

Qualia beskriver sig som "the understanding engine for robot data". Det är en
molnplattform för att granska och rensa robotdata och finjustera
VLA-modeller. Inloggning delas ut på plats.

| Funktion | Vad den gör |
|---|---|
| Uppladdning | LeRobot v2.1, LeRobot v3, ROS 2 MCAP, UMI-handhållna inspelningar |
| Automatiska kontroller (gratis) | Fastnade leder (`frozen`), NaN, tappade kamerabilder, tidsstämpelluckor. Bara `nan` och `frozen` blockerar. |
| VLM-kontroll (betald) | Läser varje episod mot uppgiftstexten, flaggar troliga misslyckanden |
| Kurering | Keep/reject per episod (Enter/Backspace i studion), trimma, dela, märk deluppgifter (`grasp`, `place`) |
| Versioner | Oföränderliga urval ("1.0"). Träning sker alltid på en version. |
| Finjustering (Public Beta) | **ACT och π0.5.** SmolVLA och SARM är pensionerade. Välj GPU, region, tid, batch. |
| Rollout-granskning | Granskar policyns körningar, hittar fel, hjälper bygga nästa träningsset |
| Nedladdning | Version som LeRobot-katalog (`lerobot_v3`, `lerobot_v2_1`) eller `mcap_ros2` |

### Flöde med CLI

```bash
pip install qualia-cli
qualia auth login --base-url https://api.qualia.dev

qualia dataset upload ./fixathon-pick fixathon-pick --json      # LeRobot v3-katalog
qualia dataset summary <DATASET_UUID> --filter 'state = UNREVIEWED' --facet open_issue_codes
qualia dataset reject <DATASET_UUID> <EPISODE_UUID> --reason "dropped object"
qualia dataset keep <DATASET_UUID> --filter 'state = UNREVIEWED'
qualia dataset pin <DATASET_UUID> 1.0 --note "first cut"
qualia dataset training-features fixathon-pick:1.0                # kameror som träningen ser
qualia dataset download fixathon-pick:1.0 ./fixathon-pick-1.0 --format lerobot_v3
# Träning startas i dashboarden (välj ACT eller Pi0.5, version, mappa kameror, GPU)
qualia model list
qualia model download <MODEL_ID> --dir ./my-policy
```

- Uppladdning av LeRobot-dataset kräver ingen Hub-token. Det finns även ett API för att importera en exakt Hub-commit.
- `robot_type` i `meta/info.json` blir episodens rig. Per-episod-metadata (operatör, lyckat ja/nej) kan läggas i `meta/qualia/episodes.jsonl`.
- Om video- och radfrekvens skiljer sig flaggas det; för träning måste video exporteras om i radfrekvens.
- Nedladdad modell har Hugging Face-layout och körs med `lerobot==0.4.4` (se versionsfällan ovan).
- `--json` på alla kommandon gör CLI:n lätt att styra från en agent.

**Koppling till alternativ A:** Qualia tar emot LeRobot-dataset, inte bara
teleoperation. Om vår harness loggar agentstyrda körningar som ett
LeRobotDataset (via `LeRobotDataset.create` + `add_frame` + `finalize`) kan
vi ladda upp dem och låta Qualia granska rollouts. Det är ett sätt att använda
sponsorns produkt även i alt A.

## 8. Publika SO-101-dataset och checkpoints värda att känna till

### Dataset

| Repo | Vad |
|---|---|
| [`lerobot/svla_so101_pickplace`](https://huggingface.co/datasets/lerobot/svla_so101_pickplace) | Officiellt SO-101 pick and place (lego i låda), mest nedladdat. Bra referens för hur ett bra dataset ser ut. |
| [`lerobot/svla_so100_pickplace`](https://huggingface.co/datasets/lerobot/svla_so100_pickplace) | SmolVLA-paperets dataset: 50 episoder, 5 positioner x 10 |
| [`HuggingFaceVLA/community_dataset_v1`](https://huggingface.co/datasets/HuggingFaceVLA/community_dataset_v1) | 128 community-dataset, ~11 100 episoder, ~47 h, SO-100. v2.x-format. Kräver inloggning. |
| [`HuggingFaceVLA/community_dataset_v2`](https://huggingface.co/datasets/HuggingFaceVLA/community_dataset_v2) | Uppföljare, taggad SmolVLA/SO-100 |
| [`QianGroup/so101_sort_two_objects`](https://huggingface.co/datasets/QianGroup/so101_sort_two_objects) | Sortering, relevant för återvinningsstoryn |

Bläddra fler: <https://huggingface.co/datasets?other=LeRobot>, sök "so101".

### Checkpoints

| Repo | Vad |
|---|---|
| [`lerobot/smolvla_base`](https://huggingface.co/lerobot/smolvla_base) | SmolVLA 450M bas, utgångspunkt för finetune |
| [`lerobot/pi05_base`](https://huggingface.co/lerobot/pi05_base) | π0.5 bas (LeRobot-format) |
| [`lerobot/pi0_base`](https://huggingface.co/lerobot/pi0_base) | π0 bas |
| [`lerobot/pi05_droid`](https://huggingface.co/lerobot/pi05_droid) | π0.5 finjusterad på DROID (Franka), inte SO-101 |
| [`samarth-shukla6/act-svla-so101-pickplace`](https://huggingface.co/samarth-shukla6/act-svla-so101-pickplace) | Community-ACT, enligt namnet tränad på `svla_so101_pickplace` (ej verifierat) |
| [`Project-IRA/TPSoSe2026_Pi05_LeRobot_SO101_Finetuning_V7_Full_V2`](https://huggingface.co/Project-IRA/TPSoSe2026_Pi05_LeRobot_SO101_Finetuning_V7_Full_V2) | Community-π0.5 för SO-101, modellkortet har fullt träningskommando och checkpoint-råd |
| [`lerobot/g05_so101`](https://huggingface.co/lerobot/g05_so101) | G0.5 (OpenGalaxea) SO-101-variant, ~3B. Icke-kommersiell licens. |

Varning: en checkpoint från någon annans setup fungerar sällan direkt på vår
arm (annan kalibrering, kameraplacering, belysning). Värdet är som
utgångspunkt för finetune och som referens, inte som färdig skill.

## Risker för alt B på 24 timmar

| Risk | Motåtgärd |
|---|---|
| Armtid räcker inte till 50 episoder | Boka tidigt. Minska variation: 3 positioner x 10. |
| Träningen hinner inte klart | ACT först (< 2 h). π0.5 bara parallellt på separat GPU. |
| Policyn fungerar inte på armen | Samma kameraplacering, ljus och `robot.id` som vid inspelning. Testa flera checkpoints. |
| Versionskrock Qualia/LeRobot | Separat miljö med `lerobot==0.4.4` för Qualia-modeller. |
| Gated tokenizer för π0.5 | Acceptera PaliGemma-licensen innan hackathonet. |

## Källor

- LeRobot, Imitation Learning on Real-World Robots: <https://huggingface.co/docs/lerobot/il_robots>
- LeRobot, LeRobotDataset v3.0: <https://huggingface.co/docs/lerobot/lerobot-dataset-v3>
- LeRobot, Using Dataset Tools: <https://huggingface.co/docs/lerobot/main/en/using_dataset_tools>
- LeRobot, Compute HW Guide: <https://huggingface.co/docs/lerobot/main/en/hardware_guide>
- LeRobot, SmolVLA: <https://huggingface.co/docs/lerobot/main/en/smolvla>
- LeRobot, π0.5: <https://huggingface.co/docs/lerobot/main/en/pi05>
- LeRobot, Asynchronous Inference: <https://huggingface.co/docs/lerobot/main/en/async>
- LeRobot releases (v0.6.0 införde `lerobot-rollout`): <https://github.com/huggingface/lerobot/releases>
- HF-blogg, What makes a good dataset: <https://huggingface.co/blog/lerobot-datasets>
- openpi README: <https://github.com/Physical-Intelligence/openpi>
- Qualia: <https://qualia.dev>
- Qualia docs, Introduction: <https://docs.qualia.dev/global/guides/introduction>
- Qualia docs, Data collection: <https://docs.qualia.dev/global/guides/data-collection/>
- Qualia docs, Curation: <https://docs.qualia.dev/global/guides/curation/>
- Qualia docs, Fine-tuning: <https://docs.qualia.dev/global/guides/fine-tuning/>
- Qualia docs, Inference: <https://docs.qualia.dev/global/guides/inference/>
- Qualia docs, CLI: <https://docs.qualia.dev/cli/overview/>
- Qualia docs, Agents: <https://docs.qualia.dev/global/guides/agents/>
- LeX-O, hackathonprojekt med LLM + ACT: <https://aadarshram.github.io/2025-07-29-Le-X-O>
- Project-IRA π0.5 SO-101: <https://huggingface.co/Project-IRA/TPSoSe2026_Pi05_LeRobot_SO101_Finetuning_V7_Full_V2>
- HF Hub, dataset med "so101": <https://huggingface.co/datasets?search=so101>
