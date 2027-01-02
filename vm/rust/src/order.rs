//! A list put in order by a key, those of one key as they stood.
//!
//! The standard library writes its sort again for every kind of list, four thousand bytes each time. A page receives Haro over a network (D128:
//! under 700,000 bytes, packed), and the lists put in order here are short: there, all of them share one.

pub trait InOrder<T> {
    fn in_order<K: Ord>(&mut self, key: impl FnMut(&T) -> K);
    /// the least first
    fn ordered(&mut self)
    where
        T: Ord;
}

impl<T> InOrder<T> for [T] {
    fn in_order<K: Ord>(&mut self, key: impl FnMut(&T) -> K) {
        if cfg!(target_arch = "wasm32") { small(self, key) } else { self.sort_by_key(key) }
    }

    fn ordered(&mut self)
    where
        T: Ord,
    {
        if cfg!(target_arch = "wasm32") { least_first(self) } else { self.sort_unstable() }
    }
}

/// the one that a page uses
pub fn small<T, K: Ord>(list: &mut [T], mut key: impl FnMut(&T) -> K) {
    let order = merged(list.len(), &mut |a, b| key(&list[a]) < key(&list[b]));
    placed(list, order);
}

fn least_first<T: Ord>(list: &mut [T]) {
    let order = merged(list.len(), &mut |a, b| list[a] < list[b]);
    placed(list, order);
}

fn placed<T>(list: &mut [T], mut order: Vec<usize>) {
    // each place takes the one that belongs in it, and the one it held goes on to the place it came from
    for first in 0..list.len() {
        let mut at = first;
        loop {
            let from = std::mem::replace(&mut order[at], at);
            if from == first {
                break;
            }
            list.swap(at, from);
            at = from;
        }
    }
}

/// which of the list stands at each place, once it is in order: runs of one, two, four and so on are put together
#[inline(never)]
fn merged(len: usize, before: &mut dyn FnMut(usize, usize) -> bool) -> Vec<usize> {
    let (mut old, mut run) = ((0..len).collect::<Vec<usize>>(), 1);
    while run < len {
        let mut new = Vec::with_capacity(len);
        for pair in old.chunks(run * 2) {
            let (mut left, mut right) = pair.split_at(run.min(pair.len()));
            while let (Some((a, l)), Some((b, r))) = (left.split_first(), right.split_first()) {
                // the one on the right goes first only when it is the lesser: of two alike, the one that stood first stays first
                if before(*b, *a) {
                    new.push(*b);
                    right = r;
                } else {
                    new.push(*a);
                    left = l;
                }
            }
            new.extend_from_slice(left);
            new.extend_from_slice(right);
        }
        (old, run) = (new, run * 2);
    }
    old
}

#[cfg(test)]
mod tests {
    use super::{least_first, small};

    #[test]
    fn the_pages_sort_answers_as_the_standard_one() {
        let mut seed = 7_u64;
        for len in [0, 1, 2, 3, 7, 24, 64, 65, 400] {
            for spread in [1, 3, 50, 1 << 40] {
                let list: Vec<(u64, usize)> = (0..len)
                    .map(|at| {
                        seed = seed.wrapping_mul(6_364_136_223_846_793_005).wrapping_add(1_442_695_040_888_963_407);
                        ((seed >> 20) % spread, at)
                    })
                    .collect();
                let (mut by_key, mut want) = (list.clone(), list.clone());
                small(&mut by_key, |i| i.0);
                want.sort_by_key(|i| i.0);
                assert_eq!(by_key, want);
                let (mut whole, mut want) = (list.iter().rev().copied().collect::<Vec<_>>(), list);
                least_first(&mut whole);
                want.sort_unstable();
                assert_eq!(whole, want);
            }
        }
    }
}
