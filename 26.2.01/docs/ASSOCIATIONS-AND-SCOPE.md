# Update 0.10.15 — ARERR 12074

The historical 0.10.5 specification below is retained for context, not deployment guidance. All 20 deployed definitions now use one key per side. Twelve current-revision relationships use Native Revision (536871000) alone. See RELEASE-0.10.15.md and association-plan.json for the authoritative current mapping. Do not configure composite IS record associations.

# Helix Standup – native associations och applikationsägd komponent

## Status i 0.10.5

Detta är en **validerad relationsspecifikation, inte importerade Association Definitions**. Alla fält-ID:n och fälttyper nedan har kontrollerats mot de 20 faktiska recorddefinitionerna i respektive SDK-träd. `association-plan.json` är utvecklingsdokumentation, inte en fil som ska importeras till Helix. Ingen ny databasstruktur eller serverbehörighet ändras i 0.10.5.

## Native associations

BMC Helix 26.2 stöder direkta associationer via befintliga nyckelfält. Välj Workspace → Helix Standup → Associations → New. Använd associationens namn enligt tabellen, första och andra record, **Has Many**, befintliga fält (skapa inte nya främmande nycklar), scope Application/Library, och Enable association. För denna övergång ska Enforce referential integrity vara av och kaskadradering inte användas. Den nuvarande skrivmotorn skapar barn först och huvudrecord sist, och äldre revisioner kan finnas kvar. BMC anger dessutom att referensintegritet inte kan ändras efter skapande och att associationer till externa records inte stöds.

Alla recordnamn nedan har prefix `com.hlx.standup:Helix Standup `. Fält-ID:n anges för att undvika att blanda ihop den logiska Key med corefältet ID (379).

| Association (prefix Helix Standup) | Första record och nyckel | Andra record och främmande nyckel |
|---|---|---|
| Team to Profiles | Team: Key (536870913) | Profile: Team ID (536871016) |
| Team to Membership Requests | Team: Key (536870913) | Membership Request: Team ID (536871016) |
| Template to Profiles | Template: Key (536870913) | Profile: Template ID (536871004) |
| Team to Meetings | Team: Key (536870913) | Meeting: Team ID (536871016) |
| Profile to Meetings | Profile: Key (536870913) | Meeting: Profile ID (536871017) |
| Profile to Events | Profile: Key (536870913) | Event: Profile ID (536871017) |
| Team to Current Members | Team: Key (536870913) + Native Revision (536871000) | Team Member: Team ID (536871016) + Native Revision (536871000) |
| Template to Current Questions | Template: Key (536870913) + Native Revision (536871000) | Template Question: Template ID (536871004) + Native Revision (536871000) |
| Profile to Current Questions | Profile: Key (536870913) + Native Revision (536871000) | Profile Question: Profile ID (536871017) + Native Revision (536871000) |
| Profile to Current Inactive Members | Profile: Key (536870913) + Native Revision (536871000) | Profile Inactive Member: Profile ID (536871017) + Native Revision (536871000) |
| Text to Current Values | Text: Key (536870913) + Native Revision (536871000) | Text Value: Scope Key (536870916) + Native Revision (536871000) |
| Event to Participants | Event: Key (536870913) + Native Revision (536871000) | Meeting Participant: Scope Key (536870916) + Native Revision (536871000) |
| Event to Questions | Event: Key (536870913) + Native Revision (536871000) | Meeting Question: Scope Key (536870916) + Native Revision (536871000) |
| Event to Inactive Members | Event: Key (536870913) + Native Revision (536871000) | Meeting Inactive Member: Scope Key (536870916) + Native Revision (536871000) |
| Event to Reorder Items | Event: Key (536870913) + Native Revision (536871000) | Meeting Reorder Item: Scope Key (536870916) + Native Revision (536871000) |
| Meeting to Current Participant Results | Meeting: Key (536870913) + Native Revision (536871000) | Meeting Participant Result: Scope Key (536870916) + Native Revision (536871000) |
| Meeting to Current Help | Meeting: Key (536870913) + Native Revision (536871000) | Help: Scope Key (536870916) + Native Revision (536871000) |

