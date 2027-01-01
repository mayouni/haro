"""Haro v0.106 (D124; doc/DOORS.md rung 6): a test gives a program its clock. The fixtures, written before any code.

    haro --standins day.standins prog.haro

    DEFINE CLOCK fixed AS (AT "2026-01-01 00:00:00 UTC", OFFSET 60, STEP 0) RATIONALE "the day this report is written for"

AT is the instant the program finds when it starts; OFFSET the minutes east of UTC that it lives at, 0 when not said; STEP the milliseconds that the
clock moves after each reading, 0 when not said, which is a clock that stands still; SEED the number that chance begins from, the instant when not
said. Clock, Date, Time and TimeList read it, SysSleep moves it and waits for nothing, DiffDays counts in its zone, Random and TempName begin from it.

Whoever starts the run gives it, and the program cannot know. The run says it, on the first line of its standard error:

    stand-in: CLOCK fixed AT "2026-01-01 00:00:00 UTC", OFFSET 60, STEP 0

T the time read, M the clock moved, R chance, S what a run says and a program cannot ask, N a file refused, before anything of the program runs,
P the language in a program, V the variables that are gone, K the real clock, B the browser.

  python spike/v106/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []
DAY = 'day.standins'
NOW = '2026-01-01 00:00:00 UTC'


def clock(at=NOW, name='fixed', **seats):
    said = [f'AT "{at}"'] + [f'{k} {v}' for k, v in seats.items()]
    return f'DEFINE CLOCK {name} AS ({", ".join(said)}) RATIONALE "A test"\n'


def line(at=NOW, name='fixed', OFFSET=0, STEP=0, SEED=None):
    return f'stand-in: CLOCK {name} AT "{at}", OFFSET {OFFSET}, STEP {STEP}' + (f', SEED {SEED}' if SEED is not None else '') + '\n'


def case(id, what, program, out=None, given=None, err='', exit=0, files=None, runs=None, name='main.haro', **more):
    """`out` and `err`: what the last run says, whole; None is not asked. `given`: the seats of the clock, as clock() takes them, or a file's text."""
    f = {name: program, **(files or {})}
    if given is not None:
        f[DAY] = given if isinstance(given, str) else clock(**given)
        if isinstance(given, dict) and err == '':
            err = line(**given)
    c = {'id': id, 'what': what, 'files': f, 'runs': runs or [(['--standins', DAY] if given is not None else []) + [name]], 'out': out, 'err': err, 'exit': exit}
    cases.append({**c, **more})


SECONDS = 'func Sec\n\treturn Clock() / ClocksPerSecond()\nend\n'

case('T01', 'the day and the hour are the stand-in\'s', 'print Date()\nprint Time()\n', '01/01/2026\n00:00:00\n', {})
case('T02', 'a clock with no STEP stands still, and begins at 0', 'print Clock()\nprint Clock()\nprint Time()\nprint Time()\n', '0\n0\n00:00:00\n00:00:00\n', {})
case('T03', 'one instant, two places: nine hours east', 'print Date()\nprint Time()\n', '01/01/2026\n09:00:00\n', {'OFFSET': 540})
case('T04', 'and three hours and a half west, where it is still the day before', 'print Date()\nprint Time()\n', '31/12/2025\n20:30:00\n', {'OFFSET': -210})
LIST = 'vNow = TimeList()\nfor i = 1 to Len(vNow)\n\tprint vNow[i]\nend\n'
case('T05', 'the twenty-one forms of TimeList, and the zone by its distance', LIST,
     'Thu\nThursday\nJan\nJanuary\nThu Jan  1 15:04:05 2026\n01\n15\n03\n001\n01\n04\nPM\n05\n00\n4\n01/01/26\n15:04:05\n26\n2026\nUTC+01:00\n%\n', {'at': '2026-01-01 14:04:05 UTC', 'OFFSET': 60})
case('T06', 'the zone west of UTC, and a day late in a leap year', LIST,
     'Sun\nSunday\nDec\nDecember\nSun Dec 31 20:30:00 2028\n31\n20\n08\n366\n12\n30\nPM\n00\n53\n0\n12/31/28\n20:30:00\n28\n2028\nUTC-03:30\n%\n', {'at': '2029-01-01 00:00:00 UTC', 'OFFSET': -210})
