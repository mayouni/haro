"""Programs that serve a page or answer requests, for U3's comparison: each is started, this file is its visitor over plain sockets, and every
byte it sent back is part of its answer. {PORT} is the program's own port, the same for every build."""
import os
import socket
import subprocess
import time

GET = b'GET / HTTP/1.1\r\nHost: here\r\n\r\n'


def post(body, more=b''):
    return b'POST / HTTP/1.1\r\nHost: here\r\n' + more + b'Content-Length: %d\r\n\r\n' % len(body) + body


# name -> (the file's end, the program, what the visitor sends; a list is sent in pieces, a pause between them; a text names a file the
# program writes, and the visitor waits for it)
SERVED = {
    'page.haro': ('.haro', '''print WebServe({PORT})
print WebServe({PORT})
vForm = WebWait("<h1>one é</h1>")
print Len(vForm)
for vRow in vForm
	print vRow[1] + " = [" + vRow[2] + "]"
end
vAgain = WebWait("<h1>two</h1>")
print Len(vAgain)
print vAgain
vEmpty = WebWait("three")
print Len(vEmpty)
WebBye("<h1>Goodbye</h1>")
print "after"
''', [GET, post(b'name=Ada+Lovelace&note=a%20b%26c&empty=&alone&x=%zz&u=%C3%A9&='), GET, [post(b'part=one&q=2')[:60], post(b'part=one&q=2')[60:]], b'no request at all\r\n\r\n', post(b''), GET]),
    'page.ring': ('.ring', '''? web_serve({PORT})
aForm = web_wait("<p>" + 5 + "</p>")
? aForm
? len(aForm)
? web_done()
? web_wait("nobody") = NULL
? type(web_wait("nobody"))
web_bye("nothing")
? "end"
''', [post(b'&&a=1&&b=2&a=3&'), ]),
    'requests.haro': ('.haro', '''print rpp_http_next()
print rpp_http_listen({PORT})
print rpp_http_listen({PORT})
print rpp_http_next(20)
print "[" + rpp_http_method() + rpp_http_path() + rpp_http_query() + rpp_http_header("Host") + rpp_http_body() + "]"
print rpp_http_reply(200, "text/plain", "to nobody")
Write("ready.txt", "nobody came")
bOn = true
while bOn
	iGot = rpp_http_next(5000)
	print iGot
	print rpp_http_method() + " " + rpp_http_path() + " ? " + rpp_http_query()
	print "[" + rpp_http_header("X-Said") + "] [" + rpp_http_header("host") + "] [" + rpp_http_header("none") + "]"
	print Len(rpp_http_body())
	print Left(rpp_http_body(), 60)
	tPath = rpp_http_path()
	if tPath = "/stop"
		bOn = false
	end
	if tPath = "/none"
		print "left without a reply"
	elseif tPath = "/bad"
		try
			print rpp_http_reply(200, "text/plain" + Char(13) + Char(10) + "X-Bad: 1", "x")
		catch eIt
			print eIt.Message()
		end
		try
			print rpp_http_reply(200, Copy("t", 201), "x")
		catch eIt
			print eIt.Message()
		end
		print rpp_http_reply(400, "text/plain; charset=utf-8", "refused")
	elseif tPath = "/status"
		print rpp_http_reply(Integer(rpp_http_query()), "text/plain", "")
	else
		print rpp_http_reply(200, "text/html", "<p>" + tPath + "</p>")
		print rpp_http_reply(200, "text/html", "twice")
	end
end
''', ['ready.txt', b'GET /first?a=1&b=2 HTTP/1.1\r\nHost: here\r\nX-Said:  \t spaced out \t\r\n\r\n', b'PUT /put HTTP/1.1\r\nhost:there\r\nContent-Length: 11\r\n\r\nhello world and more',
           [b'POST /pieces HTTP/1.1\r\nContent-Le', b'ngth: 9\r\n\r\n1234', b'56789'], b'POST /big HTTP/1.1\r\ncontent-length: 200000\r\n\r\n' + b'0123456789' * 20000,
           b'GET /none HTTP/1.1\r\n\r\n', b'GET /bad HTTP/1.1\r\n\r\n', b'POST /huge HTTP/1.1\r\nContent-Length: 99999999\r\n\r\n', b'GET\r\n\r\n']
        + [b'GET /status?%d HTTP/1.1\r\n\r\n' % n for n in (201, 204, 404, 405, 409, 413, 422, 503, 299, 99, 1000)] + [b'GET /stop HTTP/1.1\r\n\r\n']),
}


def visit(port, sends, cwd):
    """what the program sent back to each of these, one after the other"""
    back = []
    for s in sends:
        got = b''
        if isinstance(s, str):
            for _ in range(500):
                if os.path.exists(os.path.join(cwd, s)):
                    break
                time.sleep(0.02)
            continue
        for t in range(200):
            try:
                c = socket.create_connection(('127.0.0.1', port), 5)
                break
            except OSError:
                time.sleep(0.02)
        else:
            back.append(b'nobody there')
            continue
        try:
            c.settimeout(10)
            for i, piece in enumerate(s if isinstance(s, list) else [s]):
                if i:
                    time.sleep(0.05)
                c.sendall(piece)
            while True:
                b = c.recv(65536)
                if not b:
                    break
                got += b
        except OSError as e:
            got += b' [%s]' % type(e).__name__.encode()
        finally:
            c.close()
        back.append(got)
    return back


def serve(exe, args, cwd, env, port, sends):
    p = subprocess.Popen([exe] + args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, env=env)
    try:
        back = visit(port, sends, cwd)
        out, err = p.communicate(timeout=20)
        return out, err, p.returncode, back
    except subprocess.TimeoutExpired:
        p.kill()
        out, err = p.communicate()
        return out, err, 'no end', []
