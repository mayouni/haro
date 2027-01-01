//! The built-ins: each one's number, which the compiler writes and the machine reads (vm/src/main.zig, `Builtin`); the names a program may
//! call them by, with how many arguments; and how a `.haro` file spells each.
use crate::hash::Map;
use std::sync::LazyLock;

macro_rules! builtins {
    ($($name:ident)*) => {
        /// A built-in, named as vm/src names it.
        #[allow(non_camel_case_types)]
        #[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
        #[repr(u16)]
        pub enum Builtin {
            $($name),*
        }

        impl Builtin {
            pub const ALL: &'static [Builtin] = &[$(Builtin::$name),*];

            fn word(self) -> &'static str {
                match self {
                    $(Builtin::$name => stringify!($name)),*
                }
            }
        }
    };
}

builtins! {
    char lower upper trim left right copystr fabs max min number sysargv stdinv stdoutv stderrv islist isstring isnumber float1 decimal1
    decimal2 integer1 divide3 near3 isempty1 text1 text2 round1 round2 integerpart1 decimalpart1 decimals1h digits1 abs1 sign1 clamp3 fromhex1
    mapof1 keys1 values1 haskey2 makedir1 cmdguard1 isnull string typeof_ decimals find2 find3 sort1 sort2 reverse isobject ispointer isalpha
    islower isupper isalnum isdigit hex dec filename syssleep removefile attributes ascii ceil floor sqrt strcmp substr2 substr3 substr4 fexists
    readf writef loadlib clock clockspersecond sin cos tan asin acos atan atan2 sinh cosh tanh log log10 exp pow direxists currentdir exefolder
    random random0 srandom nothing str2list version bye iswindows iswindows64 islinux ismacosx isfreebsd isunix isandroid ismsdos tui_init
    tui_key tui_size tui_done web_serve web_wait web_done web_bye giveline dir date time timelist adddays diffdays sysget sysset sysunset
    tempname chdir exefilename getpathtype windowsnl system rename fopen fclose fflush fwrite fread fgetc fputc fputs fgets fseek ftell rewind
    feof ferror clearerr ungetc tempfile freopen perror fgetpos fsetpos isspace isgraph ispunct iscntrl isprint isxdigit hex2str list2str1
    list2str2 list2str3 assert int2bytes bytes2int float2bytes bytes2float double2bytes bytes2double unsigned2 unsigned3 list1 list2d ismethod
    isfunction methods getattribute setattribute isattribute functions classes ringvm_classeslist cfunctions globals prevfilename packages
    addattribute addmethod refv refcount catchlast eval find4 newlist1 newlist2d reference object2pointer pointer2object obj2ptr ptr2obj
    pointercompare ptrcmp admitfile admitcode replacefile replacecode releasefile releasecode admitapp replaceapp admitstart2 admitstart3
    admitstart4 admitstate0 admitstate1 admitfinish unjudged1 standsin1
}

impl Builtin {
    /// The name of the built-in in the report of an error that ends the program; None for one that the report leaves out
    pub fn reported(self) -> Option<&'static str> {
        use Builtin as B;
        Some(match self {
            B::sysargv | B::stdinv | B::stdoutv | B::stderrv | B::catchlast | B::bye | B::giveline | B::eval => return None,
            B::float1 | B::decimal1 | B::decimal2 | B::integer1 | B::divide3 | B::near3 | B::isempty1 | B::text1 | B::text2 => return None,
            B::round1 | B::round2 | B::integerpart1 | B::decimalpart1 | B::decimals1h | B::digits1 | B::abs1 | B::sign1 => return None,
            B::clamp3 | B::fromhex1 | B::mapof1 | B::keys1 | B::values1 | B::haskey2 | B::makedir1 | B::cmdguard1 | B::unjudged1 | B::standsin1 => return None,
            B::copystr => "copy",
            B::typeof_ => "type",
            B::find2 | B::find3 | B::find4 => "find",
            B::sort1 | B::sort2 => "sort",
            B::removefile => "remove",
            B::substr2 | B::substr3 | B::substr4 => "substr",
            B::readf => "read",
            B::writef => "write",
            B::random0 => "random",
            B::list2str1 | B::list2str2 | B::list2str3 => "list2str",
            B::unsigned2 | B::unsigned3 => "unsigned",
            B::list1 | B::list2d => "list",
            B::newlist1 | B::newlist2d => "newlist",
            B::refv => "ref",
            B::admitstart2 | B::admitstart3 | B::admitstart4 => "admitstart",
            B::admitstate0 | B::admitstate1 => "admitstate",
            b => b.word(),
        })
    }
}

