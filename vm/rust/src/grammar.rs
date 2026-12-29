//! The grammar of `.ring` files: vendor/tree-sitter-ring, read by the tree-sitter runtime (both C, compiled by build.rs). Its tree is copied
//! once into `Tree` and freed, so nothing after this file knows which parser read a text. A browser build holds no grammar and reads `.haro`
//! files alone.
use crate::kind::{F, K};
use crate::tree::{Data, Point, Tree};
use std::ffi::{CStr, c_char, c_void};
use std::sync::OnceLock;

#[repr(C)]
#[derive(Clone, Copy)]
struct TsNode {
    context: [u32; 4],
    id: *const c_void,
    tree: *const c_void,
}

#[repr(C)]
struct TsCursor {
    tree: *const c_void,
    id: *const c_void,
    context: [u32; 3],
}

#[repr(C)]
struct TsPoint {
    row: u32,
    column: u32,
}

unsafe extern "C" {
    fn tree_sitter_ring() -> *const c_void;
    fn ts_language_symbol_count(l: *const c_void) -> u32;
    fn ts_language_symbol_name(l: *const c_void, symbol: u16) -> *const c_char;
    fn ts_language_field_count(l: *const c_void) -> u32;
    fn ts_language_field_name_for_id(l: *const c_void, id: u16) -> *const c_char;
    fn ts_parser_new() -> *mut c_void;
    fn ts_parser_delete(p: *mut c_void);
    fn ts_parser_set_language(p: *mut c_void, l: *const c_void) -> bool;
    fn ts_parser_parse_string(p: *mut c_void, old: *const c_void, text: *const u8, len: u32) -> *mut c_void;
    fn ts_tree_delete(t: *mut c_void);
    fn ts_tree_root_node(t: *const c_void) -> TsNode;
    fn ts_node_symbol(n: TsNode) -> u16;
    fn ts_node_start_byte(n: TsNode) -> u32;
    fn ts_node_end_byte(n: TsNode) -> u32;
    fn ts_node_start_point(n: TsNode) -> TsPoint;
    fn ts_node_end_point(n: TsNode) -> TsPoint;
    fn ts_node_is_named(n: TsNode) -> bool;
    fn ts_node_is_missing(n: TsNode) -> bool;
    fn ts_node_is_error(n: TsNode) -> bool;
    fn ts_tree_cursor_new(n: TsNode) -> TsCursor;
    fn ts_tree_cursor_delete(c: *mut TsCursor);
    fn ts_tree_cursor_current_node(c: *const TsCursor) -> TsNode;
    fn ts_tree_cursor_current_field_id(c: *const TsCursor) -> u16;
    fn ts_tree_cursor_goto_first_child(c: *mut TsCursor) -> bool;
    fn ts_tree_cursor_goto_next_sibling(c: *mut TsCursor) -> bool;
    fn ts_tree_cursor_goto_parent(c: *mut TsCursor) -> bool;
}

/// What the numbers of the grammar's symbols and fields are here.
struct Names {
    kinds: Vec<Option<K>>,
    fields: Vec<Option<F>>,
}

fn names() -> &'static Names {
    static NAMES: OnceLock<Names> = OnceLock::new();
    NAMES.get_or_init(|| {
        // SAFETY: the language is a constant of the grammar; a name it gives is a C text that lives as long, or null.
        let read = |p: *const c_char| if p.is_null() { "" } else { unsafe { CStr::from_ptr(p) }.to_str().unwrap_or("") };
        unsafe {
            let l = tree_sitter_ring();
            Names {
                kinds: (0..ts_language_symbol_count(l)).map(|i| K::of(read(ts_language_symbol_name(l, i as u16)))).collect(),
                fields: (0..=ts_language_field_count(l)).map(|i| F::of(read(ts_language_field_name_for_id(l, i as u16)))).collect(),
            }
        }
    })
}