case('T07', 'a .ring file reads the same clock', '? date()\n? time()\n? clock()\n', '01/01/2026\n01:00:00\n0\n', {'OFFSET': 60}, name='main.ring', on='native')
case('T08', 'days between two dates are counted in the stand-in\'s zone, where no day has 25 hours', 'print DiffDays("02/11/2026", "01/11/2026")\n', '1\n', {}, env={'TZ': 'CET-1CEST'}, on='native')
case('T09', 'without a stand-in the machine\'s zone counts them', 'print DiffDays("02/11/2026", "01/11/2026")\n', '2\n', env={'TZ': 'CET-1CEST'}, on='native')
case('T10', 'a date that the real clock of Windows refuses is refused', 'print DiffDays("02/11/1960", "01/11/1960")\n', '\nLine 1 Bad parameters value, error in range! \nIn diffdays() in file main.haro ', {}, exit=1, on='native')
case('T11', 'an Eval and a library read it too', 'load "lib.haro"\nprint Today()\nEval("print Date()")\n', '01/01/2026\n01/01/2026\n', {}, files={'lib.haro': 'func Today\n\treturn Date()\nend\n'})
case('T12', 'the first and the last day of its years', 'print Date()\nSysSleep(1000)\nprint Date()\n', '31/12/9999\n\nLine 3 Error: Timer Overflow! \nIn date() in file main.haro ', {'at': '9999-12-31 23:59:59 UTC'}, exit=1)
case('T13', 'the year 1900, which is no leap year', 'print Date()\nSysSleep(86400000)\nprint Date()\n', '28/02/1900\n01/03/1900\n', {'at': '1900-02-28 12:00:00 UTC'})
case('T14', 'the 29th of February of 2000 is a day', 'print Date()\nSysSleep(86400000)\nprint Date()\n', '29/02/2000\n01/03/2000\n', {'at': '2000-02-29 00:00:00 UTC'})

case('M01', 'STEP moves it after each reading, whichever built-in reads', SECONDS + 'print Sec()\nprint Sec()\nprint Time()\nprint Time()\nprint Sec()\n', '0\n1.5\n00:00:03\n00:00:04\n6\n', {'STEP': 1500})
case('M02', 'TimeList is one reading: its forms are of one instant', 'vNow = TimeList()\nprint vNow[17]\nprint Time()\n', '00:00:00\n00:00:10\n', {'STEP': 10000})
case('M03', 'SysSleep moves it, and a day passes at once', 'print Date()\nSysSleep(86400000)\nprint Date()\nprint Clock() / ClocksPerSecond()\n', '01/01/2026\n02/01/2026\n86400\n', {}, most_ms=20000)
case('M04', 'a second more makes the day after the 29th of February', 'print Date()\nSysSleep(1000)\nprint Date()\nprint Time()\n', '29/02/2028\n01/03/2028\n00:00:00\n', {'at': '2028-02-29 23:59:59 UTC'})
case('M05', 'the year 2100 has no 29th of February', 'SysSleep(86400000)\nprint Date()\n', '01/03/2100\n', {'at': '2100-02-28 00:00:00 UTC'})
case('M06', 'thirty years pass, and the clock holds them', 'SysSleep(946080000000)\nprint Clock() / ClocksPerSecond()\nprint Date()\n', '946080000\n25/12/2055\n', {}, most_ms=20000)
case('M07', 'a clock read past the largest 32-bit number, as after 25 days', 'SysSleep(2147483000)\niStart = Clock()\nwhile Clock() - iStart < ClocksPerSecond()\nend\nprint Clock() > 2147483647\n', 'true\n', {'STEP': 100})
case('M08', 'a sleep of nothing, or of less, moves nothing', 'SysSleep(0)\nSysSleep(-5)\nprint Clock()\n', '0\n', {})
case('M09', 'a program that waits for a clock that stands still is stopped by --steps', 'print 1\nwhile Clock() < ClocksPerSecond()\nend\nprint 2\n', None, {}, exit=1, has=['1\n', 'Error (STEP_LIMIT) : the run was given 200000 steps'],
     err=None, runs=[['--steps', '200000', '--standins', DAY, 'main.haro']])
case('M10', 'the two options stand in either order', 'print Date()\n', '01/01/2026\n', {}, runs=[['--standins', DAY, '--steps', '200000', 'main.haro']])
case('M11', 'five seconds of sleep take none', 'SysSleep(5000)\nprint Time()\n', '00:00:05\n', {}, most_ms=4000)

