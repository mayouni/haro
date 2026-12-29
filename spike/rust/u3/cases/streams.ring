# the same from a .ring file, where a file that is not there answers otherwise
f = fopen("s.txt", "w+")
? fwrite(f, "alpha" + nl + "beta" + nl)
? fseek(f, 0, 0)
? fgets(f, 50)
? ftell(f)
? feof(f)
? fgets(f, 50)
? fgets(f, 50)
? feof(f)
? fgetc(f)
? fputs(f, "gamma")
? ftell(f)
? fseek(f, 2.9, 0)
? fread(f, 3.9)
? fclose(f)
try
	f2 = fopen("none.txt", "r")
	? isnull(f2)
	? type(f2)
	? f2
	? fread(f2, 4)
catch
	? cCatchError
done
try
	? fclose(f)
catch
	? cCatchError
done
? perror("said")
f3 = fopen("s.txt", "a")
? fputc(f3, "z")
? fputc(f3, "long")
? fclose(f3)
? read("s.txt")
? type(stdout) + " " + type(f3)
? isPointer(f3)
aF = [ f3, 5 ]
? len(aF)
? type(aF[1])
