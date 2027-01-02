//! The kinds a tree's nodes have, and the fields a node gives its children: the names of vendor/tree-sitter-ring's grammar, which Haro's own
//! parser uses too. A kind may be a named node's and a token's at once (`self`, `super`, `null`): `Node::named` tells them apart.

macro_rules! kinds {
    ($($name:ident = $text:literal,)*) => {
        #[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
        #[repr(u8)]
        pub enum K {
            $($name),*
        }

        impl K {
            pub const ALL: &'static [K] = &[$(K::$name),*];

            /// the name the grammar gives the kind, a token's its text
            pub const fn name(self) -> &'static str {
                const NAMES: &[&str] = &[$($text),*];
                NAMES[self as usize]
            }
        }
    };
}

kinds! {
    // of no node: the kind of a child that is not there
    Nothing = "",
    Error = "ERROR",
    // named nodes
    SourceFile = "source_file", ScannerCommand = "scanner_command", PackageDefinition = "package_definition",
    ClassDefinition = "class_definition", ClassParent = "class_parent", PrivateSection = "private_section",
    FunctionDefinition = "function_definition", ParamList = "param_list", TypedParameter = "typed_parameter",
    IfStatement = "if_statement", ElseifClause = "elseif_clause", ElseClause = "else_clause", WhileStatement = "while_statement",
    ForStatement = "for_statement", DoAgainStatement = "do_again_statement", SwitchStatement = "switch_statement",
    CaseClause = "case_clause", CaseValues = "case_values", OtherClause = "other_clause", TryStatement = "try_statement",
    CatchClause = "catch_clause", FinallyClause = "finally_clause", LoadStatement = "load_statement",
    ImportStatement = "import_statement", SeeStatement = "see_statement", GiveStatement = "give_statement",
    ReturnStatement = "return_statement", ExitStatement = "exit_statement", LoopStatement = "loop_statement",
    ByeStatement = "bye_statement", ExpressionStatement = "expression_statement", AssignmentExpression = "assignment_expression",
    BinaryExpression = "binary_expression", UnaryExpression = "unary_expression", PostfixExpression = "postfix_expression",
    CallKeywordExpression = "call_keyword_expression", CallExpression = "call_expression", BraceBlock = "brace_block",
    Arguments = "arguments", MemberExpression = "member_expression", SubscriptExpression = "subscript_expression",
    BraceExpression = "brace_expression", NewExpression = "new_expression", NewWithParens = "new_with_parens",
    AnonymousFunction = "anonymous_function", ParenthesizedExpression = "parenthesized_expression",
    QualifiedIdentifier = "qualified_identifier", Identifier = "identifier", Number = "number", String = "string",
    Interpolation = "interpolation", Symbol = "symbol", ListLiteral = "list_literal", HashPair = "hash_pair", Boolean = "boolean",
    Comment = "comment",
    // a contract (D62): one clause of it, and the two conditions that only a clause writes
    ContractClause = "contract_clause", QuantifiedCondition = "quantified_condition", StateCondition = "state_condition",
    // words, in the order of the alphabet: K::word looks among those of its first letter
    Again = "again", And = "and", Break = "break", But = "but", Bye = "bye", Call = "call", Case = "case", Catch = "catch",
    Changeringkeyword = "changeringkeyword", Changeringoperator = "changeringoperator", Class = "class", Continue = "continue",
    Def = "def", Disablehashcomments = "disablehashcomments", Do = "do", Done = "done", Else = "else", Elseif = "elseif",
    Enablehashcomments = "enablehashcomments", End = "end", Endclass = "endclass", Endfor = "endfor", Endfunc = "endfunc",
    Endfunction = "endfunction", Endif = "endif", Endpackage = "endpackage", Endswitch = "endswitch", Endtry = "endtry",
    Endwhile = "endwhile", Exit = "exit", False = "false", Finally = "finally", For = "for", Foreach = "foreach", From = "from",
    Func = "func", Function = "function", Get = "get", Give = "give", If = "if", Import = "import", In = "in", Load = "load",
    Loadsyntax = "loadsyntax", Loop = "loop", New = "new", Next = "next", Not = "not", Null = "null", Off = "off", Ok = "ok",
    On = "on", Or = "or", Other = "other", Package = "package", Private = "private", Put = "put", Return = "return", See = "see",
    SelfWord = "self", Step = "step", Super = "super", Switch = "switch", This = "this", To = "to", True = "true", Try = "try",
    While = "while",
    // signs
    LBrace = "{", RBrace = "}", LParen = "(", RParen = ")", LBracket = "[", RBracket = "]", HashBrace = "#{", Colon = ":", Comma = ",",
    Dot = ".", Question = "?", DQuote = "\"", SQuote = "'", Backtick = "`", Assign = "=", PlusEq = "+=", MinusEq = "-=", StarEq = "*=",
    SlashEq = "/=", PercentEq = "%=", AmpEq = "&=", PipeEq = "|=", CaretEq = "^=", ShlEq = "<<=", ShrEq = ">>=", PowEq = "**=",
    Pow2Eq = "^^=", PipePipe = "||", AmpAmp = "&&", NotEq = "!=", Lt = "<", Gt = ">", Le = "<=", Ge = ">=", Pipe = "|", Caret = "^",
    Amp = "&", Shl = "<<", Shr = ">>", Plus = "+", Minus = "-", Star = "*", Slash = "/", Percent = "%", Pow = "**", Pow2 = "^^",
    Tilde = "~", Bang = "!", PlusPlus = "++", MinusMinus = "--",
    // the words of a contract: a name anywhere else
    Requires = "requires", Ensures = "ensures", Invariant = "invariant", EachAll = "all", EachSome = "some", Where = "where", Contains = "contains",
    IsEmpty = "empty", IsNonempty = "nonempty", IsAbsent = "absent", IsPresent = "present",
}