ROLL = 'for i = 1 to 5\n\tprint Random(30000)\nend\n'
TWICE = [['--standins', DAY, 'main.haro']] * 2
case('R01', 'two runs draw the same numbers', ROLL, None, {}, runs=TWICE, pair='same')
case('R02', 'another instant draws others', ROLL, None, {}, files={'b.standins': clock('2026-01-02 00:00:00 UTC')}, runs=[['--standins', DAY, 'main.haro'], ['--standins', 'b.standins', 'main.haro']], pair='differ',
     err=line('2026-01-02 00:00:00 UTC'))
case('R03', 'a SEED draws others at the same instant', ROLL, None, {}, files={'b.standins': clock(SEED=7)}, runs=[['--standins', DAY, 'main.haro'], ['--standins', 'b.standins', 'main.haro']], pair='differ', err=line(SEED=7))
case('R04', 'and the same SEED the same, at another instant', ROLL, None, {'SEED': 7}, files={'b.standins': clock('2030-06-01 00:00:00 UTC', SEED=7)},
     runs=[['--standins', DAY, 'main.haro'], ['--standins', 'b.standins', 'main.haro']], pair='same', err=line('2030-06-01 00:00:00 UTC', SEED=7))
case('R05', 'SRandom is the program\'s own word, and is obeyed', 'SRandom(3)\n' + ROLL, None, {'SEED': 7}, runs=[['main.haro'], ['--standins', DAY, 'main.haro']], pair='same')
case('R06', 'two runs draw the same name for a temporary file', 'print TempName()\nprint TempName()\n', None, {}, runs=TWICE, pair='same', temp=True, on='native')
case('R07', 'a name that is taken is not given again', 'tName = TempName()\nprint FExists(tName)\nWrite(tName, "x")\nprint FExists(tName)\n', 'false\ntrue\n', {}, runs=TWICE, temp=True, on='native')
case('R08', 'the zone changes nothing of chance: it is one instant', ROLL, None, {}, files={'b.standins': clock(OFFSET=540)}, runs=[['--standins', DAY, 'main.haro'], ['--standins', 'b.standins', 'main.haro']], pair='same', err=line(OFFSET=540))
case('R09', 'chance begins from the SEED as it does from SRandom: the first number drawn is the one that it gives', 'iFirst = Random(30000)\niNext = Random(30000)\nSRandom(7)\nprint Random(30000) = iFirst and Random(30000) = iNext\n', 'true\n', {'SEED': 7})

case('S01', 'the run says each seat, those left out too', 'print 1\n', '1\n', {'name': 'late_shift', 'OFFSET': 60, 'STEP': 20, 'SEED': 4294967295})
case('S02', 'the program is not told: its arguments are its own', 'vAll = SysArgv\nprint Len(vAll)\nprint vAll[2]\nprint vAll[3]\n', '3\nmain.haro\none\n', {}, runs=[['--standins', DAY, 'main.haro', 'one']])
case('S03', 'a run with no stand-in says nothing', 'print 1\n', '1\n')
case('S04', 'the stand-in is said first, before what the run says of its path', 'print 1\n', '1\n', {}, env={'HARO_PATH': '1'}, err=None, err_begins=line() + 'path: ', on='native')
case('S05', 'a program kept from a run with a stand-in reads the real clock in a run without', 'print Date()[7] + Date()[8] + Date()[9] + Date()[10] = "1999"\n', 'false\n', {'at': '1999-05-05 00:00:00 UTC'}, err='',
     runs=[['--standins', DAY, 'main.haro'], ['main.haro']], env={'HARO_NOIMAGE': None}, on='native')
cases[-1]['err'] = ''
case('S06', 'and the other way', 'print Date()\n', '05/05/1999\n', {'at': '1999-05-05 00:00:00 UTC'}, runs=[['main.haro'], ['--standins', DAY, 'main.haro']], env={'HARO_NOIMAGE': None}, on='native')
case('S07', 'an error names its line as it does without', 'print 1\nprint 1 / 0\n', "1\n\nLine 2 Error (R1) : Can't divide by zero \nin file main.haro ", {}, exit=1)


def refused(why, file=DAY):
    return f'haro --standins: {file} is refused, and nothing ran -- {why}\n'


def no(id, what, text, why, **more):
    case(id, what, 'print 1\n', '', text, err=refused(why) if why else None, exit=2, **more)


