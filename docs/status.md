# Läget

Här synkar laget: vad som är beslutat, vad som är klart och vad som är
nästa steg. Uppdatera filen när något blir klart eller ändras.

**Senast uppdaterad:** 2026-12-04, kväll.

## Beslut

- **Spår: Track 3 "Robots for Good" (Qualia), Alternativ A "Put an agent in
  control".** Preliminärt. Motivering och plan i
  [track3-alt-a.md](track3-alt-a.md).
- **Armen är SO-101**, så vi bygger på LeRobot i stället för att skriva egna
  drivrutiner.
- **Python i en venv i repot** (`.venv/`, gitignorerad), CPU-PyTorch på
  datorer utan NVIDIA. Se [setup.md](setup.md).

## Hårdvara vi har

| Vad | Status |
|---|---|
| SO-101, två stycken | Utdelade. Troligen leader och follower, inte bekräftat |
| USB-kamera | En USB-kamera ("USB2.0_CAM1") kopplades in under kvällen. Oklart om den hör till armkitet |
| Kamera ovanifrån för kalibreringen | Inte ordnad än |

## Klart

- [x] Repot med uppdraget och analysen av Track 3 A
- [x] LeRobot 0.7.0 installerat och kontrollerat på en laptop (Linux, CPU)
- [x] Kontrollerat i den installerade koden: kalibrering, teleoperation,
      followerns Python-API, inbyggd stegbegränsning (`max_relative_target`)
      och att IK-modulen finns (kräver extran `placo-dep`)

## Nästa steg

1. Koppla in armarna, hitta portarna och kalibrera båda. Spara kalibreringen
   i `calibration/` och committa den (se setup.md, steg 3).
2. Teleoperation för att se att båda armarna fungerar.
3. Första rörelsen från Python: läs lederna, öppna och stäng gripdonet.
4. Spara namngivna poser (hem, överlämning, ovanför lådorna) genom att föra
   leadern och läsa av ledvärdena.
5. Kamera ovanifrån och kalibrering mellan kamera och bord med ArUco.
6. Skills `locate`, `pick`, `place` och agentloopen.
7. Välj story: "Räck mig medicinburken" eller sortering för återvinning.

## Öppna frågor

- Är de två armarna en leader och en follower?
- Har vi armarna för oss själva hela Fixathon, eller delar vi med andra lag?
- Hör USB-kameran till kitet, och får vi montera en kamera ovanför bordet?
- Hur får vi tillgång till Qualia?

## Så synkar vi

- `git pull` innan du börjar och `git push` när du är klar med något.
- Kör `main` direkt så länge vi är få och jobbar i olika filer. Krockar vi
  går vi över till grenar.
- Ändrar du något i installationen eller hittar en fallgrop: skriv in den i
  [setup.md](setup.md), under Felsökning.
- Committa kalibreringsfilerna, men aldrig nycklar eller tokens (Nebius,
  Qualia med flera). De hör hemma i en `.env` som inte committas.
