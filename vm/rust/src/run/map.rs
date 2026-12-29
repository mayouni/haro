//! Lists read by key: a list of `[key, value]` pairs, whose texts are compared whatever their case, and a map of `.haro` code, whose keys
//! are a text in its exact case or an integer. A long one has an index, which holds where each key first stands.
use super::words::{type_article, vector};
use super::{Got, Machine};
use crate::plant::planted;
use crate::value::{Index, List, NONE, P, Text, Value, keep, release};
use crate::words;
use std::cell::Cell;

/// fewer items than this are looked through one by one
const SHORT: usize = 8;

thread_local! {
    /// How many times the first item of a list that stands in an index was written over in place. A pair does not know the lists that hold it,
    /// so an index made before the change is made again.
    static REKEYED: Cell<u32> = const { Cell::new(0) };
}

/// The item at `n` is another one from now on, and so may be those after it: the list's index goes. A first item is a key when the list is a pair,
/// and then the indexes it may stand in are made again too.
#[cold]
#[inline(never)]
pub(super) fn moved(l: &mut List, n: usize) {
    l.index = None;
    if n == 0 && l.keyed && !planted("rekeyed") {
        REKEYED.set(REKEYED.get().wrapping_add(1));
    }
}

fn mix(bytes: impl Iterator<Item = u8>) -> u64 {
    let h = bytes.fold(0xcbf2_9ce4_8422_2325_u64, |h, b| (h ^ u64::from(b)).wrapping_mul(0x0100_0000_01b3));
    h ^ h >> 29
}

/// a key's place in the index of a map, or of a list of pairs
fn hash(k: Value, map: bool) -> u64 {
    match k {
        Value::Str(t) if map => mix(t.bytes.iter().copied()),
        Value::Str(t) => mix(t.bytes.iter().map(u8::to_ascii_lowercase)),
        Value::Int(i) => mix(i.to_le_bytes().into_iter()),
        _ => 0,
    }
}

fn same_key(a: Value, b: Value, map: bool) -> bool {
    match (a, b) {
        (Value::Int(a), Value::Int(b)) => map && a == b,
        (Value::Str(a), Value::Str(b)) if map => a.bytes == b.bytes,
        (Value::Str(a), Value::Str(b)) => a.bytes.eq_ignore_ascii_case(&b.bytes),
        _ => false,
    }
}

/// the key of an item, when the item is a pair
fn key_of(item: Value, map: bool) -> Option<Value> {
    let Value::Vec(p) = item else { return None };
    let k = *p.items.first()?;
    (map || p.items.len() > 1 && matches!(k, Value::Str(_))).then_some(k)
}

impl Index {
    fn of(items: &[Value], map: bool) -> Index {
        let mut ix = Index { slots: vec![0; (items.len() * 4).next_power_of_two().max(16)], count: 0, rekeyed: REKEYED.get(), holes: false };
        items.iter().enumerate().for_each(|(i, v)| ix.add(*v, i, map));
        ix
    }

    fn add(&mut self, item: Value, at: usize, map: bool) {
        self.count += 1;
        if let Value::Vec(mut p) = item {
            p.keyed = true;
            self.holes |= p.items.len() < 2;
        }
        let Some(k) = key_of(item, map) else { return };
        let mask = self.slots.len() - 1;
        let mut s = hash(k, map) as usize & mask;
        while self.slots[s] != 0 {
            s = (s + 1) & mask;
        }
        self.slots[s] = at as u32 + 1;
    }
}

/// The items at the end of a list that its index does not hold yet, put into it; or an index made again
fn index(l: &mut List) {
    let map = l.map;
    let old = l.index.take().filter(|ix| {
        ix.rekeyed == REKEYED.get() && ix.count as usize <= l.items.len() && l.items.len() * 2 <= ix.slots.len() || planted("index")
    });
    let mut ix = old.unwrap_or_else(|| Box::new(Index::of(&l.items, map)));
    if !planted("index") {
        for at in ix.count as usize..l.items.len() {
            ix.add(l.items[at], at, map);
        }
    }
    l.index = Some(ix);
}

