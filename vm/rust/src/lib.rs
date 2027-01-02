//! Haro's VM and compiler in Rust: the second, whole program of doc/RUST.md, grown border by border beside the Zig one of vm/src.
//!
//! What is here so far: U0 -- the numbers, the table of instructions, and the loop measured against Zig's; U1 -- reading a file, by Haro's own
//! parser or by the grammar of `.ring` files, and laying it out; U2 -- compiling a program; U3 -- running it, and what the machine opens.

pub mod builtin;
pub mod c;
pub mod check;
pub mod cli;
pub mod compile;
pub mod decimal;
pub mod dump;
pub mod fmt;
pub mod forge;
#[cfg_attr(target_os = "wasi", path = "no_grammar.rs")]
pub mod grammar;
pub mod graph;
pub mod hash;
pub mod json;
pub mod keep;
pub mod kept;
pub mod kind;
pub mod layout;
pub mod lift;
pub mod memory;
pub mod number;
pub mod numlit;
pub mod op;
pub mod order;
pub mod page;
pub mod parse;
pub mod plan;
pub mod plant;
pub mod promise;
pub mod refuse;
pub mod run;
pub mod say;
pub mod sha256;
pub mod sig;
pub mod standin;
pub mod sugar;
pub mod tree;
pub mod twin;
pub mod value;
