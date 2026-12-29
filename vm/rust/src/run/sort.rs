//! `Sort`: a pattern-defeating quicksort whose steps are those of the sort the first Haro was built with (`std.sort.pdq` of Zig 0.15.2, MIT
//! licence), so items that are equal by their key end in the same order. A sort that is quicker or keeps their order would answer another list.

struct Items<'a, T, F: Fn(&T, &T) -> bool> {
    items: &'a mut [T],
    less: F,
}

#[derive(PartialEq, Eq)]
enum Hint {
    Increasing,
    Decreasing,
    Unknown,
}

pub fn sort<T>(items: &mut [T], less: impl Fn(&T, &T) -> bool) {
    let end = items.len();
    Items { items, less }.sort(end);
}

impl<T, F: Fn(&T, &T) -> bool> Items<'_, T, F> {
    fn less(&self, a: usize, b: usize) -> bool {
        (self.less)(&self.items[a], &self.items[b])
    }

    fn swap(&mut self, a: usize, b: usize) {
        self.items.swap(a, b);
    }

    fn sort(&mut self, end: usize) {
        if end < 2 {
            return;
        }
        let mut waiting = vec![(0, end, (1 << end.ilog2()) + 1)];
        while let Some((mut a, mut b, mut limit)) = waiting.pop() {
            let (mut balanced, mut partitioned) = (true, true);
            loop {
                let len = b - a;
                if len <= 24 {
                    self.insertion(a, b);
                    break;
                }
                if limit == 0 {
                    self.heap(a, b);
                    break;
                }
                if !balanced {
                    self.break_patterns(a, b);
                    limit -= 1;
                }
                let (mut pivot, mut hint) = self.pivot(a, b);
                if hint == Hint::Decreasing {
                    self.items[a..b].reverse();
                    pivot = (b - 1) - (pivot - a);
                    hint = Hint::Increasing;
                }
                if balanced && partitioned && hint == Hint::Increasing && self.nearly_sorted(a, b) {
                    break;
                }
                if a > 0 && !self.less(a - 1, pivot) {
                    a = self.partition_equal(a, b, pivot);
                    continue;
                }
                let mid;
                (mid, partitioned) = self.partition(a, b, pivot);
                let (left, right) = (mid - a, b - mid);
                balanced = left.min(right) >= len / 8;
                if left < right {
                    waiting.push((a, mid, limit));
                    a = mid + 1;
                } else {
                    waiting.push((mid + 1, b, limit));
                    b = mid;
                }
            }
        }
    }

    fn insertion(&mut self, a: usize, b: usize) {
        for i in a + 1..b {
            let mut j = i;
            while j > a && self.less(j, j - 1) {
                self.swap(j, j - 1);
                j -= 1;
            }
        }
    }

    fn heap(&mut self, a: usize, b: usize) {
        for i in (a..a + (b - a) / 2).rev() {
            self.sift(a, i, b);
        }
        for i in (a..b).rev() {
            self.swap(a, i);
            self.sift(a, a, i);
        }
    }

    fn sift(&mut self, a: usize, mut at: usize, b: usize) {
        loop {
            let mut child = (at - a) * 2 + a + 1;
            if child >= b {
                return;
            }
            if child + 1 < b && self.less(child, child + 1) {
                child += 1;
            }
            if self.less(child, at) {
                return;
            }
            self.swap(child, at);
            at = child;
        }
    }

    /// what is less than the pivot, the pivot, the rest; where it stands, and whether nothing had to move
    fn partition(&mut self, a: usize, b: usize, pivot: usize) -> (usize, bool) {
        self.swap(a, pivot);
        let (mut i, mut j) = (a + 1, b - 1);
        let mut moved = false;
        loop {
            while i <= j && self.less(i, a) {
                i += 1;
            }
            while i <= j && !self.less(j, a) {
                j -= 1;
            }
            if i > j {
                self.swap(j, a);
                return (j, !moved);
            }
            self.swap(i, j);
            moved = true;
            i += 1;
            j -= 1;
        }
    }

    fn partition_equal(&mut self, a: usize, b: usize, pivot: usize) -> usize {
        self.swap(a, pivot);
        let (mut i, mut j) = (a + 1, b - 1);
        loop {
            while i <= j && !self.less(a, i) {
                i += 1;
            }
            while i <= j && self.less(a, j) {
                j -= 1;
            }
            if i > j {
                return i;
            }
            self.swap(i, j);
            i += 1;
            j -= 1;
        }
    }

    /// a few steps of an insertion sort; true when they were enough
    fn nearly_sorted(&mut self, a: usize, b: usize) -> bool {
        let mut i = a + 1;
        for _ in 0..5 {
            while i < b && !self.less(i, i - 1) {
                i += 1;
            }
            if i == b {
                return true;
            }
            if b - a < 50 {
                return false;
            }
            self.swap(i, i - 1);
            if i - a >= 2 {
                let mut j = i - 1;
                while j > a && self.less(j, j - 1) {
                    self.swap(j, j - 1);
                    j -= 1;
                }
            }
            if b - i >= 2 {
                let mut j = i + 1;
                while j < b && self.less(j, j - 1) {
                    self.swap(j, j - 1);
                    j += 1;
                }
            }
        }
        false
    }

    /// some items elsewhere, where a pattern made the parts uneven
    fn break_patterns(&mut self, a: usize, b: usize) {
        let len = b - a;
        if len < 8 {
            return;
        }
        let mut random = len as u64;
        let from = a + (len / 4) * 2 - 1;
        for i in from..=from + 2 {
            random ^= random << 13;
            random ^= random >> 7;
            random ^= random << 17;
            let other = random as usize & (len.next_power_of_two() - 1);
            self.swap(i, a + if other >= len { other - len } else { other });
        }
    }

    fn pivot(&mut self, a: usize, b: usize) -> (usize, Hint) {
        let quarter = (b - a) / 4;
        let (i, j, k) = (a + quarter, a + quarter * 2, a + quarter * 3);
        let mut swaps = 0;
        if b - a >= 8 {
            if b - a >= 50 {
                for m in [i, j, k] {
                    swaps += self.three(m - 1, m, m + 1);
                }
            }
            swaps += self.three(i, j, k);
        }
        let hint = match swaps {
            0 => Hint::Increasing,
            12 => Hint::Decreasing,
            _ => Hint::Unknown,
        };
        (j, hint)
    }

    fn three(&mut self, a: usize, b: usize, c: usize) -> u32 {
        [(b, a), (c, b), (b, a)].into_iter().map(|(x, y)| if self.less(x, y) { self.swap(x, y); 1 } else { 0 }).sum()
    }
}

#[cfg(test)]
mod tests {
    use super::sort;

    #[test]
    fn sorts_what_it_is_given() {
        let mut seed = 7_u64;
        for len in [0, 1, 2, 7, 24, 25, 49, 50, 51, 400, 5000] {
            for spread in [1, 3, 50, u64::MAX] {
                let mut v: Vec<u64> = (0..len)
                    .map(|_| {
                        seed = seed.wrapping_mul(6_364_136_223_846_793_005).wrapping_add(1_442_695_040_888_963_407);
                        (seed >> 20) % spread
                    })
                    .collect();
                for _ in 0..3 {
                    let mut want = v.clone();
                    want.sort_unstable();
                    sort(&mut v, |a, b| a < b);
                    assert_eq!(want, v);
                    v.reverse();
                }
            }
        }
    }
}
