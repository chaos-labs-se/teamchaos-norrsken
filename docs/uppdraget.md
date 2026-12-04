# Uppdraget: Physical AI

Sammanfattning med egna ord av utmaningens Notion-sida, läst 2026-12-04.
Originalet är källan om något skiljer sig:
<https://app.notion.com/p/norrskenfoundation/Physical-AI-4294b2eeb66380239cd2e9101cf2a8d6>

## Ramen

Utmaningen handlar om AI som förstår, förutsäger och agerar i den fysiska
världen: sensorer, datorseende, robotik och simulering. Lösningen ska bidra
till en säkrare, friskare eller mer hållbar framtid. Man behöver inte bygga en
robot; simulering och syntetiska miljöer räknas också.

Tre spår, man väljer ett. Egna idéer och metoder är välkomna inom spåret.

| Spår | Partner | Kärnan |
|---|---|---|
| 1. AI that Understands the Physical World | NVIDIA, Nebius, Flox | Vilda djur och människor som krockar: vägar, järnvägar, åkermark |
| 2. Prompt, Snap, Solve | Atech | Bygg en fysisk AI-pryl med Atechs modulära hårdvarukit |
| 3. Robots for Good | Qualia | Lär en robotarm en praktisk färdighet med social eller miljömässig nytta |

**Gemensamt för alla spår:** en fungerande prototyp eller proof of concept,
plus en kort video som juryn bedömer efter Fixathon.

## Track 1: Flox (vilda djur)

Välj ett av tre underspår:

- **A. Var är älgen?** Uppskatta var ett djur som syns i en viltkamera befinner
  sig på kartan (avstånd, storlek, riktning) med hjälp av flyg- eller
  satellitbild, med så lite manuell kalibrering som möjligt.
- **B. Floxland.** Generera syntetisk viltkamerafilm (djur, miljöer, väder,
  ljus) i 3D eller med AI-världsmodeller. Testet är om en detektionsmodell
  tränad på den syntetiska världen blir bättre i den verkliga.
- **C. Vad säger räven?** Finjustera en text-till-tal-modell så att den
  genererar styrbara djurläten.

## Track 2: Atech (fysiska prylar)

Bygg en prototyp med Atechs kit som löser ett verkligt problem och reagerar på
verkliga signaler. Det finns 10 "Big Kits" på plats, och ingen
elektronikerfarenhet krävs. Prototypen ska vara redo att testas av de den är
byggd för. Bonus: en avsiktsförklaring (letter of intent) från någon som
berörs av problemet.

## Track 3: Qualia (robotarmar), vårt preliminära val

**Uppgiften:** hitta ett verkligt socialt problem eller miljöproblem och lär en
robotarm en praktisk färdighet som kan bidra till att lösa det. Visa
färdigheten, vem som har nytta av den och varför.

Välj ett av två alternativ:

- **A. Put an agent in control.** Låt kodagenten ta kontroll över robotarmen och
  bygg en harness runt den. Agenten skapar återanvändbara skills för att hitta
  objekt och styra roboten.
  *Bonus:* harnessen fungerar offline, utan uppkopplad agent.
- **B. Learn from demonstrations.** Spela in demonstrationer på den riktiga armen
  eller i simulering, använd Qualia för att behålla de bra, träna en modell
  (ACT eller π0.5) och spela in roboten när den utför uppgiften.
  *Bonus:* visa hur mycket roboten förbättrades med renare data.

**Leverans:** video där roboten utför uppgiften (eller den simulerade roboten),
med förklaring av hur färdigheten togs fram och hur den bidrar till det valda
problemet.

**Exempel på inriktningar från arrangören:** tillgänglighet (hämta saker åt
någon med nedsatt rörlighet), vård (sortera material), cirkulär ekonomi
(sortera för återvinning eller reparation), matsvinn (sortera förpackad mat,
matdonationer), arbetsmiljö (repetitiva eller tunga moment).

**Förutsättningar på plats:**

- **Tre robotarmar** delas mellan alla lag. Arrangören rekommenderar att man
  förbereder i simulering innan man testar på hårdvaran.
- Följ säkerhetsinstruktionerna från teamet på plats när armarna körs.
- Hårdvaruspecifikationer och inloggning till Qualia delas ut under Fixathon.
- Arrangörens tips: börja med en tydligt avgränsad uppgift (plocka, flytta,
  sortera). Med agentspåret: bryt ner uppgiften i små återanvändbara skills.
  Mät hur tillförlitligt roboten utför uppgiften och dokumentera var den
  har problem.

## Verktyg och resurser

### Track 3

| Resurs | Vad | Länk |
|---|---|---|
| Qualia | Granska och rensa robotdata, träna ACT eller π0.5 | <https://app.qualia.dev> |
| LeRobot (Hugging Face) | Öppna verktyg, dataset och modeller för robotinlärning | <https://github.com/huggingface/lerobot> |
| ACT | Imitationsinlärning från inspelade demonstrationer | <https://github.com/tonyzhaozh/act> |
| OpenPI (Physical Intelligence) | Öppna vision-language-action-modeller, bland annat π0.5 | <https://github.com/Physical-Intelligence/openpi> |
| TRLC-DK1 | Öppen robotarm, hårdvara och dokumentation | <https://github.com/robot-learning-co/trlc-dk1> |
| ROS | Bibliotek och verktyg för robotstyrning | <https://www.ros.org> |

### Alla spår

| Resurs | Vad | Länk |
|---|---|---|
| NVIDIA Isaac Sim | Robotsimulering, syntetisk data | <https://developer.nvidia.com/isaac/sim> |
| NVIDIA Omniverse | Fysikbaserade simuleringar och digitala tvillingar | <https://developer.nvidia.com/omniverse> |
| NVIDIA SimReady Assets | Simuleringsklara 3D-objekt | <https://huggingface.co/datasets/nvidia/simready-assets> |
| NVIDIA Skills: CAD to SimReady | Agentskills som gör CAD-modeller simuleringsklara | <https://github.com/NVIDIA/skills/tree/main/skills/omniverse-cad-to-simready> |
| Nebius AI Cloud | GPU-moln för träning och inferens (krediter delas ut på plats) | <https://nebius.com/> |
| Nebius Token Factory | Förtränade modeller via API (krediter delas ut på plats) | <https://nebius.com/services/token-factory> |
| Tavily | Webbsök och innehållsextraktion för agenter | <https://www.tavily.com/> |
| OpenCV | Datorseende: detektera, spåra, analysera bild och video | <https://opencv.org> |
| PyTorch | Träna och finjustera modeller | <https://pytorch.org> |

Notion-sidan har också en valfri "AI starter prompt" för att komma igång. Ett
av dess steg ligger i ett synkat block som vi inte har behörighet att läsa.
