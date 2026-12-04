# SO-101: felsökning

Läst 2026-12-04. Vanliga problem från LeRobots GitHub-issues, Hugging Face-docs
och Seeeds wiki. Varje post: symptom, orsak, åtgärd, källa. Felmeddelandenas
exakta text varierar mellan LeRobot-versioner (äldre: `FeetechMotorsBus` och
scservo_sdk, nyare: `SerialMotorsBus` och rustypot).

## Snabbchecklista innan felsökning

1. Nätdel **och** USB i styrkortet. USB driver inte servona.
2. Rätt nätdel för rätt arm (5V till 7.4V-servon, 12V till 12V-servon). Mät med multimeter om osäker.
3. Jumpers på Waveshare-kortet på **B** (USB).
4. Alla 3-pin kablar sitter i hela kedjan (1 → 6). Lyser LED på varje motor?
5. Rätt port (`lerobot-find-port`) och samma `id` som vid kalibreringen.
6. Strömcykla armen (dra ur nätdelen, vänta, sätt i). Löser förvånansvärt mycket.

## Ingen anslutning, port och rättigheter

### Porten hittas inte / fel port
- **Symptom:** `lerobot-find-port` visar ingen ny port, eller fel arm svarar.
- **Orsak:** ingen USB-data (laddkabel utan data, USB-hub), kortet saknar ström, eller portar byter namn mellan omstarter.
- **Åtgärd:** kör `lerobot-find-port` och dra ur USB när den ber om det. Koppla direkt till datorn, inte via hub. Windows: Enhetshanteraren → Portar (COM & LPT) → `COMx`, använd sedan `--robot.port=COM5`. Linux: första armen blir oftast `/dev/ttyACM0`, andra `/dev/ttyACM1`; ordningen beror på inkopplingsordning, så kör find-port igen efter omstart eller använd `/dev/serial/by-id/...`.
- **Källa:** https://huggingface.co/docs/lerobot/so101 , https://github.com/huggingface/lerobot/issues/1110 , https://wiki.seeedstudio.com/lerobot_so100m_new/

### `Could not connect on port "/dev/ttyACM0"` / permission denied (Linux)
- **Symptom:** åtkomst nekas till porten.
- **Orsak:** användaren saknar rättighet till seriella enheter.
- **Åtgärd:** snabbt: `sudo chmod 666 /dev/ttyACM0` (måste göras om efter omkoppling). Permanent: `sudo usermod -aG dialout $USER` och logga ut/in.
- **Källa:** https://huggingface.co/docs/lerobot/so101 , https://wiki.seeedstudio.com/lerobot_so100m_new/

### Porten upptagen (`Port is in use`)
- **Symptom:** connect misslyckas trots rätt port.
- **Orsak:** annan process har porten öppen (ett gammalt Python-skript, Feetech-debugverktyget, en andra agent-session).
- **Åtgärd:** stäng andra program. I vår harness: en enda process äger armen, andra pratar via den.
- **Källa:** Feetech SDK-felkoder: https://github.com/Adam-Software/Feetech-Servo-SDK/blob/master/scservo_sdk/scservo_def.py

### Windows: ingen COM-port alls
- **Symptom:** inget dyker upp i Enhetshanteraren.
- **Orsak:** sannolikt drivrutin för kortets USB-seriekrets eller en ren laddkabel. Vilken krets Waveshare-kortet har är inte verifierat här.
- **Åtgärd:** testa annan kabel och port. Kolla "Okända enheter" i Enhetshanteraren och installera tillverkarens drivrutin. Overifierat i SO-101-källor.

## Motor-ID och setup