use Builtin as B;

/// What a program may call: the name in lowercase, the built-in, how many arguments it takes. A name with several has one row for each count.
pub const CALLED: &[(&str, Builtin, u32)] = &[
    ("char", B::char, 1), ("lower", B::lower, 1), ("upper", B::upper, 1), ("trim", B::trim, 1), ("left", B::left, 2), ("right", B::right, 2),
    ("copy", B::copystr, 2), ("fabs", B::fabs, 1), ("max", B::max, 2), ("min", B::min, 2), ("number", B::number, 1), ("islist", B::islist, 1),
    ("isstring", B::isstring, 1), ("isnumber", B::isnumber, 1), ("isnull", B::isnull, 1), ("string", B::string, 1), ("type", B::typeof_, 1),
    ("decimals", B::decimals1h, 1), ("decimals", B::decimals, 1), ("find", B::find2, 2), ("find", B::find3, 3), ("find", B::find4, 4),
    ("sort", B::sort1, 1), ("sort", B::sort2, 2), ("reverse", B::reverse, 1), ("isobject", B::isobject, 1), ("ispointer", B::ispointer, 1),
    ("isalpha", B::isalpha, 1), ("islower", B::islower, 1), ("isupper", B::isupper, 1), ("isalnum", B::isalnum, 1), ("isdigit", B::isdigit, 1),
    ("hex", B::hex, 1), ("dec", B::dec, 1), ("filename", B::filename, 0), ("syssleep", B::syssleep, 1), ("remove", B::removefile, 1),
    ("attributes", B::attributes, 1), ("ascii", B::ascii, 1), ("ceil", B::ceil, 1), ("floor", B::floor, 1), ("sqrt", B::sqrt, 1),
    ("strcmp", B::strcmp, 2), ("fexists", B::fexists, 1), ("float", B::float1, 1), ("decimal", B::decimal1, 1), ("decimal", B::decimal2, 2),
    ("integer", B::integer1, 1), ("divide", B::divide3, 3), ("near", B::near3, 3), ("isempty", B::isempty1, 1), ("text", B::text2, 2),
    ("text", B::text1, 1), ("round", B::round1, 1), ("round", B::round2, 2), ("integerpart", B::integerpart1, 1),
    ("decimalpart", B::decimalpart1, 1), ("digits", B::digits1, 1), ("abs", B::abs1, 1), ("sign", B::sign1, 1), ("clamp", B::clamp3, 3),
    ("fromhex", B::fromhex1, 1), ("keys", B::keys1, 1), ("values", B::values1, 1), ("haskey", B::haskey2, 2), ("makedir", B::makedir1, 1),
    ("read", B::readf, 1), ("write", B::writef, 2), ("LoadLib", B::loadlib, 1), ("clock", B::clock, 0),
    ("clockspersecond", B::clockspersecond, 0), ("sin", B::sin, 1), ("cos", B::cos, 1), ("tan", B::tan, 1), ("asin", B::asin, 1),
    ("acos", B::acos, 1), ("atan", B::atan, 1), ("atan2", B::atan2, 2), ("sinh", B::sinh, 1), ("cosh", B::cosh, 1), ("tanh", B::tanh, 1),
    ("log", B::log, 1), ("log10", B::log10, 1), ("exp", B::exp, 1), ("pow", B::pow, 2), ("direxists", B::direxists, 1),
    ("currentdir", B::currentdir, 0), ("exefolder", B::exefolder, 0), ("random", B::random, 1), ("random", B::random0, 0),
    ("srandom", B::srandom, 1), ("nothing", B::nothing, 0), ("str2list", B::str2list, 1), ("version", B::version, 0),
    ("iswindows", B::iswindows, 0), ("iswindows64", B::iswindows64, 0), ("islinux", B::islinux, 0), ("ismacosx", B::ismacosx, 0),
    ("isfreebsd", B::isfreebsd, 0), ("isunix", B::isunix, 0), ("isandroid", B::isandroid, 0), ("ismsdos", B::ismsdos, 0), ("dir", B::dir, 1),
    ("date", B::date, 0), ("time", B::time, 0), ("timelist", B::timelist, 0), ("adddays", B::adddays, 2), ("diffdays", B::diffdays, 2),
    ("sysget", B::sysget, 1), ("sysset", B::sysset, 2), ("sysunset", B::sysunset, 1), ("tempname", B::tempname, 0), ("chdir", B::chdir, 1),
    ("exefilename", B::exefilename, 0), ("getpathtype", B::getpathtype, 1), ("windowsnl", B::windowsnl, 0), ("system", B::system, 1),
    ("rename", B::rename, 2), ("fopen", B::fopen, 2), ("fclose", B::fclose, 1), ("fflush", B::fflush, 1), ("fwrite", B::fwrite, 2),
    ("fread", B::fread, 2), ("fgetc", B::fgetc, 1), ("fputc", B::fputc, 2), ("fputs", B::fputs, 2), ("fgets", B::fgets, 2),
    ("fseek", B::fseek, 3), ("ftell", B::ftell, 1), ("rewind", B::rewind, 1), ("feof", B::feof, 1), ("ferror", B::ferror, 1),
    ("clearerr", B::clearerr, 1), ("ungetc", B::ungetc, 2), ("tempfile", B::tempfile, 0), ("freopen", B::freopen, 3), ("perror", B::perror, 1),
    ("fgetpos", B::fgetpos, 1), ("fsetpos", B::fsetpos, 2), ("isspace", B::isspace, 1), ("isgraph", B::isgraph, 1), ("ispunct", B::ispunct, 1),
    ("iscntrl", B::iscntrl, 1), ("isprint", B::isprint, 1), ("isxdigit", B::isxdigit, 1), ("hex2str", B::hex2str, 1),
    ("list2str", B::list2str1, 1), ("list2str", B::list2str2, 2), ("list2str", B::list2str3, 3), ("assert", B::assert, 1),
    ("int2bytes", B::int2bytes, 1), ("bytes2int", B::bytes2int, 1), ("float2bytes", B::float2bytes, 1), ("bytes2float", B::bytes2float, 1),
    ("double2bytes", B::double2bytes, 1), ("bytes2double", B::bytes2double, 1), ("unsigned", B::unsigned2, 2), ("unsigned", B::unsigned3, 3),
    ("list", B::list1, 1), ("list", B::list2d, 2), ("newlist", B::newlist1, 1), ("newlist", B::newlist2d, 2), ("ismethod", B::ismethod, 2),
    ("isfunction", B::isfunction, 1), ("methods", B::methods, 1), ("getattribute", B::getattribute, 2), ("setattribute", B::setattribute, 3),
    ("isattribute", B::isattribute, 2), ("functions", B::functions, 0), ("classes", B::classes, 0),
    ("ringvm_classeslist", B::ringvm_classeslist, 0), ("ringvm_cfunctionslist", B::cfunctions, 0), ("cfunctions", B::cfunctions, 0),
    ("globals", B::globals, 0), ("prevfilename", B::prevfilename, 0), ("packages", B::packages, 0), ("addattribute", B::addattribute, 2),
    ("addmethod", B::addmethod, 3), ("ref", B::refv, 1), ("reference", B::reference, 1), ("object2pointer", B::object2pointer, 1),
    ("pointer2object", B::pointer2object, 1), ("obj2ptr", B::obj2ptr, 1), ("ptr2obj", B::ptr2obj, 1), ("pointercompare", B::pointercompare, 2),
    ("ptrcmp", B::ptrcmp, 2), ("refcount", B::refcount, 1), ("tui_init", B::tui_init, 0), ("tui_key", B::tui_key, 0),
    ("tui_size", B::tui_size, 0), ("tui_done", B::tui_done, 0), ("web_serve", B::web_serve, 1), ("web_wait", B::web_wait, 1),
    ("web_done", B::web_done, 0), ("web_bye", B::web_bye, 1), ("eval", B::eval, 1), ("admitfile", B::admitfile, 1),
    ("admitcode", B::admitcode, 2), ("replacefile", B::replacefile, 1), ("replacecode", B::replacecode, 2), ("releasefile", B::releasefile, 1),
    ("releasecode", B::releasecode, 1), ("admitapp", B::admitapp, 3), ("replaceapp", B::replaceapp, 2), ("admitstart", B::admitstart2, 2),
    ("admitstart", B::admitstart3, 3), ("admitstart", B::admitstart4, 4), ("admitstate", B::admitstate0, 0), ("admitstate", B::admitstate1, 1),
    ("admitfinish", B::admitfinish, 0),
];

