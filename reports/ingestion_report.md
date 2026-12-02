# Rapport d'ingestion — CS-25

Source : `data/raw/cs25_amdt27.pdf` — Easy Access Rules for Large Aeroplanes (CS-25) (Amendment 27)

Généré par `scripts/ingest.py`. À relire à la main pour valider le découpage.

## Statistiques de contrôle

| Indicateur | Valeur |
|---|---|
| Chunks | 1362 |
| Articles distincts | 808 |
| Articles par type | AMC: 352, CS: 456 |
| Chunks par type | AMC: 844, CS: 518 |
| Articles vides | 1 (Appendix A) |
| Chunks > 1500 tokens (estimés) | 0 |
| Taille des chunks (tokens estimés) | médiane 469, max 1500 |
| Articles CS listés dans les signets du PDF | 439 |
| … dont absents des chunks | 0  |
| Articles CS sans tag `[Amdt 25/x]` | 185 |

### Articles attendus

| Article | Présent | Chunks |
|---|---|---|
| CS 25.1309 | oui | 1 |
| AMC 25.1309 | oui | 23 |
| CS 25.1322 | oui | 1 |
| AMC 25.1322 | oui | 20 |
| CS 25.571 | oui | 2 |
| AMC 25.571 | oui | 26 |
| CS 25.803 | oui | 1 |
| CS 25.807 | oui | 2 |
| CS 25.810 | oui | 2 |
| CS 25.853 | oui | 1 |
| CS 25.1419 | oui | 1 |
| CS 25.1529 | oui | 1 |
| CS 25.1583 | oui | 1 |
| AMC 25-11 | oui | 52 |
| Appendix F | oui | 22 |
| CS 25J1011 | oui | 1 |

## Articles de contrôle

### CS 25.1309

_Titre :_ Equipment, systems and installations — _Subpart :_ SUBPART F – EQUIPMENT — _Section :_ GENERAL — _Amendements :_ Amdt 25/5, Amdt 25/6, Amdt 25/19, Amdt 25/20, Amdt 25/24 — _ED Decision :_ 2020/001/R

**`CS25-1309`** — pages 831–832 — ~778 tokens

```text
(See AMC 25.1309)
The requirements of this paragraph, except as identified below, are applicable, in addition to specific design requirements of CS-25, to any equipment or system as installed in the aeroplane. Although this paragraph does not apply to the performance and flight characteristic requirements of Subpart B and the structural requirements of Subparts C and D, it does apply to any system on which compliance with any of those requirements is dependent. Jams of flight control surfaces or pilot controls covered by CS 25.671(c)(3) are excepted from the requirements of CS 25.1309(b)(1)(ii). Certain single failures covered by CS 25.735(b) are excepted from the requirements of CS 25.1309(b). The failure conditions covered by CS 25.810 and CS 25.812 are excepted from the requirements of CS 25.1309(b). The requirements of CS 25.1309(b) apply to powerplant installations as specified in CS 25.901(c).
(a) The aeroplane equipment and systems must be designed and installed so that:
(1) Those required for type certification or by operating rules, or whose improper functioning would reduce safety, perform as intended under the aeroplane operating and environmental conditions.
(2) Other equipment and systems are not a source of danger in themselves and do not adversely affect the proper functioning of those covered by sub-paragraph (a)(1) of this paragraph.
(b) The aeroplane systems and associated components, considered separately and in relation to other systems, must be designed so that -
(1) Any catastrophic failure condition
(i) is extremely improbable; and
(ii) does not result from a single failure; and
(2) Any hazardous failure condition is extremely remote; and
(3) Any major failure condition is remote; and
(4) Any significant latent failure is eliminated as far as practical, or, if not practical to eliminate, the latency of the significant latent failure is minimised; and
(5) For each catastrophic failure condition that results from two failures, either one of which is latent for more than one flight, it must be shown that:
(i) it is impractical to provide additional redundancy; and
(ii) given that a single latent failure has occurred on a given flight, the failure condition is remote; and
(iii) the sum of the probabilities of the latent failures which are combined with each evident failure does not exceed 1/1 000.
(c) Information concerning unsafe system operating conditions must be provided to the flight crew to enable them to take appropriate corrective action in a timely manner. Installed systems and equipment for use by the flight crew, including flight deck controls and information, must be designed to minimise flight crew errors which could create additional hazards.
(d) Electrical wiring interconnection systems must be assessed in accordance with the requirements of CS 25.1709.
(e) Certification Maintenance Requirements must be established to prevent the development of the failure conditions described in CS 25.1309(b), and must be included in the Airworthiness Limitations Section of the Instructions for Continued Airworthiness required by CS 25.1529.
```

