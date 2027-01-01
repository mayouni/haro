//! The built-ins a program asks about itself: its functions, its classes and what an object has, and references.
use super::object::extra_at;
use super::program::{Method, UNCHECKED};
use super::words::{low, vector};
use super::{At, Got, Machine, NO_MASK};
use crate::builtin::{Builtin as B, NAMES};
use crate::plant::planted;
use crate::compile::admit::internal;
use crate::value::{Obj, P, Value, keep, release};
use std::collections::HashSet;

const R12: &str = "Error (R12) : Error in property name, property not found";
const OBJECT: &str = "OBJECTPOINTER";

/// a method given to a class while the program ran
pub(super) struct Added {
    pub class: u16,
    pub name: Vec<u8>,
    /// one more than its place among the methods
    pub method: u32,
}

/// a function's name as a program is told it; None for one the compiler made
fn told(name: &[u8]) -> Option<Vec<u8>> {
    ((1..=256).contains(&name.len()) && !internal(name)).then(|| name.to_ascii_lowercase())
}

fn yes(t: bool) -> Value {
    Value::Int(i64::from(t))
}

fn once(names: impl Iterator<Item = Vec<u8>>) -> Value {
    let mut seen = HashSet::new();
    vector(names.filter(|n| seen.insert(n.clone())).map(Value::text).collect())
}

impl Machine {
    #[inline(never)]
    pub(super) fn reflect(&mut self, at: At, b: B, [x, y, z]: [Value; 3]) -> Got<Value> {
        Ok(match b {
            B::catchlast => {
                if matches!(self.last_caught, Value::Nil(_)) { Value::text("NULL") } else { self.last_caught }
            }
            B::packages => vector(vec![]),
            B::classes => vector(self.classes.iter().map(|c| c.lower).collect()),
            B::functions => once(self.functions.iter().filter(|f| f.owner.is_none()).filter_map(|f| told(&f.name))),
            B::cfunctions => {
                let own = NAMES.iter().map(|n| Value::text(*n));
                vector(own.chain(super::host::names().into_iter().map(Value::text)).collect())
            }
            B::globals => {
                let given = self.global_names.iter().zip(&self.given).filter(|(n, g)| **g && (1..=256).contains(&n.len()));
                vector(given.map(|(n, _)| Value::text(n.to_ascii_lowercase())).collect())
            }
            B::prevfilename => {
                let pc = if at.depth > 0 { self.frames[at.depth as usize - 1].back.saturating_sub(1) } else { at.pc };
                let name = self.file_name(self.file(pc));
                let from = name.iter().rposition(|c| *c == b'/' || cfg!(windows) && *c == b'\\').map_or(0, |p| p + 1);
                Value::text(&name[from..])
            }
            B::ringvm_classeslist => self.every_class(),
            B::isfunction => match x {
                Value::Vec(l) if l.closure => yes(true),
                Value::Str(t) => {
                    let f = self.function_seen(&t.bytes, at.pc);
                    yes(f.is_some_and(|f| !internal(&self.functions[f as usize].name)))
                }
                _ => return self.bad(),
            },
            B::refcount => Value::Int(match x {
                Value::Vec(_) | Value::Obj(_) => i64::from(self.holders(x, at)).max(1),
                _ => 1,
            }),
            B::refv | B::reference => {
                match x {
                    Value::Vec(mut l) if !l.closure => l.shared = l.shared.max(1),
                    Value::Obj(mut o) => o.shared = o.shared.max(1),
                    _ => return self.bad(),
                }
                x
            }
            B::pointer2object | B::ptr2obj => {
                let address = if let Value::Ptr(p) = x { Some(self.pointer(p)).filter(|_| self.pointer_kind(p) == OBJECT) } else { None };
                // the pointer has kept the object since it was made
                let Some(mut o) = address.and_then(P::<Obj>::at) else { return self.bad() };
                o.shared = o.shared.max(1);
                Value::Obj(o)
            }
            B::pointercompare | B::ptrcmp => {
                let (Value::Ptr(p), Value::Ptr(q)) = (x, y) else { return self.bad() };
                yes(self.pointer(p) == self.pointer(q))
            }
            _ => return self.of_object(at, b, x, y, z),
        })
    }

