import re

APPROVERS = ("manager", "director")
FORM = re.compile(r'DEFINE\s+(\w+)\s+(\w+)\s+AS\s+\((.*)\)'
                  r'\s+RATIONALE\s+"([^"]*)"\s*$')

class Refused(Exception):
    pass

def judge(text):
    match = FORM.match(text.strip())
    if not match:
        raise Refused("this is not a sentence")
    verb, name, body, reason = match.groups()
    if verb != "REFUND":
        raise Refused("unknown verb " + verb)
    seats = {}
    for part in body.split(","):
        words = part.split(None, 1)
        if len(words) != 2:
            raise Refused("a seat needs a value")
        key, value = words[0].lower(), words[1].strip()
        if key not in ("approver", "note"):
            raise Refused("unknown seat " + key)
        if key in seats:
            raise Refused(key + " is given twice")
        seats[key] = value
    if "approver" not in seats:
        raise Refused("the approver is missing")
    if seats["approver"] not in APPROVERS:
        raise Refused("a refund is approved by a manager "
                      "or a director")
    if not reason:
        raise Refused("the reason is missing")
    return seats

for who in ("manager", "intern"):
    sentence = ('DEFINE REFUND small AS (APPROVER ' + who
                + ') RATIONALE "under 100"')
    try:
        judge(sentence)
        print(who + ": accepted")
    except Refused as why:
        print(who + ": " + str(why))
