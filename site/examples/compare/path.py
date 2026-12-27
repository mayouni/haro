# the name of a note, as a visitor sends it
given = "../payroll.txt"
with open("notes/" + given) as note:
    print(note.read().strip())