    /// what is asked of an object
    fn of_object(&mut self, at: At, b: B, x: Value, y: Value, z: Value) -> Got<Value> {
        let Value::Obj(mut o) = x else { return self.bad() };
        self.grown(o);
        let name = y.bytes();
        Ok(match b {
            B::object2pointer | B::obj2ptr => {
                keep(x);
                self.new_pointer(o.address(), OBJECT)
            }
            B::attributes => {
                let of = &self.classes[usize::from(o.class)].attributes;
                let own = (0..o.slots.len()).filter_map(|s| of.iter().find(|a| a.1 as usize == s)).map(|a| low(&self.names[a.0 as usize]));
                let mut all: Vec<Value> = own.map(Value::text).collect();
                all.extend(o.extra.iter().flat_map(|e| e.items.iter().step_by(2)));
                vector(all)
            }
            B::methods => {
                let mut all = vec![];
                let mut class = Some(o.class);
                for _ in 0..64 {
                    let Some(c) = class else { break };
                    all.extend(self.functions.iter().filter(|f| f.owner == Some(c)).filter_map(|f| told(&f.name)));
                    all.extend(self.added.iter().filter(|a| a.class == c).map(|a| a.name.clone()));
                    class = self.classes[usize::from(c)].parent;
                }
                once(all.into_iter())
            }
            B::addattribute => {
                match y {
                    Value::Str(t) => self.ensure_extra(o, &t.bytes),
                    Value::Vec(l) => {
                        for v in &l.items {
                            let Some(t) = v.bytes() else { return self.bad() };
                            self.ensure_extra(o, t);
                        }
                    }
                    _ => return self.bad(),
                }
                Value::text("")
            }
            B::addmethod => {
                let Some(name) = name else { return self.bad() };
                let found = match z {
                    Value::Str(t) => self.function_seen(&t.bytes, at.pc).map(|f| (f, true)),
                    Value::Vec(l) => match l.items.first() {
                        Some(Value::Int(n)) => {
                            let f = u32::try_from(n - super::call::BIAS).ok().filter(|f| (*f as usize) < self.functions.len());
                            f.map(|f| (f, false))
                        }
                        _ => None,
                    },
                    _ => return self.bad(),
                };
                if let Some((f, shift)) = found {
                    let f = &self.functions[f as usize];
                    self.methods.push(Method { entry: f.entry, frame: f.frame, mask: NO_MASK, params: UNCHECKED, shift });
                    let method = self.methods.len() as u32;
                    if let Some(n) = self.name_place(name) {
                        let at = u32::from(o.class) * self.width + n;
                        self.dispatch[at as usize] = method;
                    }
                    self.added.push(Added { class: o.class, name: name[..name.len().min(256)].to_ascii_lowercase(), method });
                }
                Value::text("")
            }
            _ => {
                let Some(name) = name else { return self.bad() };
                let place = self.name_place(name);
                if b == B::ismethod {
                    let own = place.is_some_and(|n| self.dispatch[(u32::from(o.class) * self.width + n) as usize] != 0);
                    return Ok(yes(own || self.added.iter().any(|a| a.class == o.class && a.name.eq_ignore_ascii_case(name))));
                }
                let slot = place.and_then(|n| self.slot(o.class, n));
                let extra = if slot.is_none() { extra_at(o, name) } else { None };
                if b == B::isattribute {
                    return Ok(yes(slot.is_some() || extra.is_some()));
                }
                let named = place;
                let mut held = o.extra;
                let place = match (slot, extra, &mut held) {
                    (Some(s), ..) => o.slots.get_mut(s as usize),
                    (None, Some(x), Some(l)) => l.items.get_mut(x),
                    _ => None,
                };
                let Some(place) = place else { return self.fail(R12) };
                if b == B::getattribute {
                    return Ok(if matches!(place, Value::Nil(_)) { Value::text("") } else { *place });
                }
                if let Some(n) = named.filter(|_| self.strict_at(at.pc) && !planted("setattribute")) {
                    self.attribute_asked(x, z, n)?;
                }
                keep(z);
                release(std::mem::replace(place, z));
                Value::text("")
            }
        })
    }

    /// `ringvm_classeslist`: each class, its number, its parent and its methods, each with where it begins and its file
    fn every_class(&self) -> Value {
        let rows = self.classes.iter().enumerate().map(|(k, c)| {
            let methods = self.functions.iter().filter(|f| f.owner == Some(k as u16)).filter_map(|f| {
                let file = self.file_name(self.file(f.entry));
                Some(vector(vec![Value::text(told(&f.name)?), Value::Int(i64::from(f.entry)), Value::text(file), Value::Int(0)]))
            });
            let parent = c.parent.map_or_else(|| Value::text(""), |p| self.classes[usize::from(p)].lower);
            let package = Value::text(if cfg!(windows) { "0000000000000000" } else { "(nil)" });
            vector(vec![c.lower, Value::Int(k as i64 + 1), parent, vector(methods.collect()), Value::Int(0), package])
        });
        vector(rows.collect())
    }
}
