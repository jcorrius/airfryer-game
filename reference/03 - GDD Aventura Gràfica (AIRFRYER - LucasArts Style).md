# **AIRFRYER: The Point & Click Adventure**

Game Design Document (GDD) — Especificació Tècnica i Narrativa per a IA

* **Versió:** 1.0  
* **Gènere:** Aventura gràfica *Point & Click* (Comèdia de terror domèstic)  
* **Estil:** Clàssics de LucasArts dels anys 90 (*Day of the Tentacle*, *Maniac Mansion*, *The Secret of Monkey Island*, *Full Throttle*)  
* **Durada objectiu:** 30–50 minuts  
* **Idioma:** Català (contrast dialectal: Adrià en barceloní del Poble-sec / Eliott en mallorquí de Palma)

# **1\. Filosofia de Disseny i Mecàniques Core (Estil LucasArts)**

* **Regla d'or de LucasArts:** El jugador no pot morir ni quedar-se bloquejat en un estat irresoluble (*soft-lock*). Qualsevol decisió errònia, combinació absurda d'objectes o interacció fallida produeix respostes de veu enginyoses, ensurts de baixa intensitat o gags visuals d'animació.  
* **Interfície clàssica (SCUMM-lite):**  
  * **Resolució nativa:** 480x270 píxels (16:9, pixel art nítid amb escalat enter *integer scaling* per conservar contorns nets).  
  * **Taula de verbs:** Format clàssic de 9 accions a pantalla inferior (configurable a selector circular contextual): `MIRAR`, `AGAFAR`, `PARLAR`, `OBRIR`, `TANCAR`, `USAR`, `EMPÈNYER`, `ESTIRAR`, `DONAR`.  
  * **Inventari actiu:** Graella inferior de ranures d'inventari que permet la combinació directa d'elements mitjançant l'ordre `USAR [item_a] AMB [item_b]`.  
* **Mecànica de doble personatge (Dual-Character Switch):**  
  * A partir de l'Acte 2, s'activa un selector d'interfície a la cantonada superior per alternar entre l'**Adrià** (45 anys, barceloní) i l'**Eliott** (6 anys, mallorquí).  
  * **Atributs de l'Adrià:** Gran alçada (accedeix a marbres alts i prestatgeries superiors), força física bruta, manipulació d'eines mecàniques i ús del telèfon mòbil intel·ligent.  
  * **Atributs de l'Eliott:** Cos menut (s'esmuny per espais reduïts o sota mobles), intuïció tecnològica abstracta infantil i afinitat directa per interpretar els patrons de l'Airfryer.  
