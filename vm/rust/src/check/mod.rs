//! `haro check`: what the files of a program show to be wrong, or slow, before it runs. `shapes` looks at the shape of the code, `types` at
//! what a name, a call or an argument is, `whole` at what the files declare together; `rules` holds what each finding says beside its words.
//! `facts` writes it all for a recorder, `hook` for an assistant, and `report` for a reader; `census` counts what the compiler refuses.
pub mod census;
pub mod facts;
pub mod hook;
pub mod outside;
pub mod report;
pub mod rules;
pub mod shapes;
pub mod types;
pub mod whole;

use crate::kind::K;
use crate::plan::trim;
use crate::tree::Node;
use rules::Rule;
use std::borrow::Cow;
use std::iter::successors;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Severity {
    Error,
    Warn,
    Perf,
    Note,
    /// a measured form is faster than what is written: shown when it is asked for, since the code is not wrong
    Advice,
}

impl Severity {
    pub fn word(self) -> &'static str {
        ["error", "warn", "perf", "note", "adv"][self as usize]
    }
}

pub struct Finding {
    /// the file's place in the program
    pub file: usize,
    pub row: u32,
    pub col: u32,
    pub rule: &'static Rule,
    pub words: Vec<u8>,
    pub why: Cow<'static, [u8]>,
}

/// What is found in one file, in the order it is found.
#[derive(Default)]
pub struct Found {
    pub file: usize,
    pub all: Vec<Finding>,
}

impl Found {
    fn say(&mut self, n: Node, rule: &'static Rule, words: Vec<u8>) {
        self.say_why(n, rule, words, rule.why.as_bytes());
    }

    fn say_why(&mut self, n: Node, rule: &'static Rule, words: Vec<u8>, why: impl Into<Cow<'static, [u8]>>) {
        let at = n.data().sp;
        self.all.push(Finding { file: self.file, row: at.row + 1, col: at.col + 1, rule, words, why: why.into() });
    }
}

// ---- what every rule asks of a tree

/// the name a call is made by; empty when it is made by anything else
fn callee<'t>(call: Node<'t>) -> &'t [u8] {
    call.kid(0).filter(|k| k.is(K::Identifier)).map_or(b"", Node::text)
}

fn arguments(call: Node) -> Option<Node> {
    call.kids().find(|k| k.is(K::Arguments))
}

fn argument(call: Node, i: u32) -> Option<Node> {
    arguments(call)?.named_kid(i)
}

fn argument_count(call: Node) -> u32 {
    arguments(call).map_or(0, Node::named_count)
}

/// the sign or the word between the two sides
fn sign(n: Node) -> Option<K> {
    n.kids().find(|k| !k.named()).map(Node::kind)
}

fn above(n: Node) -> impl Iterator<Item = Node> {
    successors(n.parent(), |p| p.parent())
}

/// the statements that stand before a node beside it, the nearest first
fn before(n: Node) -> impl Iterator<Item = Node> {
    successors(n.prev_named(), |p| p.prev_named())
}

fn after(n: Node) -> impl Iterator<Item = Node> {
    successors(n.next_named(), |p| p.next_named())
}

fn defines(n: Node) -> bool {
    matches!(n.kind(), K::FunctionDefinition | K::ClassDefinition)
}

/// a number written as a whole one
fn whole_number(t: &[u8]) -> Option<i64> {
    let t = std::str::from_utf8(trim(t, b" \t")).ok().filter(|t| !t.starts_with('_') && !t.ends_with('_'))?;
    t.replace('_', "").parse().ok()
}

/// where each line of a text begins
pub struct Lines(Vec<u32>);

impl Lines {
    pub fn of(src: &[u8]) -> Lines {
        let ends = src.iter().enumerate().filter(|x| *x.1 == b'\n').map(|x| x.0 as u32 + 1);
        Lines(std::iter::once(0).chain(ends).collect())
    }

    /// the line of a byte, from 1
    pub fn row(&self, byte: u32) -> u32 {
        self.0.partition_point(|&s| s <= byte) as u32
    }

    /// where a line begins, the last one for a line that is not there
    pub fn start(&self, row: u32) -> u32 {
        self.0[(row.max(1) as usize - 1).min(self.0.len() - 1)]
    }
}
