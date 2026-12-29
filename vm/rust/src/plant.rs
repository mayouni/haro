//! The courts' plants: a build made with `--features plants` lets HARO_PLANT name one protection to switch off, and the court must then fail for
//! the text it exists for. In every other build this is the constant false, and the compiler leaves the test out.

#[cfg(feature = "plants")]
pub fn planted(name: &str) -> bool {
    static NAMED: std::sync::OnceLock<String> = std::sync::OnceLock::new();
    NAMED.get_or_init(|| std::env::var("HARO_PLANT").unwrap_or_default()) == name
}

#[cfg(not(feature = "plants"))]
#[inline(always)]
pub fn planted(_: &str) -> bool {
    false
}
