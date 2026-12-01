"""Haro v0.80's fixtures (HARO-RANGE-FRACTION-01), written BEFORE any code: a RANGE compares exactly. The dose language
(v80/dose.haro) has a RANGE with whole bounds (seconds, 1 to 999) and one with a point in a bound (rate, 0.5 to 2.5), and a
CONSTRAINT whose condition compares the rate. Four kinds of case:

  meta    haro.haro on a declaration: `ok`, or the first line holds `refusal`
  court   the court forged from dose.haro, `check` of one sentence: `ok`; or refused, `diagnose` giving the fixture's code and
          a message holding each of `says`
  gbnf    the forged grammar: each line of `has` in it, no line of `lacks`
  engine  gbnf_engine.haro probe of the forged grammar on one sentence: `accepts` 1 or 0

What v0.79 answered is written beside each case where it differs (`was`), so the change is read off the fixtures alone.

  python spike/v80/gen_fixtures.py      writes spike/v80/fixtures.json and spike/v80/cases/
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

LANG = ('DEFINE LANGUAGE dose AS (\n  VERSION "0.80", GRAMMAR "0.80",\n  COURT "fixtures.json",\n  EXTENSION ".dose"\n'
        ') RATIONALE "A rate given for a time: the court of v0.80\'s cases"\n\n')


def rng(name, lo, hi, code):
    return (f'DEFINE RANGE {name} AS (\n  MIN {lo}, MAX {hi},\n  MESSAGE "{name} is {lo} to {hi}, and {{value}} is outside that",\n'
            f'  CODE "{code}"\n) RATIONALE "A bounded {name}"\n\n')


GIVE = 'DEFINE DECLARATION give AS (\n  VERB "GIVE",\n  SEATS [rate: rate, seconds: seconds]\n) RATIONALE "A rate, for a time"\n\n'


def meta_decl(lo, hi):
    return LANG + rng('rate', lo, hi, 'RATE_OUT_OF_RANGE') + rng('seconds', 1, 999, 'SECONDS_OUT_OF_RANGE') + GIVE


cases = []


def meta(id_, what, lo, hi, refusal=None, was=None):
    c = {'id': id_, 'kind': 'meta', 'what': what, 'source': meta_decl(lo, hi)}
    if refusal:
        c['refusal'] = refusal
    if was:
        c['was'] = was
    cases.append(c)


meta('M01', 'a RANGE with a point in one bound and a whole other bound is declared', '0.5', '10',
     was='Error (NUMBER_MIX) : float > integer')
meta('M02', 'a RANGE with a point in both bounds is declared', '0.5', '2.5')
meta('M03', 'MIN above MAX, both with a point, is refused by name', '2.5', '1.5', refusal='has MIN above MAX (2.5 > 1.5)')
meta('M04', 'MIN above MAX, a whole MIN over a MAX with a point, is refused by name', '10', '2.5',
     refusal='has MIN above MAX (10 > 2.5)', was='Error (NUMBER_MIX) : integer > float')
meta('M05', 'the bounds are compared exactly: 0.30000000000000001 is above 0.3, where a float reads the two as one',
     '0.30000000000000001', '0.3', refusal='has MIN above MAX (0.30000000000000001 > 0.3)', was='ok')
meta('M06', 'equal bounds, one written with a point, are declared', '1', '1.0')


def court(id_, what, rate, seconds, code=None, says=(), was=None):
    text = f'DEFINE GIVE morning AS (RATE {rate}, SECONDS {seconds}) RATIONALE "A dose"\n'
    c = {'id': id_, 'kind': 'court', 'what': what, 'file': f'cases/{id_.lower()}.dose', 'sentence': text}
    if code:
        c['code'] = code
        c['says'] = list(says)
    if was:
        c['was'] = was
    cases.append(c)


court('C01', 'a whole rate inside bounds written with a point is admitted', '1', '30', was='PARSE: NUMBER_MIX')
court('C02', 'both lower bounds are admitted', '0.5', '1')
court('C03', 'both upper bounds are admitted', '2.5', '60')
court('C04', 'a bound written with more places is the same number: 2.50 is admitted', '2.50', '60')
court('C05', 'a rate above its bound is refused in the RANGE\'s own words', '2.51', '30', code='RATE_OUT_OF_RANGE',
      says=['rate is 0.5 to 2.5, and 2.51 is outside that'])
court('C06', 'a rate below its bound is refused in the RANGE\'s own words', '0.49', '30', code='RATE_OUT_OF_RANGE',
      says=['and 0.49 is outside that'])
court('C07', 'a whole rate above bounds written with a point is refused in the RANGE\'s words', '3', '30',
      code='RATE_OUT_OF_RANGE', says=['and 3 is outside that'], was='PARSE: NUMBER_MIX')
court('C08', 'a fraction where both bounds are whole is refused in the RANGE\'s words (iris\'s case)', '1', '1.5',
      code='SECONDS_OUT_OF_RANGE', says=['seconds is 1 to 999, and 1.5 is outside that'], was='PARSE: NUMBER_MIX')
court('C09', 'where both bounds are whole a value is written whole: 30.0 is refused', '1', '30.0',
      code='SECONDS_OUT_OF_RANGE', says=['and 30.0 is outside that'], was='PARSE: NUMBER_MIX')
court('C10', 'a whole value above whole bounds is refused, as before', '1', '1000', code='SECONDS_OUT_OF_RANGE',
      says=['and 1000 is outside that'])
court('C11', 'a whole value below whole bounds is refused, as before', '1', '0', code='SECONDS_OUT_OF_RANGE',
      says=['and 0 is outside that'])
court('C12', 'exactly: 2.5000000000000001 is above 2.5, where a float reads the two as one', '2.5000000000000001', '30',
      code='RATE_OUT_OF_RANGE', says=['and 2.5000000000000001 is outside that'])
court('C13', 'a condition compares a value with a point: rate 2.25 is above 2, so the constraint refuses', '2.25', '120',
      code='HIGH_RATE_LONG', says=['GIVE morning gives more than 2 for more than a minute'],
      was='ok: a value with a point compared as no number, the condition false')
court('C14', 'a condition compares exactly: rate 2 is not above 2', '2', '120')
court('C15', 'a condition compares exactly: rate 2.0000000000000001 is above 2', '2.0000000000000001', '120',
      code='HIGH_RATE_LONG', says=['gives more than 2'], was='ok')
court('C16', 'the condition false on its other half: rate 2.25 for a minute is admitted', '2.25', '60')

cases.append({'id': 'G01', 'kind': 'gbnf', 'what': 'the forged grammar writes a RANGE with a point in a bound as a decimal, '
              'and one with whole bounds as a whole number',
              'has': ['clause_GIVE ::= "RATE" sp decimal | "SECONDS" sp number', 'decimal ::= [0-9]+ ("." [0-9]+)?',
                      'number ::= [0-9]+'],
              'lacks': [], 'was': 'RATE sp number'})
cases.append({'id': 'G02', 'kind': 'gbnf-other', 'what': 'a language with no RANGE written with a point forges its grammar as '
              'before: no decimal rule', 'declaration': '../notice_v28.haro', 'lacks': ['decimal ::=']})


def engine(id_, what, rate, seconds, accepts):
    cases.append({'id': id_, 'kind': 'engine', 'what': what, 'file': f'cases/{id_.lower()}.dose',
                  'sentence': f'DEFINE GIVE morning AS (RATE {rate}, SECONDS {seconds}) RATIONALE "A dose"',
                  'accepts': accepts})


engine('E01', 'the engine\'s decoder, given the forged grammar, takes a rate with a point', '2.5', '30', 1)
engine('E02', 'and refuses a time with a point, which no whole RANGE admits', '1', '1.5', 0)

for c in cases:
    if c.get('was') is None:
        c.pop('was', None)

doc = {'rung': 'v0.80', 'written': 'before any code', 'declaration': 'dose.haro',
       'comment': ('HARO-RANGE-FRACTION-01: a RANGE compares exactly, as decimals; where both bounds are whole a value is written whole; '
                   'a condition compares a value with a point; the forged grammar writes a RANGE with a point in a bound as a decimal. '
                   'Each case runs on haro and on its checked build, and the two must print the same bytes.'),
       'cases': cases}
os.makedirs(os.path.join(HERE, 'cases'), exist_ok=True)
with open(os.path.join(HERE, 'dose.haro'), 'w', encoding='utf-8', newline='\n') as f:
    f.write(LANG + rng('rate', '0.5', '2.5', 'RATE_OUT_OF_RANGE') + rng('seconds', 1, 999, 'SECONDS_OUT_OF_RANGE') + GIVE +
            'DEFINE CONSTRAINT high_rate_is_short AS (\n  ON give, WHEN "rate > 2 and seconds > 60",\n'
            '  MESSAGE "GIVE {name} gives more than 2 for more than a minute",\n  CODE "HIGH_RATE_LONG"\n'
            ') RATIONALE "A high rate is given briefly"\n')
for c in cases:
    if 'sentence' in c:
        with open(os.path.join(HERE, c['file']), 'w', encoding='utf-8', newline='\n') as f:
            f.write(c['sentence'])
with open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n') as f:
    json.dump(doc, f, indent=1, ensure_ascii=False)
    f.write('\n')
print('written', len(cases), 'cases')