### CS 25.1322

_Titre :_ Flight Crew Alerting — _Subpart :_ SUBPART F – EQUIPMENT — _Section :_ INSTRUMENTS: INSTALLATION — _Amendements :_ Amdt 25/11 — _ED Decision :_ 2011/004/R

**`CS25-1322`** — pages 878–879 — ~681 tokens

```text
(See AMC 25.1322)
(a) Flight crew alerts must:
(1) provide the flight crew with the information needed to:
(i) identify non-normal operation or aeroplane system conditions, and
(ii) determine the appropriate actions, if any;
(2) be readily and easily detectable and intelligible by the flight crew under all foreseeable operating conditions, including conditions where multiple alerts are provided;
(3) be removed when the alerting condition no longer exists.
(b) Alerts must conform to the following prioritisation hierarchy based on the urgency of flight crew awareness and response:
(1) Warning: For conditions that require immediate flight crew awareness and immediate flight crew response.
(2) Caution: For conditions that require immediate flight crew awareness and subsequent flight crew response.
(3) Advisory: For conditions that require flight crew awareness and may require subsequent flight crew response.
(c) Warning and Caution alerts must:
(1) be prioritised within each category, when necessary;
(2) provide timely attention-getting cues through at least two different senses by a combination of aural, visual, or tactile indications;
(3) permit each occurrence of the attention-getting cues required by sub-paragraph (c)(2) to be acknowledged and suppressed, unless they are required to be continuous.
(d) The alert function must be designed to minimise the effects of false and nuisance alerts. In particular, it must be designed to:
(1) prevent the presentation of an alert when it is inappropriate or unnecessary;
(2) provide a means to suppress an attention-getting component of an alert caused by a failure of the alerting function that interferes with the flight crew’s ability to safely operate the aeroplane. This means must not be readily available to the flight crew so that it could be operated inadvertently or by habitual reflexive action. When an alert is suppressed, there must be a clear and unmistakable annunciation to the flight crew that the alert has been suppressed.
(e) Visual alert indications must:
(1) conform to the following colour convention:
(i) Red for Warning alert indications.
(ii) Amber or yellow for Caution alert indications.
(iii) Any colour except red or green for Advisory alert indications.
(2) use visual coding techniques, together with other alerting function elements on the flight deck, to distinguish between Warning, Caution and Advisory alert indications, if they are presented on monochromatic displays that are incapable of conforming to the colour convention in paragraph (e)(1).
(f) Use of the colours red, amber and yellow on the flight deck for functions other than flight crew alerting must be limited and must not adversely affect flight crew alerting.
```

## 10 articles tirés au hasard (graine 25)

### CS 25.1091 — Air intake

_Subpart :_ SUBPART E – POWERPLANT — _Section :_ AIR INTAKE SYSTEM — _Amendements :_ Amdt 25/18

**`CS25-1091`** — pages 734–734 — ~359 tokens

```text
(See AMC 25.1091)
(a) The air intake system for each engine must supply –
(1) The air required by that engine under each operating condition for which certification is requested; and
(2) The air for proper fuel metering and mixture distribution with the air intake system valves in any position.
(b) Reserved.
(c) Air intakes may not open within the cowling, unless that part of the cowling is isolated from the engine accessory section by means of a fireproof diaphragm.
(d) (1) There must be means to prevent hazardous quantities of fuel leakage or overflow from drains, vents, or other components of flammable fluid systems from entering the engine air intake system; and
(2) The aeroplane must be designed to prevent water or slush on the runway, taxiway, or other airport operating surfaces from being directed into the engine air intake ducts in hazardous quantities, and the air intake ducts must be located or protected so as to minimise the ingestion of foreign matter during take-off, landing and taxying. (See AMC 25.1091(d)(2).)
(e) If the engine air intake system contains parts or components that could be damaged by foreign objects entering the air intake, it must be shown by tests or, if appropriate, by analysis that the air intake system design can withstand the foreign object ingestion test conditions of CS-E 790 and CS-E 800 without failure of parts or components that could create a hazard. (See AMC 25.1091(e).)
```