/// where the words of each first letter stand in `K::ALL`
const LETTERS: [(u8, u8); 26] = {
    let mut at = [(0u8, 0u8); 26];
    let mut i = K::Again as usize;
    while i <= K::While as usize {
        let first = (K::ALL[i].name().as_bytes()[0] - b'a') as usize;
        if at[first].1 == 0 {
            at[first].0 = i as u8;
        }
        at[first].1 = i as u8 + 1;
        i += 1;
    }
    at
};

impl K {
    /// The word a name spells, or None: every keyword of a `.ring` file, and `to`, `in` and `step`, which are one in a loop's header alone.
    pub fn word(w: &[u8]) -> Option<K> {
        let (from, to) = LETTERS.get(w.first()?.wrapping_sub(b'a') as usize)?;
        K::ALL[*from as usize..*to as usize].iter().copied().find(|k| k.name().as_bytes() == w)
    }

    /// `word`, in any case: how a `.ring` file reads its keywords
    pub fn word_any_case(w: &[u8]) -> Option<K> {
        let mut low = [0u8; 24];
        let low = low.get_mut(..w.len())?;
        low.copy_from_slice(w);
        low.make_ascii_lowercase();
        K::word(low)
    }

    /// a word that is a keyword wherever it stands
    pub fn is_keyword(self) -> bool {
        (K::Again as u8..=K::While as u8).contains(&(self as u8)) && !matches!(self, K::To | K::In | K::Step)
    }

    /// the kind of a name, or None when the grammar has no such node
    pub fn of(name: &str) -> Option<K> {
        K::ALL.iter().copied().find(|k| k.name() == name)
    }
}

/// The fields a node gives its children.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum F {
    Binding,
    Condition,
    Name,
    Parameters,
    Parent,
    Type,
    Values,
    Variable,
}

impl F {
    pub const ALL: [F; 8] = [F::Binding, F::Condition, F::Name, F::Parameters, F::Parent, F::Type, F::Values, F::Variable];

    pub fn name(self) -> &'static str {
        ["binding", "condition", "name", "parameters", "parent", "type", "values", "variable"][self as usize]
    }

    pub fn of(name: &str) -> Option<F> {
        F::ALL.into_iter().find(|f| f.name() == name)
    }
}
