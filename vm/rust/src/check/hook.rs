//! `haro check --hook`, which an AI assistant runs after a tool of its own edited a file: what the assistant gives on the standard input, and
//! the answer that its model reads.
use crate::json::Json;
use crate::plant::planted;
use crate::words;
use std::io::Read;

/// how much an assistant may give
const CAP: u64 = 64 << 20;
const NOT_JSON: &str = "haro check --hook: the standard input is not the JSON object a hook is given";
const OVER: &str = "haro check --hook: the standard input is over 64 MiB";
const NOT_TEXT: &str = "haro check --hook: tool_input.file_path is not a text";
pub const ALONE: &str = "haro check --hook takes no other argument, and reads the hook's input from the standard input";

/// The file the tool edited, or none; or what is wrong with what was given.
pub fn edited() -> Result<Option<String>, &'static str> {
    let mut given = vec![];
    // a reader that has gone gave all it had
    let _ = std::io::stdin().take(CAP + 1).read_to_end(&mut given);
    if given.len() as u64 > CAP {
        return Err(OVER);
    }
    let all = Json::read(&given).filter(|j| matches!(j, Json::Object(_))).ok_or(NOT_JSON)?;
    match all.get("tool_input").and_then(|t| t.get("file_path")) {
        None => Ok(None),
        Some(path) => path.text().map(|p| Some(p.into())).ok_or(NOT_TEXT),
    }
}

/// The answer that stops the assistant and gives its model the report: letters of ASCII alone, whatever the report holds.
pub fn answer(report: &[u8]) -> Vec<u8> {
    let mut said = String::new();
    for part in report.utf8_chunks() {
        // a byte that is no letter is said as one mark each
        let marks = std::iter::repeat_n('\u{FFFD}', part.invalid().len());
        for c in part.valid().chars().chain(marks) {
            match c {
                '"' => said.push_str("\\\""),
                '\\' => said.push_str("\\\\"),
                '\n' => said.push_str("\\n"),
                '\r' => said.push_str("\\r"),
                '\t' => said.push_str("\\t"),
                ' '..='~' => said.push(c),
                _ if planted("ascii") => said.push(c),
                _ => c.encode_utf16(&mut [0; 2]).iter().for_each(|u| said.push_str(&format!("\\u{u:04x}"))),
            }
        }
    }
    words!["{\"decision\":\"block\",\"reason\":\"", &said[..], "\"}\n"]
}