### CS 25J1549 — APU instruments

_Subpart :_ SUBPART J – AUXILIARY POWER UNIT INSTALLATIONS — _Section :_ MARKINGS AND PLACARDS — _Amendements :_ Amdt 25/1

**`CS25J1549`** — pages 1240–1240 — ~177 tokens

```text
For each APU instrument either a placard or colour markings or an acceptable combination must be provided to convey information on the maximum and (where applicable) minimum operating limits. Colour coding must comply with the following:
(a) Each maximum and, if applicable, minimum safe operating limit must be marked with a red radial or a red line;
(b) Each normal operating range must be marked with a green arc or green line, not extending beyond the maximum and minimum safe limits;
(c) Each precautionary operating range must be marked with a yellow arc or a yellow line; and
(d) Each APU speed range that is restricted because of excessive vibration stresses must be marked with red arcs or red lines.
```

### AMC 25.1043 — Cooling tests

_Subpart :_ SUBPART E – POWERPLANT — _Section :_ COOLING — _Amendements :_ Amdt 25/15

**`AMC25-1043`** — pages 732–733 — ~400 tokens

```text
In accordance with CS 25.1041, applicants must show that the cooling provisions can maintain the temperatures of powerplant components and engine fluids within the temperature limits for which they have been certified, under ground and flight operating conditions, and after normal engine shutdown.
CS 25.1043(b) establishes 37.8° C (100°F) at sea level as the lowest maximum ambient temperature, except for winterisation installations. Applicants may establish a higher temperature limit if desired.
The assumed temperature lapse rate is 6.6°C per thousand meter (3.6°F per thousand feet) of altitude above sea level until a temperature of -56.5°C (–69.7°F) is reached, above which altitude the temperature is considered at -56.5°C (–69.7°F). The compliance demonstration flight test should be conducted with an ambient temperature as close to the desired maximum ambient atmospheric temperature as practical; the maximum temperature deviation should not normally exceed 13.9°C (25°F). If testing is accomplished at lower ambient temperatures, then the test data must be corrected to that which would have resulted from testing on a day with the maximum ambient atmospheric temperature.
The maximum ambient temperature selected and demonstrated satisfactorily, taking account of correction factors, shall not be less than the minimum hot day conditions prescribed by CS 25.1043(b) and shall be an aeroplane operating limitation per the requirements of CS 25.1521(d). The applicant should correct the engine temperatures to as high a value as possible in order to minimise the impact of this limitation.
```

### AMC 25.745(d) — Nose-wheel steering

_Subpart :_ SUBPART D – DESIGN AND CONSTRUCTION — _Section :_ LANDING GEAR — _Amendements :_ Amdt 25/13

**`AMC25-745-d`** — pages 445–447 — ~1058 tokens

