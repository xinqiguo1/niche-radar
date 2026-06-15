# Locale & market file format

Everything niche-radar knows about a market lives in TOML here (or in your own
`--locales-dir` / `$NICHE_RADAR_LOCALES`). Files whose names start with `_` are
shared registries; every other `*.toml` is one language locale.

## `_markets.toml` — country → locale → storefront

```toml
[pl]                 # country code (the --markets value)
hl = "pl"            # Google autocomplete "hl" language param
lang = "pl"          # which <lang>.toml to load
store_country = "pl" # App Store / iTunes country code
```

One language can back several markets — point multiple blocks at the same `lang`.

## `<lang>.toml` — one language locale

```toml
lang = "pl"
script = "latin"     # "latin" | "cjk" | "rtl" — drives tokenization & autocomplete expansion

# Demand: Google autocomplete seed phrases. Keep them CATEGORY-NEUTRAL — generic
# function words ("manage", "tracker") are good; specific category words bias the scan.
seeds = ["aplikacja", "najlepsza aplikacja", "aplikacja do"]

# Autocomplete recursive expansion: seed + space + each char pries out deeper completions.
# Use the language's alphabet. For Latin scripts the a–z list is typical.
expansion_chars = ["a", "b", "c"]

# Demand clustering stop words: platform names, generic app words, dictionary queries.
stop_words = ["aplikacja", "aplikacje", "najlepsza", "iphone", "android"]

# Gap-scoring noise: substrings that mark NON-app demand (stock prices, dictionary
# lookups, "how to uninstall" queries). Matched case-insensitively as regex fragments.
noise_patterns = ["cena", "co to", "jak usunąć"]

# Complaint vocabulary: theme id -> this language's keywords (substring match).
# Theme ids are language-neutral and shared across locales; only add YOUR language's words.
[complaint_themes]
ads     = ["reklama", "reklamy"]
crash   = ["zawiesza"]
pricing = ["drogie", "subskrypcja"]
```

## Canonical complaint theme ids

`ads`, `crash`, `slow`, `pricing`, `bug`, `sync`, `login`, `update_regression`,
`paid_still_ads`, `missing_feature`, `data_loss`, `notifications`.

Generic English complaint words (crash, bug, slow, subscription, …) are matched
universally by the analyzer, so you only need to supply your language's native terms.
