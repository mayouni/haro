def total(top):
    s = 0
    for i in range(1, top + 1):
        if i % 3 == 0 or i % 5 == 0:
            s += i
    return s

print(total(20000000))