### `Motor 'gripper' (model 'sts3215') was not found` / `No motors detected`
- **Symptom:** `lerobot-setup-motors` hittar inget servo, timeout på alla baudrates.
- **Orsak:** nästan alltid hårdvara: jumpers inte på B, ingen eller fel matning, lös 3-pin kabel, nätdel med fel spänning (en "12V"-adapter mätte 16V och satte servona i skyddsläge).
- **Åtgärd:** jumpers på B, kolla nätdelen med multimeter, byt kabel, testa ett ensamt servo i Feetech-debugverktyget (Windows: FD; Linux/macOS: FT_SCServo_Debug_Qt).
- **Källa:** https://github.com/huggingface/lerobot/issues/3394 , https://github.com/huggingface/lerobot/issues/1110

### `Missing motor IDs: - 2 (expected model: 777) ...`
- **Symptom:** connect/kalibrering listar saknade ID:n.
- **Orsak:** (a) servot har inte fått sitt ID (alla nya servon har ID 1), (b) **dubbla ID:n**, t.ex. två motorer med ID 6, vilket gör hela bussen instabil, (c) lös kabel före motorn i kedjan.
- **Åtgärd:** koppla in motorn ensam och kör `lerobot-setup-motors` igen. Skanna bussen (äldre LeRobot: `FeetechMotorsBus.scan_port`) för att se vilka ID:n som faktiskt finns; ett saknat ID plus ett dubblerat avslöjar krocken.
- **Källa:** https://github.com/huggingface/lerobot/issues/3211 , https://github.com/huggingface/lerobot/issues/1110

### `Input voltage error!` under setup, motorns LED blinkar rött
- **Symptom:** `{2: '[RxPacketError] Input voltage error!'}`, ofta bara på en motor.
- **Orsak:** 12V-nätdel på 7.4V-servon (leaderns servon är alltid 7.4V). Kan även vara 7.4V-servon som levererats i ett "12V"-kit.
- **Åtgärd:** byt till 5V-nätdel för leader/7.4V-servon. Märk nätdelarna. Fel spänning kan bränna servon.
- **Källa:** https://github.com/huggingface/lerobot/issues/2387 , https://github.com/huggingface/lerobot/issues/1010 , https://wiki.seeedstudio.com/lerobot_so100m_new/

### Firmware skiljer mellan servon
- **Symptom:** `Incorrect status packet` vid kalibrering, eller LeRobot klagar på blandade firmwareversioner.
- **Orsak:** servon med olika firmware (t.ex. 3.9 och 3.10) på samma buss.
- **Åtgärd:** uppdatera alla till samma version med Feetechs FD-verktyg på Windows (Upgrade → Online → Upgrade). Bryt inte ström under uppdateringen, servot kan förstöras. Baudrate i verktyget: 1 000 000.
- **Källa:** https://github.com/huggingface/lerobot/issues/1010 , https://huggingface.co/docs/lerobot/feetech

## Kommunikationsfel under körning

### `[TxRxResult] There is no status packet!` / `Failed to sync read 'Present_Position'`
- **Symptom:** läsning misslyckas, ibland efter några sekunders teleop eller under rörelse.
- **Orsak:** glapp i kablar eller ström, ett servo som gått i skyddsläge, för hög loopfrekvens, eller en ensam transient störning.
- **Åtgärd:** kolla att alla motor-LED lyser (släckt LED = kabeln före är lös). Sänk frekvensen (60 → 30 Hz hjälpte i en issue). Lägg till retries: nyare LeRobot har `num_read_retries` (default 2) i follower-konfigurationen; i äldre versioner har användare satt `sync_read("Present_Position", num_retry=3)`. Vår harness bör fånga felet och försöka igen i stället för att krascha.
- **Källa:** https://github.com/huggingface/lerobot/issues/1252 , https://github.com/huggingface/lerobot/issues/3131 , https://wiki.seeedstudio.com/lerobot_so100m_new/

