> **2.1 correction (Stage V-B).** The labels below are refined into four tiers (`core.SETTING_PROVENANCE`):
> * vendor: `compare`, `shadow`, `w1c`, and `immediate` in compare mode;
> * community: `overflow`;
> * inspired: `t+2`, `t+1` and `rc`;
> * synthetic: `immediate` in overflow mode.
>
> `t+2` is downgraded because "first count at t+2" is our interpretation of a one-clock enable latency.
> `rc` is downgraded because a global multi-bit IF that clears wholesale and ignores writes is our
> composite of documented clear-on-read flags. **No assignment is fully hardware-documented:** 12 are
> *inspired* and 4 *synthetic*. The ARM SysTick and ATmega328P CTC citations could not be re-fetched in
> Stage V-B (pages not machine-readable from here) and are **unverified by direct reading**.

# Provenance of the randomised behaviours (tb-spec-2.0.0)

**Scope of the claim.** The settings below range from documented mechanisms to inspired and synthetic
conventions. No *combination* of settings is claimed to be a real device. Every one of the 16
assignments is a synthetic composite. Sources come from the Stage V-A documentation search, recorded
in the conversation research report "TimerBench: Real-Hardware Documentation for Each Factor
Setting". Section numbers in ST manuals change between revisions; check them against the cited
revision before publication.

Labels used in code (`timerbench/core.py: SETTING_PROVENANCE, setting_provenance(), assignment_class()`):
* **vendor:** a vendor manual describes the underlying mechanism; exact citation verification is noted below.
* **community:** an authoritative community hardware reference (GBATEK, Pan Docs) describes it.
* **inspired:** modelled on documented behaviour of a related mechanism, not that exact behaviour.
* **synthetic:** no documented device found.

| Factor | Setting | Label | Real-device support (primary first) |
|---|---|---|---|
| D1 period | overflow (count to 0xFFFF, reload from RELOAD; COUNT := RELOAD on enable) | community | GBA timers TM0–TM3 (GBATEK "GBA Timers", community reference); Game Boy DMG TIMA/TMA (Pan Docs) |
| D1 period | compare (count 0..RELOAD, reset to 0; a top below the count is reached only after wrapping at 0xFFFF) | vendor | ST RM0008 Rev 21, general-purpose timers, upcounting mode; ATmega328P datasheet 7810D, Timer/Counter1 CTC mode, including the warning that a lowered TOP forces a run to 0xFFFF and wrap |
| D2 update | shadow (buffered, committed at the next update event) | vendor | ST RM0008, TIMx_CR1.ARPE = 1 (auto-reload preload); GBA reload register is used only at overflow or enable (GBATEK); Intel 8254 mode 2 (231164-005) |
| D2 update | immediate, with D1 = compare | vendor | ST RM0008, ARPE = 0; ATmega328P CTC mode (OCR1A not double-buffered) |
| D2 update | immediate, with D1 = overflow (the write also loads COUNT) | **synthetic** | No overflow-reload up-counter found that does this; GBATEK documents the opposite for the GBA. Closest analogues: Intel 8254 mode 0 (a new count loads on the next CLK, down-counter) and ARM SysTick SYST_CVR (write clears the counter, separate register). Treated as 8254-mode-0-inspired, synthetic |
| D3 start | t+2 (enabling write at t, cycle t+1 unclocked, first count visible at t+2) | inspired | ST STM32 time-base unit (counter enable takes effect one clock after CEN; vendor note); Intel 8254 (the load CLK does not decrement). **The GBA's own timer start latency is NOT documented.** Emulator sources disagree (one cycle in NanoBoyAdvance's changelog, two master cycles in a second-hand report on SkyEmu), so no GBA claim is made |
| D3 start | t+1 (first count at t+1) | inspired | Idealised immediate start; no specific device cited |
| D4 IF clear | w1c (write 1 to clear; reads do not clear) | vendor | ATmega328P TIFR1 (write logic one to clear); GBA IF register (GBATEK) |
| D4 IF clear | rc (read returns and clears all bits; writes ignored) | inspired | ARM DUI 0497A SysTick SYST_CSR.COUNTFLAG (cleared by reading); Microchip SAM TC_SR (status cleared on read); PC16550D IIR/LSR. "Writes ignored" is this benchmark's convention |
| common | cascade / count-up (timer i counts timer i-1's period events, prescaler ignored; not on timer 0) | community | GBATEK TMxCNT_H bit 2 "count-up timing" |

**The t+2 startup convention** is fixed in `docs/SPEC.md` D3 and tested by
`tests/test_spec_audit.py` (`start_presc1`, `start_presc64`, `presc1024_boundary`,
`irq_timestamps_latency`, `cascade_not_delayed`). It is a definition of this benchmark, not a claim
about GBA hardware. Per the Stage V-A direction, no further research effort was spent on GBA timing.

**Assignment classes.** Assignments with period = overflow and update = immediate (4 of 16) are
`synthetic`; the other 12 have weakest provenance `inspired` and retain the legacy code label
`hardware` for compatibility. That label does not mean every setting is documented. Historical
analyses report results separately by this legacy class (`decoder.score()['adoption_by_provenance']`, and `by_assignment_class` in
`results/evaluation.json`).

**Source URLs** (opened by the documentation search, not re-verified in this stage):
* GBATEK: https://problemkaputt.de/gbatek.htm
* Pan Docs: https://gbdev.io/pandocs/Timer_and_Divider_Registers.html
* ST RM0008: https://www.st.com/resource/en/reference_manual/cd00171190-stm32f101xx-stm32f102xx-stm32f103xx-stm32f105xx-and-stm32f107xx-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf
* ATmega328P: https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7810-Automotive-Microcontrollers-ATmega328P_Datasheet.pdf
* Intel 8254: https://www.scs.stanford.edu/23wi-cs212/pintos/specs/8254.pdf
* ARM Cortex-M0 Generic User Guide (SysTick): https://support.arm.com/documentation/dui0497/a/Bhccbfia
* Microchip SAM TC_SR: https://onlinedocs.microchip.com/oxy/GUID-0265987E-0E72-4A61-BC22-821E491C6E08-en-US-2/GUID-18F642B0-D991-4917-80D1-8A1512BBAA05.html
* PC16550D: https://media.digikey.com/pdf/Data%20Sheets/Texas%20Instruments%20PDFs/PC16550D.pdf
* ST AN5990 (timer enable latency): https://www.st.com/resource/en/application_note/an5990--sr5-e1-line--cross-series-timer-overview-stmicroelectronics.pdf
* NanoBoyAdvance releases: https://github.com/nba-emu/NanoBoyAdvance/releases (secondary)