* **Composició sonora i ritme dramàtic:**  
  * **Smash cut inicial:** Fosa completa en negre \$\\rightarrow\$ Línia de veu tremolosa de l'Eliott \$\\rightarrow\$ Aparició de la tipografia vermella **AIRFRYER** \$\\rightarrow\$ Efecte acústic de subgreu `CLAC!`, seguit de descompressió de vapor `PFFFT-XSSS!` i campana d'avís `PING!` \$\\rightarrow\$ Tall immediat a so d'ocells de Palma i llum diürna.  
  * **Banda sonora:** Composicions melòdiques basades en sintetitzadors FM i analògics dels 80/90 (estil John Carpenter combinat amb l'humor de Michael Land). La cadència augmenta de BPM segons s'incrementa el valor de la temperatura de la cuina.

# **2\. Arquitectura de Dades per a Programació (Màquina d'Estats)**

Estructura de l'arbre global de memòria JSON per al motor d'execució:

```
{
  "act": 1,
  "activeCharacter": "adria",
  "currentRoom": "cuina",
  "kitchenTemp": 22,
  "airfryerState": "OFF_UNPLUGGED",
  "flags": {
    "manualRead": false,
    "croquetesCooked": false,
    "eyebrowBurned": false,
    "toysFused": false,
    "cockroachHunted": false,
    "airfryerOnTerrace": false,
    "airfryerReturned": false,
    "doorLockedRedHot": false,
    "eliottTrapped": false,
    "potFilledWithWater": false,
    "endingUnlocked": null
  },
  "inventory": {
    "adria": [],
    "eliott": []
  }
}
```

## **Màquina d'Estats de l'Airfryer (`airfryerState`)**

* `OFF_UNPLUGGED`: Electrodomèstic fred, apagat i completament desconnectat de la xarxa elèctrica.  
* `IDLE_RED_EYE`: Desendollada, però amb el display frontal il·luminat per un únic punt vermell carmesí.  
* `COOKING_LOUD`: Ventilador de convecció actiu a màxima potència sonora; cistella bloquejada automàticament.  
* `OPEN_TRAP`: Cistella oberta uns centímetres que emet calor i olor de menjar preparat; funciona com a esquer.  
* `OVERDRIVE_SAUNA`: Entorn tancat a temperatura crítica, emanació de vapor d'aire roent i metall incandescent.  
* `DESTROYED`: Carcassa esquerdada, components danyats per aigua freda i curts circuits inactius.  
* `POSSESSED_CYBORG`: Estat lligat al desenllaç alternatiu on el dispositiu s'integra orgànicament amb un personatge.

# **3\. Mapa d'Escenaris (Rooms)**

## **1\. `cuina` (INT. Àtic \- Cuina)**

* **Descripció visual:** Espai de treball domèstic amb rajoles clares. A la dreta hi ha la porta que connecta amb el passadís. Al fons, bloc integrat amb forn, nevera/congelador i microones. A la banda dreta se situa el marbre amb pica d'acer i placa de cocció. A l'esquerra hi ha una prestatgeria sobre la taula massissa de fusta on descansa l'airfryer.  
* **Punts calents (Hotspots):** `porta_passadis`, `porta_terrassa`, `taula_fusta`, `airfryer`, `marbre_pica`, `congelador`, `aixeta`.  
* **Connexions de navegació:** `passadis` (est), `terrassa` (oest, tancament vidre).

## **2\. `passadis` (INT. Àtic \- Passadís)**

* **Descripció visual:** Zona de pas estreta decorada amb elements de la cultura popular de finals de segle XX. Penjats a la paret s'observen pòsters de *2001: A Space Odyssey*, *Christine*, *Gremlins* i *The Thing*, intercalats amb portades de còmics de Robert Crumb i Charles Burns. Hi ha un rellotge digital a la paret.  
* **Punts calents (Hotspots):** `poster_2001`, `poster_christine`, `poster_gremlins`, `poster_thething`, `rellotge_digital`, `porta_cuina`, `porta_eliott`, `porta_menjador`, `porta_bany`.  
* **Connexions de navegació:** `cuina` (nord), `habitacio_eliott` (est), `menjador` (sud), `bany` (oest).

## **3\. `terrassa` (EXT. Àtic \- Terrassa)**

* **Descripció visual:** Zona exterior amb llum mediterrània i vistes sobre els perfils de teulades de Palma. Hi ha una taula rodona d'alumini resistent a la intempèrie, testos amb vegetació urbana, un estenedor de roba i el cubell general d'escombraries de plàstic gruixut.  
* **Punts calents (Hotspots):** `cubell_escombraries`, `taula_exterior`, `estenedor`, `panoramica_palma`, `porta_corredissa`.  
* **Connexions de navegació:** `cuina` (est).

## **4\. `habitacio_eliott` (INT. Dormitori Infantil)**

* **Descripció visual:** Cambra amb llit baix, escriptori petit de fusta aglomerada i una caixa de joguines oberta. Pòsters de *Bola de Drac Z* a la paret i el ninot de drap del personatge infantil Mic damunt el coixí.  
* **Punts calents (Hotspots):** `caixa_joguines`, `llit`, `peluix_mic_spot`, `poster_bola_drac`, `finestra`.  
* **Connexions de navegació:** `passadis` (oest).

## **5\. `menjador` (INT. Saló \- Menjador)**

* **Descripció visual:** Àrea d'oci amb sofà entapissat, moble auxiliar amb televisor de tub CRT connectat a un reproductor VHS, prestatgeries plenes de novel·les gràfiques i una caixa metàl·lica d'eines sobre la taula principal per reformes pendents.  
* **Punts calents (Hotspots):** `tv_crt`, `reproductor_vhs`, `caixa_eines`, `estanteria_llibres`, `quadre_torcat`.  
* **Connexions de navegació:** `passadis` (nord).

## **6\. `bany` (INT. Bany \- Safareig)**

* **Descripció visual:** Enrajolat vintage amb mirall ampli sobre el rentamans, tovalloler de barra, farmaciola d'emergències fixada a la paret i una zona inferior amb rentadora i galledes de neteja.  
* **Punts calents (Hotspots):** `mirall`, `farmaciola`, `aixeta_bany`, `tovalloles`, `galleda`.  
* **Connexions de navegació:** `passadis` (est).

# **4\. Estructura d'Actes i Resolució de Puzles**

## **ACTE 1: La Ganga del Segle**

* **Fita narrativa:** Sopar les croquetes preparades a l'aparell adquirit de segona mà i constatar el seu comportament anòmal.  
* **Puzle 1.1: El manual inintel·ligible**  
  * *Condició inicial:* El document tècnic inclòs amb la màquina està redactat en una llengua desconeguda.  
  * *Acció:* L'Adrià no aconsegueix extreure instruccions clares. Cal canviar o interactuar amb l'Eliott utilitzant `PARLAR` o `DONAR [manual] A [Eliott]`. L'Eliott assenyala el diagrama d'un pollastre amb ulls rodons desorbitats i tradueix el funcionament bàsic: la màquina requereix pujar la temperatura al límit.  
  * *Flag actualitzat:* `"manualRead": true`.  
* **Puzle 1.2: Les croquetes congelades**  
  * *Condició inicial:* El bloc de croquetes està emmagatzemat a la zona superior del congelador, fora de l'abast de l'Eliott.  
  * *Acció:* S'utilitza l'Adrià per aplicar `OBRIR [congelador]` i tot seguit `AGAFAR [croquetes]`. Posteriorment, cal ordenar `USAR [croquetes] AMB [airfryer]`. La màquina s'activa de manera sobtada amb un so metàl·lic seguit d'un xiulet ardent que socarrima la meitat de la cella de l'Adrià.  
  * *Flags actualitzats:* `"croquetesCooked": true`, `"eyebrowBurned": true`.  
* **Puzle 1.3: L'endoll rebel**  
  * *Condició inicial:* L'Adrià es prepara per anar a dormir i decideix desconnectar la màquina per seguretat.  
  * *Acció:* Seleccionar `ESTIRAR [cable]` o `USAR [endoll]`. El cable es desconnecta físicament de la paret, però el díode frontal roman encès en to carmesí (`IDLE_RED_EYE`). S'executa la caminada de tornada al llit a través del passadís fins que se sent un `PING!` agut des de la cuina que força l'inici del segon acte.  
  * *Flag actualitzat:* `"act": 2`.

## **ACTE 2: L'Experiment i la Panerola**

* **Fita narrativa:** Comprovar la naturalesa de l'aparell mitjançant la transformació d'elements inorgànics i expulsar-lo a la terrassa.  
* **Puzle 2.1: El berenar de l'Eliott**  
  * *Condició inicial:* L'Adrià treballa amb el trepant al saló. L'Eliott actua sol a la cuina i vol donar menjar a la màquina.  
  * *Acció:* Desplaçar l'Eliott a `habitacio_eliott` per agafar les figures de Son Goku, Batman i el cotxe vermell. Tornar a la cuina i aplicar `USAR [joguines] AMB [airfryer]`. La màquina inicia un cicle curt de convecció sense corrent i fon els polímers fins a convertir-los en l'element `escultura_daurada`. L'Eliott l'emmagatzema abans de ser descobert.  
  * *Flag actualitzat:* `"toysFused": true`.  
* **Puzle 2.2: La cacera de la panerola mallorquina**  
  * *Condició inicial:* Un insecte de grans dimensions es mou veloçment pel sòl de la cuina i la màquina manté la cistella entreoberta com a trampa.  
  * *Acció:* Seleccionar l'Eliott o l'Adrià per aplicar `USAR [escultura_daurada] AMB [airfryer]` (o dipositar molles de l'Acte 1 a la safata). L'insecte s'enfila cap a l'interior buscant l'esquer, la tapa es tanca amb un cop sec `CLAC!` i de l'escletxa sorgeix una bafarada amb aroma de rostit de diumenge.  
  * *Flag actualitzat:* `"cockroachHunted": true`.  
* **Puzle 2.3: El trasllat pesant**  
  * *Condició inicial:* L'Adrià decideix treure la màquina de l'habitatge per la calor radiant que desprèn.  
  * *Acció:* L'intent d'agafar-la directament amb les mans nues falla pel perill de cremada. Cal anar al taulell per fer `AGAFAR [drap]` o utilitzar la tovallola del bany. Executar `USAR [drap] AMB [airfryer]` controlant l'Adrià per transportar-la fins a la taula metàl·lica de l'exterior. Tot seguit, cal tancar la porta corredissa i aplicar `TANCAR [pestell]`.  
  * *Flags actualitzats:* `"airfryerOnTerrace": true`, `"act": 3`.

## **ACTE 3: 03:14 — La Cuina de Convecció**

* **Fita narrativa:** Neutralitzar l'amenaça tèrmica a la cuina, alliberar l'Eliott i desactivar definitivament el mecanisme.  
* **Puzle 3.1: El retorn i la queixa digital**  
  * *Condició inicial:* A les 03:14 AM la temperatura puja sobtadament a 38 °C. L'electrodomèstic torna a ser damunt la taula de fusta, deixant dues marques fumegants.  
  * *Acció:* L'Adrià es nega a procedir sense documentar l'estafa comercial. S'ha de seleccionar `USAR [mobil] AMB [airfryer]` per registrar les marques i el cable flotant.  
  * *Flag actualitzat:* `"airfryerReturned": true`.  
* **Puzle 3.2: El bloqueig del pestell roent**  
  * *Condició inicial:* L'Eliott s'acosta a l'aparell amb el ninot del Mic. La cistella absorbeix l'extrem de la seva màniga dreta i bloqueja la sortida tancant la porta d'accés de cop. El metall del pestell adquireix un to roig viu per la calor interna.  
  * *Acció:* Des de l'interior amb l'Eliott o assistit des de la porta per l'Adrià, cal emprar el teixit humit de la pica per agafar el pestell sense cremades o realitzar `ESTIRAR [Eliott]` combinat amb teixits gruixuts per salvar el braç del nen.  
  * *Flags actualitzats:* `"doorLockedRedHot": true`, `"eliottTrapped": false`.  
* **Puzle 3.3: L'atac d'aigua freda (Clímax)**  
  * *Condició inicial:* Els selectors frontals de l'aparell no responen i el volum de calor amenaça la integritat de la cuina.  
  * *Acció:* L'Adrià agafa l'element `olla` situada als fogons. S'ha de portar a la pica i executar `USAR [aixeta] AMB [olla]` per obtenir `olla_amb_aigua`. Posteriorment, s'aplica `USAR [olla_amb_aigua] AMB [airfryer]`. El xoc tèrmic produeix una densa boira blanquinosa (`CRAC-XSSS!`). Finalment, el jugador empra `USAR [olla] AMB [airfryer]` per descarregar cops contundents (`CLANG! CLANG! CLANG!`) fins a destruir els circuits principals.  
  * *Flags actualitzats:* `"potFilledWithWater": true`, `"airfryerState": "DESTROYED"`.

# **5\. Desenllaços Jugables (Epíleg a la Terrassa)**

Durant el matí posterior, l'Adrià i l'Eliott esmorzen a l'exterior:

* **Final A — El Clàssic (Retorn domèstic / *Inside No. 9*):**  
  * *Condició d'activació:* L'Adrià utilitza el seu dispositiu mòbil per publicar una ressenya destructiva d'una sola estrella contra el venedor de Wallapop.  
  * *Seqüència de tancament:* En revisar visualment el cubell d'escombraries de la terrassa (`MIRAR [cubell_escombraries]`), s'aprecia una llum vermella que s'activa sota la tapa de plàstic. Sonarà el clàssic `PING!` abans d'un tall ràpid a crèdits.  
  * *Flag:* `"endingUnlocked": "A"`.  
* **Final B — El Cíborg (Mecanització orgànica / *HAL 9000*):**  
  * *Condició d'activació:* L'Adrià serveix el plat de pa amb sobrassada freda i fa un comentari lamentant no tenir cap mètode ràpid per escalfar-la.  
  * *Seqüència de tancament:* L'Eliott pronuncia en dialecte de Palma: *"No te preocupis, papa. Ja la fonc jo."* El personatge s'aixeca la roba per mostrar la safata d'acer d'un electrodomèstic incrustada a la caixa toràcica. Les seves pupil·les s'il·luminen com dos focus carmesí, acompanyades d'un cop d'aire roent i el so `PING!` abans del negre absolut.  
  * *Flag:* `"endingUnlocked": "B"`.

# **6\. Diccionari d'Objectes d'Inventari (Items)**

| ID Objecte | Nom visible | Ubicació inicial | Usos principals |
| :---- | :---- | :---- | :---- |
| `manual` | Manual groguenc | `cuina (damunt taula de fusta)` | Es llegeix amb l'Eliott per entendre els símbols de calor. |
| `croquetes` | Croquetes congelades | `cuina (interior del congelador)` | S'introdueixen a l'airfryer per activar el primer ensurt. |
| `drap` | Drap de cuina | `cuina (damunt marbre de la pica)` | Permet manipular elements ardents i protegir mans. |
| `goku` | Figura de Son Goku | `habitacio_eliott (caixa joguines)` | Part del lot per a l'experiment de fosa tèrmica. |
| `batman` | Figura de Batman | `habitacio_eliott (caixa joguines)` | Part del lot per a l'experiment de fosa tèrmica. |
| `cotxe_vermell` | Cotxe de joguina vermell | `habitacio_eliott (caixa joguines)` | Referència a Christine, component de l'escultura fosa. |
| `escultura_daurada` | Croqueta de joguines | `cuina (obtinguda de l'airfryer)` | Funciona com a esquer atraient per a la panerola. |
| `peluix_mic` | Peluix del Mic | `habitacio_eliott (damunt el llit)` | Desbloqueja línies de diàleg i actua en el parany de l'Acte 3\. |
| `tornavis` | Tornavís pla | `menjador (dins la caixa d'eines)` | Permet interaccions fallides intentant desmuntar carcasses. |
| `sabatilla` | Sabatilla de casa | `bany (vora el rentamans)` | Utilitzada en intents d'esclafar la panerola. |
| `mobil` | Telèfon intel·ligent | Inventari de l'Adrià | Permet fer fotografies per a la reclamació i ressenyes. |
| `olla` | Olla metàl·lica | `cuina (damunt la zona de fogons)` | Contenidor per transportar aigua freda i eina d'impacte. |
| `torrada_sobrassada` | Pa amb sobrassada | `cuina / terrassa` | Desencadenant gastronòmic per activar el Final B. |

# **7\. Referències Culturals i Interaccions Secundàries**

* **Pòster de *2001: A Space Odyssey* (`passadis`):** Aplicar `PARLAR [poster_2001]` fa que l'Adrià imiti la veu de Douglas Rain: *"Ho sento, Adrià, em temo que no puc deixar-te fer croquetes."*  
* **Pòster de *Christine* (`passadis`):** En examinar-lo amb l'Eliott, aquest assenyala la similitud exacta entre la carrosseria vermella del vehicle i el to del pilot lluminós de l'airfryer.  
* **Pòster de *Gremlins* (`passadis`):** La descripció textual recorda: *"Tres normes bàsiques: no exposar-lo a la llum, no donar-li menjar passada la mitjanit i mai tirar-li aigua."* Anticipa de forma irònica la resolució final per xoc tèrmic.  
* **Pòster de *The Thing* (`passadis`):** L'observació d'aquest cartell fa reflexionar l'Adrià sobre la desconfiança envers qualsevol màquina moderna connectada a la llar.  
* **Llibres i còmics del menjador:** Conté exemplars d'obres de Robert Crumb i de la novel·la gràfica *Black Hole* de Charles Burns, reforçant l'ambientació contracultural de l'habitatge.  
* **Autoreferències LucasArts:** Si s'intenta combinar elements absurds com un drap amb una politja a la cuina, l'Adrià respondrà trencant la quarta paret explicant que les solucions amb pollastres de goma pertanyen a una altra època del gènere.  
* **Cinta VHS del menjador:** L'etiqueta manuscrita indica *"Concert Bar Mavi '96"*, acompanyada d'una gravació televisiva del combat d'en Vegeta a *Bola de Drac*.

# **8\. Sistema Multiidioma i Localització (4 Idiomes)**

* **Menú inicial de selecció d'idioma:** Abans del Pròleg, una pantalla senzilla sobre fons negre amb 4 opcions en *pixel art*: `CATALÀ`, `CASTELLANO`, `ENGLISH`, `FRANÇAIS`. L'idioma seleccionat es desa a `user://settings.json` per a futures partides i es pot canviar des del menú de pausa (`ESC`).  
* **Tractament dialectal:**  
  * **Català (`ca`):** Es manté intacte el contrast dialectal del guió original. **Adrià** parla català central/barceloní del Poble-sec (*"de trinca"*, *"al Poble-sec"*, *"no fotis"*) i **Eliott** parla mallorquí de Palma amb article salat (*"es motor"*, *"sa màquina"*, *"idò"*, *"encalentesc"*).  
  * **Castellà (`es`), Anglès (`en`) i Francès (`fr`):** S'adapta a un registre neutre i natural, o bé es poden introduir petits matisos regionals equivalents si es vol potenciar la comèdia (per exemple, un registre urbà/pragmàtic per a l'Adrià i un to infantil/espontani per a l'Eliott).  
* **Arquitectura de textos per a IA (i18n JSON):**  
  * Tots els textos (verbs, noms d'objectes, descripcions i diàlegs) han d'estar desacoplats del codi en 4 fitxers: `locales/ca.json`, `locales/es.json`, `locales/en.json` i `locales/fr.json`.  
  * Exemple d'estructura d'entrada JSON: `{ "ui": { "verbs": { "look": "MIRAR", "take": "AGAFAR", ... } }, "dlg": { "act1_p1_adria": "Quinze euros, Eliott. Quinze. I nova de trinca." } }`

# **9\. Motor Recomanat i Empaquetat (AGS per a Windows vs Godot)**

* **Opció escollida: Adventure Game Studio (AGS) 3.6.x (branca estable) per a Windows.**  
  * *Avantatges d'AGS per a AIRFRYER:*  
    * **ADN pur dels 90:** Està dissenyat específicament per a aventures gràfiques *point-and-click* clàssiques i ja resol de sèrie les mecàniques pròpies del gènere (caminades amb *walkable areas*, profunditat amb *walk-behinds* / escala per perspectiva, *hotspots*, inventari, diàlegs i transicions).  
    * **Menys codi d'infraestructura:** En lloc de programar des de zero un sistema de *rooms*, *pathfinding* o interacció d'objectes, pots centrar l'esforç en els puzles, la comèdia, el ritme i la màquina d'estats (`airfryerState` i `kitchenTemp`).  
    * **Distribució directa en `.zip` a Windows:** Es pot compilar i empaquetar en un `.zip` autònom per a Windows perquè l'usuari el descomprimeixi i l'executi directament sense instal·ladors complexos.  
    * **Comunitat i plantilles clàssiques:** Compta amb molts anys de recursos, *scripts* i plantilles de verbs i inventari pensats per emular l'estil LucasArts / Sierra.  
  * *Contres a tenir en compte:*  
    * La generació de codi i *scripts* d'AGS amb IA requereix més supervisió i comprovació manual que en motors d'ús general, i l'ecosistema d'editor natiu és principalment Windows.  
  * **Compatibilitat òptima:** AGS 3.6.x ofereix la millor compatibilitat amb plantilles clàssiques de 9 verbs, Wine (per editar des de Linux) i compilació desatesa via línia d'ordres (`/compile`) en fluxos de CI.  
  * **Entorn de treball a Linux i flux de sprites:**  
    * **Edició i proves:** Edició a Linux mitjançant un prefix dedicat de Wine (`AGSEditor.exe`) i prova ràpida amb el motor AGS natiu per a Linux (o via Wine per validar el comportament exacte a Windows).  
    * **Flux gràfic:** Dibuix i retoc de sprites i fons en entorn natiu (Aseprite / LibreSprite / GIMP) en format **32-bit PNG amb transparència alfa**, desant sempre els fitxers font a la carpeta `art/` i emprant l'opció **Re-import from source** de l'Sprite Manager d'AGS.  
  * **Mida estimada i requisits mínims (Windows):**  
    * **Mida estimada:** Sense doblatge (només text \+ música/SFX en format `.ogg`): \~25–60 MB descomprimit (\~20–45 MB en fitxer `.zip`). Amb doblatge complet en els 4 idiomes: \~120–250 MB.  
    * **Requisits mínims:** Sistema operatiu Windows 7/8/10/11 (64 bits), processador dual-core \~1.5 GHz+, 2 GB de memòria RAM, targeta gràfica integrada amb suport Direct3D 9 / OpenGL i 100–300 MB d'espai lliure al disc dur.

# **10\. Interfície Clàssica de 9 Verbs (Estil Monkey Island)**

La pantalla (`480x270` o `320x180`, escalada en *integer scaling* 16:9) es divideix en tres franges fixes:

* **Àrea de joc (70% superior):** Escenari pixel art amb els personatges, *hotspots* i punter de ratolí en creu.  
* **Línia d'acció (franja fina central):** Mostra en temps real la frase construïda (ex.: `USAR Olla metàl·lica AMB Airfryer`).  
* **Panell inferior SCUMM (30% inferior):**  
  * **Esquerra (graella 3x3):** Els 9 verbs clàssics fixos:  
    `DONAR` \| `OBRIR` \| `TANCAR`  
    `AGAFAR` \| `MIRAR` \| `PARLAR`  
    `USAR` \| `EMPÈNYER` \| `ESTIRAR`  
  * **Dreta:** Graella d'inventari (2x4 o amb fletxes amunt/avall) amb icones *pixel art*.  
  * **Botó de canvi de personatge (Acte 2+):** Retrat pixel art de l'Adrià / Eliott a la cantonada superior esquerra per alternar amb un clic o tecla `TAB`.

# **11\. Presentació (Intro) i Títols de Crèdit**

## **Seqüència d'Obertura (Flux exacte)**

* **Pantalla de selecció d'idioma:** Fons negre, logotip discret i els 4 botons (`CATALÀ`, `CASTELLANO`, `ENGLISH`, `FRANÇAIS`).  
* **Pròleg sonor (Smash Cut):** Pantalla negra amb brunzit greu de ventilador i respiració agitada. Veu tremolosa de l'Eliott (*"Papa, papa... m'està fregint..."*).  
* **Títol principal animat:** Sobre negre absolut apareix **AIRFRYER** en vermell sang amb animació de lletres fonent-se per calor extrema. Impacte sonor simultani: `CLAC!` (subgreu metàl·lic) \+ `PFFFT-XSSS!` (buf ardent) \+ `PING!` reverberant.  
* **Tall sec a l'Acte 1:** Silenci plàcid, ocells de Palma i llum de capvespre a la `cuina`.  
* **Menú principal discret (si es prem `ESC` o un cop acabat el joc):** `NOVA PARTIDA`, `CARREGAR`, `IDIOMA`, `CRÈDITS`, `SORTIR`.

## **Títols de Crèdit (Final A i Final B)**

* Després del `PING!` final i del tall a negre, arrenca una base de sintetitzador retro dels 80/90 (estil John Carpenter / LucasArts).  
* **Crèdits en *scroll* vertical pixel art:**  
  * `GUIÓ I IDEA ORIGINAL` — Jesús Corrius i Llavina  
  * `DISSENY DE PUZLES I GDD` — AIRFRYER Project  
  * `PROGRAMACIÓ I MOTOR` — Adventure Game Studio (AGS) 3.6.x  
  * `INSPIRACIÓ` — 2001: A Space Odyssey, Christine, Gremlins, The Thing & els clàssics de LucasArts  
  * `AGRAÏMENT ESPECIAL` — A les croquetes congelades i al venedor de Wallapop  
* **Gag post-crèdits:** Al final dels crèdits apareix una notificació estil Wallapop a la pantalla negra (*"Gràcies per jugar\! Valora aquest joc de 1 a 5 estrelles"*) i, facis el clic que facis, sona un últim i suau `PING!`.

