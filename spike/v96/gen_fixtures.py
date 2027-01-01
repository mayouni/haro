"""Haro v0.96 (D122): the clock is whole, and a file position is whole. The fixtures, written before any code.

Three rows, all seen beside v0.95 (HF-204, point 5) or while writing these cases:

  HARO-CLOCK-WIDE-01      on Windows `Clock()` is the C library's clock, a number of 32 bits there: its largest value is 2,147,483,647
                          milliseconds, 24.8 days of a program's life. It becomes a whole number of 64 bits.
  HARO-CLOCK-BROWSER-01   in the browser build `Clock()` counts nanoseconds and `ClocksPerSecond()` answered 1,000,000 (measured on v0.95:
                          a loop of 2.3 seconds read 2,333,566,800 ticks). It answers 1,000,000,000, the unit the clock counts in.
  HARO-FSEEK-WHOLE-01     in a `.haro` file `FSeek(hF, 2.5, 0)` went to byte 2 without a word. A position with a fraction is refused by name.

No court waits 24.8 days: a case is given a clock (`haro --standins`, v0.106), and sleeps that long on it.

A case may carry `env` (variables of its run), `on` ("wasm": the browser build alone, under vm/wasm/run.mjs) and `least_ms` (its run takes
at least that long by the court's own watch: a second by the clock is a second).

CHANGED BY v0.98 (D125, the Principal's "Yes, both"): FSeek refuses by type, as every whole-number built-in does, under the name
INTEGER_EXPECTED. The W cases and B03 carry the new words; W06 and W08, which held that a whole decimal or float is taken, now hold that
an integer is taken however it is made. The clock's cases are as they were written.

CHANGED BY v0.106 (D124 (d), D152): C01, C02, C03 and C05 aged the program by a variable, HARO_CLOCK_AGE, which is gone; they are given a clock and
sleep on it, and C03's moves a tenth of a second at each reading. C06 and C07, which held what that variable does not read, are gone with it. What
the machine's own clock answers after 24.8 days is asked of its arithmetic, in vm/rust/src/run/times.rs (`a_program_of_many_days`).

  python spike/v96/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []

DAY = 86400 * 1000
D25 = 25 * DAY                  # 2,160,000,000 ms: past the largest 32-bit clock
Y30 = 30 * 365 * DAY            # 946,080,000,000 ms
NEAR = 2147483000               # 647 ms before the largest 32-bit clock
TEN = {'ten.txt': '0123456789'}
OPEN = 'hF = FOpen("ten.txt", "rb")\nFSeek(hF, 4, 0)\n'
TODO = ' -- say what is meant: Floor(x), Ceil(x), or Integer(x) when it is whole'


def msg(arg, value):
    return f"Error (INTEGER_EXPECTED) : FSeek's {arg} takes an integer, and this is {value}{TODO}"


CODE = '\nINTEGER_EXPECTED\n4\n4\n'
WAIT = ('iStart = Clock()\niNow = iStart\nwhile iNow - iStart < %s\n\tiNow = Clock()\n\tif iNow < iStart\n\t\texit\n\tend\nend\n')


def case(cid, what, main, has, exit_code=0, files=None, name='main.haro', lacks=None, env=None, on=None, least_ms=None):
    c = {'id': cid, 'what': what, 'files': dict({name: main}, **(files or {})), 'runs': [[name]], 'has': has, 'exit': exit_code}
    if lacks:
        c['lacks'] = lacks
    if env:
        c['env'] = env
    if on:
        c['on'] = on
    if least_ms:
        c['least_ms'] = least_ms
    cases.append(c)


def aged(ms, step=0):
    """what a case is given to be so many milliseconds old: a clock, and the sleep it begins with"""
    return f'SysSleep({ms})\n', f'DEFINE CLOCK old AS (AT "2026-01-01 00:00:00 UTC", STEP {step}) RATIONALE "A program that has run for days"\n'


def old(cid, what, ms, main, has, step=0, name='main.haro'):
    sleep, clock = aged(ms, step)
    case(cid, what, (sleep.lower() if name.endswith('.ring') else sleep) + main, has, files={'old.standins': clock}, name=name)
    cases[-1]['runs'] = [['--standins', 'old.standins', name]]


def refused(call):
    """the call caught: its words, its code, then where the file stands and what it reads there"""
    return OPEN + f'try\n\tprint {call}\ncatch e\n\tprint e.Message()\n\tprint e.Code()\nend\nprint FTell(hF)\nprint FRead(hF, 1)\nFClose(hF)\n'


# ---- the clock past 24.8 days ---------------------------------------------------------------------------------------------------------
old('C01', 'a program 25 days old reads a clock past the largest 32-bit number, and within a minute of its age', D25,
     'iNow = Clock()\nprint iNow > 2147483647\nprint iNow >= 2160000 * ClocksPerSecond()\nprint iNow < 2160060 * ClocksPerSecond()\n',
     ['true\ntrue\ntrue\n'])
old('C02', 'a program 30 years old reads its age, to the minute', Y30,
     'iNow = Clock()\nprint iNow >= 946080000 * ClocksPerSecond()\nprint iNow < 946080060 * ClocksPerSecond()\n',
     ['true\ntrue\n'])
old('C03', 'the clock goes on across the largest 32-bit number while the program runs: it never goes back', NEAR,
     WAIT % 'ClocksPerSecond()' + 'print iStart > 0\nprint iNow > iStart\nprint iNow > 2147483647\n',
     ['true\ntrue\ntrue\n'], step=100)
case('C04', 'a young program reads a small clock, as it did',
     'print Clock() >= 0\nprint Clock() < 60 * ClocksPerSecond()\nprint ClocksPerSecond() > 0\n', ['true\ntrue\ntrue\n'])
old('C05', 'a .ring file reads the same clock', D25,
     '? clock() > 2147483647\n? clock() >= 2160000 * clockspersecond()\n? clock() < 2160060 * clockspersecond()\n', ['1\n1\n1\n'],
     name='main.ring')
case('C08', 'a second by the clock is a second by the watch',
     WAIT % 'ClocksPerSecond()' + 'print iNow > iStart\n', ['true\n'], least_ms=950)

# ---- the browser build ----------------------------------------------------------------------------------------------------------------
case('B01', 'in the browser build ClocksPerSecond says the unit Clock counts in, a nanosecond',
     'print ClocksPerSecond()\n', ['1000000000\n'], on='wasm')
case('B02', 'in the browser build five seconds by the clock are five seconds by the watch',
     WAIT % '5 * ClocksPerSecond()' + 'print iNow > iStart\n', ['true\n'], on='wasm', least_ms=4800)
case('B03', 'the browser build refuses a position with a fraction in the same words',
     refused('FSeek(hF, 2.5, 0)'), [msg('offset', 'the decimal 2.5') + CODE], files=TEN, on='wasm')

# ---- a position is whole --------------------------------------------------------------------------------------------------------------
case('W01', 'a position with a fraction is refused by name, and the file stays where it stood',
     refused('FSeek(hF, 2.5, 0)'), [msg('offset', 'the decimal 2.5') + CODE], files=TEN)
case('W02', 'a quotient that is not whole is refused',
     refused('FSeek(hF, 7 / 2, 0)'), [msg('offset', 'the decimal 3.5') + CODE], files=TEN)
case('W03', 'a float with a fraction is refused, and named a float',
     refused('FSeek(hF, 2.5f, 0)'), [msg('offset', 'the float 2.5f') + CODE], files=TEN)
case('W04', 'a fraction below zero, counted from the end, is refused',
     refused('FSeek(hF, -0.5, 2)'), [msg('offset', 'the decimal -0.5') + CODE], files=TEN)
case('W05', 'the origin is whole too',
     refused('FSeek(hF, 2, 1.5)'), [msg('origin', 'the decimal 1.5') + CODE], files=TEN)
case('W06', 'an integer is taken however it is made: written, floored, converted',
     'hF = FOpen("ten.txt", "rb")\nprint FSeek(hF, 2, 0)\nprint FTell(hF)\nprint FSeek(hF, Floor(9 / 2), 0)\nprint FTell(hF)\n'
     'print FSeek(hF, Integer(3.0), 0)\nprint FTell(hF)\nprint FSeek(hF, 1, 1)\nprint FTell(hF)\nFClose(hF)\n',
     ['0\n2\n0\n4\n0\n3\n0\n4\n'], files=TEN, lacks=['INTEGER_EXPECTED'])
case('W07', 'a .ring file reads as Ring reads: the fraction is cut',
     'fp = fopen("ten.txt", "rb")\n? fseek(fp, 2.5, 0)\n? ftell(fp)\n? fseek(fp, 2, 1.5)\n? ftell(fp)\nfclose(fp)\n',
     ['0\n2\n0\n4\n'], files=TEN, name='main.ring', lacks=['INTEGER_EXPECTED'])
case('W08', 'the forms the refusal names are taken',
     'hF = FOpen("ten.txt", "rb")\nprint FSeek(hF, Floor(2.5), 0)\nprint FTell(hF)\nprint FSeek(hF, Integer(Round(3.5f, 0)), 0)\nprint FTell(hF)\nFClose(hF)\n',
     ['0\n2\n0\n4\n'], files=TEN, lacks=['INTEGER_EXPECTED'])
case('W09', 'not caught, the refusal ends the program at its line, with 1',
     'hF = FOpen("ten.txt", "rb")\nprint FSeek(hF, 2.5, 0)\nprint "after"\n', ['Line 2 ' + msg('offset', 'the decimal 2.5')], exit_code=1,
     files=TEN, lacks=['after'])

fx = {
    'version': '0.96',
    'rows': ['HARO-CLOCK-WIDE-01', 'HARO-CLOCK-BROWSER-01', 'HARO-FSEEK-WHOLE-01'],
    'law': 'the clock is a whole number of 64 bits whose unit ClocksPerSecond says, on every platform; in a .haro file a file position '
           'with a fraction is refused by name',
    'cases': cases,
}
json.dump(fx, open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), indent=1, ensure_ascii=False)
print(len(cases), 'cases')
