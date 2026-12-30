//! The table a compiler and a machine look names and places up in. Nothing that is printed or written comes out of one in its own order.
use std::collections::{HashMap, HashSet};
use std::hash::{BuildHasherDefault, Hasher};

pub type Map<K, V> = HashMap<K, V, BuildHasherDefault<Quick>>;
pub type Set<K> = HashSet<K, BuildHasherDefault<Quick>>;

/// Where each name first stands in a list that only grows, whatever its case. The list is read on to its end before an answer.
#[derive(Default)]
pub struct First {
    at: Map<Vec<u8>, u32>,
    read: usize,
}

impl First {
    /// `of` answers the name at a place of the list, None for one that is never looked for.
    pub fn find<'a>(&mut self, name: &[u8], count: usize, of: impl Fn(usize) -> Option<&'a [u8]>) -> Option<usize> {
        for i in self.read..count {
            if let Some(n) = of(i) {
                self.at.entry(n.to_ascii_lowercase()).or_insert(i as u32);
            }
        }
        self.read = count;
        let mut b = [0; 256];
        let at = match b.get_mut(..name.len()) {
            Some(to) => {
                to.copy_from_slice(name);
                to.make_ascii_lowercase();
                self.at.get(&*to)
            }
            None => self.at.get(&name.to_ascii_lowercase()),
        };
        at.map(|&i| i as usize)
    }

    /// The list ends at `to` again: what stood there and after, up to `count`, is forgotten.
    pub fn cut<'a>(&mut self, to: usize, count: usize, of: impl Fn(usize) -> &'a [u8]) {
        for i in to..count.min(self.read) {
            let name = of(i).to_ascii_lowercase();
            if self.at.get(&name) == Some(&(i as u32)) {
                self.at.remove(&name);
            }
        }
        self.read = self.read.min(to);
    }
}

/// One multiplication for each eight bytes.
#[derive(Default)]
pub struct Quick(u64);

impl Quick {
    fn mix(&mut self, x: u64) {
        self.0 = (self.0.rotate_left(5) ^ x).wrapping_mul(0x517C_C1B7_2722_0A95);
    }
}

impl Hasher for Quick {
    fn write(&mut self, bytes: &[u8]) {
        let mut c = bytes.chunks_exact(8);
        for x in &mut c {
            self.mix(x.iter().rev().fold(0, |n, &b| n << 8 | u64::from(b)));
        }
        self.mix(c.remainder().iter().fold(bytes.len() as u64, |n, &b| n << 8 | u64::from(b)));
    }

    fn write_u32(&mut self, x: u32) {
        self.mix(u64::from(x));
    }

    fn write_u64(&mut self, x: u64) {
        self.mix(x);
    }

    fn write_usize(&mut self, x: usize) {
        self.mix(x as u64);
    }

    fn finish(&self) -> u64 {
        // the table takes its place from the low bits and its tag from the high ones
        self.0 ^ self.0 >> 32
    }
}
