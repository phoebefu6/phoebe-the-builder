# The Override Did Not Apply

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/yaml-merge-key/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/yaml-merge-key/demo.ipynb)

> The service config said `<<: *defaults` and overrode one database host; the Python service got the new host and lost the port, and the Node service got no defaults at all - and neither one raised an error.

![yaml merge key](merge_key.png)

## The short version

The merge key `<<` lets a YAML block inherit an anchored block of defaults. It is a YAML 1.1 type; YAML 1.2
dropped it from the core schema. This build runs nine small merge-key fixtures and a fictional 300-service config
fleet (seeded `Generator(217)`) through 13 YAML readers - 8 Python, 5 JavaScript configurations - and compares what
comes back with what the 1.1 merge spec says and with what each config's author meant. Every number is in
`evidence.txt`.

| reader | plain `<<: *defaults` | nested override (`db: {host: prod}`) | 300-service fleet, exactly as meant |
|---|---|---|---|
| PyYAML safe_load / SafeLoader, ruamel.yaml, OmegaConf | merges | **whole `db` replaced, port lost** | 192 of 300, 0 of 108 nested |
| `yaml` (npm) with `merge: true` or `version: '1.1'` | merges | whole `db` replaced | **refuses the file** (anchor aliased 100x) |
| js-yaml 5 `load`, `yaml` default `parse`, yamlcore (1.2), PyYAML BaseLoader | **keeps `<<` as a key, inherits nothing** | nothing inherited | **0 of 300**, 2,302 settings missing, no error |
| strictyaml | refuses anchors | refuses | refuses |

## What it found

- **Three camps on the same line.** A plain `<<: *defaults` is merged by 8 readers, kept as an ordinary key by 4,
  refused by 1. js-yaml 5 and the `yaml` package's default `parse` are in the literal camp: the config gets a key
  called `<<` and no defaults, with no warning. A service doing `cfg.get("timeout", 30)` then quietly runs on its
  fallback; 109 of 300 services have no `timeout` at all.
- **Every merging reader is shallow, as the spec says.** Overriding `db.host` replaces the whole `db` block, so
  `port`, `pool` and `ssl` vanish. In the fleet, 108 services override one nested key and all 108 come out wrong in
  every reader - 262 settings missing. Over 30 seeds, exact + nested = 300 every time: the shallow merge explains
  every miss.
- **The edge cases disagree too.** Two `<<` keys in one mapping: PyYAML and OmegaConf take the last, `yaml` with
  merge takes the first, five readers refuse (the spec says duplicate keys are an error). An anchor name used twice
  (legal YAML): PyYAML, yamlcore and OmegaConf refuse. Only ruamel.yaml matches the spec on all nine fixtures.
- **The `yaml` package caps aliases.** It refuses a document once one anchor is aliased 100 times
  (`ReferenceError`, a resource-exhaustion guard): it accepts the first 99 services and refuses the file at 100.
  `maxAliasCount: -1` lifts it. A config that grows one service at a time breaks on the 100th.
- **One anchor is one object.** In 11 of 12 readers that load an aliased block, mutating `p.db` changes `q.db` too;
  only OmegaConf copies. Code that patches a loaded config in place patches every service sharing the anchor.
- **The fix inside YAML works for the merging camp only.** Anchor each nested block (`db: &db {...}`) and merge it
  where you override it (`db: {<<: *db, host: x}`): all 300 services exact in 6 readers, still 0 in the literal camp.
- Negative: a quoted `'<<'` is a plain key in every reader that loads anchors - nobody merges a quoted key.
  strictyaml "matches the spec" on two fixtures only because it refuses everything with an anchor.

## Business Impact
- **Before:** a config refactor to `<<: *defaults` passes review and the Python tests; the Node worker or a
  1.2-strict validator reads the same file with none of the defaults, found in production.
- **After:** one run shows what each reader in your stack makes of the file, and which overrides lose siblings.
- **Estimated ROI:** 1-3 hours per config incident of diffing "what the file says" against "what the service saw".

## Tech Stack
Python, PyYAML (C and pure loaders), ruamel.yaml, yamlcore, strictyaml, OmegaConf, Node 22 with js-yaml and yaml,
numpy, matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (paste a YAML document, see every reader's result):
```bash
pip install -r requirements.txt
npm ci
streamlit run app.py
```

Rebuild everything: `npm ci && python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb && python3 -m pytest -q`

Without Node, the five JavaScript readers are skipped and everything else runs.

## Learning Connection
Continues the serialisation series (`float-roundtrip`, `json-number-precision`, `duplicate-json-keys`,
`csv-quote-writer`, Days 213-216): the same file, many readers, compared value for value.
Applies: YAML 1.1 vs 1.2 schemas, anchors and aliases, config-as-code testing.

## Impact Note
- **Who benefits:** platform and data engineers who share one YAML config across services in different languages.
- **Potential risks:** results are for the versions pinned in `requirements.txt` and `package.json` with default
  options (js-yaml 5.5.0 keeps `<<` as a key, while js-yaml 4.3.2 merges the same file, so a major upgrade silently changes the result). Test with the exact
  reader and version each service runs.