### `[TxRxResult] Incorrect status packet!` (ofta på `Torque_Enable`)
- **Symptom:** t.ex. `Read failed ... for group_key Torque_Enable_shoulder_pan_...: Incorrect status packet!`
- **Orsak:** korrupt svar på bussen. Kända orsaker: fel spänning (servon i överspänningslarm), olika firmware, instabil DC-matning, USB-hub. Kan även hända sporadiskt när flera leder rör sig samtidigt.
- **Åtgärd:** rätt nätdel, samma firmware, koppla direkt utan hub, retries. Sporadiska fall hanteras med `num_read_retries`.
- **Källa:** https://github.com/huggingface/lerobot/issues/1010 , https://github.com/huggingface/lerobot/issues/1110 , LeRobot `config_so_follower.py`

## Kalibrering

### `ValueError: Magnitude 2114 exceeds 2047 (max for sign_bit_index=11)`
- **Symptom:** kalibreringen kraschar direkt efter första Enter.
- **Orsak:** `Homing_Offset` kan bara vara ±2047. Om en led står för långt från mitten (2048) när "middle of range" registreras blir offseten för stor. Särskilt `wrist_roll`.
- **Åtgärd:** strömcykla (dra ur nätdelen) och kör igen. Ställ alla leder, även `wrist_roll`, nära mitten innan Enter. Fortsätter det: skriv mittposition 2048 med Seeeds/Feetechs verktyg och kalibrera om. Delvis fixat i LeRobot PR #3373.
- **Källa:** https://github.com/huggingface/lerobot/issues/1296 , https://github.com/huggingface/lerobot/issues/3193 , https://wiki.seeedstudio.com/lerobot_so100m_new/

### `wrist_roll` syns inte under kalibreringen
- **Symptom:** bara 5 motorer visas när man rör lederna.
- **Orsak:** avsiktligt. `wrist_roll` är en "full turn"-motor och får hårdkodat intervall 0-4095.
- **Åtgärd:** inget, men positionen `wrist_roll` står i när kalibreringen startar blir dess nolla. Ställ den som i kalibreringsvideon.
- **Källa:** https://github.com/huggingface/lerobot/issues/2924 , LeRobot `so_follower.py`

### `wrist_roll` hoppar eller slår i ändläget (wraparound)
- **Symptom:** handleden vrider sig åt fel håll, hoppar ett halvt varv, eller går mot ett mekaniskt stopp.
- **Orsak:** nollpunkten satt fel vid kalibreringen (leader och follower ca 180° ur fas), eller servots mitt inte på 2048. Vissa kit (Seeed Pro) har hårda stopp på `wrist_roll` trots att mjukvaran antar full rotation.
- **Åtgärd:** kalibrera om med båda handlederna i samma, väldefinierade läge. Hjälper inte det: mittkalibrera servot (2048) med verktyg och kalibrera om. I vår harness: begränsa `wrist_roll` till ett säkert intervall, lita inte på att hela 360° går.
- **Källa:** https://github.com/huggingface/lerobot/issues/3193

### Leden drar mot ändläge direkt efter start (ett varvs offset)
- **Symptom:** efter kalibrering eller connect kör en led (sett på `shoulder_lift`, `wrist_flex`) mot mekaniskt stopp med full last, fast `Present_Position` ser rätt ut.
- **Orsak:** STS3215 kan behålla en multi-turn-räknare som skiljer 4096 steg. Att skriva om offset och gränser rensar den inte.
- **Åtgärd:** strömcykla armen efter kalibrering. Rapporterat i LeRobot 0.7 med firmware 3.10; öppen issue.
- **Källa:** https://github.com/huggingface/lerobot/issues/5324

### Kalibreringen stämmer inte längre / gammal kalibrering används
- **Symptom:** armen hamnar fel efter motorbyte, ombyggnad eller byte av dator.
- **Orsak:** kalibreringsfilen matchar inte längre hårdvaran, eller fel `id` pekar på en annan fil.
- **Åtgärd:** filen ligger i `~/.cache/huggingface/lerobot/calibration/robots/<typ>/<id>.json` (`<typ>` är `so101_follower` i v0.4, `so_follower` i nyare main; kan flyttas med `HF_LEROBOT_CALIBRATION`). Radera den eller svara `c` på frågan för att kalibrera om. Använd samma `id` överallt. Kalibreringen skrivs också till servona (offset och gränser), så en arm som kalibrerats på en annan dator kan bete sig annorlunda.
- **Källa:** https://wiki.seeedstudio.com/lerobot_so100m_new/ , LeRobot `robots/robot.py`, https://github.com/huggingface/lerobot/issues/2693

