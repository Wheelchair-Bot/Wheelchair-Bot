# Power chair dimensions for simulation

The simulator uses a rectangle for occupied floor space. Start with the widest and longest parts of a chair as configured, including foot supports, bags, controls and other accessories. In **Dimensions**, edit width and length in centimetres. The same chair can have different dimensions in different configurations. The browser keeps these changes only for the current session.

No entry indicates an electrical interface, manufacturer endorsement, compatible joystick, verified turning radius, safe clearance, real braking distance or permission to modify a chair.

## Published examples

The first ten entries in [the shared catalog](../src/wheelchair/wheelchairs/profiles.json) use the listed configurations below. Each model name links to the source. The Python column gives the argument for `wheelchair-sim --model`.

| Chair | Width × length in cm | Python | Basis |
| --- | --- | --- | --- |
| [Forcemech Navigator PRO](https://www.forcemech.com/products/navigator-pro) | 60.96 × 96.52 | `navigator_pro` | Published size · 24 × 38 in |
| [Foldawheel PW-999UL](https://wheelchair88.com/product/pw-999ul/) | 59 × 89 | `pw_999ul` | Published width · length varies by version |
| [Pride Jazzy Elite HD](https://www.pridemobility.com/pdf/owners_manuals/intl_jazzy/australia/infinfb3345_au_elite_hd_specifications.pdf) | 61.6 × 107.9 | `pride_jazzy` | Australian model with front rigging |
| [WHILL Model C2](https://whill.inc/us/whill-model-c2/) | 65 × 98.5 | `whill_c2` | Widest listed seat configuration |
| [Golden Cricket](https://goldentech.com/wp-content/uploads/2024/01/GP302-Cricket-Sell-Sheet-5.pdf#page=2) | 56.515 × 92.964 | `golden_cricket` | GP302 · 22.25 × 36.6 in |
| [Permobil M3 Corpus](https://hub.permobil.com/hubfs/Landing%20Pages/2020%20M-Series/M3_Corpus-User_manual-eng-US-v1-337261.pdf?hsLang=en-us#page=6) | 79 × 101.6 | `permobil_m3` | Model version 2 · widest listed configuration (65–79 cm) |
| [Pride Jazzy Carbon](https://www.pridemobility.com/jazzy-power-chairs/jazzy-carbon/specifications.asp) | 60.96 × 93.98 | `pride_carbon` | US model · 24 × 37 in |
| [Robooter E60 Pro](https://www.robooter.com/robooter-e60) | 64 × 103 | `robooter_e60_pro` | E60 Pro-A dimensions |
| [Robooter X40](https://www.robooter.com/robooter-x) | 63 × 107 | `robooter_x40` | Metric size used · listed inches differ. Check your chair. |
| [WHILL Model Ci2](https://whill.inc/product-literature/us/model-ci2-user-manual.pdf#page=109) | 55.4 × 98.5 | `whill_ci2` | US manual · includes leg rest |

**Navigator PRO** uses the published 24 × 38 inch dimensions. The rear wheel size used for the model is 12.5 inches. The [Forcemech product page](https://www.forcemech.com/products/navigator-pro) describes the product, without establishing an interface for this project.

**PW-999UL** uses the [Foldawheel listing](https://wheelchair88.com/product/pw-999ul/) for 59 cm width and an 8 inch rear wheel. The metric width and the inch listing do not match exactly. Length is a provisional 89 cm from a [TAIS record for the PW-999UL](https://www.techno-tais.jp/ServiceWelfareGoodsDetail.php?RowNo=0&YouguCode1=01694&YouguCode2=000001). Version and setup matter. Replace these values with measurements of the exact chair when comparing simulations.

## Illustrative examples

The other 39 names use one of four **example** sizes. The names come from the earlier project catalog. Their presence here does not verify a manufacturer's dimensions, controller or current model availability. Replace the size before comparing a configuration. For the Python emulator quote the full name, for example `wheelchair-sim --model "Quantum Edge 3" --duration 1`.

### Travel example · 60 × 95 cm

ComfyGo IQ-8000, ComfyGo Phoenix, EZ Lite Cruiser Deluxe Wide, Feather Mobility Power Chair, Forcemech Navigator, Golden LiteRider Envy GP162, Pride Go Chair, Pride Jazzy Passport, Pride Jazzy Ultra Light, WHILL Model C.

### Standard example · 65 × 105 cm

Drive Cirrus Plus HD, Drive Titan AXS, Golden Compass Sport, Hoveround LX-5, Pride Jazzy Select 6, Pride Jazzy 600 ES, Pride Jazzy Air 2, Pride Jazzy EVO 613, Shoprider 6Runner 10.

### Rehab example · 68 × 115 cm

Invacare Aviva RX, Invacare Storm Series, Invacare TDX SP2, Permobil F5 Corpus VS, Permobil K450 MX, Permobil M5 Corpus, Quantum 4 Front 2, Quantum Edge 3, Quantum Edge 3 Stretto, Quantum Q6 Edge, Sunrise Medical Quickie Q300, Sunrise Medical Quickie Q400, Sunrise Medical Quickie Q500 M, Sunrise Medical Quickie Q700.

### Wide example · 77 × 120 cm

Drive Trident HD, Magic Mobility Extreme X8, Magic Mobility Frontier V6, Merits Vision Super HD P327, Pride Jazzy 1450, Pride Jazzy EVO 614 HD.

## Simulation assumptions

A **Custom chair** can use 40–120 cm width and 60–180 cm length. Doorways can be 50–160 cm. These limits describe the example scene. The browser uses an extra 2.5 cm around each edge and a simulated stop 12 cm before contact along a straight approach. A centred 65 cm opening therefore gives different results for the two folding profiles. These constants are for demonstrating the algorithm. They cannot establish that a real chair fits.

Only the footprint catalog is shared. The Python emulator uses estimated drive parameters, a separate synthetic scene and circular obstacles. The browser uses an ideal pivot about the centre and simplified furniture. Neither models a rider, seating motion, wheel scrub, tyre slip in the room, castor swing, foot movement or physical braking accurately. The 3D chair is an illustration.

## Real chair status

The six older controller family classes are software examples. No chair control or live navigation has been validated. A family name, connector or product page cannot establish compatibility. Do not wire the prototypes into a chair, bypass its controls or rely on simulated warnings. A wheelchair service and a low-vision rehabilitation specialist can evaluate the exact chair, rider and environment together. See [WHO guidance on wheelchair provision](https://www.who.int/publications/i/item/9789240074521/).
