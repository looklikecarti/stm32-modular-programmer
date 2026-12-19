# Modular Programmer STM32 (Rev 2.1)

Single-board modular programmer and debugger built around **STM32F103C8T6**, designed in **EasyEDA Standard** with programmatic schematic/PCB assembly and automated structural netlist verification in Python.

![Schematic Preview](docs/schematic_preview_v2.png)

## Key Hardware Specifications

| Subsystem | Implementation |
| :--- | :--- |
| **MCU** | STM32F103C8T6 (`LQFP-48`, LCSC `C8734`), 8 MHz HSE crystal (`Y1`, 33 pF load caps), full `VDDA`/`VSSA`/`VBAT` decoupling (`C11–C15`), reset & boot straps (`SW1`, `R10–R12`) |
| **Power & Charging** | USB Type-C (`J1`, `TYPE-C-31-M-12`, `C165948`) with 5.1 kΩ CC pull-downs, `TP4056` Li-Ion charger (`U3`, `R_PROG = 3.3 kΩ`, ~360 mA), JST-PH 2P battery header (`J_BAT`, `C131337`), status LEDs (`CHRG` / `FULL`) |
| **Power-Path & Regulation** | Schottky OR-ing diode `B5819W` (`D1`) + P-MOSFET `AO3401A` (`Q1`, `R_G = 5.1 kΩ`), slide power switch (`SW_PWR`, `MSK12C02`), `AP2112K-3.3` LDO (`U2`, `C51118`) |
| **Storage** | microSD slot (`Molex 473521001`, `C293569`) on `SPI1` with `SD_CS` (`PA4`), `SD_DET` (`PA3`), 10 kΩ pull-ups, shielded shell grounded, `100 nF + 10 µF` decoupling |
| **Target & Debug Interfaces** | `TARGET_SWD` 2×3P header (`H1`, `C77761`, 100 Ω series protection `R20–R23`, `JP1` target power jumper), `TARGET_UART` 1×3P header (`J4`), `SELF_SWD` 1×5P header (`J2`, `C492404`) |
| **User Controls & Status** | `PROG` pushbutton (`SW2`) with hardware debounce (`C3 = 100 nF`), dedicated status LEDs `LED1` (red, `PB0`) and `LED2` (green, `PB10`) |
| **PCB** | 2-layer routed EasyEDA Standard layout |

## Rev 2.1 Improvements over v1.0
- Complete `VDDA`/`VSSA`/`VBAT` power wiring and local decoupling (`C11–C15`), 8 MHz HSE crystal (`Y1`), and `BOOT0`/`BOOT1` resistors.
- Integrated USB-C + `TP4056` + Li-Ion power-path (`Q1`/`D1`) + `AP2112K-3.3` regulator stage.
- Connected microSD `CS` (`PA4`), card-detect (`PA3`), 10 kΩ pull-ups, shell ground, and local bulk/bypass capacitors (`C16`/`C17`).
- Separated status LEDs on `PB0`/`PB10` and added `100 nF` debounce capacitor in parallel with `SW2`.
- Added target power jumper (`JP1`), `TARGET_SWD` (`H1`), `TARGET_UART` (`J4`), and `SELF_SWD` (`J2`).

## Repository Structure

```text
stm32-modular-programmer/
├── hardware/
│   ├── SCH_Modular-Programmer-STM32_v2.json        # EasyEDA Standard schematic (Rev 2.1)
│   ├── PCB_Modular-Programmer-STM32_v2.json        # Placed 2-layer PCB JSON
│   ├── PCB_Modular-Programmer-STM32_v2_routed.json # Routed 2-layer PCB JSON
│   └── lcsc_symbols_v2.json                        # Cached LCSC symbol/footprint definitions
├── scripts/
│   ├── build_easyeda_schematic.py                  # Schematic builder + structural netlist verifier
│   ├── build_easyeda_pcb.py                        # 2-layer PCB placement & transform script
│   └── render_schematic_preview.py                 # High-res schematic PNG renderer (matplotlib)
└── docs/
    └── schematic_preview_v2.png                    # Rendered schematic preview
```

## Usage

Regenerate the schematic preview PNG:

```bash
python3 scripts/render_schematic_preview.py
```

Open any JSON file in `hardware/` directly in EasyEDA Standard via **File → Open → EasyEDA...**.
