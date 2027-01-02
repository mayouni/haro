//! The table of instructions: each name's place is its number, the one the compiler writes and the machine reads (vm/src/main.zig,
//! `Op`, where each instruction's meaning is written; spike/rust/u0/table.py compares the two tables).

/// One instruction: what it does, three registers or small numbers, and a number of 32 bits.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(C)]
pub struct Instr {
    pub op: Op,
    pub a: u8,
    pub b: u8,
    pub c: u8,
    pub d: i32,
}

const _: () = assert!(size_of::<Instr>() == 8);

macro_rules! ops {
    ($($name:ident)*) => {
        #[allow(non_camel_case_types)]
        #[derive(Clone, Copy, Debug, PartialEq, Eq)]
        #[repr(u8)]
        pub enum Op {
            $($name),*
        }

        impl Op {
            pub const ALL: &'static [Op] = &[$(Op::$name),*];

            /// the name `haro dis` prints
            pub fn name(self) -> &'static str {
                const NAMES: &[&str] = &[$(stringify!($name)),*];
                let n = NAMES[self as usize];
                n.strip_prefix("r#").unwrap_or(n)
            }
        }
    };
}

ops! {
    halt loadi r#move add sub mul r#mod div idiv addi muli modi idivi jmp jlt jle jgt jge jeq jne jeqi jnei jgti forprep forloop
    forloops vnew vpush vget vset vlen sgetb sgets slen call ret dget dlen vgetw bcall jfalsy jtruthy truth lnot say range hget
    hset vdel sfind loadk newobj gattr sattr callm ncall ptry pend calli gget gset ggeta trap istag gattrw ggetw clsname substr2d
    raise opcall cmpv isglob band bor bxor shl shr gattrn sattrn copyv vins iget vsetq r24 gorc callmq callmf nchk sig labels
    choice chkl nilr dvget dvset dvclr jmpl lnhi add_u sub_u mul_u addi_u muli_u modi_u idivi_u newn callp lchk ldnone jnone ofck asks held
    clause
}

impl Op {
    /// The instruction of this name, as `haro dis` prints it
    pub fn named(name: &str) -> Option<Op> {
        Op::ALL.iter().copied().find(|o| o.name() == name)
    }

    /// whether an instruction's number is a place in the code
    pub fn jumps(self) -> bool {
        use Op::*;
        matches!(
            self,
            jmp | jlt | jle | jgt | jge | jeq | jne | jeqi | jnei | jgti | jfalsy | jtruthy | jnone | forloop | forloops | ptry | jmpl | lnhi
        )
    }
}
