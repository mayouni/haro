//! What a program's compiling makes and every part of it then reads: the texts written for it and the trees of the texts read again. Each is
//! kept until the program is given up, so a name is a slice wherever it came from.
use crate::plan::Marks;
use crate::tree::Tree;
use std::cell::OnceCell;

enum Kept {
    Text(Vec<u8>),
    Tree(Tree),
    Marks(Marks),
}

struct Link {
    what: Kept,
    next: OnceCell<Box<Link>>,
}

/// A list that only grows, so what it holds never moves.
#[derive(Default)]
pub struct Keep {
    first: OnceCell<Box<Link>>,
}

/// The end of a `Keep`, where the next one goes.
#[derive(Clone, Copy)]
pub struct Keeper<'t> {
    end: &'t OnceCell<Box<Link>>,
}

impl Keep {
    pub fn keeper(&self) -> Keeper<'_> {
        let mut end = &self.first;
        while let Some(l) = end.get() {
            end = &l.next;
        }
        Keeper { end }
    }
}

impl<'t> Keeper<'t> {
    fn add(&mut self, what: Kept) -> &'t Kept {
        // another keeper of the same list may have gone on
        while let Some(l) = self.end.get() {
            self.end = &l.next;
        }
        let l = self.end.get_or_init(|| Box::new(Link { what, next: OnceCell::new() }));
        self.end = &l.next;
        &l.what
    }

    pub fn text(&mut self, t: impl Into<Vec<u8>>) -> &'t [u8] {
        match self.add(Kept::Text(t.into())) {
            Kept::Text(t) => t,
            _ => b"",
        }
    }

    pub fn tree(&mut self, t: Tree) -> &'t Tree {
        match self.add(Kept::Tree(t)) {
            Kept::Tree(t) => t,
            _ => unreachable!("a tree was just kept"),
        }
    }

    pub fn marks(&mut self, m: Marks) -> &'t Marks {
        match self.add(Kept::Marks(m)) {
            Kept::Marks(m) => m,
            _ => unreachable!("marks were just kept"),
        }
    }
}

impl Drop for Keep {
    fn drop(&mut self) {
        // one link at a time: the list is long, and each link would drop the next inside its own drop
        let mut l = self.first.take();
        while let Some(mut x) = l {
            l = x.next.take();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn what_is_kept_stays() {
        let k = Keep::default();
        let mut a = k.keeper();
        let first = a.text("one");
        let mut b = k.keeper();
        let all: Vec<_> = (0..100_000).map(|i| b.text(i.to_string())).collect();
        assert_eq!(a.text("last"), b"last");
        assert_eq!((first, all[99_999]), (&b"one"[..], &b"99999"[..]));
    }
}
