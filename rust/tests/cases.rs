use serde_json::Value;
use tehas_flags::{Build, Declared, FeatureName, Flags, FlagsSetting, Registry, State};

fn state(s: &str) -> State {
    match s {
        "building" => State::Building,
        "experimental" => State::Experimental,
        "shipped" => State::Shipped,
        "retiring" => State::Retiring,
        k => panic!("state {k}"),
    }
}

fn doc() -> Value {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/../cases/cases.json");
    serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap()
}

#[test]
fn shared_cases() {
    let doc = doc();
    let reg = &doc["registry"];
    let features: Vec<Declared> = reg["features"]
        .as_array()
        .unwrap()
        .iter()
        .map(|f| Declared {
            name: f["name"].as_str().unwrap(),
            state: state(f["state"].as_str().unwrap()),
            removal: f.get("removal").and_then(Value::as_str),
        })
        .collect();
    let removed: Vec<(&str, &str)> = reg["removed"]
        .as_object()
        .unwrap()
        .iter()
        .map(|(k, v)| (k.as_str(), v.as_str().unwrap()))
        .collect();
    let registry = Registry {
        features: &features,
        removed: &removed,
    };

    for c in doc["cases"].as_array().unwrap() {
        let name = c["name"].as_str().unwrap();
        let build = if c.get("build").and_then(Value::as_str) == Some("test") {
            Build::Test
        } else {
            Build::Release
        };
        let setting: FlagsSetting = serde_json::from_value(c["setting"].clone()).unwrap();
        let got = Flags::from_setting(&setting, &registry, build);
        if let Some(m) = c.get("malformed") {
            assert_eq!(got.unwrap_err().to_string(), m.as_str().unwrap(), "{name}");
            continue;
        }
        let (flags, warnings) = got.unwrap();
        for (flag, value) in c["flags"].as_object().unwrap() {
            assert_eq!(flags.on(flag), value.as_bool().unwrap(), "{name}: {flag}");
        }
        let set: Vec<Value> = flags
            .set()
            .iter()
            .map(|s| {
                serde_json::json!({
                    "name": s.name, "state": s.state.as_str(), "value": s.value,
                })
            })
            .collect();
        assert_eq!(Value::Array(set), c["set"], "{name}");
        let want: Vec<&str> = c["warnings"]
            .as_array()
            .unwrap()
            .iter()
            .map(|w| w.as_str().unwrap())
            .collect();
        assert_eq!(warnings, want, "{name}");
    }
}

#[test]
fn an_absent_field_is_an_absent_setting() {
    #[derive(serde::Deserialize)]
    struct Settings {
        #[serde(default)]
        flags: FlagsSetting,
    }
    let s: Settings = serde_json::from_str("{}").unwrap();
    let registry = Registry {
        features: &[],
        removed: &[],
    };
    let (flags, warnings) = Flags::from_setting(&s.flags, &registry, Build::Release).unwrap();
    assert!(flags.set().is_empty() && warnings.is_empty());
}

#[test]
fn a_generated_enum_reads_through_is() {
    struct Telemetry;
    impl FeatureName for Telemetry {
        fn name(&self) -> &'static str {
            "telemetry"
        }
    }
    let features = [Declared {
        name: "telemetry",
        state: State::Experimental,
        removal: None,
    }];
    let registry = Registry {
        features: &features,
        removed: &[],
    };
    let setting: FlagsSetting = serde_json::from_str(r#"{"telemetry": true}"#).unwrap();
    let (flags, _) = Flags::from_setting(&setting, &registry, Build::Release).unwrap();
    assert!(flags.is(Telemetry));
}

#[test]
#[should_panic(expected = "fast-sync has no flag")]
fn reading_a_shipped_feature_is_a_bug() {
    let features = [Declared {
        name: "fast-sync",
        state: State::Shipped,
        removal: None,
    }];
    let registry = Registry {
        features: &features,
        removed: &[],
    };
    let (flags, _) =
        Flags::from_setting(&FlagsSetting::default(), &registry, Build::Release).unwrap();
    flags.on("fast-sync");
}
