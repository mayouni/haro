//! A file's tree: what every reader of a program reads -- the checker, the compiler, the printer -- whichever parser made it. The nodes stand
//! in one table and are named by their place in it; a node's children are a range of one shared list, its named children a second range.
//! `Node` is a copy of (tree, place): walking a tree makes nothing and frees nothing.
use crate::kind::{F, K};

/// A line and a column, both from 0, the column in bytes.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord)]
pub struct Point {
    pub row: u32,
    pub col: u32,
}

/// The text a reader is given for a token that the token pass of a .haro file reads as another (plan.rs): `print` as `?`, a definition's `end`
/// as `}`, an `else` that resolves a maybe as `or`, `record` as `class`, a map's `:` as `,`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Said {
    Written,
    /// the brace a definition's header is given, where the file has nothing
    Open,
    Question,
    Brace,
    Or,
    Class,
    Comma,
    /// a range's `to` read as the sign the compiler takes for a shift: a court's plant
    Shift,
}

impl Said {
    fn text(self) -> Option<&'static [u8]> {
        match self {
            Said::Written => None,
            Said::Open => Some(b"{"),
            Said::Question => Some(b"?"),
            Said::Brace => Some(b"}"),
            Said::Or => Some(b"or"),
            Said::Class => Some(b"class"),
            Said::Comma => Some(b","),
            Said::Shift => Some(b"<<"),
        }
    }
}

pub const NONE: u32 = u32::MAX;

/// One node.
#[derive(Clone, Copy, Debug)]
pub struct Data {
    pub kind: K,
    pub named: bool,
    pub error: bool,
    pub missing: bool,
    /// this node or one under it holds an error
    pub has_error: bool,
    pub field: Option<F>,
    pub said: Said,
    /// which of the tree's texts the bytes index: 0 the file's, another one the parser made
    pub text: u32,
    pub start: u32,
    pub end: u32,
    pub sp: Point,
    pub ep: Point,
    pub parent: u32,
    /// the children, in `Tree::kids`, and the named ones
    pub kids: (u32, u32),
    pub named_kids: (u32, u32),
    /// the node's place among its parent's children, and among the named ones
    pub at: u32,
    pub named_at: u32,
    /// where a node of a text the parser made stands in the file, for `haro twin`
    pub stands: Option<(u32, u32)>,
}

/// what a node that is not there says of itself
static NOTHING: Data = Data::new(K::Nothing, false, 0, 0, Point { row: 0, col: 0 }, Point { row: 0, col: 0 });

impl Data {
    pub const fn new(kind: K, named: bool, start: u32, end: u32, sp: Point, ep: Point) -> Data {
        Data {
            kind,
            named,
            error: false,
            missing: false,
            has_error: false,
            field: None,
            said: Said::Written,
            text: 0,
            start,
            end,
            sp,
            ep,
            parent: NONE,
            kids: (0, 0),
            named_kids: (0, 0),
            at: 0,
            named_at: 0,
            stands: None,
        }
    }
}

pub struct Tree {
    pub nodes: Vec<Data>,
    pub kids: Vec<u32>,
    pub root: u32,
    /// the text the tree is of, then the texts the parser made for nodes of its own
    pub texts: Vec<Vec<u8>>,
}

impl Tree {
    pub fn root(&self) -> Node<'_> {
        Node { tree: self, id: self.root }
    }

    pub fn src(&self) -> &[u8] {
        &self.texts[0]
    }

    pub fn node(&self, id: u32) -> Node<'_> {
        Node { tree: self, id }
    }

    /// Once every node has its children: each child's parent and place, the named ranges, and which nodes hold an error. The children of
    /// every node under the root are set here, so a list a parser gave up is never read.
    pub fn finish(&mut self) {
        let mut order = Vec::with_capacity(self.nodes.len());
        order.push(self.root);
        let mut next = 0;
        while next < order.len() {
            let id = order[next];
            next += 1;
            self.nodes[id as usize].has_error = false;
            let (from, n) = self.nodes[id as usize].kids;
            let named_from = self.kids.len() as u32;
            for i in 0..n {
                let k = self.kids[(from + i) as usize];
                let named_at = self.kids.len() as u32 - named_from;
                let kid = &mut self.nodes[k as usize];
                kid.parent = id;
                kid.at = i;
                kid.named_at = named_at;
                if kid.named {
                    self.kids.push(k);
                }
                order.push(k);
            }
            self.nodes[id as usize].named_kids = (named_from, self.kids.len() as u32 - named_from);
        }
        for &id in order.iter().rev() {
            let d = &mut self.nodes[id as usize];
            d.has_error |= d.error || d.missing;
            if d.has_error && d.parent != NONE {
                let p = d.parent;
                self.nodes[p as usize].has_error = true;
            }
        }
    }
}

/// A node of a tree.
#[derive(Clone, Copy)]
pub struct Node<'t> {
    pub tree: &'t Tree,
    pub id: u32,
}

impl PartialEq for Node<'_> {
    fn eq(&self, o: &Self) -> bool {
        self.id == o.id && std::ptr::eq(self.tree, o.tree)
    }
}