```text
CS 25.745(d) provides for the two following options:
1. A ‘no damage’ situation exists, because damage is precluded.
2. Damage can occur, but indication to the flight crew is provided.
(a) General consideration to CS 25.745(d)(1) and (2)
Some damage may occur during ground manoeuvring activities that can be considered acceptable and judged to be normal wear and tear. It is not intended that such damage needs necessarily to be precluded or that it should initiate a flight crew alert.
(b) To comply with CS 25.745(d)(1) the following applies:
The aeroplane may be designed in such a way that under all ground manoeuvring operations by any towing means, no damage affecting the steering system can occur.
Examples are:
— The steering system is designed sufficiently strong to resist any applied towing input.
— The steering system is designed to allow 360 degrees rotation.
— The steering system is disconnected either automatically or by operational procedure.
— The steering system is protected by shear sections installed on the nose landing gear.
(c) To comply with CS 25.745(d)(2), the following applies:
When protection is afforded by the flight crew alerting system, the damage detection means should be independent of the availability of aeroplane power supplies and should be active during ground manoeuvring operations effected by means independent of the aeroplane. If damage may have occurred, a latched signal should be provided to the flight crew alerting system.
(d) Alternative Acceptable Means of Compliance to CS 25.745(d)(1) and (2):
In the case where the aeroplane design does not comply with CS 25.745(d)(1) and (d)(2), the following apply:
(1) The Aeroplane Flight Manual, in the Section Limitations, should include a statement that ‘Towbarless towing is prohibited’, or
(2) The Aeroplane Flight Manual, in the Section Limitations, should include a statement that:
‘Towbarless towing is prohibited unless the towbarless towing operations are performed in compliance with the appropriate operational regulation using towbarless towing vehicles that are designed and operated to preclude damage to the aeroplane nose wheel steering system, or which provide a reliable and unmistakable warning when damage to the steering system has occurred.
Towbarless towing vehicles that are specifically accepted for this type of aeroplane are listed in the [appropriate maintenance documentation] provided by the aeroplane manufacturer.’
‘Appropriate maintenance documentation’ means Instructions for Continued Airworthiness as described in Appendix H, paragraph H25.3(a)(4) of CS-25.
(3) The acceptance by the aeroplane manufacturer of the applicable towbarless towing vehicles and its reliability of the oversteer protection and/or indication system as referred to in subparagraph ((d)(2)) above should be based on the following:
(i) The aeroplane Nose Wheel Steering Failure Analysis should include the effects of possible damage caused by towbarless towing operations.
(ii) If the Nose Wheel Steering Failure Analysis shows that damage to the steering system by the use of towbarless towing may result in a Failure Condition that can be classified as Hazardous or Catastrophic (refer to CS 25.1309), the acceptance of a towing vehicle oversteer protection and/or indication system should be based on an aeroplane safety analysis, encompassing the reliability of that vehicle system in order to meet the aeroplane safety objectives.
(iii) If the Nose Wheel Steering Failure Analysis shows that damage to the steering system by the use of towbarless towing may result in a Failure Condition that can be classified as Major or less severe, the aeroplane manufacturer can accept the design of the towing vehicle oversteer indication and/or protection system based on a ‘Declaration of Compliance’, issued by the towbarless towing vehicle manufacturer. This declaration will state that the vehicle design complies with the applicable standards (SAE ARPs, Aeroplane Towing Assessment Criteria Document) and that it is designed and built under ISO 9001 quality standards or equivalent.
Such a declaration must be made regarding all Towbarless Towing Vehicles to be used for ground manoeuvring of CS-25 certificated aeroplanes.
```

### AMC 25.994 — Fuel system components

_Subpart :_ SUBPART E – POWERPLANT — _Section :_ FUEL SYSTEM COMPONENTS — _Amendements :_ —

**`AMC25-994`** — pages 725–725 — ~51 tokens

```text
FAA Advisory Circular 25.994-1 Design Considerations To Protect Fuel Systems During A Wheels-Up Landing, dated 24/07/86, is accepted by the Agency as providing acceptable means of compliance with CS 25.994.
```

### CS 25.693 — Joints

_Subpart :_ SUBPART D – DESIGN AND CONSTRUCTION — _Section :_ CONTROL SYSTEMS — _Amendements :_ —

**`CS25-693`** — pages 399–399 — ~104 tokens

```text
Control system joints (in push-pull systems) that are subject to angular motion, except those in ball and roller bearing systems must have a special factor of safety of not less than 3·33 with respect to the ultimate bearing strength of the softest material used as a bearing. This factor may be reduced to 2·0 for joints in cable control systems. For ball or roller bearings, the approved ratings, may not be exceeded.
```

### CS 25.1457 — Cockpit voice recorders

_Subpart :_ SUBPART F – EQUIPMENT — _Section :_ MISCELLANEOUS EQUIPMENT — _Amendements :_ Amdt 25/23, Amdt 25/26