/// What a `.ring` file may call beside them: the natives (vm/src/builtins.zig, `names`).
pub const NAMES: &[&str] = &[
    "acos", "add", "addattribute", "adddays", "addmethod", "ascii", "asin", "assert", "atan", "atan2", "attributes", "binarysearch",
    "bytes2double", "bytes2float", "bytes2int", "callgarbagecollector", "callgc", "ceil", "cfunctions", "char", "chdir", "checkoverflow",
    "classes", "classname", "clearerr", "clock", "clockspersecond", "closelib", "copy", "cos", "cosh", "currentdir", "date", "dec", "decimals",
    "del", "diffdays", "dir", "direxists", "double2bytes", "eval", "exefilename", "exefolder", "exp", "fabs", "fclose", "feof", "ferror",
    "fexists", "fflush", "fgetc", "fgetpos", "fgets", "filename", "find", "float2bytes", "floor", "fopen", "fputc", "fputs", "fread", "freopen",
    "fseek", "fsetpos", "ftell", "functions", "fwrite", "getarch", "getattribute", "getchar", "getfilesize", "getnumber", "getpathtype",
    "getpointer", "getptr", "getstring", "globals", "hex", "hex2str", "importpackage", "input", "insert", "int2bytes", "intvalue", "isalnum",
    "isalpha", "isandroid", "isattribute", "iscfunction", "isclass", "iscntrl", "isdigit", "isfreebsd", "isfunction", "isglobal", "isgraph",
    "islinux", "islist", "islocal", "islower", "ismacosx", "ismethod", "ismsdos", "isnull", "isnumber", "isobject", "ispackage",
    "ispackageclass", "ispointer", "isprint", "isprivateattribute", "isprivatemethod", "ispunct", "isspace", "isstring", "isunix", "isupper",
    "iswindows", "iswindows64", "isxdigit", "left", "len", "lines", "list", "list2str", "loadlib", "locals", "log", "log10", "lower", "max",
    "memcpy", "memorycopy", "mergemethods", "methods", "min", "murmur3hash", "newlist", "nofprocessors", "nothing", "nullpointer", "nullptr",
    "number", "obj2ptr", "object2pointer", "objectid", "optionalfunc", "packageclasses", "packagename", "packages", "parentclassname", "perror",
    "pointer2object", "pointer2string", "pointercompare", "pow", "prevfilename", "print", "print2str", "ptr2obj", "ptr2str", "ptrcmp", "puts",
    "raise", "random", "randomize", "read", "ref", "refcount", "reference", "remove", "rename", "reverse", "rewind", "right", "ring_give",
    "ring_see", "ring_state_delete", "ring_state_filetokens", "ring_state_findvar", "ring_state_init", "ring_state_main", "ring_state_mainfile",
    "ring_state_new", "ring_state_newvar", "ring_state_resume", "ring_state_runcode", "ring_state_runcodeatins", "ring_state_runfile",
    "ring_state_runobjectfile", "ring_state_scannererror", "ring_state_setvar", "ring_state_stringtokens", "ringvm_callfunc", "ringvm_calllist",
    "ringvm_cfunctionslist", "ringvm_classeslist", "ringvm_codelist", "ringvm_evalinscope", "ringvm_fileslist", "ringvm_functionslist",
    "ringvm_genarray", "ringvm_give", "ringvm_hideerrormsg", "ringvm_info", "ringvm_ismempool", "ringvm_memorylist", "ringvm_packageslist",
    "ringvm_passerror", "ringvm_ringolists", "ringvm_runcode", "ringvm_scopescount", "ringvm_see", "ringvm_settrace", "ringvm_tracedata",
    "ringvm_traceevent", "ringvm_tracefunc", "ringvm_translatecfunction", "ringvm_writeringo", "setattribute", "setpointer", "setptr",
    "shutdown", "sin", "sinh", "sort", "space", "sqrt", "srandom", "str2hex", "str2hexcstyle", "str2list", "strcmp", "string", "substr", "swap",
    "sysget", "sysset", "syssleep", "system", "sysunset", "tan", "tanh", "tempfile", "tempname", "time", "timelist", "trim", "type", "ungetc",
    "unsigned", "upper", "uptime", "variablepointer", "varptr", "version", "windowsnl", "write",
];

