//! Haro's VM and compiler in Rust: the second, whole program of doc/RUST.md, grown border by border beside the Zig one of vm/src.
//!
//! What is here so far: U0 -- the numbers, the table of instructions, and the loop measured against Zig's.

pub mod decimal;
pub mod machine;
pub mod memory;
pub mod number;
pub mod numlit;
pub mod op;
pub mod value;