**Revisionsnyckeln är viktig:** för de sammansatta relationerna behöver både nyckel och Native Revision matcha. Om din Association Designer endast låter dig välja ett nyckelpar ska du inte skapa dessa relationer med enbart Key; då kan gamla eller delvis skrivna barn felaktigt ingå. Kontrollera SDK-/exportstödet för sammansatta nycklar först, alternativt bygg en separat aktuell dataprojektion.

Meeting är ännu en rapporteringsprojektion, medan Event fortfarande är auktoritativt för pågående möten. Koppla inte Meeting till alla start/reorder-barn som om de redan vore live-deltagare i en auktoritativ modell. Ingen association direkt mot ARS:User: externa records stöds inte av native association enligt BMC. Login Name kan användas som ett logiskt samband i rapporter.

### För att skapa deploybara definitioner

1. Skapa först `Helix Standup Team to Profiles` i sandbox: Team.Key (536870913) → Profile.Team ID (536871016), Has Many, scope Application/Library, ingen referensintegritet eller kaskadradering.
2. Exportera Helix Standup från samma SDK-version. Hämta den faktiska `.def`-filen i `db/association/` (helst också ett exempel på sammansatt nyckel).
3. Använd den exporten som mall för övriga associationer, med unika GUID:er och korrekta owner/overlay-värden. Validera mot recorddefinitionerna, importera till sandbox, och kontrollera att record association-navigering returnerar rätt poster för både befintliga och nybildade team.
4. Checka in den verifierade exporten under `app/definitions/db/association/` i båda SDK-träden. Behåll record-GUID:er och fält-ID:n.

## Applikationsägd komponent

BMC dokumenterar att en view component kan tillhöra en **coded application** eller en library. Den nuvarande komponenten registreras från `com.hlx.standup.lib`; applikationen `com.hlx.standup` har ett beroende till den. Eftersom komponenten bara används av Standup är en appägd komponent en rimlig målarkitektur.

Enbart scope BUNDLE på record/view/association innebär däremot inte automatiskt att en Angular view component döljs i andra applikationers palett. BMC:s dokumentation om object definition scope beskriver definitioner, inte en verifierad privat flagga för RxViewComponentRegistryService.

### Säker övergång till en bundle

- Behåll `com.hlx.standup`, befintliga records och deras GUID:er. Generera ett nytt SDK-appträd med `isApplication=true` och `skipUICodeGeneration=false` i en isolerad byggkatalog.
- Synkronisera runtime, design, shared och registreringsmodulen till applikationens eget Angular-projekt; låt SDK generera manifest och Module Federation. Behåll befintlig component type `com-hlx-standup-meeting` om den genererade registreringen stödjer det.
- Ta bort library-beroendet i Maven/manifest först när den appägda komponenten har byggts och verifierats. Kontrollera att Dashboard och Administration använder rätt ägarbundle.
- Verifiera i en ren sandbox att appens palett visar komponenten och att en annan apps palett inte erbjuder den. Testa både nyinstallation och uppgradering, inklusive bevarade temavärden och recordmappningar.
- Avinstallera inte det gamla libraryt innan den nya ägaren och alla referenser är verifierade. Två samtidiga registreringar med samma component type kan krocka. Det gamla libraryt ska avvecklas i ett kontrollerat steg efter migrationen.

I 0.10.5 behålls båda bundle-ID:n, beroendet och tidigare deploymentflöde. Det finns ingen påstådd privat palettregistrering eller server-RLS i denna version.

## BMC-referenser

- [Creating record associations (26.2)](https://docs.helixops.ai/bin/Service-Management/Innovation-Suite/BMC-Helix-Innovation-Suite/is262/Tailoring-applications-and-automating-processes/Creating-the-definitions-for-a-tailorable-application/Defining-record-definitions-to-store-and-manage-data/Creating-record-associations/)
- [Introduction to view components and view actions (26.2)](https://docs.helixops.ai/bin/Service-Management/Innovation-Suite/BMC-Helix-Innovation-Suite/is262/Developing-applications-by-using-BMC-Helix-Innovation-Studio/Developing-and-deploying-code-based-applications/Introduction-to-view-components-and-view-actions/)
- [Object definition scope (26.3)](https://docs.helixops.ai/bin/Service-Management/Innovation-Suite/BMC-Helix-Innovation-Suite/is263/Getting-started/Key-concepts/Application-development-overview/BMC-Helix-Innovation-Studio-application-components/Object-definition-scope/)
