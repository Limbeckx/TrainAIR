# Zone presentation mapping

The canonical engine and data contracts use the **Coggan seven-zone power model**. Zones and boundaries are stored and returned canonically; the engine does not infer session intent from a zone number.

A future presentation layer may show a simplified **five-zone view** without changing canonical records. This mapping is a proposed presentation-layer decision and is **not implemented in this PR**; UI behavior remains deferred.

| 5-zone display | Canonical Coggan zones | Approximate %FTP |
|---|---|---|
| Recovery | Zone 1 active recovery | 0–55% |
| Endurance | Zone 2 endurance | 56–75% |
| Tempo / threshold | Zones 3 tempo + 4 lactate threshold | 76–105% |
| VO2 max | Zone 5 VO2 max | 106–120% |
| Anaerobic / neuromuscular | Zones 6 anaerobic capacity + 7 neuromuscular power | 121% and above |

Rules for any future implementation:

- Preserve the canonical `zone`, `zone_label`, `zone_model`, target range and session intent; do not overwrite them with the presentation bucket.
- Version the mapping (for example, `five_zone_v1`) so historical records and later changes remain understandable.
- Define and test every canonical-to-presentation transition, including the display-range gaps between Coggan integer-percent bands.
- Keep sweet-spot and threshold `session_intent` separate from the displayed zone label.
- Treat the mapping as a view/API projection, not a schema change or training prescription.
