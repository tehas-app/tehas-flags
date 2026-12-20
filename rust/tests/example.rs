//! The example part's generated registry compiles and reads.

#[path = "support/example_features.rs"]
mod example_features;

use example_features::{Feature, REGISTRY};
use tehas_flags::{Build, Flags, FlagsSetting};

#[test]
fn the_generated_registry_reads() {
    let setting: FlagsSetting = serde_json::from_str(r#"{"opt-in-export": true}"#).unwrap();
    let (flags, warnings) = Flags::from_setting(&setting, &REGISTRY, Build::Release).unwrap();
    assert!(flags.is(Feature::OptInExport));
    assert!(!flags.is(Feature::NewBoard));
    assert!(warnings.is_empty());
    // the shipped and the retiring feature have no name to read
    assert_eq!(Feature::ALL, &[Feature::NewBoard, Feature::OptInExport]);
}