## Överlast, värme och ström

### Servot blir stelt eller slutar svara
- **Symptom:** ett servo är "halvstelt", svarar inte, eller rapporterar `Overload error` / `Overheat error`.
- **Orsak:** skyddsläge efter överlast eller överhettning; servot slår av moment och ligger kvar i fel tills strömmen bryts. Om ID eller baud ändrats av en annan dator svarar det inte heller.
- **Åtgärd:** strömcykla. Koppla in servot ensamt i debugverktyget och läs ID, baud, spänning och statusbyte. Hjälper inget kan servot vara trasigt.
- **Källa:** https://github.com/huggingface/lerobot/issues/2693

### Gripperservot går sönder
- **Symptom:** gripparen blir stel och kommunikationen fallerar efter att ha hållit ett objekt.
- **Orsak:** gripparen har kört mot ett objekt med fullt moment för länge (t.ex. leaderns trigger helt stängd medan follower håller något). LeRobot-utvecklare bekräftar att servot kan förstöras så.
- **Åtgärd:** LeRobot sätter redan `Max_Torque_Limit=500`, `Protection_Current=250`, `Overload_Torque=25` på gripparen. Behåll dem. I harnessen: stäng till ett mål som motsvarar objektets bredd, inte helt, och övervaka `Present_Load`/`Present_Current`. Ha reservservo på plats om möjligt.
- **Källa:** https://github.com/huggingface/lerobot/issues/2819 , LeRobot `so_follower.py`

### Armen orkar inte / sjunker vid utsträckt läge
- **Symptom:** `shoulder_lift` eller `elbow_flex` når inte målet med last eller utsträckt arm.
- **Orsak:** 7.4V-servon på 5V ger lägre moment (16.5 kg·cm vid 6V, "likely slightly less" vid 5V). Last långt ut.
- **Åtgärd:** håll objekten lätta och nära basen. 12V-servon (30 kg·cm) med 12V 5A+-nätdel är alternativet.
- **Källa:** https://github.com/TheRobotStudio/SO-ARM100

## Rörelsekvalitet

### Leden stannar några steg från målet, beroende på håll
- **Symptom:** samma `Goal_Position` ger olika slutläge beroende på varifrån leden kommer.
- **Orsak:** LeRobot sätter `P_Coefficient=16` (fabrik 32). Låg P räcker inte mot statisk friktion nära målet, så en dödzon uppstår. Uppmätt i en issue: ca 63 ticks fel med P=16, ca 27 med P=32.
- **Åtgärd:** sätt `position_p_coefficient=32` i follower-konfigurationen om precision är viktigare än mjukhet. Läs `Present_Position` efter rörelse i stället för att anta att målet nåddes.
- **Källa:** https://github.com/huggingface/lerobot/issues/3400

### Vibrationer / skakningar / jitter
- **Symptom:** armen skakar under rörelse eller i vila.
- **Orsak:** för snabba eller ryckiga mål (t.ex. en policy eller agent som skickar brusiga kommandon), CPU som inte hinner, för hög P-förstärkning, lösa motorhorn.
- **Åtgärd:** interpolera mål i små steg och använd `max_relative_target`. Skicka inte nya mål snabbare än loopen hinner. Kolla att horn och skruvar sitter. Pröva lägre P om det oscillerar.
- **Källa:** https://github.com/huggingface/lerobot/issues/2557 , LeRobot `config_so_follower.py`