/// The tree the grammar makes of a text: an answer for every text of up to 4 GB, with `Error` nodes where it is not Ring.
pub fn parse(src: Vec<u8>) -> Option<Tree> {
    let len = u32::try_from(src.len()).ok()?;
    // SAFETY: the parser, the tree and the cursor are made, used and freed here, on one thread; the text outlives the tree, whose nodes are
    // read only while it stands.
    unsafe {
        let p = ts_parser_new();
        ts_parser_set_language(p, tree_sitter_ring());
        let t = ts_parser_parse_string(p, std::ptr::null(), src.as_ptr(), len);
        ts_parser_delete(p);
        if t.is_null() {
            return None;
        }
        let tree = copy(ts_tree_root_node(t), src);
        ts_tree_delete(t);
        Some(tree)
    }
}

/// SAFETY: `root` is a node of a tree that stands until this returns.
unsafe fn copy(root: TsNode, src: Vec<u8>) -> Tree {
    let names = names();
    let mut t = Tree { nodes: Vec::with_capacity(src.len() / 3 + 8), kids: Vec::new(), root: 0, texts: vec![src] };
    // the children met so far of each node the cursor is under, one list for all of them
    let mut met: Vec<u32> = vec![];
    let mut open: Vec<(u32, usize)> = vec![];
    unsafe {
        let mut c = ts_tree_cursor_new(root);
        'walk: loop {
            let n = ts_tree_cursor_current_node(&c);
            let at = |p: TsPoint| Point { row: p.row, col: p.column };
            let symbol = ts_node_symbol(n) as usize;
            let kind = names.kinds.get(symbol).copied().flatten().unwrap_or(K::Error);
            let mut d =
                Data::new(kind, ts_node_is_named(n), ts_node_start_byte(n), ts_node_end_byte(n), at(ts_node_start_point(n)), at(ts_node_end_point(n)));
            d.error = ts_node_is_error(n);
            d.missing = ts_node_is_missing(n);
            d.field = names.fields.get(ts_tree_cursor_current_field_id(&c) as usize).copied().flatten();
            let id = t.nodes.len() as u32;
            t.nodes.push(d);
            met.push(id);
            if ts_tree_cursor_goto_first_child(&mut c) {
                open.push((id, met.len()));
                continue;
            }
            while !ts_tree_cursor_goto_next_sibling(&mut c) {
                if !ts_tree_cursor_goto_parent(&mut c) {
                    break 'walk;
                }
                let (parent, from) = open.pop().expect("a parent for every child");
                t.nodes[parent as usize].kids = (t.kids.len() as u32, (met.len() - from) as u32);
                t.kids.extend(met.drain(from..));
            }
        }
        ts_tree_cursor_delete(&mut c);
    }
    t.finish();
    t
}

/// The fields as the grammar itself answers them: how many of the text's nodes have a field whose first child is not the one `Node::field`
/// gives. The copy reads a field's name from the cursor, and this is the check that the two agree.
pub fn fields_that_differ(src: &[u8]) -> usize {
    unsafe extern "C" {
        fn ts_node_child_by_field_id(n: TsNode, id: u16) -> TsNode;
    }
    let Some(tree) = parse(src.to_vec()) else { return 0 };
    let names = names();
    let mut off = 0;
    // SAFETY: as in `parse`.
    unsafe {
        let p = ts_parser_new();
        ts_parser_set_language(p, tree_sitter_ring());
        let t = ts_parser_parse_string(p, std::ptr::null(), src.as_ptr(), src.len() as u32);
        ts_parser_delete(p);
        let mut c = ts_tree_cursor_new(ts_tree_root_node(t));
        let mut id = 0;
        'walk: loop {
            let n = ts_tree_cursor_current_node(&c);
            for (i, f) in names.fields.iter().enumerate() {
                let Some(f) = f else { continue };
                let k = ts_node_child_by_field_id(n, i as u16);
                let theirs = (!k.id.is_null()).then(|| (ts_node_start_byte(k), ts_node_end_byte(k), ts_node_symbol(k)));
                let ours = tree.node(id).field(*f).map(|k| (k.start(), k.end()));
                off += (theirs.map(|x| (x.0, x.1)) != ours) as usize;
            }
            id += 1;
            if ts_tree_cursor_goto_first_child(&mut c) {
                continue;
            }
            while !ts_tree_cursor_goto_next_sibling(&mut c) {
                if !ts_tree_cursor_goto_parent(&mut c) {
                    break 'walk;
                }
            }
        }
        ts_tree_cursor_delete(&mut c);
        ts_tree_delete(t);
    }
    off
}
