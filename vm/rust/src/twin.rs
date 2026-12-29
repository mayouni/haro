//! `haro twin --own <file>`: the tree of a `.haro` file, one node a line, indented by depth -- its field, its kind (a word or a sign in quotes),
//! its bytes, and what the file holds there when nothing stands under it. A court's instrument: two parsers that read a file alike print the same.
use crate::tree::Tree;

pub fn print(tree: &Tree) -> Vec<u8> {
    let text = tree.src();
    let mut out = Vec::with_capacity(tree.nodes.len() * 40);
    let mut stack = vec![(tree.root(), 0usize)];
    while let Some((n, depth)) = stack.pop() {
        out.resize(out.len() + 2 * depth, b' ');
        if let Some(f) = n.field_name() {
            out.extend([f.name(), ": "].concat().bytes());
        }
        let name = n.kind().name();
        let (s, e) = n.data().stands.unwrap_or((n.start(), n.end()));
        let line = if n.named() { format!("{name} {s}..{e}") } else { format!("\"{name}\" {s}..{e}") };
        out.extend(line.bytes());
        if n.count() == 0
            && let Some(bytes) = text.get(s as usize..e as usize)
        {
            out.extend(b" '");
            for &b in &bytes[..bytes.len().min(60)] {
                match b {
                    b'\n' => out.extend(b"\\n"),
                    b'\r' => out.extend(b"\\r"),
                    b'\t' => out.extend(b"\\t"),
                    _ => out.push(b),
                }
            }
            out.extend(if bytes.len() > 60 { &b"...'"[..] } else { b"'" });
        }
        out.push(b'\n');
        stack.extend(n.kids().rev().map(|k| (k, depth + 1)));
    }
    out
}
