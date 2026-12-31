//! A browser's haro holds no grammar of `.ring` files (doc/PARSER.md, P3): it reads `.haro` files alone, and says so when it is given another.
use crate::tree::Tree;

pub fn parse(_: Vec<u8>) -> Option<Tree> {
    None
}

pub fn fields_that_differ(_: &[u8]) -> usize {
    0
}
