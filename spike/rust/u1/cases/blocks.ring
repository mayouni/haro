$g = 1
within $g = 2
	? $g
	if $g = 2
		within $g = 3
			? $g
		done
	ok
done
using oFile = new File("x")
	oFile.Read()
	try
		raise("a")
	catch e
		? e
	done
done
try
	raise("b")
catch cError
	? cError
finally
	? "last"
done
try raise("c") catch
	e
done
try raise("d") catch(e) ? e done
within
within = 3
class File
	func init cName
	func Read
		within $g = 4
			? $g
		done
	func Close
