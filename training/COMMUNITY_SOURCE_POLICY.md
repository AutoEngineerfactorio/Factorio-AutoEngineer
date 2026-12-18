# Factorio community blueprint intake policy (v1)

Discovery sources:
- https://www.factorio.school/ — community submissions; check each author's reuse terms.
- https://github.com/sparr/factorio-blueprint-compendium — community-contributed compendium; inspect repository and individual contributions' licenses/attribution before training.
- https://github.com/jsmenzies/factorio-atlas — discovery, analysis and author-linked source records; do not assume mirror data has training rights.
- https://github.com/topics/factorio-blueprints — find explicitly licensed collections.
- https://mods.factorio.com/mod/blueprint-exporter-fork — option to export the user's own library, without touching gameplay saves.

Ingest blueprint strings and books only with permission, suitable license, or user ownership.
Keep source URL, author, attribution, collection revision, license evidence and download date.
Hash decoded canonical entities plus recipes/connections; identify duplicates, variants and nested books.
Preserve unmodified originals in a restricted source archive; derive feature records separately.
Limit decompression depth and byte size; never execute untrusted code or Lua from downloads.
Tag version, mods and mod signature; flag unknown prototypes and deprecated mechanics.
Keep community examples in the candidate pool, never label them expert or throughput-verified based only on likes/favorites.
Validate with offline geometry, live placement, external supplies, powered production, sustained throughput, and UPS.
Train only on rights-cleared examples. Split by source family/blueprint lineage and map seed to prevent leakage.
Do not mass scrape sites that prohibit it or bypass rate limits.
