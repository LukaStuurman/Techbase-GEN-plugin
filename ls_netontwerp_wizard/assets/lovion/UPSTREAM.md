# LOVION extractor

`LovionCoordinateTool.Gui.ps1` and the macro XML originate from
LukaStuurman/Lovion-Aansluiting-Extractor-AKA-LAE, commit
`21dab024b1b54194220c22211e5700ae8588ca5b` (version 1.4.0).
The macro XML remains unmodified.

SHA-256 of the unmodified PowerShell source:
`92c82e976981dbdb56b8bf805d03aeee1e27afbf290d312b12bac92c6d6f5539`
(repository/release bytes with LF line endings).

Source: https://github.com/LukaStuurman/Lovion-Aansluiting-Extractor-AKA-LAE

## Local patch in TechBase GEN 1.33.11

After the native input routine successfully enters a station number,
`Open-LovionConnectionsForStation` waits 500 ms and continues to EXPLORE /
Start query. It no longer waits up to 30 seconds for an exact OCR match of
the typed number: some Lovion/Citrix views do not reliably expose that text.
Input failure, cancellation, initial-window recognition, fresh query results,
transformer status/selection and connection-table/export checks remain in place.

SHA-256 of the bundled patched PowerShell source:
`91348b4ab35493e741be738d2feda1637f32923e6f1a40e11b264a50ac40eb54`
(repository/release bytes with LF line endings).

`test_lovion_station_entry.ps1` parses the full source with the PowerShell AST
and executes the production station-opening function with simulated GUI
boundaries. It reproduces unreadable station text and verifies continued query
and export, plus the retained input, cancellation, window and result checks.
It does not operate a live LOVION session.

The QGIS runner dot-sources the upstream workflow without starting its GUI.
OCR navigation, multi-transformer handling, planned transformer exclusions,
mouse guarding and modifier cleanup remain in the upstream engine.