**`CS25-1457-part-1`** — sous-partie `part 1` — pages 1085–1087 — ~1394 tokens

```text
(See AMC 25.1457)
(a) Each cockpit voice recorder required by the operating rules must be approved and must be installed so that it will record the following:
(1) Voice communications transmitted from or received in the aeroplane by radio.
(2) Voice communications of flight-crew members on the flight deck.
(3) Voice communications of flight-crew members on the flight deck, using the aeroplane’s interphone system.
(4) Voice or audio signals identifying navigation or approach aids introduced into a headset or speaker.
(5) Voice communications of flight-crew members using the passenger loudspeaker system, if there is such a system and if the fourth channel is available in accordance with the requirements of sub-paragraph (c)(4)(ii) of this paragraph.
(b) The recording requirements of sub-paragraph (a)(2) of this paragraph must be met by installing a cockpit-mounted area microphone, located in the best position for recording voice communications originating at the first and second pilot stations and voice communications of other crew members on the flight deck when directed to those stations. The microphone must be so located and, if necessary, the pre-amplifiers and filters of the recorder must be so adjusted or supplemented, that the intelligibility of the recorded communications is as high as practicable when recorded under flight cockpit noise conditions and played back. Repeated aural or visual playback of the record may be used in evaluating intelligibility.
(c) Each cockpit voice recorder must be installed so that the part of the communication or audio signals specified in subparagraph (a) of this paragraph obtained from the following sources is recorded on at least four separate channels:
(1) From each boom, mask, or hand-held microphone, headset, or speaker used at the first pilot station.
(2) From each boom, mask, or hand-held microphone, headset, or speaker used at the second pilot station.
(3) From the cockpit-mounted area microphone.
(4) From:
(i) each boom, mask, or handheld microphone, headset or speaker used at the stations for the third and fourth crew members; or
(ii) if the stations specified in subparagraph (c)(4)(i) of this paragraph are not required or if the signal at such a station is picked up by another channel, each microphone on the flight deck that is used with the passenger loudspeaker system if its signals are not picked up by another channel.
No channel shall record communication or audio signals from more than one of the following sources: the first pilot station, second pilot station, cockpit-mounted area microphone, or additional crew member stations.
As far as is practicable, all the sounds received by the microphones listed in subparagraphs
(c)(1), (2) and (4) of this paragraph must be recorded without interruption irrespective of the position of the interphone-transmitter key switch. The design must ensure that sidetone for the flight crew is produced only when the interphone, public address system or radio transmitters are in use.
(d) Each cockpit voice recorder must be installed so that –
(1) (i) It receives its electrical power from the bus that provides the maximum reliability for operation of the cockpit voice recorder without jeopardising service to essential or emergency loads; and
(ii) It remains powered for as long as possible without jeopardising emergency operation of the aeroplane;
(2) If the recorder has a recording duration of less than 25 hours, there is an automatic means to stop the recording within 10 minutes after crash impact;
(3) There is an aural or visual means for pre-flight checking of the recorder for proper operation;
(4) Any single electrical failure that is external to the recorder does not disable both the cockpit voice recorder function and the flight data recorder function;
(5) There is a means for the flight crew to stop the cockpit voice recorder function upon completion of the flight in a way such that re-enabling the cockpit voice recorder function is only possible by dedicated manual action;
(6) It has an alternate power source:
— that provides at least 10 minutes of electrical power to operate both the recorder and the cockpit-mounted area microphone; and
— to which the recorder and the cockpit-mounted area microphone are switched automatically in the event that all other power to the recorder is interrupted either by a normal shutdown or by any other loss of power; and
(7) If the recorder is deployable:
(i) It has an automatic deployment capability that is engaged no later than when the aeroplane is airborne and that remains engaged as long as the aeroplane is airborne;
(ii) The automatic deployment capability and the emergency locator transmitter integrated in the deployable recorder cannot be manually disengaged from the cockpit when the aeroplane is capable of moving under its own power;
(iii) The deployment occurs upon the detection of severe structural damage that causes the immediate break-up of the aeroplane;
(iv) The deployment occurs upon the immersion of the aeroplane in water;
(v) An assessment of the effects of unintended deployment is made in accordance with the specifications of CS 25.1309;
(vi) Effects on persons other than aeroplane occupants and on search-and-rescue services are taken into account when assessing the unintended deployment failure condition;
(vii) There is no means to manually deploy the recorder while the aeroplane is capable of moving under its own power; and
(viii) An alert is provided to the flight crew when the flight recorder is no longer attached to the aeroplane.
```