### Ryck vid start
- **Symptom:** armen far snabbt mot en position vid första kommandot.
- **Orsak:** första `Goal_Position` långt från nuvarande läge, eller fel kalibrering.
- **Åtgärd:** läs `Present_Position` först och rampa därifrån. Sätt `max_relative_target`. Ha handen på nätdelen vid första testet.
- **Källa:** LeRobot `so_follower.py` (`send_action`, `ensure_safe_goal_position`)

## Kameror (kort)

- **USB-kamera ger ingen bild:** undvik USB-hubbar, använd USB 3-port direkt. `lerobot-find-cameras opencv` för index. Källa: https://wiki.seeedstudio.com/lerobot_so100m_new/
- **Kamerorna byter index efter omstart:** kör find-cameras igen. Vår harness bör identifiera kameran på annat sätt än index om möjligt.

## Felbitar och felkoder (referens)

| Meddelande | Kod/bit | Betydelse |
|---|---|---|
| `There is no status packet!` | `COMM_RX_TIMEOUT` (-6) | Inget svar: kabel, ström, ID, baud |
| `Incorrect status packet!` | `COMM_RX_CORRUPT` (-7) | Trasigt svar: störning, spänning, firmware |
| `Port is in use!` | `COMM_PORT_BUSY` (-1) | Annan process har porten |
| `Input voltage error!` | bit 0 | Fel matningsspänning |
| `Angle sen error!` | bit 1 | Vinkelsensorfel |
| `Overheat error!` | bit 2 | Överhettning |
| `OverEle error!` | bit 3 | Överström |
| `Overload error!` | bit 5 | Överlast |

Källa: https://github.com/Adam-Software/Feetech-Servo-SDK/blob/master/scservo_sdk/scservo_def.py och `protocol_packet_handler.py` i samma repo.

## Verktyg

- **Feetech FD** (Windows, officiellt): skanna bussen, läs/skriv register, uppdatera firmware. https://www.feetechrc.com/software.html , https://gitee.com/ftservo/fddebug
- **FT_SCServo_Debug_Qt** (Linux/macOS, bara debug, ingen firmware-uppdatering): https://github.com/Kotakku/FT_SCServo_Debug_Qt
- **Seeed RoboController** (mittkalibrering 2048 m.m.): https://github.com/Seeed-Projects/Seeed_RoboController

## Källor

- LeRobot SO-101-guide: https://huggingface.co/docs/lerobot/so101
- LeRobot firmware-guide: https://huggingface.co/docs/lerobot/feetech
- LeRobot follower-kod: https://github.com/huggingface/lerobot/tree/main/src/lerobot/robots/so_follower
- Seeed SO-101-wiki med FAQ: https://wiki.seeedstudio.com/lerobot_so100m_new/
- TheRobotStudio SO-ARM100: https://github.com/TheRobotStudio/SO-ARM100
- LeRobot issues: #1010 https://github.com/huggingface/lerobot/issues/1010 , #1110 https://github.com/huggingface/lerobot/issues/1110 , #1252 https://github.com/huggingface/lerobot/issues/1252 , #1296 https://github.com/huggingface/lerobot/issues/1296 , #2387 https://github.com/huggingface/lerobot/issues/2387 , #2557 https://github.com/huggingface/lerobot/issues/2557 , #2693 https://github.com/huggingface/lerobot/issues/2693 , #2819 https://github.com/huggingface/lerobot/issues/2819 , #2924 https://github.com/huggingface/lerobot/issues/2924 , #3131 https://github.com/huggingface/lerobot/issues/3131 , #3193 https://github.com/huggingface/lerobot/issues/3193 , #3211 https://github.com/huggingface/lerobot/issues/3211 , #3394 https://github.com/huggingface/lerobot/issues/3394 , #3400 https://github.com/huggingface/lerobot/issues/3400 , #5324 https://github.com/huggingface/lerobot/issues/5324
- Feetech SDK (felkoder): https://github.com/Adam-Software/Feetech-Servo-SDK
