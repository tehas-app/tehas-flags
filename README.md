# tehas-flags

Feature flags for the programs of the tehas system, the same way in
Rust, JavaScript and Python. Only an unfinished feature has a flag. It
implements tehas-standard std5, contracts C11 and C12. This is the one
place that names them; the text cites them as you read.

## How it works

1. **The record.** Each repository lists every feature it ships or
   builds in `.tehas/features.toml`: its state, when it was added and
   what it does. The state says whether it is on; there is no other
   switch. See [example/.tehas/features.toml](example/.tehas/features.toml).
2. **The registry.** `python3 -m tehas_flags generate` turns the record
   into code for each language the repository is written in: a typed
   `Feature` enum and `REGISTRY` in Rust, `FEATURE` and `REGISTRY` in
   JavaScript and Python. The generated files are checked in, and
   `generate --check` in CI fails when they drift from the record.
3. **The setting.** A person or a site turns an experimental feature on
   in the program's settings, `[flags]` in a TOML settings file. The
   program parses its own settings and hands the flag values, with its
   registry, to `Flags.from_setting`. The library reads no file.
4. **One seam.** The shell reads the flags once at start and passes each
   to the one place that chooses whether the feature is there.

## A feature's life

| State | The feature | A flag set for it | Where it goes next |
| --- | --- | --- | --- |
| `building` | off | on only in a test build (debug or lab); a release refuses it with 78 | `experiment` or `ship`, or `remove` if dropped |
| `experimental` | off | honoured, in a release too | `ship`, or `remove` if dropped |
| `shipped` | on, with no flag | ignored, with a warning | `retiring`, when the feature itself is to go |
| `retiring` | on, and goes in the major its `removal` names | ignored, with a warning | `remove` in that major |
| removed | gone | ignored, with a warning naming the release | |

An unfinished feature, building or experimental, has a `retire-by` at
most 90 days after `added`, unless a `why` says otherwise; `check` fails
once it has passed.

**Shipping takes the flag out.** Only unfinished features have a name in
the generated code, so code that still reads the flag of a shipped one
does not compile in Rust, and fails at once in JavaScript and Python:

```sh
python3 -m tehas_flags experiment fast-sync   # people may turn it on now
python3 -m tehas_flags uses fast-sync src/    # every line that reads its flag
# delete the flag and the code for "off" at each place it lists
python3 -m tehas_flags ship fast-sync src/    # refused while anything still reads it
python3 -m tehas_flags generate --rust src/features.rs
```

Once it has shipped nobody can turn it off: the way back is a patch
release. A choice a site really needs is a setting of its own.

## A feature that moves between parts

When a feature takes over one that another repository offers today (C12),
its entry says which: `replaces = "<repository>:<feature>"`. `check` refuses
another form, two features that replace the same one, and an experimental
feature that replaces one, since a person would then have both. It reads
only this repository's record, so whether the old feature is gone in the
same release set is for a check that sees both.

## Adopting it in a part that has features already

Record each existing feature as `shipped`. Nothing changes for anyone,
and it needs no flag.

## Use

```rust
// Rust: settings struct field `#[serde(default)] flags: tehas_flags::FlagsSetting`
let build = if cfg!(debug_assertions) { Build::Test } else { Build::Release };
let (flags, warnings) = Flags::from_setting(&settings.flags, &features::REGISTRY, build)
    .unwrap_or_else(|e| { eprintln!("prog: {e}"); std::process::exit(78) });
for w in warnings { eprintln!("prog: {w}"); }
let export = flags.is(Feature::SheetExport).then(SheetExport::new);
```

```js
// JavaScript
import { Flags, MalformedFlags } from "tehas-flags";
import { REGISTRY, FEATURE } from "./features.js";
const { flags, warnings } = Flags.fromSetting(settings.flags, REGISTRY);
```

```python
# Python
from tehas_flags import Flags, MalformedFlags
from myprog.features import FEATURE, REGISTRY
flags, warnings = Flags.from_setting(settings.get("flags"), REGISTRY)
```

## Layout

- `cases/cases.json`: the behaviour, as cases every language's tests run.
- `rust/`, `js/`, `python/`: the libraries. `python/` also holds the
  record tool (`python3 -m tehas_flags`), which needs Python 3.11.
- `example/`: a record, with its generated registries under each
  language's tests; `./generate-example.sh --check` is their drift test.

## Taking a release

Until the packages are published in crates.io, npm and PyPI, a part pins
a tag of this repository:

```toml
# Cargo.toml
tehas-flags = { git = "https://github.com/tehas-app/tehas-flags", tag = "v0.1.0" }
```

```sh
pip install "tehas-flags @ git+https://github.com/tehas-app/tehas-flags@v0.1.0#subdirectory=python"
```

npm cannot install from a subdirectory of a git repository, so a
JavaScript part waits for the npm package, or packs the `js/` folder of
a checkout itself: `npm pack` in `js/` gives
`tehas-flags-<version>.tgz`, which a part installs by file or URL.

## Tests

```sh
(cd python && PYTHONPATH=. python3 -m unittest discover -s tests -t .)
(cd js && node --test)
(cd rust && cargo test)
```

Licensed under the Apache License 2.0.
