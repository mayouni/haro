//! `haro dump --json <file>`: the parse of a file, with nothing lost.
//!
//!   {"format":"haro-dump/1", "file":<path as given>, "bytes":N, "error":false,
//!    "head":<the bytes before the root>, "tail":<the bytes after it>, "nodes":[NODE, ...]}
//!
//!   NODE = {"k":kind, "n":1 (named), "s":start byte, "e":end byte, "p":index of the parent (absent for the root),
//!           "x":1 (what could not be read, or was put in for it),
//!           "t":text            -- a node with no child: its full text
//!           "g":{"i":text, ...} -- a node with children: its gaps that are not empty}
//!
//! The nodes are flat, a node before its children, each child naming its parent: a chain of a thousand `+` is a thousand levels deep, and a nested
//! JSON of it is safe to no reader. A gap is what stands between a node's start and its first child (key 0), between child i-1 and child i (key i),
//! and after the last child: where the layout lives, and the few signs the grammar gives no node. So the text of a node is its gaps and its
//! children in order, and the file is `head`, the root and `tail`. An absent field is empty or false.
//!
//! Every string is bytes: each byte is one code point U+0000..U+00FF, so an offset in the JSON is an offset in the file.
use crate::tree::Tree;
use std::io::Write;

fn quoted(out: &mut Vec<u8>, bytes: &[u8]) {
    out.push(b'"');
    for &b in bytes {
        match b {
            b'"' => out.extend(b"\\\""),
            b'\\' => out.extend(b"\\\\"),
            b'\n' => out.extend(b"\\n"),
            b'\r' => out.extend(b"\\r"),
            b'\t' => out.extend(b"\\t"),
            0x20..0x7f => out.push(b),
            _ => out.extend(format!("\\u{b:04x}").bytes()),
        }
    }
    out.push(b'"');
}

/// The export of a file: `src` its bytes, `tree` the grammar's tree of them.
pub fn json(path: &str, src: &[u8], tree: &Tree) -> Vec<u8> {
    let root = tree.root();
    let mut out = Vec::with_capacity(tree.nodes.len() * 48);
    // writing into memory does not fail
    macro_rules! put {
        ($($x:tt)*) => { write!(out, $($x)*).expect("memory") };
    }
    put!("{{\"format\":\"haro-dump/1\",\"file\":");
    quoted(&mut out, path.as_bytes());
    put!(",\"bytes\":{},\"error\":{},\"head\":", src.len(), root.has_error());
    quoted(&mut out, &src[..root.start() as usize]);
    put!(",\"tail\":");
    quoted(&mut out, &src[root.end() as usize..]);
    put!(",\"nodes\":[");
    let mut stack = vec![(root, None)];
    let mut index = 0usize;
    while let Some((n, parent)) = stack.pop() {
        if index > 0 {
            put!(",");
        }
        let (s, e) = (n.start(), n.end());
        put!("{{\"k\":");
        quoted(&mut out, n.kind().name().as_bytes());
        if n.named() {
            put!(",\"n\":1");
        }
        put!(",\"s\":{s},\"e\":{e}");
        if let Some(p) = parent {
            put!(",\"p\":{p}");
        }
        if n.is_error() {
            put!(",\"x\":1");
        }
        if n.count() == 0 {
            put!(",\"t\":");
            quoted(&mut out, &src[s as usize..e as usize]);
        } else {
            let mut from = s;
            let mut any = false;
            let ends = n.kids().map(|k| (k.start(), k.end())).chain([(e, e)]);
            for (i, (next, end)) in ends.enumerate() {
                if next > from {
                    put!("{}\"{i}\":", if any { "," } else { ",\"g\":{" });
                    any = true;
                    quoted(&mut out, &src[from as usize..next as usize]);
                }
                from = from.max(end);
            }
            if any {
                put!("}}");
            }
        }
        put!("}}");
        stack.extend(n.kids().rev().map(|k| (k, Some(index))));
        index += 1;
    }
    put!("]}}\n");
    out
}