/// How a `.haro` file spells each: Softanza's way of writing a name.
pub const SPELLED: &[(&str, &str)] = &[
    ("acos", "ACos"), ("add", "Add"), ("addattribute", "AddAttribute"), ("adddays", "AddDays"), ("addmethod", "AddMethod"), ("ascii", "Ascii"),
    ("asin", "ASin"), ("assert", "Assert"), ("atan", "ATan"), ("atan2", "ATan2"), ("attributes", "Attributes"),
    ("binarysearch", "BinarySearch"), ("bytes2double", "Bytes2Double"), ("bytes2float", "Bytes2Float"), ("bytes2int", "Bytes2Int"),
    ("callgarbagecollector", "CallGarbageCollector"), ("callgc", "CallGC"), ("ceil", "Ceil"), ("cfunctions", "CFunctions"), ("char", "Char"),
    ("chdir", "ChDir"), ("checkoverflow", "CheckOverflow"), ("classes", "Classes"), ("classname", "ClassName"), ("clearerr", "ClearErr"),
    ("clock", "Clock"), ("clockspersecond", "ClocksPerSecond"), ("closelib", "CloseLib"), ("copy", "Copy"), ("cos", "Cos"), ("cosh", "CosH"),
    ("currentdir", "CurrentDir"), ("date", "Date"), ("dec", "Dec"), ("decimals", "Decimals"), ("del", "Del"), ("diffdays", "DiffDays"),
    ("dir", "Dir"), ("direxists", "DirExists"), ("double2bytes", "Double2Bytes"), ("eval", "Eval"), ("exefilename", "ExeFileName"),
    ("exefolder", "ExeFolder"), ("exp", "Exp"), ("fabs", "FAbs"), ("fclose", "FClose"), ("feof", "FEOF"), ("ferror", "FError"),
    ("fexists", "FExists"), ("fflush", "FFlush"), ("fgetc", "FGetC"), ("fgetpos", "FGetPos"), ("fgets", "FGets"), ("filename", "FileName"),
    ("find", "Find"), ("float2bytes", "Float2Bytes"), ("floor", "Floor"), ("fopen", "FOpen"), ("fputc", "FPutC"), ("fputs", "FPuts"),
    ("fread", "FRead"), ("freopen", "FReopen"), ("fseek", "FSeek"), ("fsetpos", "FSetPos"), ("ftell", "FTell"), ("functions", "Functions"),
    ("fwrite", "FWrite"), ("getarch", "GetArch"), ("getattribute", "GetAttribute"), ("getchar", "GetChar"), ("getfilesize", "GetFileSize"),
    ("getnumber", "GetNumber"), ("getpathtype", "GetPathType"), ("getpointer", "GetPointer"), ("getptr", "GetPtr"), ("getstring", "GetString"),
    ("globals", "Globals"), ("hex", "Hex"), ("hex2str", "Hex2Str"), ("importpackage", "ImportPackage"), ("input", "Input"),
    ("insert", "Insert"), ("int2bytes", "Int2Bytes"), ("intvalue", "IntValue"), ("isalnum", "IsAlnum"), ("isalpha", "IsAlpha"),
    ("isandroid", "IsAndroid"), ("isattribute", "IsAttribute"), ("iscfunction", "IsCFunction"), ("isclass", "IsClass"), ("iscntrl", "IsCntrl"),
    ("isdigit", "IsDigit"), ("isfreebsd", "IsFreeBSD"), ("isfunction", "IsFunction"), ("isglobal", "IsGlobal"), ("isgraph", "IsGraph"),
    ("islinux", "IsLinux"), ("islist", "IsList"), ("islocal", "IsLocal"), ("islower", "IsLower"), ("ismacosx", "IsMacOSX"),
    ("ismethod", "IsMethod"), ("ismsdos", "IsMSDOS"), ("isnull", "IsNull"), ("isnumber", "IsNumber"), ("isobject", "IsObject"),
    ("ispackage", "IsPackage"), ("ispackageclass", "IsPackageClass"), ("ispointer", "IsPointer"), ("isprint", "IsPrint"),
    ("isprivateattribute", "IsPrivateAttribute"), ("isprivatemethod", "IsPrivateMethod"), ("ispunct", "IsPunct"), ("isspace", "IsSpace"),
    ("isstring", "IsString"), ("isunix", "IsUnix"), ("isupper", "IsUpper"), ("iswindows", "IsWindows"), ("iswindows64", "IsWindows64"),
    ("isxdigit", "IsXDigit"), ("left", "Left"), ("len", "Len"), ("lines", "Lines"), ("list", "List"), ("list2str", "List2Str"),
    ("loadlib", "LoadLib"), ("locals", "Locals"), ("log", "Log"), ("log10", "Log10"), ("lower", "Lower"), ("max", "Max"), ("memcpy", "MemCpy"),
    ("memorycopy", "MemoryCopy"), ("mergemethods", "MergeMethods"), ("methods", "Methods"), ("min", "Min"), ("murmur3hash", "Murmur3Hash"),
    ("newlist", "NewList"), ("nofprocessors", "NOfProcessors"), ("nothing", "Nothing"), ("nullpointer", "NullPointer"), ("nullptr", "NullPtr"),
    ("number", "Number"), ("obj2ptr", "Obj2Ptr"), ("object2pointer", "Object2Pointer"), ("objectid", "ObjectID"),
    ("optionalfunc", "OptionalFunc"), ("packageclasses", "PackageClasses"), ("packagename", "PackageName"), ("packages", "Packages"),
    ("parentclassname", "ParentClassName"), ("perror", "PError"), ("pointer2object", "Pointer2Object"), ("pointer2string", "Pointer2String"),
    ("pointercompare", "PointerCompare"), ("pow", "Pow"), ("prevfilename", "PrevFileName"), ("print", "Print"), ("print2str", "Print2Str"),
    ("ptr2obj", "Ptr2Obj"), ("ptr2str", "Ptr2Str"), ("ptrcmp", "PtrCmp"), ("puts", "Puts"), ("raise", "Raise"), ("random", "Random"),
    ("randomize", "Randomize"), ("read", "Read"), ("ref", "Ref"), ("refcount", "RefCount"), ("reference", "Reference"), ("remove", "Remove"),
    ("rename", "Rename"), ("reverse", "Reverse"), ("rewind", "Rewind"), ("right", "Right"), ("ring_give", "RingGive"), ("ring_see", "RingSee"),
    ("ring_state_delete", "RingStateDelete"), ("ring_state_filetokens", "RingStateFileTokens"), ("ring_state_findvar", "RingStateFindVar"),
    ("ring_state_init", "RingStateInit"), ("ring_state_main", "RingStateMain"), ("ring_state_mainfile", "RingStateMainFile"),
    ("ring_state_new", "RingStateNew"), ("ring_state_newvar", "RingStateNewVar"), ("ring_state_resume", "RingStateResume"),
    ("ring_state_runcode", "RingStateRunCode"), ("ring_state_runcodeatins", "RingStateRunCodeAtIns"),
    ("ring_state_runfile", "RingStateRunFile"), ("ring_state_runobjectfile", "RingStateRunObjectFile"),
    ("ring_state_scannererror", "RingStateScannerError"), ("ring_state_setvar", "RingStateSetVar"),
    ("ring_state_stringtokens", "RingStateStringTokens"), ("ringvm_callfunc", "RingVMCallFunc"), ("ringvm_calllist", "RingVMCallList"),
    ("ringvm_cfunctionslist", "RingVMCFunctionsList"), ("ringvm_classeslist", "RingVMClassesList"), ("ringvm_codelist", "RingVMCodeList"),
    ("ringvm_evalinscope", "RingVMEvalInScope"), ("ringvm_fileslist", "RingVMFilesList"), ("ringvm_functionslist", "RingVMFunctionsList"),
    ("ringvm_genarray", "RingVMGenArray"), ("ringvm_give", "RingVMGive"), ("ringvm_hideerrormsg", "RingVMHideErrorMsg"),
    ("ringvm_info", "RingVMInfo"), ("ringvm_ismempool", "RingVMIsMemPool"), ("ringvm_memorylist", "RingVMMemoryList"),
    ("ringvm_packageslist", "RingVMPackagesList"), ("ringvm_passerror", "RingVMPassError"), ("ringvm_ringolists", "RingVMRingoLists"),
    ("ringvm_runcode", "RingVMRunCode"), ("ringvm_scopescount", "RingVMScopesCount"), ("ringvm_see", "RingVMSee"),
    ("ringvm_settrace", "RingVMSetTrace"), ("ringvm_tracedata", "RingVMTraceData"), ("ringvm_traceevent", "RingVMTraceEvent"),
    ("ringvm_tracefunc", "RingVMTraceFunc"), ("ringvm_translatecfunction", "RingVMTranslateCFunction"),
    ("ringvm_writeringo", "RingVMWriteRingo"), ("setattribute", "SetAttribute"), ("setpointer", "SetPointer"), ("setptr", "SetPtr"),
    ("shutdown", "Shutdown"), ("sin", "Sin"), ("sinh", "SinH"), ("sort", "Sort"), ("space", "Space"), ("sqrt", "Sqrt"), ("srandom", "SRandom"),
    ("str2hex", "Str2Hex"), ("str2hexcstyle", "Str2HexCStyle"), ("str2list", "Str2List"), ("strcmp", "StrCmp"), ("string", "String"),
    ("substr", "SubStr"), ("swap", "Swap"), ("sysget", "SysGet"), ("sysset", "SysSet"), ("syssleep", "SysSleep"), ("system", "System"),
    ("sysunset", "SysUnset"), ("tan", "Tan"), ("tanh", "TanH"), ("tempfile", "TempFile"), ("tempname", "TempName"), ("time", "Time"),
    ("timelist", "TimeList"), ("trim", "Trim"), ("type", "Type"), ("ungetc", "UnGetC"), ("unsigned", "Unsigned"), ("upper", "Upper"),
    ("uptime", "UpTime"), ("variablepointer", "VariablePointer"), ("varptr", "VarPtr"), ("version", "Version"), ("windowsnl", "WindowsNL"),
    ("write", "Write"), ("admitapp", "AdmitApp"), ("admitcode", "AdmitCode"), ("admitfile", "AdmitFile"), ("admitfinish", "AdmitFinish"),
    ("admitstart", "AdmitStart"), ("admitstate", "AdmitState"), ("releasecode", "ReleaseCode"), ("releasefile", "ReleaseFile"),
    ("replaceapp", "ReplaceApp"), ("replacecode", "ReplaceCode"), ("replacefile", "ReplaceFile"), ("tui_done", "TUIDone"),
    ("tui_init", "TUIInit"), ("tui_key", "TUIKey"), ("tui_size", "TUISize"), ("web_bye", "WebBye"), ("web_done", "WebDone"),
    ("web_serve", "WebServe"), ("web_wait", "WebWait"), ("systemcmd", "SystemCmd"), ("decimal", "Decimal"), ("divide", "Divide"),
    ("float", "Float"), ("integer", "Integer"), ("near", "Near"), ("isempty", "IsEmpty"), ("text", "Text"), ("round", "Round"),
    ("integerpart", "IntegerPart"), ("decimalpart", "DecimalPart"), ("digits", "Digits"), ("abs", "Abs"), ("sign", "Sign"), ("clamp", "Clamp"),
    ("fromhex", "FromHex"), ("keys", "Keys"), ("values", "Values"), ("haskey", "HasKey"), ("makedir", "MakeDir"),
];

