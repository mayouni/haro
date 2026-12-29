# lists: copies and what they share, items changed in place, deep and wide ones, a list that holds itself through an object
a = [1, [2, [3, [4]]], "x"]
b = a
b[2][2][2][1] = 40
? a[2][2][2][1] + b[2][2][2][1]
a[2] = a
? len(a[2][2])
a = [1, 2, 3]
a + a
? a
a[5] = 9
? a
