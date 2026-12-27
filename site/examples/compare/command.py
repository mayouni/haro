import subprocess

# a name, as a visitor sends it
name = "ada & echo and this ran too"
subprocess.run("echo hello " + name, shell=True)