/// where the pair of a key stands: the first one, when a list of pairs holds several
fn find(mut l: P<List>, k: Value) -> Option<usize> {
    let map = l.map;
    let holds = |v: Value| key_of(v, map).is_some_and(|x| same_key(x, k, map));
    if l.items.len() < SHORT {
        return l.items.iter().position(|v| holds(*v));
    }
    index(&mut l);
    let ix = l.index.as_deref()?;
    let mask = ix.slots.len() - 1;
    let mut s = hash(k, map) as usize & mask;
    while ix.slots[s] != 0 {
        let at = ix.slots[s] as usize - 1;
        if l.items.get(at).is_some_and(|v| holds(*v)) {
            return Some(at);
        }
        s = (s + 1) & mask;
    }
    if ix.holes && !planted("holes") { l.items.iter().position(|v| holds(*v)) } else { None }
}

fn pair_value(l: P<List>, at: usize) -> Option<Value> {
    if let Value::Vec(p) = l.items[at] { p.items.get(1).copied() } else { None }
}

/// the pair at `at` holds another value from now on
fn put_value(l: P<List>, at: usize, v: Value) {
    if let Value::Vec(mut p) = l.items[at]
        && let Some(slot) = p.items.get_mut(1)
    {
        keep(v);
        release(std::mem::replace(slot, v));
    }
}

/// `list["key"]` of a list of pairs: the first pair whose key is this text, whatever its case
pub(super) fn pair_read(l: P<List>, k: Value) -> Option<Value> {
    pair_value(l, find_pair(l, k)?)
}

/// The same place in a map that `.ring` code reads: it is a list of pairs there, looked through one by one
fn find_pair(l: P<List>, k: Value) -> Option<usize> {
    if l.map {
        return l.items.iter().position(|v| key_of(*v, false).is_some_and(|x| same_key(x, k, false)));
    }
    find(l, k)
}

pub(super) fn pair_write(mut l: P<List>, k: Value, v: Value) {
    match find_pair(l, k) {
        Some(at) => put_value(l, at, v),
        None => l.push(vector(vec![k, v])),
    }
}

impl Machine {
    /// `map[key]`: its value, or none
    pub(super) fn map_read(&mut self, l: P<List>, k: Value) -> Got<Value> {
        self.key_fault(k)?;
        Ok(find(l, k).and_then(|at| pair_value(l, at)).unwrap_or(NONE))
    }

    pub(super) fn map_write(&mut self, mut l: P<List>, k: Value, v: Value) -> Got<()> {
        self.key_fault(k)?;
        match find(l, k) {
            Some(at) => put_value(l, at, v),
            None => l.push(vector(vec![k, v])),
        }
        Ok(())
    }

    pub(super) fn map_del(&mut self, mut l: P<List>, k: Value) -> Got<()> {
        self.key_fault(k)?;
        if let Some(at) = find(l, k) {
            l.index = None;
            release(l.items.remove(at));
        }
        Ok(())
    }

    pub(super) fn map_has(&mut self, l: P<List>, k: Value) -> Got<bool> {
        self.key_fault(k)?;
        Ok(find(l, k).is_some())
    }

    /// a map made of a list of pairs
    pub(super) fn map_of(&mut self, from: P<List>) -> Got<Value> {
        let mut m = List::room(from.items.len());
        m.map = true;
        for (i, item) in from.items.iter().enumerate() {
            let pair = if let Value::Vec(p) = item { <[Value; 2]>::try_from(&p.items[..]).ok() } else { None };
            let Some([k, v]) = pair else {
                return self.fail(words!["Error (TYPE_LETTER) : a map is made of [key, value] pairs, and item ", i + 1, " is ", type_article(*item)]);
            };
            self.key_fault(k)?;
            if find(m, k).is_some() && !planted("duplicate") {
                return self.twice(k);
            }
            m.push(vector(vec![k, v]));
        }
        Ok(Value::Vec(m))
    }
}

/// a text in lowercase, for a name that is compared without its case
pub(super) fn is_named(v: Value, name: &[u8]) -> bool {
    matches!(v, Value::Str(t) if <P<Text> as std::ops::Deref>::deref(&t).bytes.eq_ignore_ascii_case(name))
}
