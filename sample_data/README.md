# Sample data

A small, fictional cut of the course's legacy system, so anyone can try the tool without it.

- Products: 200004 AIR FRYER 4L, 200005 BLENDER 1.5L, 200006 STANDING FAN 16IN (build products, never evaluation products).
- `exports/` holds the six SAP downloads, cut to those products; `company_files/` holds only the price lists and old BOM sheets they use.
- The files keep the real layouts, so the same code reads the sample and the real folders.
- Made by script, never by hand: `python -m sample_data.make_sample --exports <SAP export folder> --company <company folder>`.

Ask first: "Why did 200004 AIR FRYER 4L cost more?" It includes an Excel/SAP price conflict (100018), suppliers SAP does not know, blank and vague remarks, and a reason that names the wrong currency.