EXAMPLE = 'an instant is written 2026-01-01 00:00:00 UTC, in the years 1900 to 9999'
no('N01', 'a file that is not there', None, None, runs=[['--standins', 'none.standins', 'main.haro']])
cases[-1]['err'] = refused('STANDINS_NOT_READ: no such file can be read', 'none.standins')
no('N02', 'a door that no stand-in exists for yet is refused by the court', 'DEFINE COMMAND c AS (RUNS "x") RATIONALE "A test"\n', None, has=[refused('UNKNOWN')[:-1]])
no('N03', 'a clock with no instant', 'DEFINE CLOCK fixed AS (OFFSET 60) RATIONALE "A test"\n', None, has=[refused('')[:-1]], lacks=['stand-in: '])
no('N04', 'an instant in other words', clock('yesterday'), f'CLOCK_AT: CLOCK fixed stands AT "yesterday", and {EXAMPLE}')
no('N05', 'an instant without its zone', clock('2026-01-01 00:00:00'), f'CLOCK_AT: CLOCK fixed stands AT "2026-01-01 00:00:00", and {EXAMPLE}')
no('N06', 'a day that the calendar does not have', clock('2026-02-30 00:00:00 UTC'), 'CLOCK_AT: CLOCK fixed stands AT "2026-02-30 00:00:00 UTC", and that month has 28 days')
no('N07', 'the 29th of February of 2100', clock('2100-02-29 00:00:00 UTC'), 'CLOCK_AT: CLOCK fixed stands AT "2100-02-29 00:00:00 UTC", and that month has 28 days')
no('N08', 'an hour that no day has', clock('2026-01-01 24:00:00 UTC'), f'CLOCK_AT: CLOCK fixed stands AT "2026-01-01 24:00:00 UTC", and {EXAMPLE}')
no('N09', 'a year before 1900', clock('1899-12-31 00:00:00 UTC'), f'CLOCK_AT: CLOCK fixed stands AT "1899-12-31 00:00:00 UTC", and {EXAMPLE}')
no('N10', 'a zone that no place has', clock(OFFSET=900), 'CLOCK_OFFSET: OFFSET is the minutes east of UTC, from -840 to 840, and 900 is outside that')
no('N11', 'a clock that goes back', clock(STEP=-1), 'CLOCK_STEP: STEP is the milliseconds a clock moves after each reading, from 0 to 31536000000, and -1 is outside that')
no('N12', 'a step with a fraction', clock(STEP=1.5), 'CLOCK_STEP: STEP is the milliseconds a clock moves after each reading, from 0 to 31536000000, and 1.5 is outside that')
no('N13', 'a seed that SRandom would not take', clock(SEED=4294967296), 'CLOCK_SEED: SEED is a number that SRandom takes, from 0 to 4294967295, and 4294967296 is outside that')
no('N14', 'two clocks', clock() + clock(name='late'), 'STANDIN_TWICE: it declares two clocks, fixed and late, and a run has one')
no('N15', 'a file that stands in for nothing', '-- nothing yet\n', 'PARSE: A standins file declares nothing')
no('N16', 'no reason given', 'DEFINE CLOCK fixed AS (AT "2026-01-01 00:00:00 UTC")\n', None, has=[refused('')[:-1]], lacks=['stand-in: '])
USAGE = 'haro --standins: a file of stand-ins, then the program: haro --standins day.standins prog.haro\n'
no('N17', 'the option with no program after its file', clock(), None, runs=[['--standins', DAY]])
cases[-1]['err'] = USAGE
no('N18', 'the option with no file', clock(), None, runs=[['--standins', 'main.haro']])
cases[-1]['err'] = USAGE
no('N19', 'the option given twice', clock(), None, runs=[['--standins', DAY, '--standins', DAY, 'main.haro']])
cases[-1]['err'] = USAGE
no('N20', 'a haro that finds no forge', clock(), None, env={'HARO_HOME': 'nowhere'}, has=[refused('')[:-1]], lacks=['stand-in: '])
for i, (what, at) in enumerate([('another sign between the day and the hour', '2026-01-01T00:00:00 UTC'), ('a letter for a digit', '2026-O1-01 00:00:00 UTC'),
                                ('a minute past 59', '2026-01-01 23:60:00 UTC'), ('a second past 59', '2026-01-01 23:59:60 UTC'),
                                ('a thirteenth month', '2026-13-01 00:00:00 UTC'), ('no month', '2026-00-01 00:00:00 UTC'), ('no day', '2026-01-00 00:00:00 UTC')]):
    no(f'N{21 + i}', what, clock(at), f'CLOCK_AT: CLOCK fixed stands AT "{at}", and {EXAMPLE}')