/// the rows of each name, by its lowercase letters
static ROWS: LazyLock<Map<Vec<u8>, Vec<(Builtin, u32)>>> = LazyLock::new(|| {
    let mut m: Map<Vec<u8>, Vec<(Builtin, u32)>> = Map::default();
    for r in CALLED {
        m.entry(r.0.to_ascii_lowercase().into_bytes()).or_default().push((r.1, r.2));
    }
    m
});

static SPELLINGS: LazyLock<Map<&'static [u8], &'static str>> = LazyLock::new(|| SPELLED.iter().rev().map(|r| (r.0.as_bytes(), r.1)).collect());

/// the built-ins of a name, in any case, each with how many arguments it takes
pub fn rows(name: &[u8]) -> &'static [(Builtin, u32)] {
    ROWS.get(name.to_ascii_lowercase().as_slice()).map_or(&[], |r| r)
}

/// how a `.haro` file spells the built-in of this lowercase name
pub fn spelled(low: &[u8]) -> Option<&'static str> {
    SPELLINGS.get(low).copied()
}

/// whether a name in lowercase is one of those that start a program, or serve pages, and have no row of their own
pub fn serves(low: &[u8]) -> bool {
    let pages = |w: &[u8]| matches!(w, b"listen" | b"next" | b"method" | b"path" | b"query" | b"header" | b"body" | b"reply");
    matches!(low, b"systemcmd" | b"systemrun" | b"shutdown") || low.strip_prefix(b"rpp_http_").is_some_and(pages)
}

/// whether a name is a built-in's
pub fn known(name: &[u8]) -> bool {
    let low = name.to_ascii_lowercase();
    !rows(name).is_empty() || serves(&low) || underscored(name).is_some() || (name.len() <= 64 && spelled(&low).is_some())
}

/// the name of the built-in that holds an underscore and is written without one: `TUISize` is `tui_size`
pub fn underscored(written: &[u8]) -> Option<&'static str> {
    SPELLED.iter().find(|r| r.0.contains('_') && r.1.as_bytes().eq_ignore_ascii_case(written)).map(|r| r.0)
}

/// whether a built-in is of `.haro` code alone
pub fn haro_only(b: Builtin) -> bool {
    matches!(
        b,
        B::float1 | B::decimal1 | B::decimal2 | B::integer1 | B::divide3 | B::near3 | B::isempty1 | B::text1 | B::text2 | B::round1 | B::round2
            | B::integerpart1 | B::decimalpart1 | B::decimals1h | B::digits1 | B::abs1 | B::sign1 | B::clamp3 | B::fromhex1 | B::mapof1 | B::keys1
            | B::values1 | B::haskey2 | B::makedir1
    )
}