**`CS25-1457-e-g`** — sous-partie `(e)–(g)` — pages 1087–1087 — ~469 tokens

```text
(e) If the recorder is not deployable, the container of the recording medium must be located and mounted so as to minimise the probability of the container rupturing, the recording medium being destroyed, or the underwater locating device failing as a result of any possible combinations of:
(1) impact with the Earth’s surface;
(2) the heat damage caused by a post-impact fire; and
(3) immersion in water.
If the recorder is deployable, the deployed part must be designed and installed so as to minimise the probability of the recording medium being destroyed or the emergency locator transmitter failing to transmit (after damage or immersion in water) as a result of any possible combinations of:
(1) the deployment of the recorder;
(2) impact with the Earth’s surface;
(3) the heat damage caused by a post-impact fire; and
(4) immersion in water.
(f) If the cockpit voice recorder has an erasure device or function, the installation must be designed to minimise the probability of inadvertent operation and actuation of the erasure device or function during crash impact.
(g) The container of the cockpit voice recorder must –
(1) Be bright orange; however, if the recorder is deployable, the surface that is visible from outside the aeroplane, when the recorder is installed, may be of another colour;
(2) Have reflective tape affixed to its external surface to facilitate locating it;
(3) Have, if the recorder is not deployable, an underwater locating device on or adjacent to the container which is secured in such a manner that they are not likely to be separated during crash impact;
(4) Have, if the recorder is deployable, an integrated emergency locator transmitter that automatically starts emitting upon deployment; and
(5) Be, if the recorder is deployable, able to float on water and self-oriented so that the transmission of the emergency signal is not impeded.
```

### AMC 25.121(a)(1) — Climb: One-engine-inoperative

_Subpart :_ SUBPART B – FLIGHT — _Section :_ PERFORMANCE — _Amendements :_ —

**`AMC25-121-a-1`** — pages 145–145 — ~64 tokens

```text
A ‘power operating condition’ more critical than that existing at the time when retraction of the landing gear is begun would occur, for example, if water injection were discontinued prior to reaching the point at which the landing gear is fully retracted.
```

### CS 25J1195 — Fire extinguisher systems

_Subpart :_ SUBPART J – AUXILIARY POWER UNIT INSTALLATIONS — _Section :_ APU FIRE PROTECTION — _Amendements :_ Amdt 25/1, Amdt 25/18

**`CS25J1195`** — pages 1235–1235 — ~122 tokens

```text
(See AMC 25J1195)
(a) There must be a fire extinguisher system serving the APU compartment.
(b) The fire extinguishing system, the quantity of the extinguishing agent, the rate of discharge, and the discharge distribution must be adequate to extinguish fires. An individual 'one shot' system is acceptable. (See AMC 25J1195(b).)
(c) The fire-extinguishing system for an APU compartment must be able to simultaneously protect each zone of the APU compartment for which protection is provided.
```

### AMC 25.812 — Emergency lighting

_Subpart :_ SUBPART D – DESIGN AND CONSTRUCTION — _Section :_ EMERGENCY PROVISIONS — _Amendements :_ Amdt 25/11, Amdt 25/26

**`AMC25-812`** — pages 523–523 — ~117 tokens

```text
The relevant parts of FAA Advisory Circular (AC) 25-17A Change 1, Transport Airplane Cabin Interiors Crashworthiness Handbook, dated 24.5.2016 and AC 25.812-2 Floor Proximity Emergency Escape Path Marking Systems Incorporating Photoluminescent Elements, dated 24/7/97 are accepted by the Agency as providing acceptable means of compliance with CS 25.812.
Note: ‘The relevant parts’ means ‘the parts of AC 25-17A Change 1 that address the applicable FAR/CS-25 paragraph’.
```