no('N28', 'the 31st of April', clock('2026-04-31 00:00:00 UTC'), 'CLOCK_AT: CLOCK fixed stands AT "2026-04-31 00:00:00 UTC", and that month has 30 days')
no('N29', 'a zone too far west', clock(OFFSET=-841), 'CLOCK_OFFSET: OFFSET is the minutes east of UTC, from -840 to 840, and -841 is outside that')
no('N30', 'the option before a command of haro', clock(), None, runs=[['--standins', DAY, 'check', 'main.haro']])
cases[-1]['err'] = USAGE

DOORS = 'load "doors.haro"\nsDoors = doors\'DEFINE CLOCK fixed AS (AT "2026-01-01 00:00:00 UTC") RATIONALE "A test"\'\nprint Date()\n'
case('P01', 'a program declares no clock among its doors: its court has no such word, when the program is compiled', DOORS, None, exit=1, err=None, has=['UNKNOWN', 'line 2 of main.haro'])
MAKES = '''load "standins.haro"
load "doors.haro"
sDoors = doors'DEFINE ROOT here AS (AT ".", ALLOWS [read, write]) RATIONALE "The folder of the test"
DEFINE COMMAND subject AS (ITSELF yes, TAKES [option, place, place]) RATIONALE "The program under test"'
sDay = standins.Judge('DEFINE CLOCK fixed AS (AT "2031-07-09 00:00:00 UTC") RATIONALE "A test"')
Write(sDoors.Place("here", "made.standins"), sDay.Text())
hCall = sDoors.Invocation("subject", ["--standins", sDoors.Place("here", "made.standins"), sDoors.Place("here", "subject.haro")])
rRun = hCall.Run()
print rRun.iCode
print rRun.tOutput
print rRun.tErrors
'''
case('P02', 'a test written in Haro makes the stand-in, judges it, and starts its subject with it', MAKES, '0\n09/07/2031\n' + line('2031-07-09 00:00:00 UTC'), files={'subject.haro': 'print Date()\n'})
case('P03', 'a sentence of standins changes nothing of the program that holds it', 'load "standins.haro"\nsDay = standins\'DEFINE CLOCK fixed AS (AT "1999-01-01 00:00:00 UTC") RATIONALE "A test"\'\nprint Date()[7] + Date()[8] = "19"\n',
     'false\n')
case('P04', 'a program started by one that has a stand-in reads the real clock: a stand-in is for one run', '''load "doors.haro"
sDoors = doors'DEFINE ROOT here AS (AT ".") RATIONALE "The folder"
DEFINE COMMAND other AS (ITSELF yes, TAKES [place]) RATIONALE "Another program"'
rRun = sDoors.Invocation("other", [sDoors.Place("here", "other.haro")]).Run()
print Date()
print rRun.tOutput
''', '01/01/2026\nfalse\n', {}, files={'other.haro': 'print Date() = "01/01/2026" and Clock() = 0\n'})

case('V01', 'HARO_CLOCK_AGE is not read any more', 'print Clock() < 60 * ClocksPerSecond()\n', 'true\n', env={'HARO_CLOCK_AGE': '2160000000'})
case('V02', 'nor HARO_TEMPNAME_SEED: two runs draw two names', 'print TempName()\n', None, runs=[['main.haro']] * 2, pair='differ', env={'HARO_TEMPNAME_SEED': '7'}, temp=True, on='native')

case('K01', 'without a stand-in a second by the clock is a second by the watch', 'iStart = Clock()\nwhile Clock() - iStart < ClocksPerSecond()\nend\nprint true\n', 'true\n', least_ms=950)
case('K02', 'and a sleep waits', 'SysSleep(700)\nprint true\n', 'true\n', least_ms=690)
case('K03', 'and the clock goes on through a sleep', 'iStart = Clock()\nSysSleep(700)\nprint (Clock() - iStart) / ClocksPerSecond() >= 0.6\n', 'true\n', on='windows')

case('B01', 'a page gives no stand-in, and says so', 'print 1\n', '', {}, exit=2, on='wasm', err='haro --standins: a browser\'s haro takes no stand-ins\n')

for c in cases:
    if c.get('on') is None and any(r and r[0].startswith('--') for r in c['runs']):
        c['on'] = 'native'
for i in {c['id'] for c in cases if c['id'][0] == 'P'} | {'N20'}:
    next(c for c in cases if c['id'] == i)['on'] = 'native'

fx = {'version': '0.106', 'task': 'HARO-STANDINCLOCK-01', 'law': __doc__.strip().split('\n')[0], 'cases': cases}
with open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n') as f:
    json.dump(fx, f, indent=1, ensure_ascii=False)
    f.write('\n')
print(len(cases), 'cases')