/// the node of what was compiled in another run: nothing, of no text
pub fn nowhere() -> Node<'static> {
    static EMPTY: std::sync::OnceLock<Tree> = std::sync::OnceLock::new();
    let tree = EMPTY.get_or_init(|| Tree { nodes: vec![], kids: vec![], root: NONE, texts: vec![vec![]] });
    Node { tree, id: NONE }
}

impl<'t> Node<'t> {
    pub fn data(self) -> &'t Data {
        self.tree.nodes.get(self.id as usize).unwrap_or(&NOTHING)
    }

    fn to(self, id: u32) -> Node<'t> {
        Node { tree: self.tree, id }
    }

    pub fn kind(self) -> K {
        self.data().kind
    }

    pub fn is(self, k: K) -> bool {
        self.data().kind == k
    }

    /// a node the grammar names, and not a word or a sign
    pub fn named(self) -> bool {
        self.data().named
    }

    /// what could not be read, or what the parser put in for it
    pub fn is_error(self) -> bool {
        self.data().error || self.data().missing
    }

    pub fn missing(self) -> bool {
        self.data().missing
    }

    pub fn has_error(self) -> bool {
        self.data().has_error
    }

    pub fn start(self) -> u32 {
        self.data().start
    }

    pub fn end(self) -> u32 {
        self.data().end
    }

    pub fn row(self) -> u32 {
        self.data().sp.row
    }

    pub fn end_row(self) -> u32 {
        self.data().ep.row
    }

    pub fn field_name(self) -> Option<F> {
        self.data().field
    }

    /// the text the node's bytes index
    pub fn src(self) -> &'t [u8] {
        &self.tree.texts[self.data().text as usize]
    }

    pub fn text(self) -> &'t [u8] {
        let d = self.data();
        d.said.text().unwrap_or_else(|| self.src().get(d.start as usize..d.end as usize).unwrap_or(b""))
    }

    pub fn count(self) -> u32 {
        self.data().kids.1
    }

    pub fn kid(self, i: u32) -> Option<Node<'t>> {
        let (from, n) = self.data().kids;
        (i < n).then(|| self.to(self.tree.kids[(from + i) as usize]))
    }

    pub fn last_kid(self) -> Option<Node<'t>> {
        self.count().checked_sub(1).and_then(|i| self.kid(i))
    }

    pub fn kids(self) -> impl DoubleEndedIterator<Item = Node<'t>> + ExactSizeIterator {
        let (from, n) = self.data().kids;
        self.tree.kids[from as usize..(from + n) as usize].iter().map(move |&k| self.to(k))
    }

    pub fn named_count(self) -> u32 {
        self.data().named_kids.1
    }

    pub fn named_kid(self, i: u32) -> Option<Node<'t>> {
        let (from, n) = self.data().named_kids;
        (i < n).then(|| self.to(self.tree.kids[(from + i) as usize]))
    }

    /// the named child at `i`; one that is not there is a node of nothing, whose kind is no kind and whose text is empty
    pub fn nth(self, i: u32) -> Node<'t> {
        self.named_kid(i).unwrap_or(Node { tree: self.tree, id: NONE })
    }

    pub fn named_kids(self) -> impl DoubleEndedIterator<Item = Node<'t>> + ExactSizeIterator {
        let (from, n) = self.data().named_kids;
        self.tree.kids[from as usize..(from + n) as usize].iter().map(move |&k| self.to(k))
    }

    /// the named children that are no comment
    pub fn operands(self) -> impl DoubleEndedIterator<Item = Node<'t>> {
        self.named_kids().filter(|k| !k.is(K::Comment))
    }

    pub fn field(self, f: F) -> Option<Node<'t>> {
        self.kids().find(|k| k.data().field == Some(f))
    }

    pub fn parent(self) -> Option<Node<'t>> {
        let p = self.data().parent;
        (p != NONE).then(|| self.to(p))
    }

    pub fn prev(self) -> Option<Node<'t>> {
        self.data().at.checked_sub(1).and_then(|i| self.parent()?.kid(i))
    }

    pub fn prev_named(self) -> Option<Node<'t>> {
        self.data().named_at.checked_sub(1).and_then(|i| self.parent()?.named_kid(i))
    }

    pub fn next_named(self) -> Option<Node<'t>> {
        self.parent()?.named_kid(self.data().named_at + self.data().named as u32)
    }

    /// A definition that says where it ends: its last child is `end`, or the brace that stands for a .haro definition's `end`. A definition
    /// without one -- a .ring file's -- holds what follows it.
    pub fn closed_by_end(self) -> bool {
        self.last_kid().is_some_and(|k| matches!(k.kind(), K::End | K::RBrace))
    }

    /// the node, then every node under it, a node before its children
    pub fn walk(self) -> Walk<'t> {
        Walk { tree: self.tree, stack: vec![self.id] }
    }
}

pub struct Walk<'t> {
    tree: &'t Tree,
    stack: Vec<u32>,
}

impl<'t> Iterator for Walk<'t> {
    type Item = Node<'t>;

    fn next(&mut self) -> Option<Node<'t>> {
        let id = self.stack.pop()?;
        let (from, n) = self.tree.nodes[id as usize].kids;
        self.stack.extend(self.tree.kids[from as usize..(from + n) as usize].iter().rev());
        Some(Node { tree: self.tree, id })
    }
}
