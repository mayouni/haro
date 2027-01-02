//! Words put together: `words!["`", name, "` at line ", 4]` is their bytes, one after the other. A name is bytes, whatever its file holds.

pub trait Say {
    fn say(&self, out: &mut Vec<u8>);
}

/// Every part of every sentence ends here. A page receives Haro over a network, so there this is one function that hundreds of places call, and
/// not a copy of it in each (D128: under 700,000 bytes, packed).
#[cfg_attr(target_arch = "wasm32", inline(never))]
fn put(part: &[u8], out: &mut Vec<u8>) {
    out.extend_from_slice(part);
}

impl<T: Say + ?Sized> Say for &T {
    fn say(&self, out: &mut Vec<u8>) {
        (**self).say(out);
    }
}

impl Say for str {
    fn say(&self, out: &mut Vec<u8>) {
        put(self.as_bytes(), out);
    }
}

impl Say for String {
    fn say(&self, out: &mut Vec<u8>) {
        self.as_str().say(out);
    }
}

impl<T: Say + ToOwned + ?Sized> Say for std::borrow::Cow<'_, T> {
    fn say(&self, out: &mut Vec<u8>) {
        (**self).say(out);
    }
}

impl Say for [u8] {
    fn say(&self, out: &mut Vec<u8>) {
        put(self, out);
    }
}

impl<const N: usize> Say for [u8; N] {
    fn say(&self, out: &mut Vec<u8>) {
        put(self, out);
    }
}

impl Say for Vec<u8> {
    fn say(&self, out: &mut Vec<u8>) {
        put(self, out);
    }
}

macro_rules! by_display {
    ($($t:ty)*) => {
        $(impl Say for $t {
            fn say(&self, out: &mut Vec<u8>) {
                put(self.to_string().as_bytes(), out);
            }
        })*
    };
}

by_display!(char i32 i64 u8 u32 usize);

#[macro_export]
macro_rules! words {
    ($($x:expr),* $(,)?) => {{
        let mut out: Vec<u8> = Vec::new();
        $($crate::say::Say::say(&$x, &mut out);)*
        out
    }};
}
